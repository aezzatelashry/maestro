import http.client
import json
import threading
from urllib.parse import urlsplit

import hooklib
import pytest
import ui


@pytest.fixture
def served(tmp_path, monkeypatch):
    monkeypatch.setenv("MAESTRO_HOME", str(tmp_path))
    server, url = ui.make_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    parts = urlsplit(url)
    token = parts.query[2:]
    yield {"port": parts.port, "token": token, "home": tmp_path}
    server.shutdown()
    server.server_close()


def call(s, method, path, body=None, headers=None, host=None):
    conn = http.client.HTTPConnection("127.0.0.1", s["port"], timeout=15)
    h = {"Host": host or f"127.0.0.1:{s['port']}"}
    h.update(headers if headers is not None else {"X-Maestro-Token": s["token"]})
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h.setdefault("Content-Type", "application/json")
    conn.request(method, path, body=data, headers=h)
    r = conn.getresponse()
    raw = r.read()
    conn.close()
    try:
        return r.status, json.loads(raw), r
    except ValueError:
        return r.status, raw, r


def test_binds_to_loopback_only():
    server, _ = ui.make_server(0)
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()


def test_page_needs_the_token_and_ships_a_csp(served):
    s = served
    code, _, _ = call(s, "GET", "/", headers={})
    assert code == 403
    code, body, r = call(s, "GET", f"/?t={s['token']}", headers={})
    assert code == 200 and b"Maestro" in body and s["token"].encode() in body
    csp = r.getheader("Content-Security-Policy")
    assert "default-src 'none'" in csp and "nonce-" in csp and "connect-src 'self'" in csp
    assert "__TOKEN__" not in body.decode() and "__NONCE__" not in body.decode()


def test_api_rejects_missing_or_wrong_token_host_and_origin(served):
    s = served
    assert call(s, "GET", "/api/status", headers={})[0] == 403
    assert call(s, "GET", "/api/status", headers={"X-Maestro-Token": "nope"})[0] == 403
    assert call(s, "GET", "/api/status", host="evil.example:80")[0] == 403
    bad_origin = {"X-Maestro-Token": s["token"], "Origin": "http://evil.example"}
    assert call(s, "GET", "/api/status", headers=bad_origin)[0] == 403
    assert call(s, "GET", "/api/nothing")[0] == 404


def test_status_reports_version_hooks_agents_and_launchers(served):
    code, data, _ = call(served, "GET", "/api/status")
    assert code == 200
    assert data["version"] and data["plugin_layout"] is True
    assert {h["event"] for h in data["hooks"]} == {"SessionStart", "SubagentStop", "Stop", "UserPromptSubmit"}
    assert {a["name"] for a in data["agents"]} >= {"builder", "runner", "reviewer", "deep-reviewer", "expert"}
    assert set(data["python"]["launchers"]) == {"python3", "python", "py"}
    assert data["data_dir"] == str(served["home"])


def test_save_file_makes_a_backup_and_only_known_files_are_writable(served):
    s = served
    assert call(s, "PUT", "/api/file", {"name": "rules.md", "text": "one\r\n"})[0] == 200
    assert (s["home"] / "rules.md").read_bytes() == b"one\r\n"
    code, data, _ = call(s, "PUT", "/api/file", {"name": "rules.md", "text": "two\n"})
    assert code == 200 and data["backup"]
    backups = list((s["home"] / "backups").glob("rules.md.*.bak"))
    assert len(backups) == 1 and backups[0].read_bytes() == b"one\r\n"
    for bad in ("ledger.jsonl", "../evil.md", "..\\evil.md", "/etc/passwd", "backups/rules.md", ""):
        assert call(s, "PUT", "/api/file", {"name": bad, "text": "x"})[0] == 404, bad
    assert not (s["home"].parent / "evil.md").exists()
    assert call(s, "PUT", "/api/file", {"name": "rules.md", "text": 5})[0] == 400
    assert call(s, "PUT", "/api/file", {"name": "rules.md", "text": "x" * (ui.MAX_BYTES + 1)})[0] == 413
    code, got, _ = call(s, "GET", "/api/file?name=rules.md")
    assert code == 200 and got["text"] == "two\n" and got["exists"] is True
    assert call(s, "GET", "/api/file?name=ledger.jsonl")[0] == 404


