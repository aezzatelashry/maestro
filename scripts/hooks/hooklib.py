"""Shared helpers for the Maestro hooks. Standard library only; never raises to the caller."""

import contextlib
import datetime as dt
import json
import math
import os
import random
import shutil
import sys
import time
from pathlib import Path

LOG_LIMIT = 200
RETRIES = 3
RETRY_DELAY = 0.5
MANIFEST = (".claude-plugin", "plugin.json")
LOCK_TIMEOUT = 5  # seconds to wait for a lock file
LOCK_STALE = 30  # a lock older than this was left by a dead process


def ltr(value):
    """A number inside Arabic text. Plain on purpose: invisible direction marks show as boxes in some terminals."""
    return str(value)


def hooks_dir():
    return Path(__file__).resolve().parent


def scripts_dir():
    return hooks_dir().parent


def python_cmd(platform=None, which=shutil.which):
    """The Python launcher to put in commands the model runs: python3, or the py launcher on Windows."""
    if (platform or sys.platform) == "win32":
        return "py -3" if which("py") else "python"
    return "python3"


def ledger_cmd():
    """The command that runs this install's ledger.py, with its real absolute path."""
    return f'{python_cmd()} "{scripts_dir() / "ledger.py"}"'


def manifest_path(scripts=None):
    return Path(scripts or scripts_dir()).parent.joinpath(*MANIFEST)


def is_plugin_layout(scripts=None):
    """True when scripts/ sits next to .claude-plugin/plugin.json (installed as the plugin)."""
    return manifest_path(scripts).is_file()


def data_dir(project=None, scripts=None):
    """Where learning files live: MAESTRO_HOME, else ~/.claude/maestro (plugin), else <project>/.claude/conductor."""
    env = os.environ.get("MAESTRO_HOME")
    if env:
        return Path(env).expanduser()
    if is_plugin_layout(scripts):
        return Path.home() / ".claude" / "maestro"
    return Path(project or os.getcwd()) / ".claude" / "conductor"


def version(hooks=None):
    """VERSION file next to the hooks, else the plugin manifest's version, else '?'."""
    hd = Path(hooks or hooks_dir())
    vf = hd / "VERSION"
    if vf.is_file():
        try:
            return vf.read_text(encoding="utf-8").strip() or "?"
        except OSError:
            return "?"
    try:
        v = json.loads(manifest_path(hd.parent).read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return "?"
    return v.strip() if isinstance(v, str) and v.strip() else "?"


def read_payload():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def project_dir(payload):
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or os.getcwd())


def project_name(payload):
    return project_dir(payload).name or "?"


