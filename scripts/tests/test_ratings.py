"""Ratings are appended rows: the merged view, the race with concurrent appends, export and hooks."""

import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import hooklib
from helpers import LEDGER, env_for, hook, install_project, ledger_rows_of, run, stop_payload, transcript, write_tx


def dispatch(n, outcome="unrated", agent_id=True, **extra):
    row = {
        "ts": f"2026-11-24T10:00:{n:02d}+00:00",
        "model": "sonnet",
        "role": "builder",
        "kind": "builder",
        "tokens": 100,
        "duration_ms": 5,
        "outcome": outcome,
        "task": f"task {n}",
    }
    if agent_id:
        row["agent_id"] = f"ag{n}"
    return {**row, **extra}


def rating(line, outcome="pass", agent_id=None, **extra):
    row = {"type": "rating", "ts": "2026-11-24T11:00:00+00:00", "line": line, "outcome": outcome}
    if agent_id:
        row["agent_id"] = agent_id
    return {**row, **extra}


def write(tmp_path, items, eol="\n"):
    f = tmp_path / "p" / ".claude" / "conductor" / "ledger.jsonl"
    f.parent.mkdir(parents=True, exist_ok=True)
    text = "".join((x if isinstance(x, str) else json.dumps(x)) + eol for x in items)
    f.write_bytes(text.encode("utf-8"))
    return f


def report(f, *extra):
    return json.loads(run(LEDGER, "report", "--json", "--file", f, *extra).stdout)


def outcomes(f):
    return [r["outcome"] for r in report(f)["rows"]]


def test_old_format_rated_in_place_reads_as_before(tmp_path):
    rows = [dispatch(1, "pass"), dispatch(2, "rework"), dispatch(3, "unrated"), dispatch(4, "fail")]
    f = write(tmp_path, [*rows, "garbage"])
    data = report(f)
    assert data["dispatches"] == 4 and data["unreadable_lines"] == 1 and data["unrated"] == 1
    assert data["first_pass_rate"] == 0.33  # 1 of 3 rated
    assert [r["outcome"] for r in data["rows"]] == ["pass", "rework", "unrated", "fail"]
    # a rating that targets an already rated row changes nothing
    f2 = write(tmp_path / "b", [*rows, rating(1, "fail"), rating(2, "pass")])
    assert report(f2)["rows"] == data["rows"] and report(f2)["unrated"] == 1


def test_rating_rows_are_not_dispatches_anywhere(tmp_path):
    f = write(tmp_path, [dispatch(1), dispatch(2), rating(1, "pass"), rating(2, "fail")])
    data = report(f)
    assert data["dispatches"] == 2 and data["unreadable_lines"] == 0 and "unrated" not in data
    assert data["by_tier"]["sonnet"]["n"] == 2 and len(data["by_kind"]) == 1
    assert report(f, "--last", 2)["dispatches"] == 2
    text = run(LEDGER, "report", "--file", f).stdout
    assert "dispatches: 2" in text and "first-time pass: 1/2" in text


def test_report_last_counts_dispatch_rows_only(tmp_path):
    f = write(tmp_path, [dispatch(1), dispatch(2), dispatch(3), rating(1), rating(2), rating(3, "fail")])
    data = report(f, "--last", 2)
    assert [r["task"] for r in data["rows"]] == ["task 2", "task 3"]
    assert [r["outcome"] for r in data["rows"]] == ["pass", "fail"]


def test_rate_last_ignores_rating_rows_without_agent_id(tmp_path):
    f = write(tmp_path, [dispatch(1), dispatch(2), dispatch(3), rating(1, "pass")])  # rating has no agent_id
    r = run(LEDGER, "rate", "--last", 2, "--outcome", "rework", "--file", f)
    assert "2 row(s) changed" in r.stdout and "line 2" in r.stdout and "line 3" in r.stdout
    assert outcomes(f) == ["pass", "rework", "rework"]


def test_first_rating_wins_and_mismatched_agent_id_is_ignored(tmp_path):
    f = write(
        tmp_path,
        [
            dispatch(1),
            dispatch(2),
            rating(1, "fail", "ag1"),
            rating(1, "pass", "ag1"),  # later: ignored
            rating(2, "pass", "someone-else"),  # wrong agent: ignored
            rating(9, "pass"),  # no such line
            rating("x", "pass"),  # malformed
            rating(2, "bogus"),  # unknown outcome
            rating(2, "pass"),  # valid, no agent id
        ],
    )
    assert outcomes(f) == ["fail", "pass"]
    f2 = write(tmp_path / "b", [dispatch(1), dispatch(2), rating(2, "pass", "someone-else"), rating(7), rating(0)])
    data = report(f2)
    assert outcomes(f2) == ["unrated", "unrated"] and data["unreadable_lines"] == 0