def test_save_writes_the_exact_bytes_it_was_sent(served):
    s = served
    for text in ("a\r\nb\r\n", "a\nb\r\nc", "\ufeffx\r\n\r\n", "lone\rcr\r\n", "\r\n"):
        code, data, _ = call(s, "PUT", "/api/file", {"name": "ideas.md", "text": text})
        assert code == 200, text
        assert (s["home"] / "ideas.md").read_bytes() == text.encode("utf-8"), repr(text)
        assert data["bytes"] == len(text.encode("utf-8"))
        code, got, _ = call(s, "GET", "/api/file?name=ideas.md")
        assert got["text"] == text and got["etag"] == data["etag"]
        # the etag from the answer is accepted for the next save without a conflict
        assert call(s, "PUT", "/api/file", {"name": "ideas.md", "text": text, "etag": data["etag"]})[0] == 200


def test_writes_need_json_and_the_token(served):
    s = served
    plain = {"X-Maestro-Token": s["token"], "Content-Type": "text/plain"}
    assert call(s, "PUT", "/api/file", {"name": "rules.md", "text": "x"}, headers=plain)[0] == 415
    assert (
        call(s, "PUT", "/api/file", {"name": "rules.md", "text": "x"}, headers={"Content-Type": "application/json"})[0]
        == 403
    )
    assert not (s["home"] / "rules.md").exists()


def test_backups_are_pruned(served):
    s = served
    for i in range(ui.KEEP_BACKUPS + 5):
        assert call(s, "PUT", "/api/file", {"name": "ideas.md", "text": f"v{i}"})[0] == 200
    assert len(list((s["home"] / "backups").glob("ideas.md.*.bak"))) == ui.KEEP_BACKUPS


