"""Dispatch ledger for the Maestro plugin.

  ledger.py add --model sonnet --role builder --tokens 48211 \
      --duration-ms 93000 --outcome pass --task "users import endpoint" [--kind implement]
  ledger.py report [--last N] [--json] [--file F | --all DIR] [--prices FILE]

The ledger is `ledger.jsonl` in the data directory: env MAESTRO_HOME if set; else
~/.claude/maestro when this script sits in a plugin layout (<scripts dir>/../.claude-plugin/plugin.json
exists); else <project>/.claude/conductor, where <project> is the git root of the current
directory (or the current directory). Override the file with --file or CONDUCTOR_LEDGER.
It records subagent dispatches only; the Maestro's own token use is not visible to this
script. --prices FILE (JSON) adds a cost estimate to the report: a model's value is either
a number (blended dollars per million over `tokens`) or an object with any of input, output,
cache_write, cache_read (dollars per million, applied to the matching category fields of a
row; rows without them are "unpriced").

Row fields. Always: ts, model, role, kind, tokens, duration_ms, outcome, task.
Optional: project (folder name, set by the hooks), agent_id, source ("hook" | "manual"), input_tokens, output_tokens,
cache_write_tokens, cache_read_tokens, final_context_tokens, messages.
outcome is pass | rework | escalated | fail, or "unrated" (logged by a hook, not
judged yet; `report` leaves it out of pass rates and flags).

The ledger is append-only: `rate` never rewrites it (a rewrite could drop a row a hook appends at
the same moment). It appends a rating row instead,
  {"type": "rating", "ts": ..., "line": <1-based line of the dispatch row>, "outcome": ..., "agent_id": ...}
and every reader merges it into the dispatch row (hooklib.merge_ledger): the first rating of an
unrated row wins, a rating whose agent_id differs from the row's is ignored, and a rating row is
never counted as a dispatch. Rows rated in place by older versions read as they always did.
Hook rows may also carry session_id.

`report` also prints (and --json carries as `fable_coverage` and `priorities`): how many sessions with 2+
dispatch rows had a Fable agent row (rows without a session_id are counted apart), and up to 5 (model, kind)
groups with the highest rework-or-worse rate among those with MIN_SAMPLE rated dispatches.

`tokens` in a manual row (copied from a completion notice) is only the size of the
subagent's FINAL request, not the work of the whole run. In a hook row `tokens` =
input + output + cache_write (new work; cache reads excluded) and cache_read is kept
separately in cache_read_tokens.

  ledger.py rate (--agent-id ID | --last N) --outcome pass|rework|escalated|fail
  ledger.py unrated
  ledger.py export-store [--all]   JSON batches for the shared dashboard store
  ledger.py goal set|phase|queue|done|switch|show   the current goal and its queue, kept in state.json
  ledger.py estimate --model M --role R [--kind K] [--json]   average tokens and time from this ledger
"""

import argparse
import contextlib
import datetime as dt
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "hooks"))  # same folder layout in both installs

import hooklib  # the merge of ratings into dispatch rows lives there: one copy for hooks and CLI

OUTCOMES = hooklib.OUTCOMES
UNRATED = hooklib.UNRATED
ADD_OUTCOMES = (*OUTCOMES, UNRATED)
SOURCES = ("hook", "manual")
NUM_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_write_tokens",
    "cache_read_tokens",
    "final_context_tokens",
    "messages",
)
PRICE_KEYS = ("input", "output", "cache_write", "cache_read")
CATEGORY = (
    ("input_tokens", "input"),
    ("output_tokens", "output"),
    ("cache_write_tokens", "cache_write"),
    ("cache_read_tokens", "cache_read"),
)
BATCH = 50
TIERS = ("haiku", "sonnet", "opus", "fable")
MIN_SAMPLE = 4  # dispatches before a rate means anything
REWORK_LIMIT = 0.30  # above this, route up or fix the brief
SMALL_TOKENS = 25_000  # an Opus dispatch this small that passed first time may be over-routed


def project_root():
    """Git root of the current directory, or the current directory."""
    try:
        root = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        root = os.getcwd()
    return Path(root)


def is_plugin_layout(scripts=None):
    """True when scripts/ sits next to .claude-plugin/plugin.json (installed as the plugin)."""
    return (Path(scripts or Path(__file__).resolve().parent).parent / ".claude-plugin" / "plugin.json").is_file()


def data_dir(project=None, scripts=None):
    """Where learning files live: MAESTRO_HOME, else ~/.claude/maestro (plugin), else <project>/.claude/conductor."""
    env = os.environ.get("MAESTRO_HOME")
    if env:
        return Path(env).expanduser()
    if is_plugin_layout(scripts):
        return Path.home() / ".claude" / "maestro"
    return Path(project or project_root()) / ".claude" / "conductor"


