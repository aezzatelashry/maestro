"""state.json writes: retry on PermissionError, no leftover tmp file, and no lost update next to `goal`."""

import json
import subprocess
import sys
import threading
from types import SimpleNamespace

import hooklib
import ledger
import pytest
import stop_nudge
from helpers import env_for, hold_lock, hook, install_project


def deny(n):
    """An os.replace that raises PermissionError n times (n=None: always), then works."""
    real = hooklib.os.replace
    calls = []

    def replace(a, b):
        calls.append(1)
        if n is None or len(calls) <= n:
            raise PermissionError("in use")
        return real(a, b)

    replace.calls = calls
    return replace


def test_replace_retry_succeeds_after_two_denials(tmp_path, monkeypatch):
    fake = deny(2)
    monkeypatch.setattr(hooklib.os, "replace", fake)
    monkeypatch.setattr(hooklib.time, "sleep", lambda s: None)
    src, dst = tmp_path / "a.tmp", tmp_path / "a"
    src.write_text("x", encoding="utf-8")
    hooklib.replace_retry(src, dst)
    assert dst.read_text(encoding="utf-8") == "x" and len(fake.calls) == 3


def test_replace_retry_raises_after_the_last_try(tmp_path, monkeypatch):
    fake = deny(None)
    monkeypatch.setattr(hooklib.os, "replace", fake)
    monkeypatch.setattr(hooklib.time, "sleep", lambda s: None)
    src = tmp_path / "a.tmp"
    src.write_text("x", encoding="utf-8")
    with pytest.raises(PermissionError):
        hooklib.replace_retry(src, tmp_path / "a", tries=4)
    assert len(fake.calls) == 4


def test_write_state_leaves_no_tmp_file_when_the_replace_keeps_failing(tmp_path, monkeypatch):
    monkeypatch.setattr(hooklib.os, "replace", deny(None))
    monkeypatch.setattr(hooklib.time, "sleep", lambda s: None)
    with pytest.raises(PermissionError):
        hooklib.write_state(tmp_path, {"a": 1})
    assert list(tmp_path.glob("*.tmp")) == []


def ledger_rows(cdir, n=2):
    rows = [{"ts": f"2026-11-24T10:00:0{i}+00:00", "model": "sonnet", "kind": "builder", "tokens": 5,
             "outcome": "unrated", "task": "t", "agent_id": f"ag{i}"} for i in range(n)]  # fmt: skip
    (cdir / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_stop_nudge_falls_back_and_logs_when_the_state_lock_is_held(tmp_path):
    cdir = install_project(tmp_path)
    ledger_rows(cdir)
    with hold_lock(cdir / "state.json.lock", tmp_path / "_home"):
        r = hook("stop_nudge", {}, tmp_path, env_extra={"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"})
    assert r.returncode == 0 and json.loads(r.stdout)["decision"] == "block"
    assert json.loads((cdir / "state.json").read_text(encoding="utf-8"))["nudged_lines"] == 2
    log = (cdir / "hooks.log").read_text(encoding="utf-8")
    assert "could not lock" in log and "without the lock" in log


def goal_writer(cdir, real_read):
    """A `goal set` stand-in: takes the state lock, reads fresh, adds a goal, writes."""

    def run():
        with hooklib.file_lock(cdir / "state.json.lock"):
            state = real_read(cdir)
            state["goals"] = {"proj": ["ship"]}
            hooklib.write_state(cdir, state)

    return threading.Thread(target=run)


def test_goal_set_during_stop_nudge_is_kept(tmp_path, monkeypatch):
    cdir = tmp_path / "c"
    cdir.mkdir()
    ledger_rows(cdir)
    real_read = hooklib.read_state
    writer, first = goal_writer(cdir, real_read), []

    def read_then_goal(c):
        state = real_read(c)
        if not first:  # the first read: a goal is set right after it
            first.append(1)
            writer.start()
            writer.join(0.3)  # finishes at once unless stop_nudge holds the lock
        return state

    monkeypatch.setattr(hooklib, "read_state", read_then_goal)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    stop_nudge.main({}, cdir)
    writer.join(10)
    state = json.loads((cdir / "state.json").read_text(encoding="utf-8"))
    assert state["goals"] == {"proj": ["ship"]} and state["nudged_lines"] == 2


def test_goal_set_during_export_store_is_kept(tmp_path, monkeypatch, capsys):
    cdir = tmp_path / "c"
    cdir.mkdir()
    ledger_rows(cdir)
    writer, first = goal_writer(cdir, hooklib.read_state), []
    original = ledger.read_state

    def read_then_goal(path):
        state = original(path)
        if not first:  # the first read: a goal is set right after it
            first.append(1)
            writer.start()
            writer.join(0.3)
        return state

    monkeypatch.setattr(ledger, "read_state", read_then_goal)
    assert ledger.cmd_export_store(SimpleNamespace(file=str(cdir / "ledger.jsonl"), all=False)) == 0
    writer.join(10)
    state = json.loads((cdir / "state.json").read_text(encoding="utf-8"))
    assert state["goals"] == {"proj": ["ship"]} and state["synced_lines"] == 2
    assert "warning" not in capsys.readouterr().err


def test_export_store_writes_with_a_warning_when_the_state_lock_is_held(tmp_path):
    cdir = tmp_path / "c"
    cdir.mkdir()
    ledger_rows(cdir)
    cmd = [sys.executable, str(ledger.__file__), "export-store", "--file", str(cdir / "ledger.jsonl")]
    with hold_lock(cdir / "state.json.lock", tmp_path / "_home"):
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            env=env_for(tmp_path / "_home", {"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"}),
        )
    assert r.returncode == 0
    assert "without the lock" in r.stderr
    assert json.loads((cdir / "state.json").read_text(encoding="utf-8"))["synced_lines"] == 2