def read_config(cdir):
    try:
        cfg = json.loads((cdir / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def log_error(cdir, msg):
    """Append one line to hooks.log (one write, under the lock, so concurrent warnings are all kept)."""
    if cdir is None:
        return
    try:
        cdir.mkdir(parents=True, exist_ok=True)
        log = cdir / "hooks.log"
        stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        text = " ".join(str(msg).split())[:500]
        line = f"{stamp} {text}\n".encode()
        try:
            with file_lock(lock_path(log), timeout=2):
                append_line(log, line)
                lines = log.read_bytes().split(b"\n")
                if len(lines) > LOG_LIMIT + 1:  # the last item is the empty string after the final newline
                    log.write_bytes(b"\n".join(lines[-(LOG_LIMIT + 1) :]))
        except LockTimeout:
            # No lock: this append can land while the lock holder rewrites the file to trim it, and then the
            # line is lost. Rare, and a warning line is not worth more machinery.
            append_line(log, line)
    except Exception:  # noqa: BLE001, S110
        pass


# the write lock: one copy, used by ledger.py and the hooks
def test_env(name):
    """A switch for the tests only: ignored unless pytest is running (it sets PYTEST_CURRENT_TEST, children inherit it)."""
    return os.environ.get(name) if "PYTEST_CURRENT_TEST" in os.environ else None


def lock_timeout():
    """Seconds to wait for a lock. MAESTRO_TEST_LOCK_TIMEOUT (tests only) must be a finite number above 0."""
    raw = test_env("MAESTRO_TEST_LOCK_TIMEOUT")
    if raw is not None:
        try:
            value = float(raw)
        except ValueError:
            return LOCK_TIMEOUT
        if math.isfinite(value) and value > 0:
            return value
    return LOCK_TIMEOUT


def lock_path(path):
    return path.with_name(path.name + ".lock")


class LockTimeout(TimeoutError):
    """The lock could not be had in time. Callers catch this, not TimeoutError: a write on a network share can
    raise a plain TimeoutError (ETIMEDOUT) too, and that is not a reason to write a second time."""


def wait_or_timeout(lock, deadline, timeout):
    if time.monotonic() >= deadline:
        raise LockTimeout(f"could not lock {lock} within {timeout}s")
    time.sleep(0.01 + random.random() * 0.03)


@contextlib.contextmanager
def file_lock(lock, timeout=None):
    """Exclusive lock between processes, LockTimeout (a TimeoutError) when it cannot be had within `timeout` seconds.

    Windows: the operating system's byte lock (msvcrt.locking) on the first byte of the lock file. The file is
    never deleted, and Windows releases the lock when the process dies, so there is no stale-lock logic.
    Elsewhere: a lock file created with O_EXCL and removed on release; one older than LOCK_STALE was left by a
    dead process and is removed. A caller that times out must not write the locked file without the lock: the
    ledger callers spill the row to a file of their own (see locked_append); the state.json callers still write.
    MAESTRO_TEST_NO_LOCK=1 (tests only) turns the lock off, to show that the lock is what keeps rows.
    """
    if test_env("MAESTRO_TEST_NO_LOCK") == "1":
        yield
        return
    lock = Path(lock)
    lock.parent.mkdir(parents=True, exist_ok=True)
    timeout = lock_timeout() if timeout is None else timeout
    deadline = time.monotonic() + timeout
    if os.name == "nt":
        import msvcrt

        fd = None
        while fd is None:
            try:
                fd = os.open(lock, os.O_CREAT | os.O_RDWR | getattr(os, "O_BINARY", 0))
            except OSError:
                wait_or_timeout(lock, deadline, timeout)  # a scanner may hold the new file for a moment
        try:
            while True:
                try:
                    os.lseek(fd, 0, os.SEEK_SET)  # msvcrt.locking works from the current position
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)  # raises OSError at once when held
                    break
                except OSError:
                    wait_or_timeout(lock, deadline, timeout)
            try:
                yield
            finally:
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass  # closing the file drops the lock anyway
        finally:
            os.close(fd)
        return
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError, FileNotFoundError):
            pass  # held by someone else: look at its age, then try again
        try:
            if time.time() - lock.stat().st_mtime > LOCK_STALE:
                lock.unlink()
                continue
        except (FileNotFoundError, PermissionError):
            pass
        wait_or_timeout(lock, deadline, timeout)
    try:
        yield
    finally:
        try:
            lock.unlink()
        except OSError:
            pass


def write_all(f, data):
    """Write every byte: a raw file write may take fewer than asked."""
    view = memoryview(data)
    while view:
        n = f.write(view)
        if n is None:
            raise OSError("write returned nothing")
        if n <= 0:
            raise OSError("could not write the whole line")
        view = view[n:]


def append_line(path, line):
    """Append one line, caller holding file_lock(lock_path(path)). If the file does not end in a newline
    (a cut-off last line), start with one, so the new row does not stick to it and spoil both."""
    path = Path(path)
    try:
        size = path.stat().st_size
        if size:
            with path.open("rb") as f:
                f.seek(size - 1)
                if f.read(1) != b"\n":
                    line = b"\n" + line
    except FileNotFoundError:
        pass
    if test_env("MAESTRO_TEST_SPLIT_APPEND") == "1":
        # TESTS ONLY: append the way Windows can (find the end, pause, write), to prove the lock holds
        path.touch()
        with path.open("r+b", buffering=0) as f:
            f.seek(0, os.SEEK_END)
            end = f.tell()
            time.sleep(0.005)
            f.seek(end)
            write_all(f, line)
        return
    with path.open("ab", buffering=0) as f:
        write_all(f, line)


