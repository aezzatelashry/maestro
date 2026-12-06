[Back to README](../README.md)

# Known limitations

From the 3.6.0 to 3.10.0 changelogs:

- **Tests:** 324 automated tests on Linux, plus `ruff check` and `ruff format --check`.
- **Windows:** exercised on one Windows 11 machine only (hooks, session-start line, ledger rating, inventory). The main pages of the control page were opened there; its add forms, status changes, charts and inventory search have not been tested on Windows. Concurrent appends to the ledger from several processes are not guaranteed to be atomic on Windows.
- **Not verified:** the control page in browsers other than Chromium or over a long session; the acceptance reviewer of the full council size; the Fable coverage figure on a ledger with many sessions; hook commands written in PowerShell syntax or with single quotes in the inventory (the label may fall back to the first word); the SessionStart hook in a fresh cloud session.
- **By design:** hooks record and inform; they cannot make the model use a tool or follow a rule.

**Every message (3.10.0)**, see [Every message](modes.md#every-message):

- **Not enforced:** the rules are instructions to the model. The hook reminds it and cannot block, so a reply can come without the status line, and the context guard depends on the model applying it.
- **Not tried in a real Claude Code session:** that the hook payload carries the message in `prompt`, and that the hook's output reaches the model, rest on the documentation read on 2026-12-06. Not tried on Windows. Not tried on real use of any kind.
- **Simulation:** 4 messages were run through an executor with a fresh context (not a session with the plugin installed). Three matched what the rules expect. The fourth showed that a large one-off job was classified as small and did not go to the queue; the rule text was fixed, and that case was not simulated again.
- **The counter** covers executors only: the main session's tokens have no source and are not counted. The default estimates are a measurement of one session, not an average of many.
- **Cost:** the hook adds about 60 words to every message. What that costs in tokens has not been measured.
- **No lock on two writers:** `stop_nudge` and `export-store` write `state.json` without the lock that `ledger.py goal` takes, so a write by one of them at the same moment as a goal command can lose one of the two changes.
- **Independent reviews:** a review of the hook and the two commands for privacy found no leak of the message text and five defects, which were fixed and their cases run again. A review of the texts for contradictions made 8 findings, which were addressed.

Listed as not verified in earlier releases, and not reported as checked since: how the desktop and web apps display hook messages; the status line outside the terminal; installing the hooks through a cloud plugin install; `export-store` against a real dashboard store; the modes that are instructions to the model (menu, plan only, watch, dashboard, audit, owner, evolve) run end to end.