def test_rating_must_come_after_its_target(tmp_path):
    f = write(tmp_path, [rating(2, "pass"), dispatch(2), dispatch(3)])
    assert outcomes(f) == ["unrated", "unrated"]  # line 2 is the dispatch, but the rating came first


def test_rating_a_rated_row_says_already_rated(tmp_path):
    f = write(tmp_path, [dispatch(1), rating(1, "pass", "ag1")])
    r = run(LEDGER, "rate", "--agent-id", "ag1", "--outcome", "fail", "--file", f)
    assert "already rated pass, left alone: line 1" in r.stdout and "0 row(s) changed" in r.stdout
    assert len(f.read_bytes().splitlines()) == 2


def test_unrated_prints_real_line_numbers_with_rating_rows_between(tmp_path):
    f = write(tmp_path, [dispatch(1), rating(1, "pass"), dispatch(3), "junk", rating(3, "fail"), dispatch(6)])
    out = run(LEDGER, "unrated", "--file", f).stdout.splitlines()
    assert len(out) == 1 and out[0].startswith("6 ") and "task 6" in out[0]
    f2 = write(tmp_path / "b", [dispatch(1), dispatch(2), rating(1, "pass")])
    out = run(LEDGER, "unrated", "--file", f2).stdout.splitlines()
    assert len(out) == 1 and out[0].startswith("2 ")


def test_crlf_ledger_and_missing_final_newline(tmp_path):
    f = write(tmp_path, [dispatch(1), dispatch(2), dispatch(3)], eol="\r\n")
    r = run(LEDGER, "rate", "--agent-id", "ag2", "--outcome", "pass", "--file", f)
    assert "1 row(s) changed" in r.stdout and "line 2" in r.stdout
    assert outcomes(f) == ["unrated", "pass", "unrated"]
    assert run(LEDGER, "unrated", "--file", f).stdout.splitlines()[1].startswith("3 ")
    f2 = tmp_path / "nonl.jsonl"
    f2.write_bytes(json.dumps(dispatch(1)).encode())  # no trailing newline at all
    assert "1 row(s) changed" in run(LEDGER, "rate", "--last", 1, "--outcome", "fail", "--file", f2).stdout
    assert outcomes(f2) == ["fail"] and report(f2)["unreadable_lines"] == 0


def test_rate_never_leaves_temp_files(tmp_path):
    f = write(tmp_path, [dispatch(1), dispatch(2)])
    run(LEDGER, "rate", "--last", 2, "--outcome", "pass", "--file", f)
    # a Windows lock file stays after the unlock (the lock is a byte lock); elsewhere it is removed
    expected = ["ledger.jsonl", "ledger.jsonl.lock"] if os.name == "nt" else ["ledger.jsonl"]
    assert sorted(p.name for p in f.parent.iterdir()) == expected


# race: concurrent adds (and a hook-like append) against rate, the bug this design removes


def run_race(script, tmp_path, adds=200, rates=20, workers=12):
    """Returns (missing_adds, unrated_left, bad_lines, total_dispatches)."""
    f = tmp_path / "race.jsonl"
    pre = [dispatch(i % 60, task=f"pre-{i}", agent_id=False) for i in range(rates)]
    for i, r in enumerate(pre):
        r["agent_id"] = f"pre-{i}"
    f.write_text("".join(json.dumps(r) + "\n" for r in pre), encoding="utf-8")
    env = env_for(tmp_path / "_home")

    def add(i):
        return subprocess.run(
            [sys.executable, str(script), "add", "--model", "haiku", "--role", "runner", "--outcome", "pass",
             "--task", f"add-{i}", "--file", str(f)],
            capture_output=True, text=True, env=env, check=False,
        )  # fmt: skip

    def rate(i):
        return subprocess.run(
            [sys.executable, str(script), "rate", "--agent-id", f"pre-{i}", "--outcome", "pass", "--file", str(f)],
            capture_output=True, text=True, env=env, check=False,
        )  # fmt: skip

    jobs = [(add, i) for i in range(adds)]
    step = max(1, adds // rates)
    for i in range(rates):  # spread the ratings through the adds
        jobs.insert(min(len(jobs), i * (step + 1) + 3), (rate, i))
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda j: j[0](j[1]), jobs))
    assert all(r.returncode == 0 for r in results), [r.stderr for r in results if r.returncode]
    lines = hooklib.read_ledger_lines(f)
    entries, bad, _ = hooklib.merge_ledger(lines)
    tasks = {r.get("task") for _, r in entries}
    missing = [i for i in range(adds) if f"add-{i}" not in tasks]
    unrated = [r["task"] for _, r in entries if r["task"].startswith("pre-") and r["outcome"] == "unrated"]
    return missing, unrated, bad, len(entries)