SPILL = ".spill."
SPILLING = ".spilling."
SPILL_ORPHAN_AGE = 60  # seconds: an unfinished spill file older than this lost its writer and is adopted


def spill_tag(path, name):
    """(finished, tag) for a spill file name of this ledger, or None if it is not one."""
    base = Path(path).name
    if name.startswith(base + SPILL):
        return True, name[len(base + SPILL) :]
    if name.startswith(base + SPILLING):
        return False, name[len(base + SPILLING) :]
    return None


def spill_files(path):
    """Every spill file next to the ledger, finished or not, in time order (the tag starts with the time).
    Two rows spilled within one tick of a coarse clock (Windows: about 15 ms) come out in no particular order."""
    path = Path(path)
    try:
        found = [(spill_tag(path, p.name), p) for p in path.parent.iterdir()]
    except OSError:
        return []
    return [(k[0], p) for (_, k), p in sorted(((k[1], k), p) for k, p in found if k is not None)]


def spill_count(path):
    return len(spill_files(path))


def spill_paths(path):
    """The spill files a drain takes: finished ones, and unfinished ones (.spilling.) older than SPILL_ORPHAN_AGE.
    A younger unfinished one may still be renamed by its writer."""
    out = []
    for finished, p in spill_files(path):
        try:
            if finished or time.time() - p.stat().st_mtime > SPILL_ORPHAN_AGE:
                out.append(p)
        except OSError:
            pass
    return out


def write_spill(path, line):
    """Save a row beside the ledger without touching it: its own file, written under a temporary name and then
    renamed, so a drain never sees half a row. Returns the file that holds the row: the spill file, or the
    temporary one when the rename keeps failing (the row is safe on disk; a drain adopts it once it is older
    than SPILL_ORPHAN_AGE). The temporary file is deleted only when the write itself did not complete."""
    path = Path(path)
    tag = f"{time.time_ns()}.{os.getpid()}.{os.urandom(4).hex()}"
    tmp = path.with_name(f"{path.name}{SPILLING}{tag}")
    final = path.with_name(f"{path.name}{SPILL}{tag}")
    try:
        with tmp.open("wb", buffering=0) as f:
            write_all(f, line)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    try:
        replace_retry(tmp, final)
    except OSError:
        return tmp
    return final


def agent_row_in(data, agent_id):
    """True when a dispatch row (not a rating row) of `data` (ledger bytes) has this agent_id.

    The id is looked for in the raw bytes first, as json.dumps writes it (with and without \\u escapes); only
    the lines that contain it are parsed, and only when there are any."""
    needles = {json.dumps(agent_id, ensure_ascii=a).encode("utf-8") for a in (False, True)}
    if not any(n in data for n in needles):
        return False
    for raw in data.split(b"\n"):
        if not any(n in raw for n in needles):
            continue
        try:
            r = json.loads(raw)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("type") != RATING and r.get("agent_id") == agent_id:
            return True
    return False


def discard_spill(sp):
    """Delete a spill file; if that fails, empty it, so a drain skips it."""
    try:
        sp.unlink()
    except OSError:
        try:
            with sp.open("wb"):
                pass
        except OSError:
            pass


def drain_spills(path):
    """Move spilled rows into the ledger. Call ONLY while holding the ledger lock.

    Each spill file, in sorted name order (the name starts with the time): read it, append its bytes with
    append_line, then delete it. A row whose agent_id is already in the ledger, or was appended earlier in
    this drain, is dropped (and its file deleted); rows without an agent_id, and content that is not JSON,
    are always appended. If the delete fails (Windows: the file is open elsewhere) the file is emptied
    instead, and an empty file is skipped, so the row is not appended again on the next drain. Append comes
    before delete, so a crash in between can only repeat a row, never lose one. The remaining hole: the delete
    AND the emptying both fail, and the row is then dropped by the id check only if it has an agent_id;
    otherwise it is appended a second time. A spill file that is empty or unreadable is skipped.
    """
    ledger = None  # the ledger bytes, read once, and only if a spilled row has an agent_id
    seen = set()
    for sp in spill_paths(path):
        try:
            data = sp.read_bytes()
        except OSError:
            continue
        if data.strip():
            try:
                r = json.loads(data)
            except ValueError:
                r = None
            aid = r.get("agent_id") if isinstance(r, dict) and r.get("type") != RATING else None
            if isinstance(aid, str) and aid:
                if ledger is None:
                    try:
                        ledger = Path(path).read_bytes()
                    except OSError:
                        ledger = b""
                if aid in seen or agent_row_in(ledger, aid):
                    discard_spill(sp)
                    continue
                seen.add(aid)
            if not data.endswith(b"\n"):
                data += b"\n"
            append_line(path, data)
        discard_spill(sp)