def test_ledger_missing_then_report_and_rate(served):
    s = served
    code, data, _ = call(s, "GET", "/api/ledger")
    assert code == 200 and data["missing"] is True and data["dispatches"] == 0
    row = {
        "ts": "2026-11-30T08:00:00+00:00",
        "model": "haiku",
        "role": "runner",
        "kind": "test",
        "tokens": 100,
        "duration_ms": 1000,
        "outcome": "unrated",
        "task": "t",
        "agent_id": "agent-1",
    }
    (s["home"] / "ledger.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    code, data, _ = call(s, "GET", "/api/ledger")
    assert code == 200 and data["dispatches"] == 1 and data["rows"][0]["outcome"] == "unrated"
    assert call(s, "POST", "/api/rate", {"agent_id": "agent-1", "outcome": "bogus"})[0] == 400
    assert call(s, "POST", "/api/rate", {"agent_id": "a b;rm", "outcome": "pass"})[0] == 400
    assert call(s, "POST", "/api/rate", {"agent_id": "agent-1", "outcome": "pass"})[0] == 200
    code, data, _ = call(s, "GET", "/api/ledger")  # the merged view, not the stored row
    assert data["dispatches"] == 1 and data["rows"][0]["outcome"] == "pass" and data["unrated"] == 0
    assert len((s["home"] / "ledger.jsonl").read_text(encoding="utf-8").splitlines()) == 2


def test_roster_and_plans(served):
    s = served
    code, data, _ = call(s, "GET", "/api/roster")
    names = [seat["name"] for g in data["groups"] for seat in g["seats"]]
    assert code == 200 and "مراجع submittals" in names and "المعارض" in names
    assert all(seat["question"].endswith("؟") for g in data["groups"] for seat in g["seats"])
    (s["home"] / "councils").mkdir()
    (s["home"] / "councils" / "plan-one.md").write_text("# plan", encoding="utf-8")
    (s["home"] / "councils" / "notes.txt").write_text("skip", encoding="utf-8")
    code, data, _ = call(s, "GET", "/api/plans")
    assert [p["name"] for p in data["plans"]] == ["plan-one.md"]


def test_inventory_endpoint_returns_sources(served):
    code, data, _ = call(served, "GET", "/api/inventory")
    assert code == 200 and "sources" in data


def test_server_makes_no_outbound_connections():
    src = (ui.SCRIPTS / "ui.py").read_text(encoding="utf-8") + (ui.SCRIPTS / "ui" / "index.html").read_text(
        encoding="utf-8"
    )
    for needle in (
        "urllib.request",
        "requests",
        "http.client",
        "socket.create_connection",
        "https://",
        "//cdn",
        "<link",
        'src="http',
    ):
        assert needle not in src, needle


def test_symlinked_file_is_written_through_and_stays_a_link(served, tmp_path_factory):
    import os

    real = tmp_path_factory.mktemp("dotfiles") / "owner.md"
    real.write_text("old\n", encoding="utf-8")
    link = served["home"] / "owner.md"
    try:
        os.symlink(real, link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    assert call(served, "PUT", "/api/file", {"name": "owner.md", "text": "new\n"})[0] == 200
    assert link.is_symlink() and real.read_text(encoding="utf-8") == "new\n"


def test_non_utf8_file_is_refused_not_corrupted(served):
    (served["home"] / "rules.md").write_bytes("قاعدة".encode("cp1256"))
    code, data, _ = call(served, "GET", "/api/file?name=rules.md")
    assert code == 415 and "UTF-8" in data["error"]


def test_negative_content_length_is_rejected(served):
    conn = http.client.HTTPConnection("127.0.0.1", served["port"], timeout=5)
    conn.putrequest("PUT", "/api/file")
    for k, v in {
        "Host": f"127.0.0.1:{served['port']}",
        "X-Maestro-Token": served["token"],
        "Content-Type": "application/json",
        "Content-Length": "-1",
    }.items():
        conn.putheader(k, v)
    conn.endheaders()
    assert conn.getresponse().status == 400
    conn.close()


def test_concurrent_ratings_and_saves_lose_nothing(served):
    s = served
    rows = [
        {
            "ts": "2026-11-30T08:00:00+00:00",
            "model": "haiku",
            "role": "runner",
            "kind": "t",
            "tokens": 1,
            "duration_ms": 1,
            "outcome": "unrated",
            "task": f"t{i}",
            "agent_id": f"a{i}",
        }
        for i in range(20)
    ]
    (s["home"] / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    results = []

    def rate_one(i):
        results.append(call(s, "POST", "/api/rate", {"agent_id": f"a{i}", "outcome": "pass"})[0])

    threads = [threading.Thread(target=rate_one, args=(i,)) for i in range(20)]
    [th.start() for th in threads]
    [th.join() for th in threads]
    saved = [r["outcome"] for r in hooklib.ledger_rows(hooklib.read_ledger_lines(s["home"] / "ledger.jsonl"))]
    assert results == [200] * 20 and saved == ["pass"] * 20


def test_child_scripts_run_with_utf8_output(monkeypatch):
    seen = {}

    def fake_run(cmd, **kw):
        seen.update(kw["env"])

        class R:
            returncode, stdout, stderr = 0, "{}", ""

        return R()

    monkeypatch.setattr(ui.subprocess, "run", fake_run)
    ui.run_script("inventory.py", "--json")
    assert seen["PYTHONIOENCODING"] == "utf-8" and seen["PYTHONUTF8"] == "1"


def test_empty_ledger_is_not_an_error_and_big_ledgers_show_all_rows(served):
    s = served
    (s["home"] / "ledger.jsonl").write_text("", encoding="utf-8")
    code, data, _ = call(s, "GET", "/api/ledger")
    assert code == 200 and data["empty"] is True and data["rows"] == []
    rows = [
        {
            "ts": "2026-11-30T08:00:00+00:00",
            "model": "haiku",
            "role": "r",
            "kind": "t",
            "tokens": 1,
            "duration_ms": 1,
            "outcome": "unrated" if i < 100 else "pass",
            "task": f"t{i}",
            "agent_id": f"a{i}",
        }
        for i in range(120)
    ]
    (s["home"] / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    code, data, _ = call(s, "GET", "/api/ledger")
    assert code == 200 and len(data["rows"]) == 120 and data["unrated"] == 100


def test_rating_a_rated_or_missing_row_is_a_conflict(served):
    s = served
    row = {
        "ts": "2026-11-30T08:00:00+00:00",
        "model": "haiku",
        "role": "r",
        "kind": "t",
        "tokens": 1,
        "duration_ms": 1,
        "outcome": "pass",
        "task": "t",
        "agent_id": "done-1",
    }
    (s["home"] / "ledger.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    assert call(s, "POST", "/api/rate", {"agent_id": "done-1", "outcome": "fail"})[0] == 409
    assert call(s, "POST", "/api/rate", {"agent_id": "ghost", "outcome": "fail"})[0] == 409
    assert json.loads((s["home"] / "ledger.jsonl").read_text(encoding="utf-8"))["outcome"] == "pass"


def test_save_with_a_stale_etag_is_a_conflict_and_loses_nothing(served):
    s = served
    (s["home"] / "lessons.md").write_text("mine\n", encoding="utf-8")
    etag = call(s, "GET", "/api/file?name=lessons.md")[1]["etag"]
    (s["home"] / "lessons.md").write_text("mine\nadded by a session\n", encoding="utf-8")
    code, data, _ = call(s, "PUT", "/api/file", {"name": "lessons.md", "text": "mine\nmy edit\n", "etag": etag})
    assert code == 409 and "changed on disk" in data["error"]
    assert (s["home"] / "lessons.md").read_text(encoding="utf-8") == "mine\nadded by a session\n"
    fresh = call(s, "GET", "/api/file?name=lessons.md")[1]["etag"]
    assert call(s, "PUT", "/api/file", {"name": "lessons.md", "text": "ok\n", "etag": fresh})[0] == 200
    assert call(s, "PUT", "/api/file", {"name": "new.md", "text": "x", "etag": ""})[0] == 404
    assert (
        call(s, "PUT", "/api/file", {"name": "owner.md", "text": "x", "etag": ""})[0] == 200
    )  # a file that did not exist yet


def test_save_keeps_file_permissions_and_refuses_big_and_broken_files(served):
    import os
    import sys

    s = served
    f = s["home"] / "rules.md"
    f.write_text("a", encoding="utf-8")
    if sys.platform != "win32":
        f.chmod(0o644)
        assert call(s, "PUT", "/api/file", {"name": "rules.md", "text": "b"})[0] == 200
        assert (f.stat().st_mode & 0o777) == 0o644
    (s["home"] / "lessons.md").write_text("x" * (ui.MAX_BYTES + 10), encoding="utf-8")
    assert call(s, "GET", "/api/file?name=lessons.md")[0] == 413
    link = s["home"] / "owner.md"
    try:
        os.symlink(s["home"] / "no-such-dir" / "owner.md", link)
    except (OSError, NotImplementedError):
        return
    assert call(s, "PUT", "/api/file", {"name": "owner.md", "text": "x"})[0] == 409


def test_concurrent_saves_to_one_file_leave_no_temp_files(served):
    s = served
    threads = [
        threading.Thread(target=lambda i=i: call(s, "PUT", "/api/file", {"name": "ideas.md", "text": f"v{i}"}))
        for i in range(15)
    ]
    [th.start() for th in threads]
    [th.join() for th in threads]
    assert (s["home"] / "ideas.md").read_text(encoding="utf-8") in {f"v{i}" for i in range(15)}
    assert not list(s["home"].glob(".ideas.md.*.tmp"))


def test_page_checks_host_and_sets_hardening_headers(served):
    s = served
    assert call(s, "GET", f"/?t={s['token']}", headers={}, host="evil.example:80")[0] == 403
    _, _, r = call(s, "GET", f"/?t={s['token']}", headers={})
    assert r.getheader("Referrer-Policy") == "no-referrer" and r.getheader("X-Content-Type-Options") == "nosniff"
    script_src = next(d for d in r.getheader("Content-Security-Policy").split(";") if "script-src" in d)
    assert "unsafe-inline" not in script_src and "unsafe-eval" not in script_src


def test_status_shows_the_last_hook_row(served):
    s = served
    rows = [
        {"ts": "2026-11-29T10:00:00+00:00", "model": "m", "source": "manual"},
        {"ts": "2026-11-30T09:00:00+00:00", "model": "m", "source": "hook"},
        {"ts": "2026-11-30T10:00:00+00:00", "model": "m", "source": "manual"},
    ]
    (s["home"] / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert call(s, "GET", "/api/status")[1]["last_hook_row"] == "2026-11-30T09:00:00+00:00"


def test_server_does_not_reuse_the_port_address():
    assert ui.Server.allow_reuse_address is False
