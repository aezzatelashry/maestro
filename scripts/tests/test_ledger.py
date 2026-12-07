import json
import os
import subprocess
import sys

import hooklib
from helpers import LEDGER, env_for, hold_lock, run


def add(ledger_file, tokens=100, outcome="pass"):
    r = run(
        LEDGER,
        "add",
        "--model",
        "sonnet",
        "--role",
        "builder",
        "--tokens",
        tokens,
        "--outcome",
        outcome,
        "--task",
        "t",
        "--file",
        ledger_file,
    )
    assert r.returncode == 0, r.stderr


def test_report_json_has_rows_and_generated_at(tmp_path):
    f = tmp_path / "l.jsonl"
    add(f)
    data = json.loads(run(LEDGER, "report", "--json", "--file", f).stdout)
    assert len(data["rows"]) == 1
    assert "generated_at" in data


def test_report_all_aggregates(tmp_path):
    for name, n in (("alpha", 1), ("beta", 2)):
        for _ in range(n):
            add(tmp_path / name / ".claude" / "conductor" / "ledger.jsonl")
    data = json.loads(run(LEDGER, "report", "--all", tmp_path, "--json").stdout)
    assert data["dispatches"] == 3
    assert {p["project"] for p in data["by_project"]} == {"alpha", "beta"}
    assert "by project" in run(LEDGER, "report", "--all", tmp_path).stdout


def test_report_all_none(tmp_path):
    r = run(LEDGER, "report", "--all", tmp_path)
    assert r.returncode == 0
    assert f"no ledgers found under {tmp_path}" in r.stdout


def test_all_and_file_exclusive(tmp_path):
    r = run(LEDGER, "report", "--all", tmp_path, "--file", tmp_path / "x")
    assert r.returncode != 0


def add_model(ledger_file, model, tokens):
    r = run(
        LEDGER,
        "add",
        "--model",
        model,
        "--role",
        "builder",
        "--tokens",
        tokens,
        "--outcome",
        "pass",
        "--task",
        "t",
        "--file",
        ledger_file,
    )
    assert r.returncode == 0, r.stderr


def priced_ledger(tmp_path):
    f = tmp_path / "l.jsonl"
    add_model(f, "haiku", 1_500_000)
    add_model(f, "sonnet", 123_456)
    add_model(f, "zeta", 1000)
    add_model(f, "alpha", 5)
    return f


def write_prices(directory, text):
    p = directory / "prices.json"
    p.write_text(text, encoding="utf-8")
    return p


def test_prices_json_cost_and_unpriced(tmp_path):
    f = priced_ledger(tmp_path)
    p = write_prices(tmp_path, '{"Haiku": 1.0, "sonnet": 3.33}')
    r = run(LEDGER, "report", "--json", "--file", f, "--prices", p)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    # haiku 1.5; sonnet 123456 * 3.33 / 1e6 = 0.41110848 -> 0.4111
    assert data["by_tier"]["haiku"]["cost"] == 1.5
    assert data["by_tier"]["sonnet"]["cost"] == 0.4111
    assert data["by_tier"]["zeta"]["cost"] == 0
    assert data["by_tier"]["alpha"]["cost"] == 0
    assert data["unpriced_models"] == ["alpha", "zeta"]
    assert data["estimated_cost"] == 1.9111


def test_prices_total_sums_unrounded_costs(tmp_path):
    f = tmp_path / "l.jsonl"
    add_model(f, "haiku", 1)
    add_model(f, "sonnet", 1)
    p = write_prices(tmp_path, '{"haiku": 30000, "sonnet": 30000}')
    data = json.loads(run(LEDGER, "report", "--json", "--file", f, "--prices", p).stdout)
    assert data["by_tier"]["haiku"]["cost"] == 0.03
    assert data["estimated_cost"] == 0.06
    assert data["unpriced_models"] == []


def test_prices_text_lines(tmp_path):
    f = priced_ledger(tmp_path)
    p = write_prices(tmp_path, '{"haiku": 1.0, "sonnet": 3.33}')
    lines = run(LEDGER, "report", "--file", f, "--prices", p).stdout.splitlines()
    i = next(n for n, line in enumerate(lines) if line.startswith("dispatches:"))
    assert lines[i + 1] == "estimated cost: $1.91"
    assert lines[i + 2] == "unpriced: alpha, zeta"
    full = write_prices(tmp_path, '{"haiku": 1, "sonnet": 1, "zeta": 1, "alpha": 1}')
    out = run(LEDGER, "report", "--file", f, "--prices", full).stdout
    assert "estimated cost: $" in out
    assert "unpriced" not in out


