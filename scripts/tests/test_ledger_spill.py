"""No duplicate row, and no unlocked write: a row that cannot get the lock goes to a spill file of its own."""

import json
import os
import subprocess
import sys
import time

import hooklib
import pytest
import subagent_stop
from helpers import (
    LEDGER,
    env_for,
    hold_lock,
    hook,
    install_plugin,
    install_project,
    stop_payload,
    transcript,
    write_tx,
)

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


# review fixes


def test_rename_that_keeps_failing_keeps_the_row_and_a_drain_adopts_it_when_old(tmp_path, monkeypatch):
    f = tmp_path / "ledger.jsonl"

    def no_rename(tmp, target, *a, **k):
        raise PermissionError("in use")

    monkeypatch.setattr(hooklib, "replace_retry", no_rename)
    kept = hooklib.write_spill(f, row("lost"))
    assert ".spilling." in kept.name and kept.read_bytes() == row("lost")
    hooklib.drain_spills(f)  # fresh: its writer may still be renaming
    assert kept.exists() and not f.exists()
    old = time.time() - 61
    os.utime(kept, (old, old))
    hooklib.drain_spills(f)
    hooklib.drain_spills(f)
    assert ids(f) == ["lost"] and not kept.exists()


def test_two_spills_with_one_agent_id_give_one_row(tmp_path):
    f = tmp_path / "ledger.jsonl"
    (tmp_path / "ledger.jsonl.spill.1.1.aaaaaaaa").write_bytes(row("same"))
    (tmp_path / "ledger.jsonl.spill.2.1.bbbbbbbb").write_bytes(row("same"))
    hooklib.drain_spills(f)
    assert ids(f) == ["same"] and not spills(tmp_path)


def test_spill_whose_agent_id_is_in_the_ledger_adds_nothing(tmp_path):
    f = tmp_path / "ledger.jsonl"
    f.write_bytes(row("same"))
    (tmp_path / "ledger.jsonl.spill.1.1.aaaaaaaa").write_bytes(row("same", task="again"))
    hooklib.drain_spills(f)
    assert ids(f) == ["same"] and not spills(tmp_path)


def test_spills_without_agent_id_and_not_json_are_all_appended(tmp_path):
    f = tmp_path / "ledger.jsonl"
    no_id = json.dumps({"task": "n", "outcome": "pass"}).encode() + b"\n"
    (tmp_path / "ledger.jsonl.spill.1.1.aaaaaaaa").write_bytes(no_id)
    (tmp_path / "ledger.jsonl.spill.2.1.bbbbbbbb").write_bytes(no_id)
    (tmp_path / "ledger.jsonl.spill.3.1.cccccccc").write_bytes(b"not json\n")
    hooklib.drain_spills(f)
    assert f.read_bytes() == no_id + no_id + b"not json\n"


def test_hook_message_says_a_row_is_waiting_when_spilled(tmp_path):
    cdir, _f, tx = setup(tmp_path)
    with hold_lock(cdir / "ledger.jsonl.lock", tmp_path / "_home"):
        r = hook("subagent_stop", stop_payload(tx, "new"), tmp_path, env_extra=SHORT)
    msg = json.loads(r.stdout)["systemMessage"]
    assert "مستني" in msg and "(1 " in msg
    ok = hook("subagent_stop", stop_payload(tx, "other"), tmp_path)  # drains, writes
    assert "مستني" not in json.loads(ok.stdout)["systemMessage"]


def test_hook_for_a_duplicate_prints_nothing(tmp_path):
    _cdir, f, tx = setup(tmp_path)
    f.write_bytes(row("same"))
    r = hook("subagent_stop", stop_payload(tx, "same"), tmp_path)
    assert r.returncode == 0 and r.stdout == ""


def test_add_when_spilled_says_waiting_not_logged_and_exits_0(tmp_path):
    f = tmp_path / "ledger.jsonl"
    with hold_lock(tmp_path / "ledger.jsonl.lock", tmp_path / "_home"):
        r = add(f, tmp_path, "x", SHORT)
    assert r.returncode == 0
    assert "logged:" not in r.stdout and "waiting" in r.stdout and "spill file" in r.stdout


def test_session_banner_counts_spill_files_and_context_is_unchanged(tmp_path):
    scripts = install_plugin(tmp_path / "plug")
    cdir = tmp_path / "data"
    cdir.mkdir()
    env = {"MAESTRO_HOME": cdir}

    def run():
        r = hook("session_start", {}, tmp_path, env_extra=env, scripts=scripts)
        out = json.loads(r.stdout)
        return out["systemMessage"], out["hookSpecificOutput"]["additionalContext"]

    plain_msg, plain_ctx = run()
    (cdir / "ledger.jsonl.spill.1.1.aaaaaaaa").write_bytes(row("sp"))
    (cdir / "ledger.jsonl.spill.2.1.bbbbbbbb").write_bytes(row("sq"))
    msg, ctx = run()
    assert ctx == plain_ctx
    assert "2 spilled row file(s) waiting" in msg and "spilled" not in plain_msg


def test_rate_finds_a_row_that_only_exists_in_a_spill_file(tmp_path):
    f = tmp_path / "ledger.jsonl"
    (tmp_path / "ledger.jsonl.spill.1.1.aaaaaaaa").write_bytes(row("X"))
    r = rate(f, tmp_path, "X")
    assert r.returncode == 0 and "1 row(s) changed" in r.stdout, r.stdout + r.stderr
    assert [json.loads(x).get("type") for x in f.read_bytes().splitlines()] == [None, "rating"]


def test_drain_order_follows_the_time_in_the_name_not_the_pid(tmp_path):
    f = tmp_path / "ledger.jsonl"
    (tmp_path / "ledger.jsonl.spill.1000000000000000002.5.aaaaaaaa").write_bytes(row("second"))
    (tmp_path / "ledger.jsonl.spill.1000000000000000001.99999.bbbbbbbb").write_bytes(row("first"))
    hooklib.drain_spills(f)
    assert ids(f) == ["first", "second"]


def test_new_spill_names_start_with_the_time(tmp_path, monkeypatch):
    f = tmp_path / "ledger.jsonl"
    # the clock is stepped by hand: on Windows two calls in a row can return the same time_ns (coarse clock),
    # and then the order of the two names is decided by the random part
    ticks = iter([1700000000000000001, 1700000000000000002])
    monkeypatch.setattr(hooklib.time, "time_ns", lambda: next(ticks))
    a = hooklib.write_spill(f, row("a"))
    b = hooklib.write_spill(f, row("b"))
    assert sorted([b, a]) == [a, b] and a.name.split(".")[3].isdigit() and len(a.name.split(".")) == 6


def test_agent_id_inside_another_rows_text_is_not_a_duplicate():
    data = row("other", task='mentions "ghost" here')
    assert not hooklib.agent_row_in(data, "ghost")
    assert hooklib.agent_row_in(data, "other")
    rating = json.dumps({"type": "rating", "line": 1, "outcome": "pass", "agent_id": "r"}).encode() + b"\n"
    assert not hooklib.agent_row_in(rating, "r")


def test_non_ascii_agent_id_is_found_either_way_it_was_written():
    name = "وكيل-é"
    for ascii_only in (False, True):
        data = (json.dumps({"agent_id": name, "outcome": "unrated"}, ensure_ascii=ascii_only) + "\n").encode()
        assert hooklib.agent_row_in(data, name)
    assert not hooklib.agent_row_in(data, "other")