def test_concurrent_adds_and_rates_lose_nothing(tmp_path):
    t0 = time.time()
    missing, unrated, bad, total = run_race(LEDGER, tmp_path)
    assert missing == [] and unrated == [] and bad == 0 and total == 220
    lines = (tmp_path / "race.jsonl").read_bytes().splitlines()
    assert len(lines) == 240 and all(json.loads(x) for x in lines)
    assert time.time() - t0 < 30


# hooklib merge and hooks


def test_hooklib_count_unrated_with_rating_rows():
    lines = [json.dumps(x) for x in (dispatch(1), dispatch(2), dispatch(3), rating(1), rating(2, "fail", "ag2"))]
    assert hooklib.count_unrated(lines) == 1
    assert len(hooklib.ledger_rows(lines)) == 3
    assert hooklib.count_unrated([*lines, "junk", json.dumps([1, 2])]) == 1
    assert hooklib.count_unrated(None) == 0


def test_ledger_and_hooklib_share_one_merge():
    import ledger

    assert ledger.hooklib is hooklib and ledger.OUTCOMES == hooklib.OUTCOMES


def fixture(tmp_path, items):
    c = install_project(tmp_path)
    (c / "hooks" / "VERSION").write_text("2.4.0\n", encoding="utf-8")
    (c / "ledger.jsonl").write_text("".join(json.dumps(x) + "\n" for x in items), encoding="utf-8")
    return c


def test_stop_nudge_stops_nagging_once_rating_rows_cover_everything(tmp_path):
    c = fixture(tmp_path, [dispatch(1), dispatch(2)])
    out = json.loads(hook("stop_nudge", {}, tmp_path).stdout)
    assert "rate the 2 unrated" in out["reason"]
    with (c / "ledger.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rating(1, "pass", "ag1")) + "\n" + json.dumps(rating(2, "fail", "ag2")) + "\n")
    assert hook("stop_nudge", {}, tmp_path).stdout == ""  # new lines, but nothing left to rate


def test_stop_nudge_counts_only_what_is_still_unrated(tmp_path):
    fixture(tmp_path, [dispatch(1), dispatch(2), dispatch(3), rating(2, "pass", "ag2")])
    out = json.loads(hook("stop_nudge", {}, tmp_path).stdout)
    assert "rate the 2 unrated" in out["reason"]


def test_session_start_banner_counts_dispatches_not_rating_rows(tmp_path):
    fixture(tmp_path, [dispatch(1), dispatch(2), rating(1, "pass")])
    ctx = json.loads(hook("session_start", {}, tmp_path).stdout)["hookSpecificOutput"]["additionalContext"]
    assert "Unrated dispatches: 1" in ctx


def test_subagent_stop_duplicate_check_ignores_rating_rows(tmp_path):
    tx = write_tx(tmp_path / "t.jsonl", transcript())
    c = fixture(tmp_path, [rating(1, "pass", "a1")])  # a rating row naming a1 is not a dispatch of a1
    hook("subagent_stop", stop_payload(tx), tmp_path)
    assert len([r for r in ledger_rows_of(c / "ledger.jsonl") if r.get("type") != "rating"]) == 1
    hook("subagent_stop", stop_payload(tx), tmp_path)  # a real dispatch of a1 now exists: no duplicate
    assert len([r for r in ledger_rows_of(c / "ledger.jsonl") if r.get("type") != "rating"]) == 1


def test_session_id_present_and_absent_in_hook_row(tmp_path):
    tx = write_tx(tmp_path / "t.jsonl", transcript())
    c = tmp_path / ".claude" / "conductor" / "ledger.jsonl"
    hook("subagent_stop", {**stop_payload(tx, "s1"), "session_id": "sess-123"}, tmp_path)
    for i, bad in enumerate((None, "", 7, ["x"])):
        hook("subagent_stop", {**stop_payload(tx, f"n{i}"), "session_id": bad}, tmp_path)
    hook("subagent_stop", stop_payload(tx, "n9"), tmp_path)
    rows = ledger_rows_of(c)
    assert rows[0]["session_id"] == "sess-123"
    assert all("session_id" not in r for r in rows[1:]) and len(rows) == 6


# export-store


def export(f):
    r = run(LEDGER, "export-store", "--file", f)
    assert r.returncode == 0, r.stderr
    return [w for line in r.stdout.splitlines() for w in json.loads(line)]


def test_export_store_rating_after_sync_reemits_same_doc_id(tmp_path):
    f = write(tmp_path, [dispatch(1), dispatch(2, session_id="s-2")])
    first = export(f)
    assert [w["data"]["outcome"] for w in first] == ["unrated", "unrated"]
    assert first[1]["data"]["session_id"] == "s-2" and "session_id" not in first[0]["data"]
    assert export(f) == []  # nothing new
    with f.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rating(2, "rework", "ag2")) + "\n")
    again = export(f)
    assert len(again) == 1 and again[0]["doc_id"] == first[1]["doc_id"] and again[0]["op"] == "set"
    assert again[0]["data"]["outcome"] == "rework" and again[0]["data"]["task"] == "task 2"
    assert export(f) == []  # the rating row is synced now and never an export on its own
    assert all("rating" not in json.dumps(w) for w in again)