def test_report_without_prices_is_unchanged(tmp_path):
    f = priced_ledger(tmp_path)
    out = run(LEDGER, "report", "--file", f).stdout
    assert "estimated cost" not in out
    assert "unpriced" not in out
    data = json.loads(run(LEDGER, "report", "--json", "--file", f).stdout)
    assert "estimated_cost" not in data
    assert "unpriced_models" not in data
    assert all("cost" not in t for t in data["by_tier"].values())


def test_bad_prices_exit_2(tmp_path):
    f = priced_ledger(tmp_path)
    cases = [
        tmp_path / "nope.json",
        write_prices(tmp_path, "{not json"),
        write_prices(tmp_path, "[1, 2]"),
        write_prices(tmp_path, '{"haiku": "1.0"}'),
        write_prices(tmp_path, '{"haiku": true}'),
        write_prices(tmp_path, '{"haiku": -1}'),
        write_prices(tmp_path, '{"haiku": NaN}'),
        write_prices(tmp_path, '{"haiku": Infinity}'),
    ]
    for p in cases:
        r = run(LEDGER, "report", "--file", f, "--prices", p)
        assert r.returncode == 2, p
        assert r.stderr.strip(), p
        assert r.stdout == ""


def test_bad_prices_exit_2_even_without_ledger(tmp_path):
    r = run(
        LEDGER,
        "report",
        "--file",
        tmp_path / "none.jsonl",
        "--prices",
        tmp_path / "nope.json",
    )
    assert r.returncode == 2
    assert "nope.json" in r.stderr


def test_prices_underscore_keys_ignored(tmp_path):
    f = priced_ledger(tmp_path)
    p = write_prices(tmp_path, '{"_note": "made up", "_n": 3, "haiku": 1.0}')
    r = run(LEDGER, "report", "--json", "--file", f, "--prices", p)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["unpriced_models"] == ["alpha", "sonnet", "zeta"]


def test_prices_with_all(tmp_path):
    add_model(tmp_path / "a" / ".claude" / "conductor" / "ledger.jsonl", "haiku", 500_000)
    add_model(tmp_path / "b" / ".claude" / "conductor" / "ledger.jsonl", "haiku", 500_000)
    p = write_prices(tmp_path / "a", '{"haiku": 2}')
    data = json.loads(run(LEDGER, "report", "--all", tmp_path, "--json", "--prices", p).stdout)
    assert data["estimated_cost"] == 2.0
    assert data["by_tier"]["haiku"]["cost"] == 2.0
    assert "by_project" in data
    out = run(LEDGER, "report", "--all", tmp_path, "--prices", p).stdout
    assert "estimated cost: $2.00" in out.splitlines()
    assert "by project" in out


def test_prices_with_empty_ledger_reports_no_dispatches(tmp_path):
    p = write_prices(tmp_path, '{"haiku": 1}')
    r = run(LEDGER, "report", "--file", tmp_path / "none.jsonl", "--prices", p)
    assert r.returncode == 0
    assert "no dispatches recorded" in r.stdout
    assert "estimated cost" not in r.stdout


# ---- unrated rows, rate, export-store, category prices ----


def raw_row(n, outcome="unrated", model="sonnet", **extra):
    row = {
        "ts": f"2026-11-24T10:00:{n:02d}+00:00",
        "model": model,
        "role": "builder",
        "kind": "builder",
        "tokens": 100,
        "duration_ms": 5,
        "outcome": outcome,
        "task": f"task {n}",
        "agent_id": f"ag{n}",
        **extra,
    }
    return json.dumps(row, ensure_ascii=False)


def write_ledger(tmp_path, lines):
    f = tmp_path / "p" / ".claude" / "conductor" / "ledger.jsonl"
    f.parent.mkdir(parents=True)
    f.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return f


def test_add_new_fields(tmp_path):
    f = tmp_path / "l.jsonl"
    r = run(
        LEDGER, "add", "--model", "opus", "--role", "builder", "--outcome", "unrated",
        "--task", "t", "--agent-id", "x9", "--source", "hook",
        "--input-tokens", 1, "--output-tokens", 2, "--cache-write-tokens", 3,
        "--cache-read-tokens", 4, "--final-context-tokens", 5, "--messages", 6,
        "--file", f,
    )  # fmt: skip
    assert r.returncode == 0, r.stderr
    row = json.loads(f.read_text(encoding="utf-8"))
    assert row["agent_id"] == "x9" and row["source"] == "hook" and row["messages"] == 6
    assert row["cache_read_tokens"] == 4 and row["outcome"] == "unrated"


def merged_rows(f):
    return json.loads(run(LEDGER, "report", "--json", "--file", f).stdout)["rows"]