def locked_append(path, line, agent_id=None, warn=None):
    """Append one row to a ledger: lock, drain spills, check for a duplicate, append. Returns what happened:
    "written", "duplicate" (agent_id already has a row; nothing written) or "spilled".

    The duplicate check runs under the lock and after the drain, so a row sitting in a spill file counts.
    When the lock cannot be had (LockTimeout) the ledger is not touched: the row goes to a spill file of its
    own and warn(message), if given, is called. The next locked write drains it. Until then a spilled row is
    invisible: readers (read_ledger_lines and everything built on it) do not look at spill files.
    Any other error, a TimeoutError from the write itself included, propagates.
    """
    path = Path(path)
    try:
        with file_lock(lock_path(path)):
            drain_spills(path)
            if agent_id:
                try:
                    current = path.read_bytes()
                except OSError:
                    current = b""
                if agent_row_in(current, agent_id):
                    return "duplicate"
            append_line(path, line)
            return "written"
    except LockTimeout as e:
        sp = write_spill(path, line)
        if warn:
            warn(f"{e}; row saved to {sp.name}, it joins the ledger on the next locked write")
        return "spilled"


def emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=True) + "\n")
    sys.stdout.flush()


RATING = "rating"
UNRATED = "unrated"
OUTCOMES = ("pass", "rework", "escalated", "fail")


def split_lines(data):
    """Ledger lines, split on \\n only (a trailing newline adds no line), so line numbers are the same everywhere."""
    if isinstance(data, bytes):
        data = data.decode("utf-8", errors="replace")
    lines = data.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def read_ledger_lines(path):
    try:
        return split_lines(Path(path).read_bytes())
    except OSError:
        return None


def ledger_lines(cdir):
    return read_ledger_lines(cdir / "ledger.jsonl")


def merge_ledger(lines):
    """The one merged view of a ledger, used by every reader.

    Returns (entries, bad, applied). entries: [(line_number, row)] of dispatch rows only, rating rows left
    out, each row a copy whose outcome is the merged outcome. bad: non-blank lines that are not JSON.
    applied: {target_line: rating_line} for every dispatch row a rating row changed.

    A rating row {"type": "rating", "line": N, "outcome": O, "agent_id"?} applies to the dispatch row at line N
    when that row's own stored outcome is "unrated" and no earlier rating applied to it (first rating wins);
    it is ignored if both carry an agent_id and they differ, or if the rating carries a target_ts that is not
    the row's ts (`rate` always writes it, so a rating cannot land on a row that slid into its line). Unknown or malformed rating rows are ignored.
    Rows rated in place (an old ledger) already carry their outcome and read as they always did.
    """
    entries, by_line, applied, bad = [], {}, {}, 0
    for n, raw in enumerate(lines or [], 1):
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="replace")
        if not raw.strip():
            continue
        try:
            r = json.loads(raw)
        except ValueError:
            bad += 1
            continue
        if not isinstance(r, dict):
            continue
        if r.get("type") != RATING:
            row = dict(r)
            entries.append((n, row))
            by_line[n] = row
            continue
        t = r.get("line")
        target = by_line.get(t) if isinstance(t, int) and not isinstance(t, bool) else None
        if target is None or r.get("outcome") not in OUTCOMES or target.get("outcome") != UNRATED:
            continue
        if target.get("agent_id") and r.get("agent_id") and target["agent_id"] != r["agent_id"]:
            continue
        if "target_ts" in r and r["target_ts"] != target.get("ts", ""):
            continue
        target["outcome"] = r["outcome"]
        applied[t] = n
    return entries, bad, applied


