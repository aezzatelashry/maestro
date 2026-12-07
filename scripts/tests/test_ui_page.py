"""Static and browser checks of the control page (scripts/ui/index.html)."""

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

REAL_HOME = os.environ.get("HOME", "")  # the fixture points HOME at a fake folder; the browser needs the real one
PAGE = (ui.SCRIPTS / "ui" / "index.html").read_text(encoding="utf-8")
TEMPLATE = ui.ROOT / "skills" / "maestro" / "references" / "templates" / "ideas.md"


def i18n():
    block = re.search(r'<script type="application/json" id="i18n">(.*?)</script>', PAGE, re.DOTALL)
    assert block, "the i18n JSON block is missing"
    return json.loads(block.group(1))


def script_body():
    return re.search(r'<script nonce="__NONCE__">(.*?)</script>', PAGE, re.DOTALL).group(1)


def test_page_has_no_unsafe_or_outbound_constructs():
    for needle in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "eval(",
        "new Function",
        "http://",
        "https://",
        "<link",
        "@import",
        "url(",
    ):
        assert needle not in PAGE, needle
    assert PAGE.count("<script") == 2 and PAGE.count("<style") == 1


def test_both_languages_have_the_same_non_empty_keys():
    d = i18n()
    assert set(d) == {"ar", "en"}
    assert set(d["ar"]) == set(d["en"])
    for lang in d:
        assert all(isinstance(v, str) and v.strip() for v in d[lang].values()), lang


def test_every_key_used_by_the_script_exists():
    keys = set(i18n()["ar"])
    js = script_body()
    used = set(re.findall(r'\b(?:t|tf)\(\s*"([A-Za-z0-9_]+)"', js))
    # keys held in tables (FILES, WARN_KINDS) are written as literals with these prefixes
    used |= set(re.findall(r'"((?:purpose|empty|start|kind|hint)_[a-z0-9_]+)"', js))
    assert used, "no t() calls found"
    assert used <= keys, sorted(used - keys)


def test_empty_state_strings_have_no_digits():
    d = i18n()
    for lang, words in d.items():
        for key, value in words.items():
            if key.startswith("empty_"):
                assert not re.search(r"[0-9٠-٩۰-۹]", value), (lang, key)


def test_routes_and_old_hashes_exist():
    js = script_body()
    for route in ("today", "usage", "ideas", "rules", "setup"):
        assert f'"{route}"' in js
    for old, new in (("status", "setup"), ("seats", "setup"), ("agents", "setup"), ("council", "ideas")):
        assert f'{old}: "{new}"' in js


def test_ideas_template_is_embedded_verbatim():
    assert json.dumps(TEMPLATE.read_text(encoding="utf-8"), ensure_ascii=False) in PAGE


def test_data_strings_are_isolated_and_numbers_are_latin():
    js = script_body()
    assert 'toLocaleString("en-US")' in js and 'dir: "auto"' in js and "bdi" in js
    assert "unicode-bidi:isolate" in PAGE and "overflow-wrap" in PAGE


@pytest.fixture
def server_url(tmp_path, monkeypatch):
    monkeypatch.setenv("MAESTRO_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    server, url = ui.make_server(0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield url
    server.shutdown()
    server.server_close()


NODE_SCRIPT = """
const { chromium } = require("playwright");
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  const errors = [];
  page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
  page.on("pageerror", e => errors.push(String(e)));
  await page.goto(process.argv[2]);
  await page.waitForFunction(() => document.querySelectorAll(".tc").length === 3 && !document.querySelector(".sk"), null, { timeout: 30000 });
  const out = { errors, cards: await page.locator(".tc").count(), nav: await page.locator("nav a").count(),
    current: await page.locator("nav a[aria-current=page]").count() };
  console.log(JSON.stringify(out));
  await browser.close();
})();
"""


def test_page_renders_three_cards_without_console_errors(server_url, tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    root = npm_root_global()
    if not root or not (Path(root) / "playwright").exists():
        pytest.skip("the node playwright module is not installed (npm root -g)")
    script = tmp_path / "check.js"
    script.write_text(NODE_SCRIPT, encoding="utf-8")
    env = {**os.environ, "NODE_PATH": root, "HOME": REAL_HOME}
    p = subprocess.run(
        [node, str(script), server_url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=90,
        env=env,
        check=False,
    )
    if p.returncode != 0 and "Executable doesn't exist" in p.stderr:
        pytest.skip("playwright has no browser installed")
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout.strip().splitlines()[-1])
    assert out["errors"] == [] and out["cards"] == 3 and out["nav"] == 5 and out["current"] == 1