def test_rate_appends_rating_rows_and_never_rewrites(tmp_path):
    lines = [
        raw_row(1, "pass"),
        "not json at all",
        raw_row(2),
        "",
        raw_row(3),
        raw_row(4, "fail"),
    ]
    f = write_ledger(tmp_path, lines)
    before = f.read_bytes()
    r = run(LEDGER, "rate", "--agent-id", "ag2", "--outcome", "rework", "--file", f)
    assert r.returncode == 0 and "1 row(s) changed" in r.stdout and "rated rework: line 3" in r.stdout
    after = f.read_bytes()
    assert after.startswith(before) and len(after.splitlines()) == len(before.splitlines()) + 1
    rating = json.loads(after[len(before) :])
    assert rating["type"] == "rating" and rating["line"] == 3 and rating["outcome"] == "rework"
    assert rating["agent_id"] == "ag2" and rating["ts"]
    assert [x["outcome"] for x in merged_rows(f)] == ["pass", "rework", "unrated", "fail"]
    r = run(LEDGER, "rate", "--agent-id", "ag2", "--outcome", "pass", "--file", f)
    assert "already rated rework" in r.stdout and "0 row(s) changed" in r.stdout
    assert merged_rows(f)[1]["outcome"] == "rework"
    r = run(LEDGER, "rate", "--last", 3, "--outcome", "escalated", "--file", f)
    assert "1 row(s) changed" in r.stdout and "already rated" in r.stdout
    assert [x["outcome"] for x in merged_rows(f)] == ["pass", "rework", "escalated", "fail"]
    r = run(LEDGER, "rate", "--agent-id", "nobody", "--outcome", "pass", "--file", f)
    assert r.returncode == 0 and "nothing matched" in r.stdout
    assert list(tmp_path.glob("*.tmp")) == []


def test_unrated_listing(tmp_path):
    f = write_ledger(tmp_path, [raw_row(1, "pass"), raw_row(2), raw_row(3)])
    before = f.read_bytes()
    r = run(LEDGER, "unrated", "--file", f)
    out = r.stdout.splitlines()
    assert len(out) == 2 and out[0].startswith("2 ") and "ag2" in out[0]
    assert "task 3" in out[1] and f.read_bytes() == before


def test_export_store_batches_and_marker(tmp_path):
    f = write_ledger(tmp_path, [raw_row(i % 60, source="hook") for i in range(120)])
    r = run(LEDGER, "export-store", "--file", f)
    batches = [json.loads(x) for x in r.stdout.splitlines()]
    assert [len(b) for b in batches] == [50, 50, 20]
    first = batches[0][0]
    assert first["op"] == "set" and first["collection"] == "data/conductor/dispatches"
    assert first["doc_id"] == "20261124T100000-001"
    assert first["data"]["project"] == "p" and first["data"]["source"] == "hook"
    assert "exported 120" in r.stderr
    state = f.parent / "state.json"
    assert json.loads(state.read_text())["synced_lines"] == 120
    assert run(LEDGER, "export-store", "--file", f).stdout == ""
    with f.open("a", encoding="utf-8") as fh:
        fh.write(raw_row(7) + "\n")
    state.write_text(json.dumps({"synced_lines": 120, "other": 1}))
    out = json.loads(run(LEDGER, "export-store", "--file", f).stdout)
    assert len(out) == 1 and out[0]["doc_id"].endswith("-121")
    assert json.loads(state.read_text()) == {"synced_lines": 121, "other": 1}
    r = run(LEDGER, "export-store", "--all", "--file", f)
    assert [len(json.loads(x)) for x in r.stdout.splitlines()] == [50, 50, 21]


def test_report_with_unrated(tmp_path):
    f = write_ledger(tmp_path, [raw_row(1, "pass"), raw_row(2, "fail"), raw_row(3)])
    r = run(LEDGER, "report", "--file", f)
    assert "unrated: 1" in r.stdout and "first-time pass: 1/2" in r.stdout
    assert r.stdout.index("dispatches: 3") < r.stdout.index("unrated: 1")
    j = json.loads(run(LEDGER, "report", "--json", "--file", f).stdout)
    assert j["unrated"] == 1 and j["first_pass_rate"] == 0.5 and j["dispatches"] == 3
    assert j["total_tokens"] == 300
    g = write_ledger(tmp_path / "x", [raw_row(1, "pass")])
    assert "unrated:" not in run(LEDGER, "report", "--file", g).stdout
    assert "unrated" not in json.loads(run(LEDGER, "report", "--json", "--file", g).stdout)


