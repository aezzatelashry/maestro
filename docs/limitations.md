[Back to README](../README.md)

# Known limitations

From the 3.6.0 to 3.10.1 changelogs:

- **Tests:** 359 automated tests, plus `ruff check` and `ruff format --check`. The checks in `.github/workflows/checks.yml` run them on Windows only (see below).
- **Windows:** on 2026-12-07 the full test suite ran on a GitHub Actions `windows-latest` runner (a hosted machine, not a computer in daily use) on Python 3.10, 3.12 and 3.14: `319 passed, 25 skipped` on each, and the browser job gave `344 passed` with nothing skipped. Before 3.10.1 the concurrency test lost 1 to 5 ledger rows in every run there. Earlier, the hooks, the session-start line, ledger rating and the inventory were exercised by hand on one Windows 11 machine, and the main pages of the control page were opened there; its add forms, status changes, charts and inventory search were not tried by hand on Windows (the browser tests of the checks run on the runner). Not tried: a real Windows machine in daily use, a folder on OneDrive or a network share, an antivirus that holds files.
- **Checks run on Windows only:** every job in `checks.yml` uses `windows-latest`, by the project owner's decision. Linux and macOS are not in the checks; macOS has not been tried at all.
- **The ledger write lock (3.10.1):** `ledger.py add`, `ledger.py rate`, the `SubagentStop` hook, writes to `hooks.log` and the `state.json` edits of `ledger.py goal` take one lock. On Windows it is the system byte lock (`msvcrt.locking`) on a `<name>.lock` file that stays in place and is released by the system when the process dies. On other systems it is a lock file made with `O_EXCL` that is removed when the lock is released, and one older than 30 seconds is removed as stale; there the race when removing a stale lock file remains (the effect is smaller because appends are atomic). The timeout is 5 seconds: `add` and the hook then write the row without the lock and log a warning, and `rate` exits with 1 and writes nothing. The move to the system lock was checked by the tests and the Windows runner, and was not reviewed independently again.
- **Flaky on Linux:** `test_ui.py::test_concurrent_ratings_and_saves_lose_nothing` sometimes fails there: the server accepts 5 waiting connections and the test opens 20.
- **Session-start text:** the limit is 4000 characters and the owner file's share is 1400. When space is very tight, the rules from `rules.md` are shortened before the list of executors.
- **Cloud sessions** do not record executor rows; the cause is not known.
- **Not verified:** the control page in browsers other than Chromium or over a long session; the acceptance reviewer of the full council size; the Fable coverage figure on a ledger with many sessions; hook commands written in PowerShell syntax or with single quotes in the inventory (the label may fall back to the first word); the SessionStart hook in a fresh cloud session.
- **By design:** hooks record and inform; they cannot make the model use a tool or follow a rule.

**Every message (3.10.0)**, see [Every message](modes.md#every-message):

- **Not enforced:** the rules are instructions to the model. The hook reminds it and cannot block, so a reply can come without the status line, and the context guard depends on the model applying it.
- **Not tried in a real Claude Code session:** that the hook payload carries the message in `prompt`, and that the hook's output reaches the model, rest on the documentation read on 2026-12-06. The hook's tests ran on the Windows runner, not on a real Windows machine. Not tried on real use of any kind.
- **Simulation:** 4 messages were run through an executor with a fresh context (not a session with the plugin installed). Three matched what the rules expect. The fourth showed that a large one-off job was classified as small and did not go to the queue; the rule text was fixed, and that case was not simulated again.
- **The counter** covers executors only: the main session's tokens have no source and are not counted. The default estimates are a measurement of one session, not an average of many.
- **Cost:** the hook adds about 60 words to every message. What that costs in tokens has not been measured.
- **`state.json` writers:** since 3.10.1 `stop_nudge` and `export-store` take the same lock as `ledger.py goal` and read the file again inside it. After 5 seconds without the lock they write anyway and leave a warning, so a change can still be lost then. The retry of a refused write on Windows was tested with a stand-in, not on Windows.
- **Independent reviews:** a review of the hook and the two commands for privacy found no leak of the message text and five defects, which were fixed and their cases run again. A review of the texts for contradictions made 8 findings, which were addressed.

Listed as not verified in earlier releases, and not reported as checked since: how the desktop and web apps display hook messages; the status line outside the terminal; installing the hooks through a cloud plugin install; `export-store` against a real dashboard store; the modes that are instructions to the model (menu, plan only, watch, dashboard, audit, owner, evolve) run end to end.
