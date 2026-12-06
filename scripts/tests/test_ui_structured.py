"""Stage 2 of the control page: the line-preserving document model, its in-page self test, and the add forms."""

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import threading
from pathlib import Path

import pytest
import ui
from helpers import npm_root_global

REAL_HOME = os.environ.get("HOME", "")
PAGE = (ui.SCRIPTS / "ui" / "index.html").read_text(encoding="utf-8")
MODEL = re.search(r"/\* DOC-MODEL-BEGIN.*?/\* DOC-MODEL-END \*/", PAGE, re.DOTALL).group(0)
FIXTURES = json.loads(
    re.search(r"/\* FIXTURES-BEGIN \*/\s*const FIXTURES = (.*?);\s*/\* FIXTURES-END \*/", PAGE, re.DOTALL).group(1)
)


def node_env():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    root = npm_root_global()
    return node, root


def playwright_env():
    node, root = node_env()
    if not root or not (Path(root) / "playwright").exists():
        pytest.skip("the node playwright module is not installed (npm root -g)")
    return node, {**os.environ, "NODE_PATH": root, "HOME": REAL_HOME}


RUNNER = """
const vm = require("vm"), fs = require("fs");
const code = fs.readFileSync(process.argv[2], "utf8");
const ctx = vm.createContext({});
vm.runInContext(code + "\\n;globalThis.__out = JSON.stringify(runSelfTest(FIXTURES));", ctx);
console.log(ctx.__out);
"""