def test_prices_object_and_numeric(tmp_path):
    cat = {
        "input_tokens": 1_000_000,
        "output_tokens": 1_000_000,
        "cache_write_tokens": 1_000_000,
        "cache_read_tokens": 1_000_000,
    }
    f = write_ledger(
        tmp_path,
        [
            raw_row(1, "pass", model="opus", **cat),
            raw_row(2, "pass", model="opus"),
            raw_row(3, "pass", model="haiku", tokens=2_000_000),
        ],
    )
    prices = tmp_path / "prices.json"
    prices.write_text(
        json.dumps(
            {
                "opus": {"input": 1, "output": 2, "cache_write": 3, "cache_read": 0.5},
                "haiku": 1.5,
            }
        )
    )
    j = json.loads(run(LEDGER, "report", "--json", "--prices", prices, "--file", f).stdout)
    assert j["unpriced_rows"] == 1
    assert j["by_tier"]["opus"]["cost"] == 6.5
    assert j["by_tier"]["haiku"]["cost"] == 3.0 + 0 and j["estimated_cost"] == 9.5
    t = run(LEDGER, "report", "--prices", prices, "--file", f).stdout
    assert "unpriced rows: 1" in t and "estimated cost: $9.50" in t
    prices.write_text('{"opus": {"bogus": 1}}')
    assert run(LEDGER, "report", "--prices", prices, "--file", f).returncode == 2
    plain = tmp_path / "plain.json"
    plain.write_text('{"haiku": 1.5, "opus": 5}')
    j = json.loads(run(LEDGER, "report", "--json", "--prices", plain, "--file", f).stdout)
    assert "unpriced_rows" not in j and j["by_tier"]["haiku"]["cost"] == 3.0


# --- Fable coverage and priorities in the report ---

CAVEAT = "  (counts Fable agent rows, not whether a decision was followed; a session that itself runs on Fable, or uses the advisor, shows none)"


def _row(model="sonnet", kind="builder", tokens=100, outcome="pass", session=None, **extra):
    r = {"ts": "2026-01-01T00:00:00+00:00", "model": model, "role": kind, "kind": kind, "tokens": tokens}
    r.update({"outcome": outcome, "task": "t"})
    if session:
        r["session_id"] = session
    r.update(extra)
    return r


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _rep(*args):
    r = run(LEDGER, "report", *args)
    assert r.returncode == 0, r.stderr
    return r.stdout


def _cov(f, *extra):
    return json.loads(_rep("--json", "--file", f, *extra))["fable_coverage"]


def test_coverage_zero_sessions(tmp_path):
    f = _write(tmp_path / "l.jsonl", [_row(session="a"), _row()])
    assert _cov(f) == {
        "sessions": 0,
        "sessions_with_fable": 0,
        "fable_dispatches": 0,
        "fable_tokens": 0,
        "rows_without_session": 1,
    }
    out = _rep("--file", f)
    assert "fable coverage: no session with 2+ dispatches yet" in out
    assert CAVEAT in out.splitlines()


def test_coverage_mixed_sessions_and_tokens(tmp_path):
    rows = [
        _row("fable", "Explore", 300, "unrated", "s1"),
        _row("sonnet", session="s1"),
        _row("sonnet", session="s2"),
        _row("haiku", session="s2"),
        _row("fable", tokens=50, session="s3"),  # single dispatch: not a qualifying session
        _row("fable", tokens=7),  # no session id: counted in fable totals, not in the ratio
        {"type": "rating", "ts": "x", "line": 1, "outcome": "pass"},
    ]
    f = _write(tmp_path / "l.jsonl", rows)
    assert _cov(f) == {
        "sessions": 2,
        "sessions_with_fable": 1,
        "fable_dispatches": 3,
        "fable_tokens": 357,
        "rows_without_session": 1,
    }
    out = _rep("--file", f)
    assert (
        "fable coverage: 1/2 sessions with 2+ dispatches had a Fable agent"
        "; 3 Fable dispatches, 357 tokens; 1 rows without a session id"
    ) in out
    assert CAVEAT in out.splitlines()


def test_coverage_last_n(tmp_path):
    rows = [_row("fable", session="s1"), _row(session="s1"), _row(session="s2"), _row(session="s2")]
    f = _write(tmp_path / "l.jsonl", rows)
    assert _cov(f)["sessions_with_fable"] == 1
    c = _cov(f, "--last", "2")
    assert (c["sessions"], c["sessions_with_fable"], c["fable_dispatches"]) == (1, 0, 0)


def test_coverage_all_dir(tmp_path):
    _write(tmp_path / "a" / ".claude" / "conductor" / "ledger.jsonl", [_row("fable", session="s1"), _row(session="s1")])
    _write(tmp_path / "b" / ".claude" / "conductor" / "ledger.jsonl", [_row(session="s2"), _row(session="s2")])
    data = json.loads(_rep("--all", tmp_path, "--json"))
    assert data["fable_coverage"]["sessions"] == 2
    assert data["fable_coverage"]["sessions_with_fable"] == 1
    assert CAVEAT in _rep("--all", tmp_path).splitlines()


