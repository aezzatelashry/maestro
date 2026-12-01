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
    root = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, check=False).stdout.strip()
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
    p = subprocess.run([node, str(script), *args], capture_output=True, text=True, timeout=120, env=env, check=False)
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
