[Back to README](../README.md)

# Known limitations

From the 3.6.0 to 3.9.1 changelogs:

- **Tests:** 273 automated tests on Linux, plus `ruff check` and `ruff format --check`.
- **Windows:** exercised on one Windows 11 machine only (hooks, session-start line, ledger rating, inventory). The main pages of the control page were opened there; its add forms, status changes, charts and inventory search have not been tested on Windows. Concurrent appends to the ledger from several processes are not guaranteed to be atomic on Windows.
- **Not verified:** the control page in browsers other than Chromium or over a long session; the acceptance reviewer of the full council size; the Fable coverage figure on a ledger with many sessions; hook commands written in PowerShell syntax or with single quotes in the inventory (the label may fall back to the first word); the SessionStart hook in a fresh cloud session.
- **By design:** hooks record and inform; they cannot make the model use a tool or follow a rule.

Listed as not verified in earlier releases, and not reported as checked since: how the desktop and web apps display hook messages; the status line outside the terminal; installing the hooks through a cloud plugin install; `export-store` against a real dashboard store; the modes that are instructions to the model (menu, plan only, watch, dashboard, audit, owner, evolve) run end to end.