def ledger_rows(lines):
    """Dispatch rows with their merged outcome (rating rows are not dispatches)."""
    return [r for _, r in merge_ledger(lines)[0]]


def count_unrated(lines):
    return sum(1 for r in ledger_rows(lines) if r.get("outcome") == UNRATED)


def read_state(cdir):
    try:
        data = json.loads((cdir / "state.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def project_key(project):
    """The key a project's goals are stored under: its absolute, resolved folder path."""
    return str(Path(project).expanduser().resolve())


def replace_retry(tmp, target, tries=5, delay=0.05):
    """os.replace, tried again when it raises PermissionError (Windows: another process has the target open)."""
    for attempt in range(tries):
        try:
            os.replace(tmp, target)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(delay)


def write_state(cdir, state):
    cdir.mkdir(parents=True, exist_ok=True)
    tmp = cdir / f"state.json.{os.getpid()}.{os.urandom(4).hex()}.tmp"
    try:
        tmp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        replace_retry(tmp, cdir / "state.json")
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def short_model(model_id):
    m = str(model_id or "").lower()
    for needle, name in (
        ("haiku", "haiku"),
        ("sonnet", "sonnet"),
        ("opus", "opus"),
        ("fable", "fable"),
        ("mythos", "fable"),
    ):
        if needle in m:
            return name
    return str(model_id or "?")


def _ts(value):
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return ""


FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_creation_input_tokens",
    "cache_read_input_tokens",
)


def _num(usage, key):
    v = usage.get(key)
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def parse_lines(lines):
    """Usage summary from transcript lines (str), or None when there is no assistant line."""
    last_usage = {}  # message id -> usage of its LAST line, in first-seen order
    last_id = None
    model = None
    task = None
    first_ts = last_ts = None
    for n, line in enumerate(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        t = _ts(d.get("timestamp")) if d.get("timestamp") else None
        if t is not None:
            first_ts = first_ts or t
            last_ts = t
        msg = d.get("message") if isinstance(d.get("message"), dict) else {}
        if d.get("type") == "user" and task is None and not d.get("isMeta"):
            text = " ".join(_text(msg.get("content")).split())
            if text:
                task = text[:80]
        if d.get("type") == "assistant" and isinstance(msg.get("usage"), dict):
            mid = msg.get("id") or f"_line{n}"
            last_usage[mid] = msg["usage"]
            last_id = mid
            if msg.get("model") and msg.get("model") != "<synthetic>":
                model = msg["model"]
    if last_id is None:
        return None
    sums = {k: sum(_num(u, k) for u in last_usage.values()) for k in FIELDS}
    final = sum(_num(last_usage[last_id], k) for k in FIELDS)
    duration = 0
    if first_ts and last_ts:
        try:
            duration = max(0, int((last_ts - first_ts).total_seconds() * 1000))
        except TypeError:  # naive vs aware timestamps
            duration = 0
    return {
        "model": short_model(model),
        "input_tokens": sums["input_tokens"],
        "output_tokens": sums["output_tokens"],
        "cache_write_tokens": sums["cache_creation_input_tokens"],
        "cache_read_tokens": sums["cache_read_input_tokens"],
        "final_context_tokens": final,
        "messages": len(last_usage),
        "duration_ms": duration,
        "task": task or "",
    }


def parse_transcript(path):
    """parse_lines of a file, retrying while it is missing or has no assistant line."""
    for attempt in range(RETRIES + 1):
        if attempt:
            time.sleep(RETRY_DELAY)
        try:
            lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        except (OSError, TypeError, ValueError):
            continue
        result = parse_lines(lines)
        if result is not None:
            return result
    return None


def run_hook(main):
    """Run main(payload, cdir); log and swallow every error."""
    cdir = None
    try:
        payload = read_payload()
        cdir = data_dir(project_dir(payload))
        main(payload, cdir)
    except Exception as e:  # noqa: BLE001
        log_error(cdir, f"{Path(sys.argv[0]).name}: {type(e).__name__}: {e}")
    return 0
