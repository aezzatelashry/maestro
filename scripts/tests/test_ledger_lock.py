"""The ledger write lock: no row lost when processes write together, and what happens when the lock is stuck."""

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import hooklib
from helpers import LEDGER, env_for, hold_lock, hook, install_project, stop_payload, transcript, write_tx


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
    # a Windows lock file stays after the unlock (the lock is a byte lock); elsewhere it is removed
    assert (tmp_path / "ledger.jsonl.lock").exists() == (os.name == "nt")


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


def test_add_spills_the_row_and_warns_when_the_lock_is_held(tmp_path):
    f = tmp_path / "ledger.jsonl"
    lock = tmp_path / "ledger.jsonl.lock"
    with hold_lock(lock, tmp_path / "_home"):  # held by a real process
        t0 = time.time()
        r = sh(add_cmd(f, 1), tmp_path, {"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"})
    assert r.returncode == 0, r.stderr
    assert time.time() - t0 < 5
    assert not f.exists()  # the ledger is not touched without the lock; the row waits in a spill file
    assert len(list(tmp_path.glob("ledger.jsonl.spill.*"))) == 1
    warning = [x for x in r.stderr.splitlines() if x.strip()]
    assert len(warning) == 1 and warning[0].startswith("warning:") and "spill" in warning[0]


def test_rate_exits_1_and_writes_nothing_when_the_lock_is_held(tmp_path):
    f = tmp_path / "ledger.jsonl"
    row = {"ts": "2026-11-24T10:00:01+00:00", "model": "sonnet", "role": "builder", "kind": "builder", "tokens": 1,
           "duration_ms": 1, "outcome": "unrated", "task": "t", "agent_id": "ag1"}  # fmt: skip
    f.write_text(json.dumps(row) + "\n", encoding="utf-8")
    before = f.read_bytes()
    cmd = [sys.executable, str(LEDGER), "rate", "--agent-id", "ag1", "--outcome", "pass", "--file", str(f)]
    with hold_lock(tmp_path / "ledger.jsonl.lock", tmp_path / "_home"):
        r = sh(cmd, tmp_path, {"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"})
    assert r.returncode == 1
    assert "could not lock" in r.stderr and "nothing was written" in r.stderr
    assert f.read_bytes() == before


def test_old_lock_file_does_not_block_the_write(tmp_path):
    f = tmp_path / "ledger.jsonl"
    lock = tmp_path / "ledger.jsonl.lock"
    lock.write_text("", encoding="utf-8")
    old = time.time() - 60
    os.utime(lock, (old, old))
    t0 = time.time()
    r = sh(add_cmd(f, 1), tmp_path)
    assert r.returncode == 0 and r.stderr == ""
    assert tasks_in(f) == ["add-1"]
    assert time.time() - t0 < 3  # no wait for the timeout
    # elsewhere a lock file that old is taken over and removed; on Windows nobody holds the byte, the file stays
    assert lock.exists() == (os.name == "nt")


# the SubagentStop hook is the writer that runs in real use: it shares the lock and the append


def hook_ledger(project):
    return project / ".claude" / "conductor" / "ledger.jsonl"


def run_hooks(project, n, extra=None):
    install_project(project)  # once, before the parallel runs: the hook would otherwise copy it on demand
    tx = write_tx(project / "t.jsonl", transcript())

    def one(i):
        return hook("subagent_stop", stop_payload(tx, agent_id=f"hook-{i}"), project, env_extra=extra)

    with ThreadPoolExecutor(20) as pool:
        return list(pool.map(one, range(n)))


def agent_ids_in(f):
    return sorted(json.loads(x)["agent_id"] for x in f.read_bytes().splitlines() if x.strip())


def test_20_parallel_hook_runs_with_split_append_give_20_whole_rows(tmp_path):
    results = run_hooks(tmp_path, 20, {"MAESTRO_TEST_SPLIT_APPEND": "1"})
    assert all(r.returncode == 0 for r in results)
    assert agent_ids_in(hook_ledger(tmp_path)) == sorted(f"hook-{i}" for i in range(20))


