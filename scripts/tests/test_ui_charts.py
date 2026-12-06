"""Stage 3 of the control page: spend charts, grouped inventory with search, and no overflow in narrow windows."""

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
LONG_PATH = "C:\\Users\\Jane Doe\\AppData\\Roaming\\" + "very-long-folder-name-without-any-break\\" * 3 + "file.md"
LONG_WORD = "x" * 150
ROUTES = ("today", "usage", "ideas", "rules", "setup")


def test_page_builds_svg_in_the_svg_namespace_without_inline_styles():
    assert "createElementNS" in PAGE and "function s(tag, attrs" in PAGE
    start = PAGE.index("/* ---- Charts")
    end = PAGE.index("/* ---- Spend ---- */")
    chart_code = PAGE[start:end]
    assert "style:" not in chart_code and ".style." not in chart_code and '"style"' not in chart_code
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", chart_code), "colours belong in the CSS tokens"
    assert 'role: "img"' in chart_code and "aria-label" in chart_code


def test_chart_colours_exist_in_both_themes():
    assert PAGE.count("--c1:") == 2


def write_ledger(data, weeks=5, models=("haiku", "sonnet", "opus")):
    rows, n = [], 0
    base = dt.datetime(2026, 10, 5, 9, tzinfo=dt.timezone.utc)
    for wk in range(weeks):
        for i in range(3):
            n += 1
            rows.append(
                {
                    "ts": (base + dt.timedelta(weeks=wk, days=i)).isoformat(timespec="seconds"),
                    "model": models[(wk + i) % len(models)],
                    "role": "builder",
                    "kind": "code",
                    "tokens": 1000 * n,
                    "duration_ms": 5000,
                    "outcome": ("pass", "rework", "unrated")[n % 3],
                    "task": f"task {n}",
                    "agent_id": f"ag-{n}",
                    "session_id": f"s{wk}",
                }
            )
    (data / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return rows


def write_rows(data, specs):
    """specs: (iso timestamp, tokens) pairs, one model, written in order."""
    rows = [
        {
            "ts": ts,
            "model": "sonnet",
            "role": "builder",
            "kind": "code",
            "tokens": tokens,
            "duration_ms": 1000,
            "outcome": "pass",
            "task": f"task {i}",
            "agent_id": f"ag-{i}",
            "session_id": "s0",
        }
        for i, (ts, tokens) in enumerate(specs)
    ]
    (data / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return rows


def write_inventory(home):
    claude = home / ".claude"
    names = ["acme-agent-hook", "example-proxy", "alpha-lib", "docs-helper", "plan-kit", "long-" + "n" * 90]
    for i, name in enumerate(names):
        folder = claude / "plugins" / "synced" / "mkt" / name
        (folder / ".claude-plugin").mkdir(parents=True)
        (folder / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": name}), encoding="utf-8")
        skill = folder / "skills" / "s0"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            f"---\nname: {name}-skill\ndescription: does things\n---\nb\n", encoding="utf-8"
        )
        if i == 1:
            (folder / ".mcp.json").write_text(json.dumps({"mcpServers": {"example-proxy": {}}}), encoding="utf-8")
    # an old generation copy of alpha-lib: the newest generation wins and the page shows the old copy count
    (claude / "plugins" / "synced" / "mkt" / "alpha-lib~g2").mkdir()
    old = claude / "plugins" / "synced" / "mkt" / "alpha-lib~g2"
    (old / ".claude-plugin").mkdir()
    (old / ".claude-plugin" / "plugin.json").write_text('{"name":"alpha-lib"}', encoding="utf-8")
    (old / "skills" / "s0").mkdir(parents=True)
    (old / "skills" / "s0" / "SKILL.md").write_text(
        "---\nname: alpha-lib-skill\ndescription: d\n---\nb\n", encoding="utf-8"
    )
    (claude / "settings.json").write_text(json.dumps({"enabledPlugins": {"plan-kit@synced": False}}), encoding="utf-8")


@pytest.fixture
def make_server(tmp_path, monkeypatch):
    started = []

    def make(ledger="rich", inventory=True):
        data, home = tmp_path / "data", tmp_path / "home"
        data.mkdir(exist_ok=True)
        home.mkdir(exist_ok=True)
        monkeypatch.setenv("MAESTRO_HOME", str(data))
        monkeypatch.setenv("HOME", str(home))
        monkeypatch.setenv("USERPROFILE", str(home))
        (data / "rules.md").write_text(
            f"# rules\n\n- 2026-11-20  Keep the library at {LONG_PATH}\n- {LONG_WORD}\n\n| model | use |\n|---|---|\n| small | {LONG_PATH} |\n",
            encoding="utf-8",
        )
        (data / "ideas.md").write_text(
            f"# ideas\n\n| d | p | idea | src | st | note |\n|---|---|---|---|---|---|\n| 2026-11-01 | demo | {LONG_PATH} | council | parked | n |\n",
            encoding="utf-8",
        )
        rows = None
        if ledger == "rich":
            rows = write_ledger(data)
        elif ledger == "one":
            rows = write_ledger(data, weeks=1)[:1]
            (data / "ledger.jsonl").write_text(json.dumps(rows[0]) + "\n", encoding="utf-8")
        elif ledger == "far_apart":  # two data weeks, twenty weeks between them: the 12-week window holds one
            rows = write_rows(data, [("2026-05-04T09:00:00+00:00", 700), ("2026-09-21T09:00:00+00:00", 900)])
        elif ledger == "all_zero":  # rows exist in four weeks but none has tokens
            rows = write_rows(data, [(f"2026-10-{d:02d}T09:00:00+00:00", 0) for d in (5, 12, 19, 26)])
        elif ledger == "zero_and_one":  # zero rows in three weeks, tokens in one
            rows = write_rows(
                data,
                [
                    ("2026-10-05T09:00:00+00:00", 0),
                    ("2026-10-12T09:00:00+00:00", 0),
                    ("2026-10-19T09:00:00+00:00", 0),
                    ("2026-10-26T09:00:00+00:00", 1234),
                ],
            )
        elif ledger == "one_week_many":  # more rows than the page receives, all in one week
            rows = write_rows(data, [(f"2026-10-{5 + i % 5:02d}T{i % 24:02d}:00:00+00:00", 10 + i) for i in range(560)])
        elif ledger == "blank":
            (data / "ledger.jsonl").write_text("", encoding="utf-8")
        if inventory:
            write_inventory(home)
        server, url = ui.make_server(0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        started.append(server)
        return url, rows

    yield make
    for server in started:
        server.shutdown()
        server.server_close()


RUNNER = r"""
const { chromium } = require("playwright");
const [url, scenario] = process.argv.slice(2);
const OVER = () => {
  const vw = document.documentElement.clientWidth, out = [];
  const clipped = el => { for (let p = el.parentElement; p && p !== document.body && p !== document.documentElement; p = p.parentElement) { const o = getComputedStyle(p).overflowX; if (o === "auto" || o === "hidden" || o === "scroll") return true; } return false; };
  for (const el of document.querySelectorAll("body *")) {
    if (el.closest(".skip") || (el.closest("svg") && el.tagName !== "svg")) continue;
    const r = el.getBoundingClientRect();
    if ((!r.width && !r.height) || getComputedStyle(el).display === "none") continue;
    if ((r.left < -0.5 || r.right > vw + 0.5) && !clipped(el)) out.push(el.tagName + "." + el.className + " " + Math.round(r.left) + ".." + Math.round(r.right));
  }
  return { scrollWidth: document.documentElement.scrollWidth, vw, out: out.slice(0, 5) };
};
async function open(page, route, lang) {
  await page.goto(url);
  await page.evaluate(l => localStorage.setItem("maestro-lang", l), lang);
  await page.goto(url + "#" + route);
  await page.reload();
  await page.waitForFunction(() => document.querySelector("main").children.length > 1 && !document.querySelector(".sk"), null, { timeout: 30000 });
  await page.waitForTimeout(250);
}
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const errors = [];
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", e => errors.push(String(e)));
  const out = {};
  if (scenario === "usage") {
    await open(page, "usage", "en");
    await page.waitForSelector(".chart svg, .empty, .one", { timeout: 10000 }).catch(() => {});
    out.svgs = await page.locator("main .chart svg").count();
    out.labelled = await page.locator("main .chart svg[role=img][aria-label]").count();
    out.bars = await page.evaluate(() => [...document.querySelectorAll(".charts .chart")].map(c => c.querySelectorAll("path.bar").length));
    out.one = await page.evaluate(() => [...document.querySelectorAll(".one .n")].map(n => n.textContent));
    out.sections = await page.evaluate(() => [...document.querySelectorAll(".charts section")].map(s => s.textContent));
    out.empty = await page.evaluate(() => { const e = document.querySelector(".empty"); return e ? e.textContent : null; });
    out.tables = await page.locator("main table").count();
    out.coverage = await page.locator("section[aria-label='Fable coverage']").count();
  } else if (scenario === "search") {
    await open(page, "setup", "en");
    const vis = () => page.evaluate(() => [...document.querySelectorAll(".ig .it")].filter(li => li.getClientRects().length).length);
    out.total = await page.locator(".ig .it").count();
    out.groups = await page.locator("details.ig").count();
    out.openBefore = await page.locator("details.ig[open]").count();
    out.offGroup = await page.locator("details.ig.off").count();
    await page.fill("input[type=search][aria-label^='Search by']", "alpha");
    out.alpha = await vis();
    out.alphaOpen = await page.locator("details.ig[open]").count();
    out.alphaHiddenGroups = await page.locator("details.ig[hidden]").count();
    await page.fill("input[type=search][aria-label^='Search by']", "zzzz-nothing");
    out.noneVisible = await vis();
    out.noMatchShown = await page.evaluate(() => [...document.querySelectorAll("p.mute")].some(p => p.textContent.includes("Nothing matches") && !p.hidden));
    await page.click("button:has-text('Clear')");
    out.afterClear = await vis();
    out.openAfter = await page.locator("details.ig[open]").count();
    out.value = await page.inputValue("input[type=search][aria-label^='Search by']");
    await page.fill("input[type=search][aria-label^='Search by']", "ALPHA");
    out.upper = await vis();
    out.oldCopies = await page.evaluate(() => document.querySelector("main").textContent.includes("old copies"));
  } else if (scenario === "console") {
    for (const lang of ["ar", "en"]) for (const route of ["today", "usage", "ideas", "rules", "setup"]) await open(page, route, lang);
    out.visited = 10;
  } else if (scenario === "overflow") {
    out.bad = [];
    for (const lang of ["ar", "en"]) for (const route of ["today", "usage", "ideas", "rules", "setup"]) for (const w of [760, 1050, 1280]) {
      await page.setViewportSize({ width: w, height: 900 });
      await open(page, route, lang);
      await page.evaluate(() => document.querySelectorAll("details").forEach(d => { d.open = true; }));
      await page.waitForTimeout(150);
      const r = await page.evaluate(OVER);
      if (r.scrollWidth > r.vw || r.out.length) out.bad.push([lang, route, w, r]);
    }
  }
  out.errors = errors;
  console.log(JSON.stringify(out));
  await browser.close();
})();
"""


def browse(url, scenario, tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    root = npm_root_global()
    if not root or not (Path(root) / "playwright").exists():
        pytest.skip("the node playwright module is not installed (npm root -g)")
    script = tmp_path / "charts_runner.js"
    script.write_text(RUNNER, encoding="utf-8")
    env = {**os.environ, "NODE_PATH": root, "HOME": REAL_HOME}
    p = subprocess.run(
        [node, str(script), url, scenario],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=240,
        env=env,
        check=False,
    )
    if p.returncode != 0 and "Executable doesn't exist" in p.stderr:
        pytest.skip("playwright has no browser installed")
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout.strip().splitlines()[-1])


def test_rich_ledger_draws_both_charts_with_the_right_number_of_bars(make_server, tmp_path):
    url, rows = make_server("rich")
    out = browse(url, "usage", tmp_path)
    weeks = {dt.datetime.fromisoformat(r["ts"]).isocalendar()[:2] for r in rows}
    models = {r["model"] for r in rows}
    assert out["errors"] == []
    assert out["svgs"] == 2 and out["labelled"] == 2
    assert out["bars"] == [len(models), len(weeks)]
    assert out["one"] == []
    assert out["tables"] >= 3  # by kind, rows, and the weekly numbers kept as a table
    assert out["coverage"] == 1


def test_one_row_draws_no_chart_only_the_number(make_server, tmp_path):
    url, rows = make_server("one")
    out = browse(url, "usage", tmp_path)
    assert out["errors"] == []
    assert out["svgs"] == 0
    assert out["one"] == [f"{rows[0]['tokens']:,}"] * 2  # one model, one week: a number and a sentence each


def week_section(out):
    return next((x for x in out["sections"] if x.startswith("Tokens per week")), None)


def test_week_chart_caption_says_the_weeks_are_in_utc(make_server, tmp_path):
    url, _ = make_server("rich")
    out = browse(url, "usage", tmp_path)
    assert "ISO weeks in UTC" in week_section(out)
    assert PAGE.count("ISO weeks in UTC") == 1 and PAGE.count("أسابيع ISO بتوقيت UTC") == 1


def test_two_data_weeks_too_far_apart_for_the_window_show_the_number_not_an_empty_chart(make_server, tmp_path):
    url, _ = make_server("far_apart")
    out = browse(url, "usage", tmp_path)
    assert out["errors"] == []
    assert out["svgs"] == 0 and out["one"] == ["1,600", "900"], out
    text = week_section(out)
    assert text is not None and "900" in text and "Older weeks are outside the chart" in text


def test_rows_without_tokens_are_not_data_weeks(make_server, tmp_path):
    url, _ = make_server("all_zero")
    out = browse(url, "usage", tmp_path)
    assert out["errors"] == []
    assert week_section(out) is None and out["svgs"] == 0 and out["bars"] == []
    url, _ = make_server("zero_and_one", inventory=False)
    out = browse(url, "usage", tmp_path)
    assert out["bars"] == [] and out["svgs"] == 0 and out["one"] == ["1,234", "1,234"]
    assert "1,234" in week_section(out) and "All the logged work falls in one week" in week_section(out)


def test_the_single_week_sentence_carries_the_latest_rows_note(make_server, tmp_path):
    url, rows = make_server("one_week_many")
    out = browse(url, "usage", tmp_path)
    assert len(rows) > 500
    text = week_section(out)
    assert out["svgs"] == 0 and "All the logged work falls in one week" in text
    assert "latest 500 rows" in text


def test_missing_and_blank_ledgers_show_the_empty_state_without_digits(make_server, tmp_path):
    for kind in ("missing", "blank"):
        url, _ = make_server(kind, inventory=False)
        out = browse(url, "usage", tmp_path)
        assert out["errors"] == [], kind
        assert out["svgs"] == 0 and out["one"] == [], kind
        assert out["empty"] and not re.search(r"[0-9]", out["empty"]), (kind, out["empty"])


def test_inventory_search_filters_opens_groups_and_clears(make_server, tmp_path):
    url, _ = make_server("rich")
    out = browse(url, "search", tmp_path)
    assert out["errors"] == []
    assert out["groups"] >= 2 and out["offGroup"] == 1
    assert out["openBefore"] == 0
    assert out["alpha"] == 1 and out["alphaOpen"] == 1 and out["alphaHiddenGroups"] == out["groups"] - 1
    assert out["noneVisible"] == 0 and out["noMatchShown"] is True
    assert out["afterClear"] == out["total"] and out["openAfter"] == 0 and out["value"] == ""
    assert out["upper"] == 1  # case-insensitive
    assert out["oldCopies"] is True


def test_no_console_errors_on_any_route_in_both_languages(make_server, tmp_path):
    url, _ = make_server("rich")
    out = browse(url, "console", tmp_path)
    assert out["errors"] == [] and out["visited"] == 10


def test_nothing_overflows_the_viewport_with_long_paths(make_server, tmp_path):
    url, _ = make_server("rich")
    out = browse(url, "overflow", tmp_path)
    assert out["errors"] == []
    assert out["bad"] == [], out["bad"]
