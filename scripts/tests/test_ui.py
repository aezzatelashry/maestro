import http.client
import json
import threading
from urllib.parse import urlsplit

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
    assert {h["event"] for h in data["hooks"]} == {"SessionStart", "SubagentStop", "Stop"}
    assert {a["name"] for a in data["agents"]} >= {"builder", "runner", "reviewer", "deep-reviewer", "expert"}
    assert set(data["python"]["launchers"]) == {"python3", "python", "py"}
    assert data["data_dir"] == str(served["home"])


def test_save_file_makes_a_backup_and_only_known_files_are_writable(served):
    s = served
    assert call(s, "PUT", "/api/file", {"name": "rules.md", "text": "one\r\n"})[0] == 200
    assert (s["home"] / "rules.md").read_text(encoding="utf-8") == "one\n"
    code, data, _ = call(s, "PUT", "/api/file", {"name": "rules.md", "text": "two\n"})
    assert code == 200 and data["backup"]
    backups = list((s["home"] / "backups").glob("rules.md.*.bak"))
    assert len(backups) == 1 and backups[0].read_text(encoding="utf-8") == "one\n"
    for bad in ("ledger.jsonl", "../evil.md", "..\\evil.md", "/etc/passwd", "backups/rules.md", ""):
        assert call(s, "PUT", "/api/file", {"name": bad, "text": "x"})[0] == 404, bad
    assert not (s["home"].parent / "evil.md").exists()
    assert call(s, "PUT", "/api/file", {"name": "rules.md", "text": 5})[0] == 400
    assert call(s, "PUT", "/api/file", {"name": "rules.md", "text": "x" * (ui.MAX_BYTES + 1)})[0] == 413
    code, got, _ = call(s, "GET", "/api/file?name=rules.md")
    assert code == 200 and got["text"] == "two\n" and got["exists"] is True
    assert call(s, "GET", "/api/file?name=ledger.jsonl")[0] == 404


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
    assert json.loads((s["home"] / "ledger.jsonl").read_text(encoding="utf-8"))["outcome"] == "pass"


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
    saved = [
        json.loads(line)["outcome"] for line in (s["home"] / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
    ]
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