def test_hook_split_append_breaks_the_ledger_without_the_lock(tmp_path):
    results = run_hooks(tmp_path, 20, {"MAESTRO_TEST_SPLIT_APPEND": "1", "MAESTRO_TEST_NO_LOCK": "1"})
    assert all(r.returncode == 0 for r in results)
    f = hook_ledger(tmp_path)
    try:
        ok = agent_ids_in(f) == sorted(f"hook-{i}" for i in range(20))
    except ValueError:  # a line that is not one JSON row
        ok = False
    assert not ok


def test_hook_add_and_rate_together_lose_nothing(tmp_path):
    install_project(tmp_path)
    f = hook_ledger(tmp_path)
    pre = [
        {"ts": f"2026-11-24T10:00:{i:02d}+00:00", "model": "sonnet", "role": "builder", "kind": "builder",
         "tokens": 1, "duration_ms": 1, "outcome": "unrated", "task": f"pre-{i}", "agent_id": f"pre-{i}"}
        for i in range(10)
    ]  # fmt: skip
    f.write_text("".join(json.dumps(r) + "\n" for r in pre), encoding="utf-8")
    tx = write_tx(tmp_path / "t.jsonl", transcript())
    extra = {"MAESTRO_TEST_SPLIT_APPEND": "1"}
    home = tmp_path / "_home"

    def job(i):
        if i % 3 == 0:
            return hook("subagent_stop", stop_payload(tx, agent_id=f"hook-{i}"), tmp_path, env_extra=extra)
        if i % 3 == 1:
            return sh(add_cmd(f, i), home.parent, extra)
        k = i // 3
        cmd = [sys.executable, str(LEDGER), "rate", "--agent-id", f"pre-{k}", "--outcome", "pass", "--file", str(f)]
        return sh(cmd, home.parent, extra)

    with ThreadPoolExecutor(20) as pool:
        results = list(pool.map(job, range(30)))
    assert all(r.returncode == 0 for r in results), [r.stderr for r in results if r.returncode]
    rows = [json.loads(x) for x in f.read_bytes().splitlines() if x.strip()]
    dispatches = [r for r in rows if r.get("type") != "rating"]
    ratings = [r for r in rows if r.get("type") == "rating"]
    assert len(dispatches) == 10 + 10 + 10 and len(ratings) == 10
    out = sh([sys.executable, str(LEDGER), "report", "--json", "--file", str(f)], home.parent)
    merged = {r["task"]: r["outcome"] for r in json.loads(out.stdout)["rows"] if r["task"].startswith("pre-")}
    assert merged == {f"pre-{i}": "pass" for i in range(10)}


def test_hook_spills_the_row_and_logs_a_warning_when_the_lock_is_held(tmp_path):
    install_project(tmp_path)
    cdir = tmp_path / ".claude" / "conductor"
    tx = write_tx(tmp_path / "t.jsonl", transcript())
    with hold_lock(cdir / "ledger.jsonl.lock", tmp_path / "_home"):
        r = hook("subagent_stop", stop_payload(tx), tmp_path, env_extra={"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"})
    assert r.returncode == 0
    assert not (cdir / "ledger.jsonl").exists()
    assert len(list(cdir.glob("ledger.jsonl.spill.*"))) == 1
    log = (cdir / "hooks.log").read_text(encoding="utf-8")
    assert "could not lock" in log and "spill" in log


# the lock itself: same checks on every system, the mechanism differs (Windows byte lock, or lock file elsewhere)

HOLDER = """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import hooklib
with hooklib.file_lock(Path(sys.argv[2]), timeout=10):
    print("held", flush=True)
    time.sleep(60)
"""

COUNTER = """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import hooklib
lock, counter = Path(sys.argv[2]), Path(sys.argv[3])
for _ in range(5):
    with hooklib.file_lock(lock, timeout=30):
        n = int(counter.read_text())
        time.sleep(0.003)  # a second process inside the section would write a stale number
        counter.write_text(str(n + 1))
"""