def run_model(tmp_path, source):
    node, _ = node_env()
    (tmp_path / "run.js").write_text(RUNNER, encoding="utf-8")
    (tmp_path / "model.js").write_text(source, encoding="utf-8")
    p = subprocess.run(
        [node, str(tmp_path / "run.js"), str(tmp_path / "model.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_fixtures_cover_the_awkward_shapes():
    assert len(FIXTURES) >= 12
    texts = [f["text"] for f in FIXTURES]
    assert any(t == "" for t in texts)
    assert any("\r\n" in t for t in texts)
    assert any(t and not t.endswith(("\n", "\r")) for t in texts)
    assert any("\r\n" in t and re.search(r"[^\r]\n", t) for t in texts), "mixed endings"
    assert any(t.startswith("\ufeff") for t in texts)
    assert any("\\|" in t for t in texts)
    assert any(re.search(r"\|\n\n.+\n\n\|", t) for t in texts), "text between two tables"
    assert any(re.search(r" +\n", t) for t in texts), "trailing spaces"
    assert {f["kind"] for f in FIXTURES} == {"ideas", "rules", "owner", "lessons"}


def test_model_passes_its_own_self_test(tmp_path):
    out = run_model(tmp_path, MODEL)
    assert out["fixtures"] == len(FIXTURES)
    assert out["fail"] == 0, out["failures"]
    assert out["pass"] > 200


@pytest.mark.parametrize(
    "old,new",
    [
        # re-rendering instead of preserving: trims every line and normalises endings
        (
            'const serializeDoc = doc => doc.lines.map(l => l.raw + l.eol).join("");',
            'const serializeDoc = doc => doc.lines.map(l => l.raw.trim() + "\\n").join("");',
        ),
        # a status change that rewrites the whole row in a compact form
        (
            "lines[index].raw = ln.raw.slice(0, a) + status + ln.raw.slice(b);",
            'lines[index].raw = ln.raw.replace(/\\s*\\|\\s*/g, "|").replace(ln.item.status, status);',
        ),
        # an append that always uses LF and drops a missing final terminator
        (
            "lines.splice(at, 0, { raw, eol });",
            'lines.splice(at, 0, { raw, eol: "\\n" }); lines.forEach(l => { l.eol = l.eol && "\\n"; });',
        ),
        # an append that lets a newline from the user text through
        (
            "const text = oneLine(f.title != null ? f.title : f.text);",
            "const text = String(f.title != null ? f.title : f.text).trim();",
        ),
        # a status change that replaces the first status word anywhere in the line, not the status cell
        (
            "lines[index].raw = ln.raw.slice(0, a) + status + ln.raw.slice(b);",
            "lines[index].raw = ln.raw.replace(/parked|rejected|done/i, status);",
        ),
        # an append that always ends its line with LF, in a CRLF file too
        ("const eol = doc.eol;", 'const eol = "\\n";'),
        # the terminator added to an unterminated last line is LF even in a CRLF file
        (
            "else tail.eol = eol;",
            'else tail.eol = "\\n";',
        ),
        # a last line ending in a lone CR gets a whole extra terminator (a blank line in CRLF files)
        ('if (/\\r$/.test(tail.raw)) tail.eol = "\\n";', "if (false) tail.eol = eol;"),
        # a last line ending in U+2028 and the like gets a terminator of its own
        (
            "else if (/[\\u000b\\u000c\\u001c-\\u001e\\u0085\\u2028\\u2029]$/.test(tail.raw)) merged = true;",
            "else if (false) merged = true;",
        ),
        # an html comment may start anywhere in a line
        ("/^ {0,3}<!--/.exec(s)", "/<!--/.exec(s)"),
        # a row that cannot be read ends the table
        ("if (!r && (rows.length === 0 || !/^ {0,3}\\|/.test(bs))) break;", "if (!r) break;"),
        # an append that is not checked by reading the new line back
        (
            'if (!nl || nl.type !== "item" || nl.item.kind !== (kind === "ideas" ? "idea" : "entry")) return doc;',
            "",
        ),
        # the new owner, lessons or rules line copies the marker of the last item
        (
            'raw = "- " + date + (style && style.gap ? style.gap : "  ") + body;',
            'raw = (style ? style.marker : "- ") + date + (style && style.gap ? style.gap : "  ") + body;',
        ),
        # a control character other than CR, LF and the Unicode separators passes through
        (
            "replace(/[\\u0000-\\u001f\\u007f-\\u009f\\u2028\\u2029]+/g,",
            "replace(/[\\r\\n\\u2028\\u2029]+/g,",
        ),
        # a table counts as an ideas table when no header names a status column
        ("if (map.status == null) return;", ""),
        # HTML comments and lone carriage returns do not hide lines
        ('live.push(!touched && !s.includes("\\r"));', "live.push(true);"),
        # front matter is parsed like any other text
        ("if (i <= front) {", "if (false) {"),
        # tables indented by four spaces are tables
        ("/^( {0,3})\\|/.exec(s)", "/^(\\s*)\\|/.exec(s)"),
    ],
    ids=[
        "rewrite-serializer",
        "rewrite-status-row",
        "append-lf-and-drop-terminator",
        "append-newline-in-text",
        "status-first-word",
        "append-always-lf",
        "terminator-added-as-lf",
        "lone-cr-gets-extra-terminator",
        "unicode-break-gets-terminator",
        "comment-starts-anywhere",
        "bad-row-ends-table",
        "append-not-read-back",
        "marker-copied",
        "weak-one-line",
        "table-without-status-header",
        "comments-and-lone-cr",
        "front-matter",
        "indented-table",
    ],
)
def test_self_test_catches_a_model_that_rewrites_lines(tmp_path, old, new):
    assert old in MODEL, old
    out = run_model(tmp_path, MODEL.replace(old, new))
    assert out["fail"] > 0


def test_no_inner_html_and_new_strings_in_both_languages():
    assert "innerHTML" not in PAGE
    d = json.loads(re.search(r'<script type="application/json" id="i18n">(.*?)</script>', PAGE, re.DOTALL).group(1))
    for key in ("edit_text", "add_idea", "verify_failed", "st_h1", "conflict_reloaded"):
        assert key in d["ar"] and key in d["en"]


@pytest.fixture
def served(tmp_path, monkeypatch):
    monkeypatch.setenv("MAESTRO_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    (tmp_path / "data").mkdir()
    server, url = ui.make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield url, tmp_path / "data"
    server.shutdown()
    server.server_close()


SELFTEST_JS = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const errors = [];
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", e => errors.push(String(e)));
  await page.goto(process.argv[2] + "#selftest");
  await page.waitForSelector("#selftest-result");
  const el = page.locator("#selftest-result");
  console.log(JSON.stringify({ errors, pass: await el.getAttribute("data-pass"), fail: await el.getAttribute("data-fail"),
    fixtures: await el.getAttribute("data-fixtures"), nav: await page.locator("nav a").count() }));
  await browser.close();
})();
"""


def run_node(node, env, tmp_path, name, source, *args):
    script = tmp_path / name
    script.write_text(source, encoding="utf-8")
    p = subprocess.run(
        [node, str(script), *args], capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, check=False
    )
    if p.returncode != 0 and "Executable doesn't exist" in p.stderr:
        pytest.skip("playwright has no browser installed")
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_selftest_route_reports_zero_failures(served, tmp_path):
    node, env = playwright_env()
    out = run_node(node, env, tmp_path, "selftest.js", SELFTEST_JS, served[0])
    assert out["errors"] == []
    assert out["fail"] == "0" and int(out["pass"]) > 200 and int(out["fixtures"]) >= 12
    assert out["nav"] == 5  # the self test is not a nav entry


MESSY_IDEAS = (
    "\ufeff# بنك الأفكار\n\nA note with C:\\Users\\Jane Doe\\project in it.\n\n"
    "| التاريخ | المشروع | الفكرة في سطر | جت منين | الحالة | ملاحظة |\n|---|---|---|---|---|---|\n"
    "| 2026-11-01 | demo | Use a \\| pipe in a title | council | parked | first note   |\n"
    "| 2026-11-02 | demo | بديل تاني | council | rejected | too slow |\n\n"
    "Free text between the tables, not an item.\n\n"
    "| Date | Idea | Status | Reason |\n| --- | --- | --- | --- |\n"
    "| 2026-11-03 | Third idea with trailing spaces   | parked |  |\n"
    "- 2026-11-04 | bullet idea | done | shipped   \n"
    "Closing line without a newline"
).encode("utf-8")
MESSY_OWNER = (
    "# ملف المالك\n\n"
    '- 2026-11-30  "اكتب ردودك قصيرة." النطاق: كل حتة. تفسيري: بدون مقدمات.   \n'
    '2026-11-29  "Keep C:\\Users\\Jane Doe\\project paths as is."\n'
    "- plain preference without a date\n"
    "trailing note, no newline"
).encode()

FLOW_JS = """
const { chromium } = require("playwright");
const fs = require("fs");
const [,, url, dir, snap] = process.argv;
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const errors = [];
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", e => errors.push(String(e)));
  await page.goto(url);
  await page.evaluate(() => localStorage.setItem("maestro-lang", "en"));
  await page.goto(url + "#ideas"); await page.reload();
  const ideas = page.locator('[data-file="ideas.md"]');
  await ideas.locator("[data-act=add]").waitFor();
  await ideas.locator("[data-act=add]").click();
  await ideas.locator("form input[name=title]").fill("New idea with | a pipe\\nand a newline");
  await ideas.locator("form input[name=reason]").fill("the reason");
  await ideas.locator("form button[type=submit]").click();
  await ideas.locator(".msg.ok").waitFor();
  const card = ideas.locator(".idea", { hasText: "Third idea" });
  await card.locator("[data-status=done]").click();
  await page.waitForFunction(() => [...document.querySelectorAll(".idea")].some(c => c.textContent.includes("Third idea") && c.querySelector("[data-status=done]").disabled));
  await page.goto(url + "#rules"); await page.reload();
  const owner = page.locator('[data-file="owner.md"]');
  await owner.locator("[data-act=add]").click();
  await owner.locator("form input[name=text]").fill("Ask before deleting");
  await owner.locator("form input[name=scope]").fill("all projects");
  await owner.locator("form input[name=interp]").fill("confirm first");
  await owner.locator("form button[type=submit]").click();
  await owner.locator(".msg.ok").waitFor();
  for (const n of ["ideas.md", "owner.md"]) fs.copyFileSync(dir + "/" + n, snap + "/" + n);
  // conflict: the file changes on disk after the page loaded it
  fs.appendFileSync(dir + "/owner.md", "external edit\\n");
  await owner.locator("[data-act=add]").click();
  await owner.locator("form input[name=text]").fill("Should not be written");
  await owner.locator("form button[type=submit]").click();
  await owner.locator(".msg.bad").waitFor();
  const conflict = await owner.locator(".msg.bad").textContent();
  console.log(JSON.stringify({ errors: errors.filter(e => !e.includes("409")), conflict }));
  await browser.close();
})();
"""


def test_forms_change_only_the_expected_bytes(served, tmp_path):
    node, env = playwright_env()
    url, data = served
    (data / "ideas.md").write_bytes(MESSY_IDEAS)
    (data / "owner.md").write_bytes(MESSY_OWNER)
    snap = tmp_path / "snap"
    snap.mkdir()
    out = run_node(node, env, tmp_path, "flow.js", FLOW_JS, url, str(data), str(snap))
    assert out["errors"] == []
    today = dt.datetime.now().astimezone().date().isoformat()

    third = b"| 2026-11-03 | Third idea with trailing spaces   | parked |  |\n"
    assert third in MESSY_IDEAS
    new_row = f"| {today} | New idea with \\| a pipe and a newline | parked | the reason |\n".encode()
    expected = MESSY_IDEAS.replace(third, third.replace(b"parked", b"done")).replace(
        b"- 2026-11-04 | bullet idea", new_row + b"- 2026-11-04 | bullet idea"
    )
    assert (snap / "ideas.md").read_bytes() == expected

    added = f'- {today}  "Ask before deleting" النطاق: all projects تفسيري: confirm first\n'.encode()
    assert (snap / "owner.md").read_bytes() == MESSY_OWNER + b"\n" + added

    # the conflicting save was refused and nothing of it reached the disk
    final = (data / "owner.md").read_bytes()
    assert final == (snap / "owner.md").read_bytes() + b"external edit\n"
    assert b"Should not be written" not in final
    assert "changed on disk" in out["conflict"]


EVAL_RUNNER = """
const vm = require("vm"), fs = require("fs");
const ctx = vm.createContext({});
vm.runInContext(fs.readFileSync(process.argv[2], "utf8") + "\\n;globalThis.__out = JSON.stringify((" + fs.readFileSync(process.argv[3], "utf8") + ")());", ctx);
console.log(ctx.__out.replace(/[\\u000b\\u000c\\u001c-\\u001e\\u0085\\u2028\\u2029]/g, c => "\\\\u" + c.charCodeAt(0).toString(16).padStart(4, "0")));
"""


def eval_in_model(tmp_path, expr_source):
    """Run `expr_source` (a JS function expression) with the page's model loaded; return its JSON result."""
    node, _ = node_env()
    (tmp_path / "eval.js").write_text(EVAL_RUNNER, encoding="utf-8")
    (tmp_path / "model.js").write_text(MODEL, encoding="utf-8")
    (tmp_path / "expr.js").write_text(expr_source, encoding="utf-8")
    p = subprocess.run(
        [node, str(tmp_path / "eval.js"), str(tmp_path / "model.js"), str(tmp_path / "expr.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


BREAKS = "\r\n\v\f\x1c\x1d\x1e\x85" + chr(0x2028) + chr(0x2029) + "\x00\x07\x1f\x7f\x9f"


def test_new_lines_from_hostile_input_are_one_line_for_python_too(tmp_path):
    hostile = "a" + "b".join(BREAKS) + "c" + BREAKS + "\tz"
    out = eval_in_model(
        tmp_path,
        """() => {
  const h = HOSTILE, res = [];
  for (const kind of ["ideas", "rules", "owner", "lessons"]) {
    const f = kind === "ideas" ? { title: h, reason: h, status: "parked", date: "2026-12-01" } : { text: h, scope: h, interp: h, date: "2026-12-01" };
    for (const text of ["", "- 2026-11-01 | x | parked | y\\n", "| Date | Idea | Status |\\n|---|---|---|\\n| 2026-11-01 | x | parked |\\n"]) {
      const nx = appendItem(parseDoc(kind, text), f);
      res.push({ kind, line: nx.lines[nx.added].raw, eol: nx.lines[nx.added].eol, whole: serializeDoc(nx) });
    }
  }
  return res;
}""".replace("HOSTILE", json.dumps(hostile)),
    )
    assert len(out) == 12
    for row in out:
        assert len(row["line"].splitlines()) == 1, (row["kind"], row["line"])
        assert row["line"] == row["line"].strip() and "\t" not in row["line"]
        # the whole file gains exactly one line as Python reads it
        assert len(row["whole"].splitlines()) == len(row["whole"].replace("\r\n", "\n").split("\n")) - (
            1 if row["whole"].endswith("\n") else 0
        ) or all(c not in row["whole"] for c in "\v\f\x1c\x1d\x1e\x85  ")


def test_long_whitespace_runs_parse_in_linear_time(tmp_path):
    out = eval_in_model(
        tmp_path,
        """() => {
  const n = 100000, sp = " ".repeat(n), tab = "\\t".repeat(n);
  const lines = ["|" + sp + "x", "| a |" + sp + "x", "| a | b |" + sp, "- x" + sp + "y", "- x" + sp, "- 2026-11-01  x" + sp + "|" + sp, "-" + sp + "x", "|" + tab + "x", sp + "|" + sp + "|"];
  const res = [];
  for (const kind of ["ideas", "rules", "owner", "lessons"]) {
    for (const line of lines) {
      const t0 = Date.now();
      const text = "| Date | Idea | Status |\\n|---|---|---|\\n" + line + "\\n" + line;
      const d = parseDoc(kind, text);
      res.push({ kind, ms: Date.now() - t0, same: serializeDoc(d) === text });
    }
  }
  return res;
}""",
    )
    assert all(r["same"] for r in out)
    assert max(r["ms"] for r in out) < 1000, out


def test_a_table_needs_a_status_header_and_hidden_regions_stay_raw(tmp_path):
    out = eval_in_model(
        tmp_path,
        """() => {
  const n = (k, t) => parseDoc(k, t).lines.filter(l => l.type === "item").length;
  return {
    noStatusHeader: n("ideas", "| Date | Idea | Note |\\n|---|---|---|\\n| 2026-11-01 | one | parked |\\n"),
    commentTable: n("ideas", "<!--\\n| Date | Idea | Status |\\n|---|---|---|\\n| 2026-11-01 | one | parked |\\n-->\\n"),
    commentBullet: n("ideas", "<!--\\n- 2026-11-01 | one | parked | x\\n-->\\n- 2026-11-02 | two | done | y\\n"),
    commentOpen: n("owner", "<!--\\n- 2026-11-01  one\\n"),
    front: n("ideas", "---\\ntitle: x\\n- 2026-11-01 | one | parked | x\\n---\\n- 2026-11-02 | two | done | y\\n"),
    frontOwner: n("owner", "---\\n- a\\n---\\n- b\\n"),
    notFront: n("owner", "- a\\n---\\n- b\\n"),
    indentedTable: n("ideas", "    | Date | Idea | Status |\\n    |---|---|---|\\n    | 2026-11-01 | one | parked |\\n"),
    indentedBullet: n("rules", "    - code\\n\\t- tab\\n- real\\n"),
    realTable: n("ideas", "   | Date | Idea | Status |\\n   |---|---|---|\\n   | 2026-11-01 | one | parked |\\n")
  };
}""",
    )
    assert out == {
        "noStatusHeader": 0,
        "commentTable": 0,
        "commentBullet": 1,
        "commentOpen": 0,
        "front": 1,
        "frontOwner": 1,
        "notFront": 2,
        "indentedTable": 0,
        "indentedBullet": 1,
        "realTable": 1,
    }


def test_a_comment_opener_that_is_not_a_comment_block_hides_nothing(tmp_path):
    out = eval_in_model(
        tmp_path,
        """() => {
  const items = (k, t) => parseDoc(k, t).lines.filter(l => l.type === "item").length;
  const repro = "# Ideas\\n\\nTip: write `<!--` to start a note.\\n\\n| Date | Idea | Status |\\n|---|---|---|\\n| 2026-11-01 | one | parked |\\n";
  const d = parseDoc("ideas", repro), nx = appendItem(d, { title: "two", date: "2026-12-01" });
  return {
    repro: items("ideas", repro), added: nx !== d, text: serializeDoc(nx),
    midLine: items("owner", "- 2026-11-01  a <!-- b\\n- 2026-11-02  c\\n"),
    indented: items("owner", "    <!-- code\\n- 2026-11-02  c\\n"),
    sameLine: items("owner", "<!-- x --> y\\n- 2026-11-02  c\\n"),
    realOpen: items("owner", "  <!-- x\\n- 2026-11-02  c\\n"),
    realClosed: items("owner", "  <!-- x\\n- 2026-11-02  c\\n-->\\n- 2026-11-03  d\\n")
  };
}""",
    )
    assert out["repro"] == 1 and out["added"]
    assert out["text"].endswith("| 2026-11-01 | one | parked |\n| 2026-12-01 | two | parked |\n")
    assert (out["midLine"], out["indented"], out["sameLine"]) == (2, 1, 1)
    assert (out["realOpen"], out["realClosed"]) == (0, 1)


def test_an_inline_comment_or_unreadable_row_does_not_cut_the_table_short(tmp_path):
    out = eval_in_model(
        tmp_path,
        """() => {
  const head = "| Date | Idea | Status |\\n|---|---|---|\\n";
  const a = head + "| 2026-11-01 | a | parked |\\n| 2026-11-02 | b <!-- why --> | done |\\n| 2026-11-03 | c | parked |\\n";
  const b = head + "| 2026-11-01 | a | parked |\\n| 2026-11-02 | no closing pipe\\n| 2026-11-03 | c | parked |\\nafter\\n";
  const run = t => { const d = parseDoc("ideas", t), nx = appendItem(d, { title: "new", date: "2026-12-01" });
    return { n: d.lines.filter(l => l.type === "item").length, out: serializeDoc(nx) }; };
  return { a: run(a), b: run(b), aText: a, bText: b };
}""",
    )
    assert out["a"]["n"] == 3
    assert out["a"]["out"] == out["aText"] + "| 2026-12-01 | new | parked |\n"
    assert out["b"]["n"] == 2
    assert out["b"]["out"] == out["bText"].replace("after\n", "| 2026-12-01 | new | parked |\nafter\n")


APPEND_ENDINGS = [
    "x\r\n- \r",
    "x\n- \r",
    "x\r\ny\r\n- a\u2028",
    "x\n- a\u0085",
    "x\r\n- a\x0b",
    "x\r\n- a\x0c",
    "x\r\n- a\x1c",
    "x\r\n- a\u2029",
    "x\r\n- 2026-11-01  y",
    "x\r\n",
    "",
]


def test_append_to_a_last_line_that_already_ends_in_a_break_adds_one_line_for_python(tmp_path):
    out = eval_in_model(
        tmp_path,
        "() => "
        + json.dumps(APPEND_ENDINGS)
        + ".map(t => { const d = parseDoc('owner', t), nx = appendItem(d, { text: 'new', date: '2026-12-01' }); return { t, out: nx === d ? null : serializeDoc(nx) }; })",
    )
    for row in out:
        before, after = row["t"], row["out"]
        assert after is not None, before
        assert after.startswith(before), (before, after)  # the original bytes stay a prefix
        assert len(after.splitlines()) == len(before.splitlines()) + 1, (before, after)
        assert after.splitlines()[-1].startswith("- 2026-12-01") and after.splitlines()[:-1] == before.splitlines()
    byt = {r["t"]: r["out"] for r in out}
    assert byt["x\r\n- \r"] == 'x\r\n- \r\n- 2026-12-01  "new"\r\n'
    assert byt["x\r\ny\r\n- a\u2028"] == 'x\r\ny\r\n- a\u2028- 2026-12-01  "new"\r\n'


def test_long_runs_of_word_characters_are_not_scanned_for_paths(tmp_path):
    node, _ = node_env()
    src = re.search(r"const PATHLIKE = .*?\nfunction richText\(text\) \{.*?\n\}\n", PAGE, re.DOTALL).group(0)
    (tmp_path / "rich.js").write_text(
        "const vm = require('vm');\n"
        "const ctx = vm.createContext({ document: { createDocumentFragment: () => ({ n: 0, append(x) { this.n += String(x).length; } }) }, ltr: x => x });\n"
        "vm.runInContext(" + json.dumps(src) + " + ';globalThis.richText = richText;', ctx);\n"
        "const res = {};\n"
        "for (const [k, text] of Object.entries({ word: 'a'.repeat(100000), path: 'a/'.repeat(50000), dots: '.'.repeat(100000), short: 'x'.repeat(2000) + '/y', mixed: 'a'.repeat(2000) + ' C:\\\\Users\\\\x\\\\y' })) {\n"
        "  const t0 = Date.now(); const f = ctx.richText(text); res[k] = { ms: Date.now() - t0, n: f.n, len: text.length };\n"
        "}\n"
        "console.log(JSON.stringify(res));\n",
        encoding="utf-8",
    )
    p = subprocess.run(
        [node, str(tmp_path / "rich.js")], capture_output=True, text=True, encoding="utf-8", timeout=60, check=False
    )
    assert p.returncode == 0, p.stderr
    res = json.loads(p.stdout)
    assert all(r["ms"] < 500 for r in res.values()), res
    assert all(r["n"] == r["len"] for r in res.values()), res  # every character is still shown


def test_new_entries_always_start_with_dash_space(tmp_path):
    out = eval_in_model(
        tmp_path,
        """() => ["* 2026-11-01  star\\n", "2026-11-01  bare\\n", "-\\t2026-11-01  tab\\n", "- 2026-11-01  dash\\n", ""].flatMap(text =>
  ["rules", "owner", "lessons"].map(kind => {
    const nx = appendItem(parseDoc(kind, text), { text: "New", date: "2026-12-01" });
    return nx.lines[nx.added].raw;
  }))""",
    )
    assert len(out) == 15 and all(x.startswith("- 2026-12-01") for x in out), out
    assert all(x.startswith("- ") for x in out)


# ---- browser flows: line endings, messages, locking, refusals, layout ----

BROWSER_JS = """
const { chromium } = require("playwright");
const fs = require("fs");
const [,, url, dir, scenario, lang, ...extra] = process.argv;
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const errors = [], dialogs = [];
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", e => errors.push(String(e)));
  page.on("dialog", d => { dialogs.push(d.message()); d.dismiss(); });
  await page.goto(url);
  await page.evaluate(l => localStorage.setItem("maestro-lang", l), lang || "en");
  const out = { scenario };
  const gotoTab = async tab => { await page.goto(url + "#" + tab); await page.reload(); };
  const ideas = page.locator('[data-file="ideas.md"]');
  const msgOf = async loc => ({ cls: await loc.locator(":scope > div > .msg").first().getAttribute("class"), text: (await loc.locator(":scope > div > .msg").first().textContent()) });
  const card = (loc, text) => loc.locator(".idea", { hasText: text });
  const gate = () => { let release; const p = new Promise(r => (release = r)); return { p, release }; };
  if (scenario === "status_click") {
    await gotoTab("ideas");
    await ideas.locator(".idea").first().waitFor();
    if (extra[0] === "filtered") {
      await ideas.locator("[data-filter=parked]").click();
      out.shown = await ideas.locator(".idea h3").allTextContents();
    }
    await card(ideas, extra[1] || "Second").locator("[data-status=done]").click();
    await ideas.locator(":scope > div > .msg.ok, :scope > div > .msg.bad").first().waitFor();
    out.msg = await msgOf(ideas);
    out.notes = await ideas.locator("text=Windows line endings").count();
  }
  if (scenario === "conflict") {
    await gotoTab("ideas");
    await ideas.locator(".idea").first().waitFor();
    fs.appendFileSync(dir + "/ideas.md", "| 2026-11-09 | Written underneath | parked | n |\\r\\n");
    out.cardsBefore = await card(ideas, "Written underneath").count();
    await card(ideas, "Second").locator("[data-status=done]").click();
    await ideas.locator(":scope > div > .msg.bad").first().waitFor();
    out.msg = await msgOf(ideas);
    /* the conflict handler reloads the file: what changed on disk shows up as a card without any other action */
    await card(ideas, "Written underneath").waitFor({ timeout: 3000 }).catch(() => {});
    out.cardsAfter = await card(ideas, "Written underneath").count();
    out.backups = fs.existsSync(dir + "/backups") ? fs.readdirSync(dir + "/backups").length : 0;
  }
  if (scenario === "verify_mismatch") {
    await gotoTab("ideas");
    await ideas.locator(".idea").first().waitFor();
    let put = false;
    await page.route("**/api/file**", async route => {
      if (route.request().method() === "PUT") { put = true; return route.continue(); }
      if (!put) return route.continue();
      const r = await route.fetch(); const j = await r.json(); j.text += "tamper\\n"; route.fulfill({ response: r, json: j });
    });
    await card(ideas, "Second").locator("[data-status=done]").click();
    await ideas.locator(":scope > div > .msg.ok, :scope > div > .msg.bad").first().waitFor();
    out.msg = await msgOf(ideas);
  }
  if (scenario === "crlf_editor") {
    await gotoTab("ideas");
    await ideas.locator("[data-act=text]").click();
    const area = ideas.locator("textarea");
    await area.waitFor();
    const box = ideas.locator("textarea").locator("xpath=..");
    out.openMsg = await box.locator(".msg").textContent();
    out.saveDisabledAtOpen = await box.getByRole("button").first().isDisabled();
    await area.click();
    await page.keyboard.press("Control+End");
    await page.keyboard.type("tail");
    out.dirtyMsg = await box.locator(".msg").textContent();
    await box.getByRole("button").first().click();
    await box.locator(".msg.ok").waitFor();
    out.savedMsg = await box.locator(".msg").textContent();
  }
  if (scenario === "mixed_editor") {
    await gotoTab("ideas");
    await ideas.locator("[data-act=text]").click();
    const area = ideas.locator("textarea");
    await area.waitFor();
    const box = area.locator("xpath=..");
    out.noteAtOpen = await box.locator("[data-eol-note]").textContent();
    await area.click();
    await page.keyboard.press("Control+End");
    await page.keyboard.type("tail");
    await box.getByRole("button").first().click();
    await box.locator(".msg.ok").waitFor();
    out.savedMsg = await box.locator(".msg").textContent();
    out.noteAfter = await box.locator("[data-eol-note]").textContent();
  }
  if (scenario === "add_idea") {
    await gotoTab("ideas");
    await ideas.locator("[data-act=add]").first().waitFor();
    await page.waitForTimeout(200);
    out.cardsBefore = await ideas.locator(".idea").count();
    out.emptyBefore = await ideas.locator(".empty").count();
    await ideas.locator("[data-act=add]").first().click();
    await ideas.locator("form input[name=title]").fill("Fresh idea");
    await ideas.locator("form button[type=submit]").click();
    await ideas.locator(":scope > div > .msg.ok, :scope > div > .msg.bad").first().waitFor();
    out.msg = await msgOf(ideas);
    out.cardsAfter = await ideas.locator(".idea").count();
  }
  if (scenario === "lock") {
    await gotoTab("ideas");
    await ideas.locator(".idea").first().waitFor();
    await ideas.locator("[data-act=text]").click();
    const area = ideas.locator("textarea");
    await area.waitFor();
    const g = gate(); let puts = 0;
    await page.route("**/api/file", async route => { if (route.request().method() === "PUT") { puts++; await g.p; } route.continue(); });
    if (extra[0] === "dirty") {
      await area.click(); await page.keyboard.press("Control+End"); await page.keyboard.type("MY NOTE");
      await card(ideas, "Second").locator("[data-status=done]").click();
      await page.waitForTimeout(300);
      out.puts = puts; out.value = await area.inputValue(); out.dialogs = dialogs.slice();
    } else if (extra[0] === "own") {
      await area.click(); await page.keyboard.press("Control+End"); await page.keyboard.type("ABC");
      const box = area.locator("xpath=..");
      await box.getByRole("button").first().click();
      await page.waitForTimeout(300);
      out.disabledDuring = await area.isDisabled();
      await page.keyboard.type("LOST?");
      g.release();
      await box.locator(".msg.ok").waitFor();
      await page.waitForTimeout(300);
      out.value = await area.inputValue();
      out.msg = await box.locator(".msg").textContent();
      out.dirtyAfter = await box.locator(".msg.warn").count();
    } else {
      await card(ideas, "Second").locator("[data-status=done]").click();
      await page.waitForTimeout(300);
      out.disabledDuring = await area.isDisabled();
      await area.focus({ timeout: 500 }).catch(() => {});
      await page.keyboard.type("LOST?");
      out.valueDuring = await area.inputValue();
      g.release();
      await ideas.locator(":scope > div > .msg.ok").first().waitFor();
      out.valueAfter = await ideas.locator("textarea").inputValue();
      out.enabledAfter = await ideas.locator("textarea").isEnabled();
    }
    out.puts = puts; out.dialogs = dialogs.slice();
  }
  if (scenario === "append_refused") {
    await gotoTab("ideas");
    await ideas.locator("[data-act=add]").first().waitFor();
    let puts = 0;
    await page.route("**/api/file", route => { if (route.request().method() === "PUT") puts++; route.continue(); });
    await ideas.locator("[data-act=add]").first().click();
    await ideas.locator("form input[name=title]").fill("Fresh idea");
    await ideas.locator("form button[type=submit]").click();
    await ideas.locator(":scope > div > .msg.bad").first().waitFor();
    out.msg = await msgOf(ideas); out.puts = puts;
    out.formOpen = await ideas.locator("form").count();
  }
  if (scenario === "rules_layout") {
    await gotoTab("rules");
    const rules = page.locator('[data-file="rules.md"]');
    await rules.locator(".sech").first().waitFor();
    out.heads = await rules.locator(".sech").evaluateAll(els => els.map(el => {
      const cs = getComputedStyle(el), b = el.querySelector("bdi"), r = b.getBoundingClientRect(), c = el.getBoundingClientRect();
      return { text: b.textContent, align: cs.textAlign, dir: cs.direction, bdiDir: b.getAttribute("dir"), left: r.left - c.left, right: c.right - r.right, width: c.width };
    }));
    out.raws = await rules.locator(".rawl").evaluateAll(els => els.map(el => ({ text: el.textContent, dir: el.getAttribute("dir") })));
    if (extra[0]) await page.screenshot({ path: extra[0], fullPage: true });
  }
  if (scenario === "setup_card") {
    await gotoTab("setup");
    await page.locator("#maestro-card").waitFor();
    await page.locator("details > summary").last().waitFor();
    out.card = await page.locator("#maestro-card").innerText();
    out.next = await page.locator("#maestro-card + *").innerText().then(x => x.split("\\n")[0]);
    if (extra[0]) await page.screenshot({ path: extra[0], fullPage: true });
  }
  out.errors = errors.filter(e => !e.includes("409"));
  console.log(JSON.stringify(out));
  await browser.close();
})();
"""

TABLE_CRLF = (
    b"| Date | Idea | Status | Note |\r\n|---|---|---|---|\r\n"
    b"| 2026-11-01 | First | parked | the done list |\r\n"
    b"| 2026-11-02 | Second parked idea | parked | note |\r\n"
    b"| 2026-11-03 | Third | rejected | done before |\r\n"
)


def browse(served, tmp_path, scenario, *extra, lang="en"):
    node, env = playwright_env()
    url, data = served
    return run_node(node, env, tmp_path, "browse.js", BROWSER_JS, url, str(data), scenario, lang, *extra)


def test_crlf_file_keeps_its_bytes_on_a_status_click(served, tmp_path):
    _, data = served
    (data / "ideas.md").write_bytes(TABLE_CRLF)
    out = browse(served, tmp_path, "status_click")
    assert out["errors"] == [] and out["msg"]["cls"] == "msg ok", out
    expected = TABLE_CRLF.replace(
        b"| 2026-11-02 | Second parked idea | parked | note |", b"| 2026-11-02 | Second parked idea | done | note |"
    )
    assert (data / "ideas.md").read_bytes() == expected
    assert out["notes"] == 0
    # the message names the backup file and does not show a stringified object
    assert "[object" not in out["msg"]["text"]
    backup = next((data / "backups").glob("ideas.md.*.bak"))
    assert backup.name in out["msg"]["text"]
    assert backup.read_bytes() == TABLE_CRLF


def test_text_editor_keeps_crlf_and_does_not_start_dirty(served, tmp_path):
    _, data = served
    (data / "ideas.md").write_bytes(TABLE_CRLF)
    out = browse(served, tmp_path, "crlf_editor")
    assert out["errors"] == []
    assert out["openMsg"].strip() == "" and out["saveDisabledAtOpen"] is True
    assert "Unsaved" in out["dirtyMsg"]
    assert out["savedMsg"].startswith("Saved") and "[object" not in out["savedMsg"] and ".bak" in out["savedMsg"]
    assert (data / "ideas.md").read_bytes() == TABLE_CRLF + b"tail"


def test_status_click_with_a_filter_changes_the_right_line(served, tmp_path):
    _, data = served
    text = (
        "| Date | Idea | Status |\n|---|---|---|\n| 2026-11-01 | A-parked | parked |\n| 2026-11-02 | B-done | done |\n"
        "| 2026-11-03 | C-rejected | rejected |\n| 2026-11-04 | D-parked | parked |\n"
    )
    (data / "ideas.md").write_text(text, encoding="utf-8")
    out = browse(served, tmp_path, "status_click", "filtered", "D-parked")
    assert out["shown"] == ["D-parked", "A-parked"], out
    assert out["msg"]["cls"] == "msg ok"
    assert (data / "ideas.md").read_text(encoding="utf-8") == text.replace(
        "| 2026-11-04 | D-parked | parked |", "| 2026-11-04 | D-parked | done |"
    )


def test_conflict_on_a_status_click_writes_nothing(served, tmp_path):
    _, data = served
    (data / "ideas.md").write_bytes(TABLE_CRLF)
    out = browse(served, tmp_path, "conflict")
    assert out["msg"]["cls"] == "msg bad" and "changed on disk" in out["msg"]["text"]
    extra_row = b"| 2026-11-09 | Written underneath | parked | n |\r\n"
    assert (data / "ideas.md").read_bytes() == TABLE_CRLF + extra_row
    assert out["backups"] == 0
    # the 409 branch reloads: the row written underneath is on the page now, though nothing else was clicked
    assert out["cardsBefore"] == 0 and out["cardsAfter"] == 1


def test_a_save_over_mixed_line_endings_says_so_before_and_after(served, tmp_path):
    _, data = served
    mixed = b"| Date | Idea | Status |\r\n|---|---|---|\n| 2026-11-01 | One | parked |\r\n| 2026-11-02 | Two | done |\nlone\rcr\n"
    (data / "ideas.md").write_bytes(mixed)
    out = browse(served, tmp_path, "mixed_editor")
    assert out["errors"] == []
    assert "mixes line endings" in out["noteAtOpen"]
    assert "unified" in out["savedMsg"] and out["savedMsg"].startswith("Saved")
    assert out["noteAfter"] == ""
    # LF is the majority (three lines against two), so every ending is LF now and the lone CR is a line break of its own
    assert (data / "ideas.md").read_bytes() == mixed.replace(b"\r\n", b"\n").replace(b"\r", b"\n") + b"tail"


def test_a_clean_file_shows_no_line_ending_note(served, tmp_path):
    _, data = served
    (data / "ideas.md").write_bytes(TABLE_CRLF)
    out = browse(served, tmp_path, "mixed_editor")
    assert out["noteAtOpen"] == "" and "unified" not in out["savedMsg"]


def test_a_comment_marker_in_prose_does_not_hide_the_ideas(served, tmp_path):
    _, data = served
    text = "# Ideas\n\nTip: write `<!--` to start a note.\n\n| Date | Idea | Status |\n|---|---|---|\n| 2026-11-01 | one | parked |\n"
    (data / "ideas.md").write_text(text, encoding="utf-8")
    out = browse(served, tmp_path, "add_idea")
    assert out["errors"] == [] and out["emptyBefore"] == 0
    assert out["cardsBefore"] == 1 and out["msg"]["cls"] == "msg ok", out
    assert out["cardsAfter"] == 2
    new = (data / "ideas.md").read_text(encoding="utf-8")
    assert new.startswith(text) and new.count("\n") == text.count("\n") + 1 and "| Fresh idea |" in new.splitlines()[-1]


def test_a_reload_that_differs_from_what_was_sent_is_not_reported_as_saved(served, tmp_path):
    _, data = served
    (data / "ideas.md").write_bytes(TABLE_CRLF)
    out = browse(served, tmp_path, "verify_mismatch")
    assert out["msg"]["cls"] == "msg bad", out
    assert out["msg"]["text"].startswith("The save was sent, but what is on disk differs")
    assert "[object" not in out["msg"]["text"] and ".bak" in out["msg"]["text"]
    assert not out["msg"]["text"].startswith("Saved")


def test_text_editor_is_locked_during_a_save_and_unsaved_typing_is_kept(served, tmp_path):
    _, data = served
    (data / "ideas.md").write_bytes(TABLE_CRLF)
    out = browse(served, tmp_path, "lock")
    assert out["disabledDuring"] is True and out["valueDuring"].count("LOST?") == 0
    assert out["valueAfter"].count("LOST?") == 0 and out["enabledAfter"] is True
    # typing first, then a structured click: the page asks, the answer is no, and nothing is sent or lost
    (data / "ideas.md").write_bytes(TABLE_CRLF)
    out = browse(served, tmp_path, "lock", "dirty")
    assert out["puts"] == 0 and out["value"].endswith("MY NOTE") and len(out["dialogs"]) == 1
    # the editor's own save: what was typed after the click is neither sent nor marked as saved
    (data / "ideas.md").write_bytes(TABLE_CRLF)
    out = browse(served, tmp_path, "lock", "own")
    assert out["disabledDuring"] is True and "LOST?" not in out["value"] and out["dirtyAfter"] == 0
    assert (data / "ideas.md").read_bytes() == TABLE_CRLF + b"ABC"


def test_append_inside_an_open_code_fence_is_refused_visibly(served, tmp_path):
    _, data = served
    text = b"- 2026-11-01 | one | parked | x\n```\nnot closed\n"
    (data / "ideas.md").write_bytes(text)
    out = browse(served, tmp_path, "append_refused")
    assert out["msg"]["cls"] == "msg bad" and "Nothing was added" in out["msg"]["text"]
    assert out["puts"] == 0 and out["formOpen"] == 1
    assert (data / "ideas.md").read_bytes() == text


RULES_SAMPLE = (
    "# Working rules\n\n## Models\n\n- Use the cheap model for lookups.\n\n## قواعد المراجعة\n\n"
    "| Seat | Looks at |\n|---|---|\n| a | b |\n\n```text\n# not a heading\n```\n"
)


def test_rules_headings_align_to_the_interface_start_in_arabic(served, tmp_path):
    _, data = served
    (data / "rules.md").write_text(RULES_SAMPLE, encoding="utf-8")
    out = browse(served, tmp_path, "rules_layout", lang="ar")
    assert out["errors"] == []
    heads = {h["text"]: h for h in out["heads"]}
    assert set(heads) == {"Working rules", "Models", "قواعد المراجعة"}, heads
    for h in heads.values():
        assert h["align"] in ("start", "right") and h["dir"] == "rtl" and h["bdiDir"] == "auto"
        # flush with the right edge (the start side of the Arabic page), not the left one
        assert h["right"] < 2 and h["left"] > h["width"] / 2, h
    assert all(r["dir"] == "auto" for r in out["raws"])
    assert any("not a heading" in r["text"] for r in out["raws"])


def test_setup_page_says_who_sits_above_the_agents(served, tmp_path):
    out = browse(served, tmp_path, "setup_card", lang="ar")
    assert out["errors"] == []
    assert "المايسترو (الجلسة الرئيسية)" in out["card"]
    assert "الخطة والتوزيع والحكم على النتيجة بييجوا من الجلسة نفسها" in out["card"]
    assert "المنفّذين المرفقين" in out["next"]
    en = browse(served, tmp_path, "setup_card", lang="en")
    assert "Maestro (the main session)" in en["card"] and "strongest model" in en["card"]
    assert "Bundled agents" in en["next"] or "agents" in en["next"].lower()