def test_report_json_has_priorities_key(tmp_path):
    f = _write(tmp_path / "l.jsonl", [_row()])
    data = json.loads(_rep("--json", "--file", f))
    assert data["priorities"] == []
    assert "priorities: none yet (needs 4 rated dispatches of one kind)" in _rep("--file", f)


def test_priorities_order_threshold_and_null(tmp_path):
    rows = (
        [_row("sonnet", "a", 100, "pass")] * 3
        + [_row("sonnet", "a", 100, "fail")]  # 25%, tokens/pass 100
        + [_row("opus", "b", 900, "pass")] * 3
        + [_row("opus", "b", 900, "rework")]  # 25%, tokens/pass 900 (ranks above a)
        + [_row("haiku", "c", 10, "fail")] * 4  # 100%, no pass
        + [_row("sonnet", "d", 10, "fail")] * 3  # below MIN_SAMPLE
        + [_row("sonnet", "e", 10, "pass")] * 3
        + [_row("sonnet", "e", 10, "unrated")] * 5  # unrated never counts as rated
    )
    f = _write(tmp_path / "l.jsonl", rows)
    p = json.loads(_rep("--json", "--file", f))["priorities"]
    assert [(x["model"], x["kind"]) for x in p] == [("haiku", "c"), ("opus", "b"), ("sonnet", "a")]
    assert p[0] == {"model": "haiku", "kind": "c", "n": 4, "rework_or_worse_rate": 1.0, "tokens_per_pass": None}
    assert p[1]["tokens_per_pass"] == 3600 // 3 and p[1]["rework_or_worse_rate"] == 0.25
    out = _rep("--file", f)
    assert "priorities (highest" in out and "no pass" in out


def test_priorities_max_five(tmp_path):
    rows = [_row("sonnet", f"k{i}", 10, "rework" if j else "pass") for i in range(7) for j in range(4)]
    f = _write(tmp_path / "l.jsonl", rows)
    assert len(json.loads(_rep("--json", "--file", f))["priorities"]) == 5


def goal(home, *args, project=None, extra=None):
    env = {"MAESTRO_HOME": home / "mh", "CLAUDE_PROJECT_DIR": project or home, **(extra or {})}
    return run(LEDGER, "goal", *args, home=home / "h", env_extra=env)


def raw_state(home):
    return json.loads((home / "mh" / "state.json").read_text(encoding="utf-8"))


def state_of(home, project=None):
    """The goals of one project (the tests' default project is the test directory)."""
    return {"goals": raw_state(home)["goals"][hooklib.project_key(project or home)]}


def test_goal_set_refuses_a_second_open_goal(tmp_path):
    (tmp_path / "mh").mkdir()
    (tmp_path / "mh" / "state.json").write_text('{"synced_lines": 7, "nudged_lines": 3}', encoding="utf-8")
    r = goal(tmp_path, "set", "--name", "alpha", "--phases", "4", "--prompt", "/p/a.md")
    assert r.returncode == 0, r.stderr
    again = goal(tmp_path, "set", "--name", "alpha", "--phases", "4", "--phase", "2")
    assert again.returncode == 0 and state_of(tmp_path)["goals"]["current"]["phase"] == 2
    r = goal(tmp_path, "set", "--name", "beta", "--phases", "2")
    assert r.returncode == 1
    assert "already open" in r.stderr and "goal queue" in r.stderr and "goal switch" in r.stderr
    st = state_of(tmp_path)
    assert st["goals"]["current"]["name"] == "alpha" and st["goals"]["current"]["prompt"] == "/p/a.md"
    assert raw_state(tmp_path)["synced_lines"] == 7 and raw_state(tmp_path)["nudged_lines"] == 3


def test_goal_queue_phase_done_switch_show(tmp_path):
    goal(tmp_path, "set", "--name", "alpha", "--phases", "3")
    assert goal(tmp_path, "phase", "2").returncode == 0
    goal(tmp_path, "queue", "--name", "beta", "--prompt", "/p/b.md")
    goal(tmp_path, "queue", "--name", "gamma")
    shown = json.loads(goal(tmp_path, "show", "--json").stdout)
    assert shown["current"]["phase"] == 2 and [g["name"] for g in shown["queue"]] == ["beta", "gamma"]

    r = goal(tmp_path, "done")
    assert r.returncode == 0 and "next in queue: beta" in r.stdout
    st = state_of(tmp_path)["goals"]
    assert st["current"] is None and [g["name"] for g in st["queue"]] == ["beta", "gamma"]

    # the owner starts beta from the queue: it leaves the queue and keeps its prompt
    goal(tmp_path, "set", "--name", "beta", "--phases", "5", "--phase", "3")
    st = state_of(tmp_path)["goals"]
    assert st["current"]["name"] == "beta" and st["current"]["prompt"] == "/p/b.md"
    assert [g["name"] for g in st["queue"]] == ["gamma"]