def ledger_path(arg):
    if arg:
        return Path(arg)
    if os.environ.get("CONDUCTOR_LEDGER"):
        return Path(os.environ["CONDUCTOR_LEDGER"])
    return data_dir() / "ledger.jsonl"


def cmd_add(a):
    path = ledger_path(a.file)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "model": a.model.lower(),
        "role": a.role.lower(),
        "kind": (a.kind or a.role).lower(),
        "tokens": a.tokens,
        "duration_ms": a.duration_ms,
        "outcome": a.outcome,
        "task": a.task,
    }
    if a.agent_id:
        row["agent_id"] = a.agent_id
    if a.source:
        row["source"] = a.source
    for name in NUM_FIELDS:
        v = getattr(a, name)
        if v is not None:
            row[name] = v
    line = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        with file_lock(lock_path(path)):
            append_line(path, line)
    except TimeoutError as e:
        # add runs from a hook, which must not hang or fail: a row that may interleave beats a row that is lost
        print(f"warning: {e}; writing the row without the lock", file=sys.stderr)
        append_line(path, line)
    print(f"logged: {row['model']}/{row['role']} {row['outcome']} {row['tokens']} tok -> {path}")


def load(path, last):
    if not path.exists():
        return [], 0
    entries, bad, _ = hooklib.merge_ledger(hooklib.split_lines(path.read_bytes()))
    rows = [r for _, r in entries]
    return (rows[-last:] if last else rows), bad


