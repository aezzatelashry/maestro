"""No duplicate row, and no unlocked write: a row that cannot get the lock goes to a spill file of its own."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import hooklib
import pytest
import subagent_stop
from helpers import LEDGER, env_for, hold_lock, hook, install_project, stop_payload, transcript, write_tx

SHORT = {"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"}


def setup(tmp_path):
    cdir = install_project(tmp_path)
    tx = write_tx(tmp_path / "t.jsonl", transcript())
    return cdir, cdir / "ledger.jsonl", tx


def spills(cdir):
    return sorted(cdir.glob("ledger.jsonl.spill.*"))


def ids(f):
    return [json.loads(x).get("agent_id") for x in f.read_bytes().splitlines() if x.strip()]


def row(agent_id, **kw):
    r = {"ts": "2026-11-24T10:00:00+00:00", "model": "haiku", "role": "r", "kind": "r", "tokens": 1,
         "duration_ms": 1, "outcome": "unrated", "task": "spilled", "agent_id": agent_id, **kw}  # fmt: skip
    return (json.dumps(r) + "\n").encode()


def add(f, tmp_path, task="t", extra=None, agent_id=None):
    cmd = [sys.executable, LEDGER, "add", "--model", "haiku", "--role", "runner", "--outcome", "pass",
           "--task", task, "--file", str(f)]  # fmt: skip
    if agent_id:
        cmd += ["--agent-id", agent_id]
    return subprocess.run(cmd, capture_output=True, text=True, check=False, env=env_for(tmp_path / "_home", extra))


def rate(f, tmp_path, agent_id):
    cmd = [sys.executable, LEDGER, "rate", "--agent-id", agent_id, "--outcome", "pass", "--file", str(f)]
    return subprocess.run(cmd, capture_output=True, text=True, check=False, env=env_for(tmp_path / "_home"))


# 1. duplicate rows


def test_parallel_hooks_with_one_agent_id_leave_one_row(tmp_path):
    _cdir, f, tx = setup(tmp_path)
    with ThreadPoolExecutor(10) as pool:
        rs = list(pool.map(lambda _: hook("subagent_stop", stop_payload(tx, "same"), tmp_path), range(10)))
    assert all(r.returncode == 0 for r in rs)
    assert ids(f) == ["same"]


def test_row_that_appears_after_the_outside_check_is_not_doubled(tmp_path, monkeypatch):
    cdir = tmp_path / "c"
    cdir.mkdir()
    tx = write_tx(tmp_path / "t.jsonl", transcript())
    real = hooklib.parse_transcript

    def parse_then_other_process_writes(path):
        (cdir / "ledger.jsonl").write_bytes(row("same"))  # between the outside check and the locked section
        return real(path)

    monkeypatch.setattr(hooklib, "parse_transcript", parse_then_other_process_writes)
    subagent_stop.main(stop_payload(tx, "same"), cdir)
    assert ids(cdir / "ledger.jsonl") == ["same"]


# 2. lock held: nothing written to the ledger, one spill file


def test_hook_on_lock_timeout_leaves_the_ledger_alone_and_spills(tmp_path):
    cdir, f, tx = setup(tmp_path)
    f.write_bytes(row("old"))
    before = f.read_bytes()
    with hold_lock(cdir / "ledger.jsonl.lock", tmp_path / "_home"):
        r = hook("subagent_stop", stop_payload(tx, "new"), tmp_path, env_extra=SHORT)
    assert r.returncode == 0 and "systemMessage" in r.stdout
    assert f.read_bytes() == before
    (sp,) = spills(cdir)
    assert json.loads(sp.read_text(encoding="utf-8"))["agent_id"] == "new"
    assert "could not lock" in (cdir / "hooks.log").read_text(encoding="utf-8")


def test_add_on_lock_timeout_leaves_the_ledger_alone_and_spills(tmp_path):
    f = tmp_path / "ledger.jsonl"
    f.write_bytes(row("old"))
    before = f.read_bytes()
    with hold_lock(tmp_path / "ledger.jsonl.lock", tmp_path / "_home"):
        r = add(f, tmp_path, "spilled-add", SHORT)
    assert r.returncode == 0 and r.stderr.startswith("warning:")
    assert f.read_bytes() == before
    (sp,) = spills(tmp_path)
    assert json.loads(sp.read_text(encoding="utf-8"))["task"] == "spilled-add"


# 3. the next locked write drains the spill first


def spill_one(cdir, agent_id="sp"):
    (cdir / "ledger.jsonl.spill.1.deadbeef").write_bytes(row(agent_id))


def test_next_hook_drains_the_spill_before_its_own_row(tmp_path):
    cdir, f, tx = setup(tmp_path)
    f.write_bytes(row("old"))
    spill_one(cdir)
    assert hook("subagent_stop", stop_payload(tx, "mine"), tmp_path).returncode == 0
    assert ids(f) == ["old", "sp", "mine"] and not spills(cdir)


def test_next_add_drains_the_spill_before_its_own_row(tmp_path):
    f = tmp_path / "ledger.jsonl"
    f.write_bytes(row("old"))
    spill_one(tmp_path)
    assert add(f, tmp_path, agent_id="mine").returncode == 0
    assert ids(f) == ["old", "sp", "mine"] and not spills(tmp_path)


def test_next_rate_drains_the_spill_and_rates_by_the_new_line_numbers(tmp_path):
    f = tmp_path / "ledger.jsonl"
    f.write_bytes(row("old"))
    spill_one(tmp_path)
    r = rate(f, tmp_path, "sp")
    assert r.returncode == 0 and "1 row(s) changed" in r.stdout, r.stdout + r.stderr
    rows = [json.loads(x) for x in f.read_bytes().splitlines()]
    assert [x.get("agent_id") for x in rows] == ["old", "sp", "sp"]
    assert rows[2]["type"] == "rating" and rows[2]["line"] == 2
    assert not spills(tmp_path)


def test_drain_ends_a_cut_off_ledger_and_skips_empty_and_unreadable_spills(tmp_path):
    f = tmp_path / "ledger.jsonl"
    f.write_bytes(row("old")[:-1])  # no final newline
    (tmp_path / "ledger.jsonl.spill.1.aaaaaaaa").write_bytes(b"")
    (tmp_path / "ledger.jsonl.spill.2.bbbbbbbb").mkdir()  # cannot be read as a file
    (tmp_path / "ledger.jsonl.spill.3.cccccccc").write_bytes(row("sp").rstrip(b"\n"))
    hooklib.drain_spills(f)
    assert ids(f) == ["old", "sp"]
    assert f.read_bytes().endswith(b"\n")


# 4. a spilled row for X, then a hook run for X


def test_spilled_row_counts_for_the_duplicate_check(tmp_path):
    cdir, f, tx = setup(tmp_path)
    spill_one(cdir, "X")
    assert hook("subagent_stop", stop_payload(tx, "X"), tmp_path).returncode == 0
    assert ids(f) == ["X"] and not spills(cdir)


# 5. a spill file that cannot be deleted


def test_failed_delete_does_not_append_the_row_twice(tmp_path, monkeypatch):
    f = tmp_path / "ledger.jsonl"
    sp = tmp_path / "ledger.jsonl.spill.1.deadbeef"
    sp.write_bytes(row("sp"))
    real_unlink = type(sp).unlink

    def deny(self, *a, **k):
        if ".spill." in self.name:
            raise PermissionError("in use")
        return real_unlink(self, *a, **k)

    monkeypatch.setattr(type(sp), "unlink", deny)
    hooklib.drain_spills(f)
    hooklib.drain_spills(f)
    assert ids(f) == ["sp"]


# 6. LockTimeout is only the lock


def test_lock_timeout_is_a_timeout_error():
    assert issubclass(hooklib.LockTimeout, TimeoutError)


def test_timeout_error_from_the_write_is_not_a_lock_timeout(tmp_path, monkeypatch):
    f = tmp_path / "ledger.jsonl"
    calls = []

    def boom(path, line):
        calls.append(path)
        raise TimeoutError("ETIMEDOUT")

    monkeypatch.setattr(hooklib, "append_line", boom)
    with pytest.raises(TimeoutError) as ei:
        hooklib.locked_append(f, row("x"))
    assert not isinstance(ei.value, hooklib.LockTimeout)
    assert len(calls) == 1 and not list(tmp_path.glob("ledger.jsonl.spill.*"))


def test_hook_logs_a_write_timeout_like_any_write_error(tmp_path, monkeypatch):
    cdir = tmp_path / "c"
    cdir.mkdir()
    tx = write_tx(tmp_path / "t.jsonl", transcript())
    monkeypatch.setattr(hooklib, "append_line", lambda p, line: (_ for _ in ()).throw(TimeoutError("ETIMEDOUT")))
    monkeypatch.setattr(hooklib, "log_error", lambda c, m: seen.append(m))
    seen = []
    with pytest.raises(TimeoutError):  # main raises; run_hook is what logs it to hooks.log and exits 0
        subagent_stop.main(stop_payload(tx, "x"), cdir)
    assert not list(cdir.glob("ledger.jsonl*spill*")) and not seen
