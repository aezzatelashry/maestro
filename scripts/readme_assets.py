"""Generate the control page screenshots used by README.md.

  python3 scripts/readme_assets.py

Copies assets/sample/ to a temporary folder, runs scripts/ui.py on it, opens the page with the node
playwright module (the same way the browser tests do), pins a visible "Sample data" bar to the top and writes
assets/dashboard.png (English page) and assets/dashboard.ar.png (Arabic page).

The images are published in a public repository, so nothing here reads or writes the real
~/.claude/maestro/: MAESTRO_HOME points at the temporary copy and HOME at an empty temporary folder (the
page's inventory card would otherwise list the plugins and settings of the machine it runs on). The server is
stopped and the temporary folder removed at the end, also after an error.
"""

import json
import os
import queue
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
SAMPLE = ROOT / "assets" / "sample"
WIDTH, HEIGHT = 1280, 740
TARGETS = (
    ("en", "Sample data", ROOT / "assets" / "dashboard.png"),
    ("ar", "بيانات عيّنة", ROOT / "assets" / "dashboard.ar.png"),
)

NODE_SCRIPT = """
const { chromium } = require("playwright");
const [url, width, height, jobs] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch();
  try {
    for (const job of JSON.parse(jobs)) {
      const context = await browser.newContext({ viewport: { width: +width, height: +height }, colorScheme: "dark" });
      await context.addInitScript(lang => { try { localStorage.setItem("maestro-lang", lang); } catch (e) {} }, job.lang);
      const page = await context.newPage();
      await page.goto(url);
      await page.waitForFunction(() => document.querySelectorAll(".tc").length === 3 && !document.querySelector(".sk"), null, { timeout: 30000 });
      await page.evaluate(label => {
        const bar = document.createElement("div");
        bar.textContent = label;
        bar.style.cssText = "background:#E8B04B;color:#101A2E;font:700 15px sans-serif;text-align:center;padding:7px 12px;letter-spacing:.04em";
        document.body.prepend(bar);
      }, job.label);
      await page.screenshot({ path: job.out });
      await context.close();
    }
  } finally {
    await browser.close();
  }
})().catch(e => { console.error(String(e)); process.exit(1); });
"""


def clean_env(**extra):
    env = {k: v for k, v in os.environ.items() if k not in ("MAESTRO_HOME", "CONDUCTOR_LEDGER", "CLAUDE_PROJECT_DIR")}
    env.update(extra)
    return env


def start_server(tmp):
    data = tmp / "data"
    home = tmp / "home"
    shutil.copytree(SAMPLE, data)
    home.mkdir()
    env = clean_env(MAESTRO_HOME=data, HOME=home, USERPROFILE=home, PYTHONUNBUFFERED="1", PYTHONUTF8="1")
    proc = subprocess.Popen(
        [sys.executable, str(SCRIPTS / "ui.py"), "--no-open", "--port", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        env=env,
    )
    lines = queue.Queue()
    threading.Thread(target=lambda: [lines.put(x) for x in proc.stdout], daemon=True).start()
    url = None
    shown = None
    try:
        while url is None or shown is None:
            line = lines.get(timeout=20)
            if "http://127.0.0.1:" in line:
                url = line.split("control page:", 1)[1].strip()
            if line.startswith("Data folder:"):
                shown = Path(line.split(":", 1)[1].strip())
    except queue.Empty:
        stop_server(proc)
        raise SystemExit("the control page did not start") from None
    if shown.resolve() != data.resolve():  # never go on if the page points at real data
        stop_server(proc)
        raise SystemExit(f"the control page is using {shown}, not the sample copy {data}")
    return proc, url


def stop_server(proc):
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def playwright_root():
    node = shutil.which("node")
    if not node:
        raise SystemExit("node is not installed")
    out = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, check=False).stdout.strip()
    if not out or not (Path(out) / "playwright").exists():
        raise SystemExit("the node playwright module is not installed (npm root -g)")
    return node, out


def png_size(path):
    head = Path(path).read_bytes()[:24]
    return struct.unpack(">II", head[16:24])


def main():
    if not (SAMPLE / "ledger.jsonl").is_file():
        raise SystemExit(f"{SAMPLE / 'ledger.jsonl'} is missing")
    node, npm_root = playwright_root()
    with tempfile.TemporaryDirectory(prefix="maestro-readme-") as name:
        tmp = Path(name)
        proc, url = start_server(tmp)
        try:
            script = tmp / "shoot.js"
            script.write_text(NODE_SCRIPT, encoding="utf-8")
            jobs = [{"lang": lang, "label": label, "out": str(out)} for lang, label, out in TARGETS]
            env = {**os.environ, "NODE_PATH": npm_root}  # the browser needs the real HOME, the page does not
            p = subprocess.run(
                [node, str(script), url, str(WIDTH), str(HEIGHT), json.dumps(jobs)],
                capture_output=True,
                text=True,
                timeout=180,
                env=env,
                check=False,
            )
            if p.returncode != 0:
                raise SystemExit(p.stderr.strip() or "playwright failed")
        finally:
            stop_server(proc)
    for _, _, out in TARGETS:
        w, h = png_size(out)
        print(f"{out.relative_to(ROOT)}: {w}x{h}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