def test_goal_switch_parks_current_and_promotes_queue_head(tmp_path):
    goal(tmp_path, "set", "--name", "alpha", "--phases", "3", "--phase", "2")
    goal(tmp_path, "queue", "--name", "beta", "--prompt", "/p/b.md")
    r = goal(tmp_path, "switch")
    assert "paused: alpha at phase 2" in r.stdout and "current: beta" in r.stdout
    st = state_of(tmp_path)["goals"]
    assert st["current"]["name"] == "beta" and st["queue"] == []
    assert st["paused"][0]["name"] == "alpha" and st["paused"][0]["phase"] == 2
    text = goal(tmp_path, "show").stdout
    assert "current: beta" in text and "paused: 1" in text and "alpha" in text
    # with an empty queue the current goal is paused where it stands
    goal(tmp_path, "done")
    goal(tmp_path, "set", "--name", "gamma", "--phases", "2", "--phase", "2")
    assert "paused: gamma at phase 2" in goal(tmp_path, "switch").stdout
    assert state_of(tmp_path)["goals"]["current"]["paused"] is True


def test_goal_commands_without_a_goal(tmp_path):
    assert goal(tmp_path, "done").returncode == 1
    assert goal(tmp_path, "phase", "2").returncode == 1
    assert goal(tmp_path, "show").stdout.startswith("current: none")


def test_goal_state_feeds_the_hook(tmp_path):
    from helpers import hook, install_plugin

    goal(tmp_path, "set", "--name", "alpha", "--phases", "4", "--phase", "2")
    goal(tmp_path, "queue", "--name", "beta")
    scripts = install_plugin(tmp_path / "plugin")
    r = hook("user_prompt", {"prompt": "hi"}, tmp_path, env_extra={"MAESTRO_HOME": tmp_path / "mh"}, scripts=scripts)
    assert r.stdout.splitlines()[1] == "Current goal: alpha · phase 2 of 4 · queued: 1"


def estimate_ledger(path, n, tokens=100, step=10, kind=None):
    for i in range(n):
        args = ["--model", "sonnet", "--role", "builder", "--tokens", tokens + i * step]
        args += ["--duration-ms", 1000 * (i + 1), "--outcome", "pass", "--task", "t", "--file", path]
        if kind:
            args += ["--kind", kind]
        assert run(LEDGER, "add", *args).returncode == 0


def test_estimate_averages_from_the_ledger(tmp_path):
    f = tmp_path / "l.jsonl"
    estimate_ledger(f, 5)  # tokens 100..140 avg 120, duration 1000..5000 avg 3000
    run(
        LEDGER,
        "add",
        "--model",
        "opus",
        "--role",
        "builder",
        "--tokens",
        9999,
        "--outcome",
        "pass",
        "--task",
        "t",
        "--file",
        f,
    )
    r = run(LEDGER, "estimate", "--model", "Sonnet", "--role", "builder", "--file", f)
    assert r.returncode == 0 and "n=5" in r.stdout and "from your ledger" in r.stdout
    data = json.loads(run(LEDGER, "estimate", "--model", "sonnet", "--role", "builder", "--json", "--file", f).stdout)
    assert data["n"] == 5 and data["enough"] is True
    assert data["tokens"] == {"avg": 120, "min": 100, "max": 140}
    assert data["duration_ms"] == {"avg": 3000, "min": 1000, "max": 5000}


def test_estimate_needs_five_rows(tmp_path):
    f = tmp_path / "l.jsonl"
    estimate_ledger(f, 4)
    r = run(LEDGER, "estimate", "--model", "sonnet", "--role", "builder", "--file", f)
    assert r.returncode == 0 and r.stdout.strip() == "not enough data (n=4)"
    data = json.loads(run(LEDGER, "estimate", "--model", "sonnet", "--role", "builder", "--json", "--file", f).stdout)
    assert data == {"n": 4, "model": "sonnet", "role": "builder", "enough": False}
    missing = run(LEDGER, "estimate", "--model", "sonnet", "--role", "builder", "--file", tmp_path / "none.jsonl")
    assert missing.returncode == 0 and missing.stdout.strip() == "not enough data (n=0)"