HOOKS = str(Path(LEDGER).resolve().parent / "hooks")


def test_lock_keeps_processes_apart_and_a_killed_holder_does_not_block(tmp_path):
    lock, counter = tmp_path / "x.lock", tmp_path / "counter"
    counter.write_text("0", encoding="utf-8")
    env = env_for(tmp_path / "_home")
    procs = [
        subprocess.Popen([sys.executable, "-c", COUNTER, HOOKS, str(lock), str(counter)], env=env) for _ in range(8)
    ]
    assert [p.wait(timeout=60) for p in procs] == [0] * 8
    assert counter.read_text(encoding="utf-8") == "40"  # nobody entered the section together

    holder = subprocess.Popen(
        [sys.executable, "-c", HOLDER, HOOKS, str(lock)],
        stdout=subprocess.PIPE, text=True, encoding="utf-8", env=env,
    )  # fmt: skip
    assert holder.stdout.readline().strip() == "held"
    other = subprocess.run(
        [sys.executable, "-c", HOLDER.replace("timeout=10", "timeout=0.3"), HOOKS, str(lock)],
        capture_output=True, text=True, encoding="utf-8", env=env, check=False,
    )  # fmt: skip
    assert other.returncode != 0 and "could not lock" in other.stderr  # held: the second one times out
    holder.kill()
    holder.wait()
    if os.name != "nt":
        old = time.time() - 60  # a lock file left by a dead process is only taken over once it is stale
        os.utime(lock, (old, old))
    t0 = time.time()
    with hooklib.file_lock(lock, timeout=5):
        pass
    assert time.time() - t0 < 3
    if os.name == "nt":
        assert lock.exists()  # the Windows lock file is never deleted


def test_append_line_starts_a_new_line_after_a_cut_off_one(tmp_path):
    f = tmp_path / "ledger.jsonl"
    f.write_bytes(b'{"a": 1}\n{"b"')
    hooklib.append_line(f, b'{"c": 3}\n')
    assert f.read_bytes() == b'{"a": 1}\n{"b"\n{"c": 3}\n'
    hooklib.append_line(f, b'{"d": 4}\n')
    assert f.read_bytes().endswith(b'{"c": 3}\n{"d": 4}\n')


def test_concurrent_log_lines_are_all_kept(tmp_path):
    code = (
        "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import hooklib; "
        "hooklib.log_error(Path(sys.argv[2]), 'warn ' + sys.argv[3])"
    )
    env = env_for(tmp_path / "_home", {"MAESTRO_TEST_SPLIT_APPEND": "1"})
    procs = [subprocess.Popen([sys.executable, "-c", code, HOOKS, str(tmp_path), str(i)], env=env) for i in range(15)]
    assert [p.wait(timeout=60) for p in procs] == [0] * 15
    lines = (tmp_path / "hooks.log").read_text(encoding="utf-8").splitlines()
    assert sorted(x.split(" ", 1)[1] for x in lines) == sorted(f"warn {i}" for i in range(15))


def test_test_switches_are_ignored_outside_pytest_and_bad_timeouts_rejected(monkeypatch):
    monkeypatch.setenv("MAESTRO_TEST_LOCK_TIMEOUT", "0.5")
    assert hooklib.lock_timeout() == 0.5
    for bad in ("nan", "inf", "-1", "0", "abc"):
        monkeypatch.setenv("MAESTRO_TEST_LOCK_TIMEOUT", bad)
        assert hooklib.lock_timeout() == hooklib.LOCK_TIMEOUT
    monkeypatch.setenv("MAESTRO_TEST_LOCK_TIMEOUT", "0.5")
    monkeypatch.delenv("PYTEST_CURRENT_TEST")
    assert hooklib.lock_timeout() == hooklib.LOCK_TIMEOUT
    assert hooklib.test_env("MAESTRO_TEST_NO_LOCK") is None
