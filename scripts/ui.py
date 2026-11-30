"""Maestro control page: a local web page to see and manage Maestro.

  ui.py [--port N] [--no-open]      (Windows: py -3 scripts\\ui.py)

Starts a server on 127.0.0.1 only and prints a link with a random token; open that link. It shows
the install status, the ledger, the council ideas and seats, your rules files, the bundled agents and
an inventory of installed plugins. It can edit rules.md, owner.md, lessons.md and ideas.md (a backup
is kept before every save) and rate unrated ledger rows. Nothing else is written, and nothing leaves
this computer: the server never opens an outbound connection. Standard library only.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "hooks"))

import hooklib
import ledger

EDITABLE = ("rules.md", "owner.md", "lessons.md", "ideas.md")
OUTCOMES = ("pass", "rework", "escalated", "fail")
MAX_BYTES = 200_000
MAX_ROWS = 500  # rows sent to the page; ledger.py report --json itself returns only the last 50
KEEP_BACKUPS = 20
WRITE_LOCK = threading.Lock()  # one write at a time: saves and ratings rewrite whole files
PLAN_NAME = re.compile(r"^[\w.-]{1,100}\.md$")
AGENT_ID = re.compile(r"^[\w.-]{1,80}$")


class HttpError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


def data_dir():
    return ledger.data_dir()


def run_script(name, *args):
    cmd = [sys.executable, str(SCRIPTS / name), *args]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}  # Windows stdout is ANSI by default
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=30, check=False, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)
    return p.returncode, p.stdout, p.stderr


def read_text(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def frontmatter(text):
    """Flat `key: value` pairs from the YAML block at the top of an agent file."""
    out = {}
    if text and text.startswith("---"):
        for line in text.split("---", 2)[1].splitlines():
            key, sep, value = line.partition(":")
            if sep and key.strip() and not key.startswith(" "):
                out[key.strip()] = value.strip()
    return out


def bundled_agents():
    agents = []
    for path in sorted((ROOT / "agents").glob("*.md")):
        meta = frontmatter(read_text(path))
        agents.append(
            {
                "name": meta.get("name", path.stem),
                "model": meta.get("model", ""),
                "effort": meta.get("effort", ""),
                "tools": meta.get("tools", ""),
                "description": meta.get("description", ""),
            }
        )
    return agents


def hook_commands():
    try:
        data = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = []
    for event, entries in (data.get("hooks") or {}).items():
        for entry in entries:
            for hook in entry.get("hooks", []):
                rows.append({"event": event, "command": hook.get("command", "")})
    return rows


def status():
    d = data_dir()
    files = {}
    for name in (*EDITABLE, "ledger.jsonl"):
        p = d / name
        files[name] = p.stat().st_size if p.is_file() else None
    hooks = hook_commands()
    last_hook = None
    for row in reversed(ledger_rows(d / "ledger.jsonl")):
        if row.get("source") == "hook":
            last_hook = row.get("ts")
            break
    return {
        "version": hooklib.version(),
        "plugin_layout": hooklib.is_plugin_layout(),
        "data_dir": str(d),
        "data_dir_exists": d.is_dir(),
        "files": files,
        "hooks": hooks,
        "python": {
            "running": f"{sys.version.split()[0]} ({sys.executable})",
            "platform": sys.platform,
            "launchers": {n: bool(shutil.which(n)) for n in ("python3", "python", "py")},
        },
        "agents": bundled_agents(),
        "last_hook_row": last_hook,
    }


def ledger_rows(path):
    rows = []
    try:
        lines = path.read_bytes().splitlines()
    except OSError:
        return rows
    for raw in lines:
        try:
            row = json.loads(raw.decode("utf-8"))
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows[-MAX_ROWS:]


def ledger_report():
    path = ledger.ledger_path(None)
    if not path.is_file():
        return {"missing": True, "ledger": str(path), "dispatches": 0, "rows": []}
    code, out, err = run_script("ledger.py", "report", "--json")
    if code != 0:
        raise HttpError(500, (err or out).strip()[:300] or "ledger report failed")
    try:
        report = json.loads(out)
    except ValueError:
        # ledger.py prints a plain sentence, with exit 0, when there are no dispatches yet
        return {
            "missing": False,
            "empty": True,
            "ledger": str(path),
            "dispatches": 0,
            "rows": [],
            "unrated": 0,
            "note": out.strip(),
        }
    report["rows"] = ledger_rows(path)
    report.setdefault("unrated", 0)
    return report


def rate(agent_id, outcome):
    if not isinstance(agent_id, str) or not AGENT_ID.match(agent_id):
        raise HttpError(400, "bad agent id")
    if outcome not in OUTCOMES:
        raise HttpError(400, "bad outcome")
    with WRITE_LOCK:
        code, out, err = run_script("ledger.py", "rate", "--agent-id", agent_id, "--outcome", outcome)
    if code != 0:
        raise HttpError(500, (err or out).strip()[:300])
    message = out.strip().splitlines()[-1] if out.strip() else ""
    if not message.endswith("1 row(s) changed"):  # also "nothing matched" and "0 row(s) changed"
        raise HttpError(409, "nothing to rate: the row is already rated or no longer in the ledger")
    return {"message": message}


def roster():
    text = read_text(ROOT / "skills" / "maestro" / "references" / "council-roster.md")
    groups, current = [], None
    for line in (text or "").splitlines():
        if line.startswith("## "):
            current = {"group": line[3:].strip(), "seats": []}
            groups.append(current)
        elif line.startswith("|") and current is not None:
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) == 3 and cells[0] != "المقعد" and not set(cells[0]) <= {"-"}:
                current["seats"].append({"name": cells[0], "looks_at": cells[1], "question": cells[2]})
    return [g for g in groups if g["seats"]]


def plans():
    folder = data_dir() / "councils"
    out = []
    for p in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        if PLAN_NAME.match(p.name):
            out.append({"name": p.name, "text": (read_text(p) or "")[:MAX_BYTES]})
    return out


def etag_of(text):
    """A fingerprint of the file as the page loaded it; "" for a file that does not exist yet."""
    return "" if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_payload(name):
    if name not in EDITABLE:
        raise HttpError(404, "unknown file")
    p = data_dir() / name
    try:
        raw = p.read_bytes()
        if len(raw) > MAX_BYTES:
            raise HttpError(413, f"{name} is larger than the page can save ({MAX_BYTES} bytes); edit it in an editor")
        text = raw.decode("utf-8")
    except FileNotFoundError:
        text = None
    except UnicodeDecodeError as exc:
        raise HttpError(415, f"{name} is not UTF-8; open it in an editor and save it as UTF-8 first") from exc
    except OSError as exc:
        raise HttpError(500, str(exc)) from exc
    return {"name": name, "path": str(p), "exists": text is not None, "text": text or "", "etag": etag_of(text)}


def save_file(name, text, etag=None):
    with WRITE_LOCK:
        return _save_file(name, text, etag)


def _save_file(name, text, etag):
    if name not in EDITABLE:
        raise HttpError(404, "unknown file")
    if not isinstance(text, str):
        raise HttpError(400, "text must be a string")
    data = text.replace("\r\n", "\n").encode("utf-8")
    if len(data) > MAX_BYTES:
        raise HttpError(413, "file too large")
    d = data_dir()
    d.mkdir(parents=True, exist_ok=True)
    target = d / name
    if target.is_symlink():
        target = target.resolve()  # keep the link: write through it
        if not target.parent.is_dir():
            raise HttpError(409, f"{name} is a broken link")
    if etag is not None:
        current = file_payload(name)["etag"]
        if current != etag:
            raise HttpError(409, f"{name} changed on disk after you opened it; reload it and apply your edit again")
    mode = stat.S_IMODE(target.stat().st_mode) if target.is_file() else None
    backup = None
    if target.is_file():
        folder = d / "backups"
        folder.mkdir(exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        backup = folder / f"{name}.{stamp}.bak"
        shutil.copy2(target, backup)
        old = sorted(folder.glob(f"{name}.*.bak"))
        for extra in old[:-KEEP_BACKUPS]:
            extra.unlink(missing_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f".{name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        if mode is not None:
            os.chmod(tmp, mode)  # mkstemp creates 0600; keep the file's own permissions
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return {
        "saved": name,
        "bytes": len(data),
        "backup": str(backup) if backup else None,
        "etag": etag_of(data.decode("utf-8")),
    }


def inventory():
    code, out, err = run_script("inventory.py", "--json")
    if code != 0:
        raise HttpError(500, (err or out).strip()[:300] or "inventory failed")
    try:
        return json.loads(out)
    except ValueError as exc:
        raise HttpError(500, f"inventory is not JSON: {exc}") from exc


def make_handler(token, nonce, port):
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    allowed_origins = {f"http://{h}" for h in allowed_hosts}
    page = (SCRIPTS / "ui" / "index.html").read_text(encoding="utf-8")
    page = page.replace("__TOKEN__", token).replace("__NONCE__", nonce)

    class Handler(BaseHTTPRequestHandler):
        server_version = "MaestroUI"

        def log_message(self, *args):
            pass

        def send(self, status_code, body, ctype):
            self.send_response(status_code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; "
                "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def send_json(self, status_code, obj):
            self.send(
                status_code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
            )

        def guard(self, write):
            if self.headers.get("Host") not in allowed_hosts:
                raise HttpError(403, "bad host")
            origin = self.headers.get("Origin")
            if origin is not None and origin not in allowed_origins:
                raise HttpError(403, "bad origin")
            if not secrets.compare_digest(self.headers.get("X-Maestro-Token", ""), token):
                raise HttpError(403, "bad token")
            if write and not (self.headers.get("Content-Type") or "").startswith("application/json"):
                raise HttpError(415, "json only")

        def body(self):
            try:
                size = int(self.headers.get("Content-Length", "0"))
            except ValueError as exc:
                raise HttpError(400, "bad length") from exc
            if size < 0:
                raise HttpError(400, "bad length")
            if size > MAX_BYTES * 2:
                raise HttpError(413, "too large")
            try:
                data = json.loads(self.rfile.read(size) or b"{}")
            except ValueError as exc:
                raise HttpError(400, "bad json") from exc
            if not isinstance(data, dict):
                raise HttpError(400, "json object expected")
            return data

        def do_GET(self):
            try:
                url = urlsplit(self.path)
                if url.path == "/":
                    if self.headers.get("Host") not in allowed_hosts:
                        raise HttpError(403, "bad host")
                    given = (parse_qs(url.query).get("t") or [""])[0]
                    if not secrets.compare_digest(given, token):
                        raise HttpError(403, "open the link that ui.py printed")
                    return self.send(200, page.encode("utf-8"), "text/html; charset=utf-8")
                self.guard(write=False)
                query = parse_qs(url.query)
                routes = {
                    "/api/status": status,
                    "/api/ledger": ledger_report,
                    "/api/roster": lambda: {"groups": roster()},
                    "/api/plans": lambda: {"plans": plans()},
                    "/api/inventory": inventory,
                }
                if url.path == "/api/file":
                    return self.send_json(200, file_payload((query.get("name") or [""])[0]))
                if url.path in routes:
                    return self.send_json(200, routes[url.path]())
                raise HttpError(404, "not found")
            except HttpError as exc:
                self.send_json(exc.status, {"error": exc.message})
            except Exception as exc:  # noqa: BLE001 - never crash the server on one bad request
                self.send_json(500, {"error": f"{type(exc).__name__}: {exc}"})

        def do_PUT(self):
            self.write_route()

        def do_POST(self):
            self.write_route()

        def write_route(self):
            try:
                self.guard(write=True)
                path = urlsplit(self.path).path
                data = self.body()
                if self.command == "PUT" and path == "/api/file":
                    return self.send_json(200, save_file(data.get("name"), data.get("text"), data.get("etag")))
                if self.command == "POST" and path == "/api/rate":
                    return self.send_json(200, rate(data.get("agent_id"), data.get("outcome")))
                raise HttpError(404, "not found")
            except HttpError as exc:
                self.send_json(exc.status, {"error": exc.message})
            except Exception as exc:  # noqa: BLE001
                self.send_json(500, {"error": f"{type(exc).__name__}: {exc}"})

    return Handler


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows SO_REUSEADDR would let another local process share the port
    daemon_threads = True


def make_server(port=0):
    token, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(12)
    server = Server(("127.0.0.1", port), lambda *a, **k: None)
    real_port = server.server_address[1]
    server.RequestHandlerClass = make_handler(token, nonce, real_port)
    return server, f"http://127.0.0.1:{real_port}/?t={token}"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Maestro control page (local, 127.0.0.1 only)")
    parser.add_argument("--port", type=int, default=0, help="0 picks a free port")
    parser.add_argument("--no-open", action="store_true", help="print the link, do not open a browser")
    args = parser.parse_args(argv)
    server, url = make_server(args.port)
    print(f"Maestro control page: {url}\nData folder: {data_dir()}\nCtrl+C to stop.", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