def test_estimate_kind_filter(tmp_path):
    f = tmp_path / "l.jsonl"
    estimate_ledger(f, 5, kind="implement")
    estimate_ledger(f, 3, tokens=1000, kind="docs")
    args = ("estimate", "--model", "sonnet", "--role", "builder", "--file", f)
    assert run(LEDGER, *args, "--kind", "implement").stdout.startswith("sonnet/builder/implement: n=5")
    assert run(LEDGER, *args, "--kind", "docs").stdout.strip() == "not enough data (n=3)"
    assert "n=8" in run(LEDGER, *args).stdout


def test_goal_is_per_project(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    assert goal(tmp_path, "set", "--name", "alpha", "--phases", "3", project=a).returncode == 0
    r = goal(tmp_path, "set", "--name", "beta", "--phases", "2", project=b)
    assert r.returncode == 0, r.stderr
    assert "current: none" in goal(tmp_path, "show", project=tmp_path / "c").stdout
    assert state_of(tmp_path, a)["goals"]["current"]["name"] == "alpha"
    assert state_of(tmp_path, b)["goals"]["current"]["name"] == "beta"
    # --project overrides the environment; the old single-goal shape in state.json is ignored
    shown = json.loads(goal(tmp_path, "show", "--json", "--project", str(a), project=b).stdout)
    assert shown["current"]["name"] == "alpha"
    (tmp_path / "mh" / "state.json").write_text('{"goals": {"current": {"name": "old"}}}', encoding="utf-8")
    assert "current: none" in goal(tmp_path, "show", project=a).stdout
    assert goal(tmp_path, "set", "--name", "new", "--phases", "1", project=a).returncode == 0


def test_twenty_parallel_queues_lose_nothing(tmp_path):
    env = env_for(tmp_path / "h", {"MAESTRO_HOME": tmp_path / "mh", "CLAUDE_PROJECT_DIR": tmp_path})
    procs = [
        subprocess.Popen(
            [sys.executable, LEDGER, "goal", "queue", "--name", f"g{i}"],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for i in range(20)
    ]
    outs = [p.communicate() for p in procs]
    assert [p.returncode for p in procs] == [0] * 20, outs
    names = {g["name"] for g in state_of(tmp_path)["goals"]["queue"]}
    assert names == {f"g{i}" for i in range(20)}
    assert not list((tmp_path / "mh").glob("*.tmp"))
    # a Windows lock file stays after the unlock (the lock is a byte lock); elsewhere it is removed
    assert (tmp_path / "mh" / "state.json.lock").exists() == (os.name == "nt")


def test_lock_times_out_without_writing_and_an_old_lock_file_does_not_block(tmp_path):
    import time

    mh = tmp_path / "mh"
    mh.mkdir()
    lock = mh / "state.json.lock"
    lock.write_text("", encoding="utf-8")
    old = time.time() - 60
    os.utime(lock, (old, old))
    t0 = time.time()
    assert goal(tmp_path, "queue", "--name", "x").returncode == 0  # nobody holds it: proceeds without waiting
    assert time.time() - t0 < 4
    assert lock.exists() == (os.name == "nt")  # elsewhere the stale file is removed; on Windows it stays
    with hold_lock(lock, tmp_path / "h"):  # held by a real process
        r = goal(tmp_path, "queue", "--name", "y", extra={"MAESTRO_TEST_LOCK_TIMEOUT": "0.3"})
    assert r.returncode == 1 and "nothing was written" in r.stderr
    assert [g["name"] for g in state_of(tmp_path)["goals"]["queue"]] == ["x"]


def test_goal_arabic_name_with_a_narrow_console(tmp_path):
    extra = {"PYTHONIOENCODING": "cp1252"}
    r = goal(tmp_path, "set", "--name", "استيراد البيانات", "--phases", "3", extra=extra)
    assert r.returncode == 0, r.stderr
    r = goal(tmp_path, "queue", "--name", "تقرير الموقع", extra=extra)
    again = goal(tmp_path, "queue", "--name", "تقرير الموقع", extra=extra)
    assert r.returncode == 0 and again.returncode == 0 and "already there" in again.stdout
    assert goal(tmp_path, "show", extra=extra).returncode == 0
    goals = state_of(tmp_path)["goals"]
    assert goals["current"]["name"] == "استيراد البيانات" and len(goals["queue"]) == 1


def test_goal_queue_does_not_duplicate_names(tmp_path):
    goal(tmp_path, "set", "--name", "alpha", "--phases", "2")
    for name in ("alpha", "beta", "beta"):
        assert goal(tmp_path, "queue", "--name", name).returncode == 0
    goal(tmp_path, "switch")
    assert goal(tmp_path, "queue", "--name", "alpha").returncode == 0  # alpha is paused now
    goals = state_of(tmp_path)["goals"]
    assert goals["queue"] == [] and [g["name"] for g in goals["paused"]] == ["alpha"]


def test_goal_names_are_cleaned_and_capped_when_saved(tmp_path):
    goal(tmp_path, "set", "--name", "  a \n  b\t" + "x" * 200, "--phases", "2")
    name = state_of(tmp_path)["goals"]["current"]["name"]
    assert name.startswith("a b xxx") and len(name) == 80
    for bad in ("", "   "):
        r = goal(tmp_path, "queue", "--name", bad)
        assert r.returncode == 1, bad
    assert goal(tmp_path, "set", "--name", "   ", "--phases", "1").returncode == 1


def test_goal_phase_limits_and_unknown_phase_count(tmp_path):
    goal(tmp_path, "set", "--name", "alpha", "--phases", "3")
    assert goal(tmp_path, "phase", "4").returncode == 1
    assert goal(tmp_path, "phase", "3").returncode == 0
    goal(tmp_path, "queue", "--name", "beta")
    goal(tmp_path, "queue", "--name", "gamma", "--phases", "4")
    assert state_of(tmp_path)["goals"]["queue"][1]["phases"] == 4
    goal(tmp_path, "done")
    # a goal that came off the queue with no phase count: the hook prints no "of 0"
    goal(tmp_path, "set", "--name", "delta", "--phases", "2")
    goal(tmp_path, "switch")
    cur = state_of(tmp_path)["goals"]["current"]
    assert cur["name"] == "beta" and "phases" not in cur and cur["phase"] == 1
    from helpers import hook, install_plugin

    scripts = install_plugin(tmp_path / "plugin")
    r = hook("user_prompt", {"prompt": "hi"}, tmp_path, env_extra={"MAESTRO_HOME": tmp_path / "mh"}, scripts=scripts)
    assert r.stdout.splitlines()[1] == "Current goal: beta · phase 1 · queued: 1"
    assert goal(tmp_path, "phase", "9").returncode == 0  # count unknown: nothing to check against


def est_rows(path, rows):
    lines = [
        json.dumps({"ts": "t", "model": m, "role": r, "kind": r, "tokens": t, "duration_ms": d, "outcome": "pass"})
        for m, r, t, d in rows
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def estimate_json(f, *args):
    out = run(LEDGER, "estimate", "--json", "--file", f, *args)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_estimate_counts_only_rows_with_valid_tokens(tmp_path):
    f = tmp_path / "l.jsonl"
    est_rows(f, [("sonnet", "builder", 1000, 5)] + [("sonnet", "builder", t, 5) for t in (0, -4, "x", None, True)])
    data = estimate_json(f, "--model", "sonnet", "--role", "builder")
    assert data["n"] == 1 and data["enough"] is False and "tokens" not in data
    assert run(LEDGER, "estimate", "--model", "sonnet", "--role", "builder", "--file", f).stdout.strip() == (
        "not enough data (n=1)"
    )


def test_estimate_duration_has_its_own_count(tmp_path):
    f = tmp_path / "l.jsonl"
    est_rows(f, [("sonnet", "builder", 100 * i, 1000 if i == 1 else 0) for i in range(1, 6)])
    data = estimate_json(f, "--model", "sonnet", "--role", "builder")
    assert data["n"] == 5 and data["tokens"]["avg"] == 300
    assert data["n_duration"] == 1 and data["duration_ms"] is None
    text = run(LEDGER, "estimate", "--model", "sonnet", "--role", "builder", "--file", f).stdout
    assert "tokens: avg 300" in text and "duration_ms: not enough data (n_duration=1)" in text
    est_rows(f, [("sonnet", "builder", 100 * i, 1000 * i) for i in range(1, 7)])
    data = estimate_json(f, "--model", "sonnet", "--role", "builder")
    assert data["n_duration"] == 6 and data["duration_ms"] == {"avg": 3500, "min": 1000, "max": 6000}


def test_estimate_matches_plugin_roles_and_model_ids(tmp_path):
    f = tmp_path / "l.jsonl"
    rows = [("sonnet", "elashry-maestro:builder", 100, 10)] * 3 + [("claude-sonnet-5-5", "builder", 200, 10)] * 2
    est_rows(f, [*rows, ("opus", "builder", 9999, 10), ("sonnet", "reviewer", 9999, 10)])
    for role in ("builder", "elashry-maestro:builder"):
        data = estimate_json(f, "--model", "sonnet", "--role", role)
        assert data["n"] == 5 and data["tokens"]["avg"] == 140, role
    assert estimate_json(f, "--model", "claude-sonnet-5-5", "--role", "builder")["n"] == 5