def test_export_store_new_dispatch_with_rating_in_same_run_is_exported_once(tmp_path):
    f = write(tmp_path, [dispatch(1)])
    export(f)
    with f.open("a", encoding="utf-8") as fh:
        for x in (dispatch(2), rating(1, "fail", "ag1"), rating(2, "pass", "ag2"), rating(1, "pass", "ag1")):
            fh.write(json.dumps(x) + "\n")
    out = export(f)
    ids = [w["doc_id"] for w in out]
    assert len(ids) == len(set(ids)) == 2
    by = {w["data"]["task"]: w["data"]["outcome"] for w in out}
    assert by == {"task 1": "fail", "task 2": "pass"}
    assert [w["doc_id"] for w in out if w["data"]["task"] == "task 1"] == [export_id(1)]


def export_id(n):
    import ledger

    return ledger.doc_id(dispatch(n)["ts"], n)


def test_export_store_all_flag_exports_merged_outcomes_once(tmp_path):
    f = write(tmp_path, [dispatch(1), rating(1, "pass"), dispatch(3), rating(3, "fail")])
    export(f)
    out = json.loads(run(LEDGER, "export-store", "--all", "--file", f).stdout)
    assert [(w["data"]["task"], w["data"]["outcome"]) for w in out] == [("task 1", "pass"), ("task 3", "fail")]
    assert [w["doc_id"] for w in out] == [export_id(1), export_id(3)]


def test_export_store_ignores_a_rating_that_did_not_apply(tmp_path):
    f = write(tmp_path, [dispatch(1, "pass"), dispatch(2)])
    export(f)
    with f.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rating(1, "fail")) + "\n")  # row 1 already rated in place: no re-export
    assert export(f) == []


def test_rating_cannot_land_on_another_row_after_a_hand_edit(tmp_path):
    # the reviewer's case: A and B have no agent id, C has one; ratings are written, then line 1 is deleted by hand
    f = write(tmp_path, [dispatch(1, agent_id=False), dispatch(2, agent_id=False), dispatch(3)])
    run(LEDGER, "rate", "--file", f, "--last", "1", "--outcome", "fail")
    run(LEDGER, "rate", "--file", f, "--last", "2", "--outcome", "pass")
    assert outcomes(f) == ["unrated", "pass", "fail"]
    lines = f.read_bytes().split(b"\n")
    f.write_bytes(b"\n".join(lines[1:]))  # every row moves up one line
    assert outcomes(f) == ["unrated", "unrated"], "a rating must not apply to the row that slid into its line"


def test_rating_with_a_wrong_target_ts_is_ignored(tmp_path):
    f = write(tmp_path, [dispatch(1), dispatch(2), rating(2, agent_id="ag2", target_ts="1999")])
    assert outcomes(f) == ["unrated", "unrated"]
    f = write(tmp_path, [dispatch(1), rating(1, agent_id="ag1", target_ts=dispatch(1)["ts"])])
    assert outcomes(f) == ["pass"]


def test_rate_writes_target_ts_and_a_losing_concurrent_rating_says_so(tmp_path):
    f = write(tmp_path, [dispatch(1)])
    assert "1 row(s) changed" in run(LEDGER, "rate", "--file", f, "--agent-id", "ag1", "--outcome", "pass").stdout
    assert json.loads(f.read_text(encoding="utf-8").splitlines()[1])["target_ts"] == dispatch(1)["ts"]
    # a second rating appended behind the first one (as a racing process would) does not count as a change
    with f.open("ab") as fh:
        fh.write((json.dumps(rating(1, "fail", agent_id="ag1", target_ts=dispatch(1)["ts"])) + "\n").encode())
    assert outcomes(f) == ["pass"]
    f2 = write(tmp_path / "x", [dispatch(1)])
    procs = [
        subprocess.Popen(
            [sys.executable, LEDGER, "rate", "--file", str(f2), "--agent-id", "ag1", "--outcome", o],
            stdout=subprocess.PIPE,
            text=True,
        )
        for o in ("pass", "fail", "rework", "escalated")
    ]
    outs = [p.communicate()[0] for p in procs]
    winners = [o for o in outs if "1 row(s) changed" in o]
    assert len(winners) == 1, outs
    assert len(outcomes(f2)) == 1 and outcomes(f2)[0] != "unrated"
