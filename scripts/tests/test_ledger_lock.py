"""The ledger write lock: no row lost when processes write together, and what happens when the lock is stuck."""

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from helpers import LEDGER, env_for


def add_cmd(f, i, script=LEDGER):
    return [
        sys.executable, str(script), "add", "--model", "haiku", "--role", "runner",
        "--outcome", "pass", "--task", f"add-{i}", "--file", str(f),
    ]  # fmt: skip


def sh(cmd, tmp_path, extra=None):
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", check=False, env=env_for(tmp_path / "_home", extra)
    )


def parallel_adds(f, tmp_path, n, extra=None, workers=20):
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(lambda i: sh(add_cmd(f, i), tmp_path, extra), range(n)))


def tasks_in(f):
    """The task of every line; fails when a line is not one whole JSON row."""
    return [json.loads(x)["task"] for x in f.read_bytes().splitlines() if x.strip()]


def test_20_parallel_adds_give_20_whole_rows(tmp_path):
    f = tmp_path / "ledger.jsonl"
    results = parallel_adds(f, tmp_path, 20)
    assert all(r.returncode == 0 for r in results), [r.stderr for r in results if r.returncode]
    assert sorted(tasks_in(f)) == sorted(f"add-{i}" for i in range(20))
    assert not (tmp_path / "ledger.jsonl.lock").exists()


def test_split_append_like_windows_loses_nothing_with_the_lock(tmp_path):
    f = tmp_path / "ledger.jsonl"
    results = parallel_adds(f, tmp_path, 40, {"MAESTRO_TEST_SPLIT_APPEND": "1"})
    assert all(r.returncode == 0 for r in results), [r.stderr for r in results if r.returncode]
    assert sorted(tasks_in(f)) == sorted(f"add-{i}" for i in range(40))


def test_split_append_loses_rows_without_the_lock(tmp_path):
    """The check that the test above can fail: with the lock off, the same run drops rows."""
    f = tmp_path / "ledger.jsonl"
    extra = {"MAESTRO_TEST_SPLIT_APPEND": "1", "MAESTRO_TEST_NO_LOCK": "1"}
    results = parallel_adds(f, tmp_path, 40, extra)
    assert all(r.returncode == 0 for r in results)
    assert len(f.read_bytes().splitlines()) < 40


def test_add_writes_the_row_and_warns_when_the_lock_is_held(tmp_path):
    f = tmp_path / "ledger.jsonl"
    lock = tmp_path / "ledger.jsonl.lock"
    lock.write_text("", encoding="utf-8")  # fresh, held by someone else
    t0 = time.time()
    r = sh(add_cmd(f, 1), tmp_path, {"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"})
    assert r.returncode == 0, r.stderr
    assert time.time() - t0 < 5
    assert tasks_in(f) == ["add-1"]
    warning = [x for x in r.stderr.splitlines() if x.strip()]
    assert len(warning) == 1 and warning[0].startswith("warning:") and "without the lock" in warning[0]
    assert lock.exists()  # not ours: left alone


def test_rate_exits_1_and_writes_nothing_when_the_lock_is_held(tmp_path):
    f = tmp_path / "ledger.jsonl"
    row = {"ts": "2026-11-24T10:00:01+00:00", "model": "sonnet", "role": "builder", "kind": "builder", "tokens": 1,
           "duration_ms": 1, "outcome": "unrated", "task": "t", "agent_id": "ag1"}  # fmt: skip
    f.write_text(json.dumps(row) + "\n", encoding="utf-8")
    before = f.read_bytes()
    (tmp_path / "ledger.jsonl.lock").write_text("", encoding="utf-8")
    r = sh(
        [sys.executable, str(LEDGER), "rate", "--agent-id", "ag1", "--outcome", "pass", "--file", str(f)],
        tmp_path,
        {"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"},
    )
    assert r.returncode == 1
    assert "could not lock" in r.stderr and "nothing was written" in r.stderr
    assert f.read_bytes() == before


def test_stale_lock_is_cleared_and_the_write_goes_through(tmp_path):
    f = tmp_path / "ledger.jsonl"
    lock = tmp_path / "ledger.jsonl.lock"
    lock.write_text("", encoding="utf-8")
    old = time.time() - 60
    os.utime(lock, (old, old))
    r = sh(add_cmd(f, 1), tmp_path)
    assert r.returncode == 0 and r.stderr == ""
    assert tasks_in(f) == ["add-1"] and not lock.exists()