def summarise(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[(r.get("model", "?"), r.get("kind") or r.get("role", "?"))].append(r)
    out = []
    for (model, kind), rs in sorted(groups.items()):
        n = len(rs)
        counts = {o: sum(1 for r in rs if r.get("outcome") == o) for o in OUTCOMES}
        tokens = sum(int(r.get("tokens") or 0) for r in rs)
        out.append(
            {
                "model": model,
                "kind": kind,
                "n": n,
                **counts,
                "tokens": tokens,
                "avg_tokens": tokens // n,
                "first_pass_rate": round(counts["pass"] / n, 2),
            }
        )
    return out


def flags(summary):
    notes = []
    for s in summary:
        if s["n"] < MIN_SAMPLE:
            continue
        label = f"{s['model']} on '{s['kind']}'"
        not_first = 1 - s["first_pass_rate"]
        if not_first > REWORK_LIMIT:
            notes.append(
                f"UNDER-ROUTED or weak briefs: {label} passed first time only "
                f"{s['pass']}/{s['n']}. Route this kind up a tier, or fix its brief template."
            )
        if s["model"] == "opus" and s["first_pass_rate"] == 1 and s["avg_tokens"] < SMALL_TOKENS:
            notes.append(
                f"POSSIBLY OVER-ROUTED: {label} passed {s['n']}/{s['n']} first time at "
                f"~{s['avg_tokens']} tokens each. Try Sonnet for this kind and compare."
            )
        if (
            s["model"] == "sonnet"
            and s["first_pass_rate"] == 1
            and s["kind"] in ("runner", "scout", "search", "extract", "summarise", "summarize")
        ):
            notes.append(f"POSSIBLY OVER-ROUTED: {label} is mechanical work passing every time. Try Haiku.")
    return notes


def load_all(base, last):
    """Rows from every ledger in base and its immediate subdirectories."""
    base = Path(base)
    candidates = [base] + sorted(d for d in base.iterdir() if d.is_dir())
    rows, bad, found = [], 0, 0
    for d in candidates:
        f = d / ".claude" / "conductor" / "ledger.jsonl"
        if not f.is_file():
            continue
        found += 1
        got, b = load(f, 0)
        bad += b
        name = d.resolve().name
        for r in got:
            r.setdefault("project", name)
        rows.extend(got)
    return (rows[-last:] if last else rows), bad, found


def by_project(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r.get("project", "?")].append(r)
    return [
        {
            "project": name,
            "dispatches": len(rs),
            "tokens": sum(int(r.get("tokens") or 0) for r in rs),
            "first_pass": sum(1 for r in rs if r.get("outcome") == "pass"),
        }
        for name, rs in sorted(groups.items())
    ]


def fable_coverage(rows):
    """How often a Fable agent row appeared, per session. Counts rows, not whether a decision was followed."""
    per_session = defaultdict(list)
    without = 0
    fable_n = fable_tokens = 0
    for r in rows:
        is_fable = str(r.get("model", "")).lower() == "fable"
        if is_fable:
            fable_n += 1
            fable_tokens += int(r.get("tokens") or 0)
        sid = r.get("session_id")
        if not sid or not isinstance(sid, str):
            without += 1
            continue
        per_session[sid].append(is_fable)
    multi = [flags_ for flags_ in per_session.values() if len(flags_) >= 2]
    return {
        "sessions": len(multi),
        "sessions_with_fable": sum(1 for f in multi if any(f)),
        "fable_dispatches": fable_n,
        "fable_tokens": fable_tokens,
        "rows_without_session": without,
    }


COVERAGE_CAVEAT = (
    "  (counts Fable agent rows, not whether a decision was followed; "
    "a session that itself runs on Fable, or uses the advisor, shows none)"
)


def priorities(summary, limit=5):
    """Per (model, kind) groups with enough rated dispatches, worst rework-or-worse rate first."""
    out = []
    for s in summary:
        if s["n"] < MIN_SAMPLE:
            continue
        bad = s["rework"] + s["escalated"] + s["fail"]
        out.append(
            {
                "model": s["model"],
                "kind": s["kind"],
                "n": s["n"],
                "rework_or_worse_rate": round(bad / s["n"], 2),
                "tokens_per_pass": s["tokens"] // s["pass"] if s["pass"] else None,
                "_raw": bad / s["n"],
            }
        )
    out.sort(key=lambda p: (-p["_raw"], -(p["tokens_per_pass"] or 0)))
    for p in out:
        del p["_raw"]
    return out[:limit]


def load_prices(path):
    """Model -> number (blended $/M) or {category: $/M} from a JSON file; ValueError if unusable."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as e:
        raise ValueError(f"cannot read prices file {path}: {e.strerror or e}") from e
    except ValueError as e:
        raise ValueError(f"prices file {path} is not valid JSON: {e}") from e
    items = data.items() if isinstance(data, dict) else None
    if items is None:
        raise ValueError(f"prices file {path} must be a JSON object of model: dollars per million tokens")

    def good(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0

    prices = {}
    for key, value in items:
        if key.startswith("_"):
            continue
        if isinstance(value, dict):
            bad = [k for k, v in value.items() if k not in PRICE_KEYS or not good(v)]
            if bad or not value:
                raise ValueError(
                    f"price for '{key}' in {path} must be a number or an object of "
                    f"{'/'.join(PRICE_KEYS)} non-negative numbers, got {value!r}"
                )
        elif not good(value):
            raise ValueError(f"price for '{key}' in {path} must be a non-negative number, got {value!r}")
        prices[key.lower()] = value
    return prices


def row_cost(row, price):
    """Dollars for a row under an object price, or None if the row lacks the category fields."""
    if any(not isinstance(row.get(f), (int, float)) for f, _ in CATEGORY):
        return None
    return sum(row[f] * price.get(k, 0) for f, k in CATEGORY) / 1_000_000


def cmd_report(a):
    prices = None
    if a.prices:
        try:
            prices = load_prices(a.prices)
        except ValueError as e:
            print(str(e), file=sys.stderr)
            return 2
    projects = None
    if a.all:
        base = Path(a.all)
        if not base.is_dir():
            print(f"not a directory: {base}", file=sys.stderr)
            return 2
        path = base
        rows, bad, found = load_all(base, a.last)
        if not found:
            print(f"no ledgers found under {base}")
            return 0
        projects = by_project(rows)
    else:
        path = ledger_path(a.file)
        rows, bad = load(path, a.last)
        if any(isinstance(r, dict) and "project" in r for r in rows):
            projects = by_project(rows)
    if not rows:
        print(f"no dispatches recorded at {path}")
        return
    rated = [r for r in rows if r.get("outcome") != UNRATED]
    n_unrated = len(rows) - len(rated)
    summary = summarise(rated)
    notes = flags(summary)
    by_tier = defaultdict(lambda: {"n": 0, "tokens": 0})
    for r in rows:
        t = by_tier[r.get("model", "?")]
        t["n"] += 1
        t["tokens"] += int(r.get("tokens") or 0)
    total_tokens = sum(t["tokens"] for t in by_tier.values())
    passed = sum(1 for r in rated if r.get("outcome") == "pass")
    coverage = fable_coverage(rows)
    prio = priorities(summary)
    unpriced_rows = 0
    if prices is not None:
        unpriced = sorted(m for m in by_tier if m not in prices)
        total_cost = 0.0
        for m, t in by_tier.items():
            price = prices.get(m, 0)
            if isinstance(price, dict):
                raw = 0.0
                for r in rows:
                    if r.get("model", "?") != m:
                        continue
                    c = row_cost(r, price)
                    if c is None:
                        unpriced_rows += 1
                    else:
                        raw += c
            else:
                raw = t["tokens"] * price / 1_000_000
            total_cost += raw
            t["cost"] = round(raw, 4)

    if a.json:
        out = {
            "ledger": str(path),
            "dispatches": len(rows),
            "unreadable_lines": bad,
            "total_tokens": total_tokens,
            "first_pass_rate": round(passed / len(rated), 2) if rated else 0.0,
            "by_tier": by_tier,
            "by_kind": summary,
            "flags": notes,
            "fable_coverage": coverage,
            "priorities": prio,
            "rows": rows[-50:],
            "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        }
        if n_unrated:
            out["unrated"] = n_unrated
        if projects is not None:
            out["by_project"] = projects
        if prices is not None:
            out["estimated_cost"] = round(total_cost, 4)
            out["unpriced_models"] = unpriced
            if unpriced_rows:
                out["unpriced_rows"] = unpriced_rows
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return

    print(f"ledger: {path}")
    print(f"dispatches: {len(rows)}   subagent tokens: {total_tokens:,}   first-time pass: {passed}/{len(rated)}")
    if n_unrated:
        print(f"unrated: {n_unrated}")
    if prices is not None:
        print(f"estimated cost: ${total_cost:.2f}")
        if unpriced:
            print(f"unpriced: {', '.join(unpriced)}")
        if unpriced_rows:
            print(f"unpriced rows: {unpriced_rows}")
    if bad:
        print(f"warning: {bad} unreadable line(s) skipped")
    if projects is not None:
        print("\nby project")
        print(f"  {'project':<20} {'dispatches':>10} {'tokens':>10} {'first-time pass':>16}")
        for p in projects:
            print(
                f"  {p['project']:<20} {p['dispatches']:>10} {p['tokens']:>10,} {p['first_pass']:>9}/{p['dispatches']}"
            )
    print("\nby tier")
    order = {t: i for i, t in enumerate(TIERS)}
    for tier, t in sorted(by_tier.items(), key=lambda kv: order.get(kv[0], 99)):
        share = (100 * t["tokens"] // total_tokens) if total_tokens else 0
        print(f"  {tier:<8} {t['n']:>3} dispatches  {t['tokens']:>10,} tokens  {share:>3}%")
    print("\nby tier and kind")
    print(f"  {'model':<8} {'kind':<14} {'n':>3} {'pass':>4} {'rework':>6} {'escal':>5} {'fail':>4} {'avg tok':>9}")
    for s in summary:
        print(
            f"  {s['model']:<8} {s['kind']:<14} {s['n']:>3} {s['pass']:>4} {s['rework']:>6} "
            f"{s['escalated']:>5} {s['fail']:>4} {s['avg_tokens']:>9,}"
        )
    print("\nflags")
    if notes:
        for n in notes:
            print(f"  - {n}")
    else:
        print(f"  none (rates are only judged from {MIN_SAMPLE} dispatches of a kind upward)")
    print()
    if coverage["sessions"]:
        line = (
            f"fable coverage: {coverage['sessions_with_fable']}/{coverage['sessions']} sessions with 2+ dispatches "
            f"had a Fable agent"
        )
    else:
        line = "fable coverage: no session with 2+ dispatches yet"
    # plain ASCII separators: this output is also read on Windows consoles and through pipes
    line += f"; {coverage['fable_dispatches']} Fable dispatches, {coverage['fable_tokens']:,} tokens"
    if coverage["rows_without_session"]:
        line += f"; {coverage['rows_without_session']} rows without a session id"
    print(line)
    print(COVERAGE_CAVEAT)
    print()
    if prio:
        print("priorities (highest rework-or-worse rate first)")
        for p in prio:
            tpp = f"{p['tokens_per_pass']:,}" if p["tokens_per_pass"] is not None else "no pass"
            print(
                f"  {p['model']:<8} {p['kind']:<14} n={p['n']}  rework-or-worse {round(100 * p['rework_or_worse_rate'])}%"
                f"  tokens/pass {tpp}"
            )
    else:
        print(f"priorities: none yet (needs {MIN_SAMPLE} rated dispatches of one kind)")


def write_atomic(path, data):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def append_line(path, line):
    """Append one line with a single unbuffered write. The caller holds file_lock(lock_path(path)):
    on Windows an append is not atomic between processes, so the lock is what keeps rows from being lost."""
    if os.environ.get("MAESTRO_TEST_SPLIT_APPEND") == "1":
        # TESTS ONLY: append the way Windows can (find the end, pause, write), to prove the lock holds
        path.touch()
        with path.open("r+b") as f:
            f.seek(0, os.SEEK_END)
            end = f.tell()
            time.sleep(0.005)
            f.seek(end)
            f.write(line)
        return
    with path.open("ab", buffering=0) as f:
        f.write(line)


def cmd_rate(a):
    path = ledger_path(a.file)
    if not path.is_file():
        print(f"no ledger at {path}: nothing matched")
        return 0
    try:
        with file_lock(lock_path(path)):
            return rate_locked(a, path)
    except TimeoutError as e:
        print(f"{e}; nothing was written", file=sys.stderr)
        return 1


def rate_locked(a, path):
    data = path.read_bytes()
    entries, _, _ = hooklib.merge_ledger(hooklib.split_lines(data))
    if a.agent_id:
        targets = [(n, r) for n, r in entries if r.get("agent_id") == a.agent_id]
    else:
        targets = entries[-a.last :] if a.last > 0 else []
    if not targets:
        print("nothing matched: no row changed")
        return 0
    glue = b"\n" if data and not data.endswith(b"\n") else b""  # a hand-edited file may lack the last newline
    written = []
    for n, r in targets:
        who = f"line {n} ({r.get('model', '?')}/{r.get('kind', '?')}, {r.get('agent_id') or 'no agent id'})"
        if r.get("outcome") != UNRATED:
            print(f"already rated {r.get('outcome')}, left alone: {who}")
            continue
        rating = {
            "type": hooklib.RATING,
            "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "line": n,
            "outcome": a.outcome,
            "target_ts": r.get("ts", ""),  # so a rating can never land on another row if lines are edited by hand
        }
        if r.get("agent_id"):
            rating["agent_id"] = r["agent_id"]
        text = json.dumps(rating, ensure_ascii=False)
        append_line(path, glue + text.encode("utf-8") + b"\n")
        glue = b""
        written.append((n, who, text))
    changed = 0
    if written:  # another rate may have rated the same row first: report what the ledger now says
        lines = hooklib.split_lines(path.read_bytes())
        entries, _, applied = hooklib.merge_ledger(lines)
        merged = dict(entries)
        for n, who, text in written:
            won = applied.get(n)
            if won and lines[won - 1].rstrip("\r") == text:
                changed += 1
                print(f"rated {a.outcome}: {who}")
            else:
                print(f"already rated {merged.get(n, {}).get('outcome')}, left alone: {who}")
    print(f"{changed} row(s) changed")
    return 0


def cmd_unrated(a):
    path = ledger_path(a.file)
    if not path.is_file():
        return 0
    entries, _, _ = hooklib.merge_ledger(hooklib.split_lines(path.read_bytes()))
    for n, r in entries:
        if r.get("outcome") != UNRATED:
            continue
        print(
            f"{n}  {r.get('ts', '?')}  {r.get('model', '?')}  {r.get('kind', '?')}  "
            f"{r.get('agent_id') or '-'}  {r.get('task', '')}"
        )
    return 0


def read_state(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def doc_id(ts, n):
    digits = re.sub(r"\D", "", str(ts))[:14].ljust(14, "0")
    return f"{digits[:8]}T{digits[8:]}-{n:03d}"


def cmd_export_store(a):
    path = ledger_path(a.file)
    if not path.is_file():
        print(f"no ledger at {path}", file=sys.stderr)
        return 0
    state_path = path.parent / "state.json"
    state = read_state(state_path)
    synced = state.get("synced_lines", 0)
    lines = hooklib.split_lines(path.read_bytes())
    if a.all or not isinstance(synced, int) or not 0 <= synced <= len(lines):
        synced = 0
    fallback_project = path.resolve().parent.parent.parent.name
    entries, _, applied = hooklib.merge_ledger(lines)
    # new dispatch rows, plus older rows a newer rating row changed (same doc_id, so the store row is replaced)
    due = {n for n, _ in entries if n > synced}
    due |= {t for t, rating_line in applied.items() if t <= synced < rating_line}
    writes = []
    for n, r in entries:
        if n not in due:
            continue
        data = {"ts": r.get("ts", ""), "project": r.get("project") or fallback_project}
        for k in ("model", "role", "kind", "tokens", "duration_ms", "outcome", "task"):
            data[k] = r.get(k, 0 if k in ("tokens", "duration_ms") else "")
        for k in ("agent_id", "source", "session_id", *NUM_FIELDS):
            if k in r:
                data[k] = r[k]
        writes.append(
            {
                "op": "set",
                "collection": "data/conductor/dispatches",
                "doc_id": doc_id(r.get("ts", ""), n),
                "data": data,
            }
        )
    for i in range(0, len(writes), BATCH):
        print(json.dumps(writes[i : i + BATCH], ensure_ascii=False))
    state["synced_lines"] = len(lines)
    write_atomic(state_path, (json.dumps(state, ensure_ascii=False, indent=2) + "\n").encode())
    print(f"exported {len(writes)} row(s)", file=sys.stderr)
    return 0


MIN_ESTIMATE = 5  # rows before an average is shown: 2 or 3 runs look precise and are not
NAME_CAP = 80
LOCK_TIMEOUT = 5  # seconds to wait for state.json.lock
LOCK_STALE = 30  # a lock older than this was left by a dead process


def utf8_output():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def stat(values):
    return {"avg": round(sum(values) / len(values)), "min": min(values), "max": max(values)}


def positive_int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def bare(value):
    """The part after the last ':' (agent types arrive as 'plugin:name'), lower case."""
    return str(value or "").lower().rsplit(":", 1)[-1]


def cmd_estimate(a):
    utf8_output()
    rows = load(ledger_path(a.file), 0)[0]
    model, role = hooklib.short_model(a.model), bare(a.role)
    kind = bare(a.kind) if a.kind else None
    hits = [
        r
        for r in rows
        if hooklib.short_model(r.get("model")) == model
        and bare(r.get("role")) == role
        and (kind is None or bare(r.get("kind")) == kind)
        and positive_int(r.get("tokens")) is not None
    ]
    n = len(hits)
    out = {"n": n, "model": model, "role": role, "enough": n >= MIN_ESTIMATE}
    if kind:
        out["kind"] = kind
    durations = [d for d in (positive_int(r.get("duration_ms")) for r in hits) if d is not None]
    if n >= MIN_ESTIMATE:
        out["tokens"] = stat([r["tokens"] for r in hits])
        out["n_duration"] = len(durations)
        out["duration_ms"] = stat(durations) if len(durations) >= MIN_ESTIMATE else None
    if a.json:
        print(json.dumps(out, ensure_ascii=False))
        return 0
    if n < MIN_ESTIMATE:
        print(f"not enough data (n={n})")
        return 0
    label = f"{model}/{role}" + (f"/{kind}" if kind else "")
    t = out["tokens"]
    print(f"{label}: n={n} (from your ledger)")
    print(f"  tokens: avg {t['avg']}, min {t['min']}, max {t['max']}")
    d = out["duration_ms"]
    if d:
        print(f"  duration_ms: avg {d['avg']}, min {d['min']}, max {d['max']} (n_duration={out['n_duration']})")
    else:
        print(f"  duration_ms: not enough data (n_duration={out['n_duration']})")
    return 0


def goals_of(state, key):
    all_goals = state.get("goals")
    g = all_goals.get(key) if isinstance(all_goals, dict) else None
    g = g if isinstance(g, dict) else {}  # the old shape (goals.current directly) has no project key: ignored

    def named(items):
        return [x for x in items if isinstance(x, dict) and x.get("name")] if isinstance(items, list) else []

    cur = g.get("current")
    return {
        "current": cur if isinstance(cur, dict) and cur.get("name") else None,
        "queue": named(g.get("queue")),
        "paused": named(g.get("paused")),
    }


def save_goals(cdir, key, goals):
    state = hooklib.read_state(cdir)  # every other key in state.json stays as it is
    all_goals = state.get("goals")
    state["goals"] = all_goals if isinstance(all_goals, dict) else {}
    state["goals"][key] = goals
    hooklib.write_state(cdir, state)


def lock_timeout():
    """Seconds to wait for a lock. MAESTRO_TEST_LOCK_TIMEOUT is for the tests only."""
    try:
        return float(os.environ["MAESTRO_TEST_LOCK_TIMEOUT"])
    except (KeyError, ValueError):
        return LOCK_TIMEOUT


def lock_path(path):
    return path.with_name(path.name + ".lock")


@contextlib.contextmanager
def file_lock(lock, timeout=None):
    """Exclusive lock on a lock file: created with O_EXCL, retried until `timeout` (TimeoutError after that).

    A lock older than LOCK_STALE was left by a dead process and is removed. On Windows another process that
    holds the file makes open/stat/unlink raise PermissionError: that means "busy, try again" (or, when
    removing, "already gone"), never an error. MAESTRO_TEST_NO_LOCK=1 turns the lock off; it exists only so
    a test can show the lock is what prevents lost rows.
    """
    if os.environ.get("MAESTRO_TEST_NO_LOCK") == "1":
        yield
        return
    lock = Path(lock)
    lock.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + (lock_timeout() if timeout is None else timeout)
    while True:
        try:
            os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError, FileNotFoundError):
            pass  # held by someone else (or being removed): look at its age, then try again
        try:
            if time.time() - lock.stat().st_mtime > LOCK_STALE:
                lock.unlink()
                continue
        except (FileNotFoundError, PermissionError):
            pass  # gone already, or held open by another process
        if time.monotonic() >= deadline:
            raise TimeoutError(f"could not lock {lock} within {lock_timeout() if timeout is None else timeout}s")
        time.sleep(0.01 + random.random() * 0.03)
    try:
        yield
    finally:
        for _ in range(5):
            try:
                lock.unlink()
                break
            except FileNotFoundError:
                break
            except PermissionError:
                time.sleep(0.01)  # a scanner may hold it for a moment; after that it ages out as stale


def state_lock(cdir):
    """Exclusive lock for a read-modify-write of state.json."""
    return file_lock(cdir / "state.json.lock")


def clean_name(name):
    return " ".join(str(name).split())[:NAME_CAP]


def goal_entry(name, phases=None, phase=None, prompt=None):
    entry = {"name": clean_name(name)}
    if phases is not None:
        entry["phases"] = phases
    if phase is not None:
        entry["phase"] = phase
    if prompt:
        entry["prompt"] = prompt
    return entry


def goal_text(g):
    text = g["name"]
    if positive_int(g.get("phases")):
        text += f" (phase {g.get('phase', 1)} of {g['phases']})"
    if g.get("paused"):
        text += f" [paused at phase {g.get('phase', 1)}]"
    return text


def bad_numbers(a):
    return any(isinstance(getattr(a, k, None), int) and getattr(a, k) < 1 for k in ("phases", "phase"))


def goal_project(a):
    return hooklib.project_key(a.project or os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def cmd_goal(a):
    utf8_output()
    if bad_numbers(a):
        print("phase numbers must be 1 or more", file=sys.stderr)
        return 1
    if getattr(a, "name", None) is not None and not clean_name(a.name):
        print("the goal name is empty", file=sys.stderr)
        return 1
    cdir, key = data_dir(), goal_project(a)
    if a.goal_cmd == "show":
        return goal_act(a, cdir, key)
    try:
        with state_lock(cdir):
            return goal_act(a, cdir, key)
    except TimeoutError as e:
        print(f"{e}; nothing was written", file=sys.stderr)
        return 1


def goal_act(a, cdir, key):
    goals = goals_of(hooklib.read_state(cdir), key)
    cur, act = goals["current"], a.goal_cmd
    if act == "show":
        if a.json:
            print(json.dumps(goals, ensure_ascii=False))
            return 0
        print(f"current: {goal_text(cur)}" if cur else "current: none")
        for k in ("queue", "paused"):
            print(f"{k}: {len(goals[k])}")
            for i, g in enumerate(goals[k], 1):
                print(f"  {i}. {goal_text(g)}")
        return 0
    if act == "set":
        name = clean_name(a.name)
        if cur and cur["name"] != name:
            print(
                f"a goal is already open: {cur['name']}. Use `goal queue` to line the new one up, "
                "or `goal switch` if the owner asked to change.",
                file=sys.stderr,
            )
            return 1
        resumed = next((g for g in goals["paused"] if g["name"] == name), None)
        if resumed:
            goals["paused"].remove(resumed)
        queued = next((g for g in goals["queue"] if g["name"] == name), None)
        if queued:  # starting a queued goal takes it off the queue
            goals["queue"].remove(queued)
        base = cur or resumed or queued or {}
        entry = goal_entry(name, a.phases, a.phase, a.prompt)
        new = {**{k: v for k, v in base.items() if k != "paused"}, **entry}
        new.setdefault("phase", 1)
        if new["phase"] > new["phases"]:
            print(f"phase {new['phase']} is past the {new['phases']} phases of this goal", file=sys.stderr)
            return 1
        goals["current"] = new
        save_goals(cdir, key, goals)
        print(f"goal: {goal_text(new)}")
        return 0
    if act == "queue":
        name = clean_name(a.name)
        if any(g["name"] == name for g in [*([cur] if cur else []), *goals["queue"], *goals["paused"]]):
            print(f"already there: {name}")
            return 0
        goals["queue"].append(goal_entry(name, a.phases, prompt=a.prompt))
        save_goals(cdir, key, goals)
        print(f"queued: {name} (queue: {len(goals['queue'])})")
        return 0
    if not cur:
        print("no current goal", file=sys.stderr)
        return 1
    if act == "phase":
        total = positive_int(cur.get("phases"))
        if total and a.phase > total:
            print(f"phase {a.phase} is past the {total} phases of this goal", file=sys.stderr)
            return 1
        cur["phase"] = a.phase
        cur.pop("paused", None)
        goals["current"] = cur
        save_goals(cdir, key, goals)
        print(f"goal: {goal_text(cur)}")
        return 0
    if act == "done":
        goals["current"] = None
        save_goals(cdir, key, goals)
        print(f"done: {cur['name']}")
        if goals["queue"]:  # named, not started: the owner decides when it begins
            print(f"next in queue: {goals['queue'][0]['name']}")
        return 0
    # switch: park the current goal where it stands and make the head of the queue current
    nxt = goals["queue"].pop(0) if goals["queue"] else None
    cur.setdefault("phase", 1)
    if nxt:
        goals["paused"].append(cur)
        goals["current"] = {**nxt, "phase": nxt.get("phase", 1)}
    else:
        goals["current"] = {**cur, "paused": True}
    save_goals(cdir, key, goals)
    print(f"paused: {cur['name']} at phase {cur['phase']}")
    if nxt:
        print(f"current: {nxt['name']}")
    return 0


def main():
    p = argparse.ArgumentParser(description="Maestro dispatch ledger")
    sub = p.add_subparsers(dest="cmd", required=True)

    add = sub.add_parser("add", help="record one dispatch")
    add.add_argument("--model", required=True, help="haiku | sonnet | opus | fable")
    add.add_argument("--role", required=True, help="scout | runner | builder | reviewer | ...")
    add.add_argument("--kind", help="kind of work, for grouping (defaults to the role)")
    add.add_argument("--tokens", type=int, default=0)
    add.add_argument("--duration-ms", type=int, default=0)
    add.add_argument("--outcome", required=True, choices=ADD_OUTCOMES)
    add.add_argument("--task", required=True, help="a few words naming the piece")
    add.add_argument("--agent-id")
    add.add_argument("--source", choices=SOURCES, help="hook | manual (manual if absent)")
    for name in NUM_FIELDS:
        add.add_argument("--" + name.replace("_", "-"), type=int)
    add.add_argument("--file")
    add.set_defaults(func=cmd_add)

    rep = sub.add_parser("report", help="summarise the ledger and print routing flags")
    rep.add_argument("--last", type=int, default=0, help="only the last N dispatches")
    rep.add_argument("--json", action="store_true")
    rep.add_argument(
        "--prices",
        metavar="FILE",
        help="JSON of model: dollars per million tokens, for a blended cost",
    )
    grp = rep.add_mutually_exclusive_group()
    grp.add_argument("--file")
    grp.add_argument(
        "--all",
        metavar="DIR",
        help="combine every project ledger in DIR and its immediate subdirectories",
    )
    rep.set_defaults(func=cmd_report)

    rate = sub.add_parser("rate", help="judge unrated rows")
    who = rate.add_mutually_exclusive_group(required=True)
    who.add_argument("--agent-id")
    who.add_argument("--last", type=int, help="the last N rows")
    rate.add_argument("--outcome", required=True, choices=OUTCOMES)
    rate.add_argument("--file")
    rate.set_defaults(func=cmd_rate)

    un = sub.add_parser("unrated", help="list unrated rows")
    un.add_argument("--file")
    un.set_defaults(func=cmd_unrated)

    ex = sub.add_parser("export-store", help="print JSON batches of rows for the store")
    ex.add_argument("--all", action="store_true", help="ignore the sync marker")
    ex.add_argument("--file")
    ex.set_defaults(func=cmd_export_store)

    est = sub.add_parser("estimate", help="average tokens and time for a model and role")
    est.add_argument("--model", required=True)
    est.add_argument("--role", required=True)
    est.add_argument("--kind")
    est.add_argument("--json", action="store_true")
    est.add_argument("--file")
    est.set_defaults(func=cmd_estimate)

    goal = sub.add_parser("goal", help="the current goal and the queue (state.json)")
    gsub = goal.add_subparsers(dest="goal_cmd", required=True)
    proj = argparse.ArgumentParser(add_help=False)
    proj.add_argument("--project", metavar="PATH", help="the project folder (default: CLAUDE_PROJECT_DIR or cwd)")
    gset = gsub.add_parser("set", parents=[proj], help="start the current goal")
    gset.add_argument("--name", required=True)
    gset.add_argument("--phases", type=int, required=True)
    gset.add_argument("--phase", type=int)
    gset.add_argument("--prompt", metavar="PATH")
    gph = gsub.add_parser("phase", parents=[proj], help="update the phase of the current goal")
    gph.add_argument("phase", type=int)
    gq = gsub.add_parser("queue", parents=[proj], help="line a goal up behind the current one")
    gq.add_argument("--name", required=True)
    gq.add_argument("--phases", type=int)
    gq.add_argument("--prompt", metavar="PATH")
    gsub.add_parser("done", parents=[proj], help="close the current goal and name the next one")
    gsub.add_parser("switch", parents=[proj], help="pause the current goal; the head of the queue becomes current")
    gshow = gsub.add_parser("show", parents=[proj], help="current goal, queue and paused goals")
    gshow.add_argument("--json", action="store_true")
    goal.set_defaults(func=cmd_goal)

    a = p.parse_args()
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
