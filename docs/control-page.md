[Back to README](../README.md)

# Control page

A local page to see and manage Maestro without opening files by hand. Say «لوحة الإدارة», or run it yourself from the plugin folder:

- macOS / Linux: `python3 scripts/ui.py`
- Windows: `py -3 scripts\ui.py`

The command prints a link with a random token and opens the browser (`--no-open` only prints it, `--port N` picks a port). It opens on a Today page with three cards: spend and first-time pass rate, what is waiting for your decision, and what is worth a look in your setup. Four more sections follow: usage (charts, the ledger with filters, rating of unrated rows), ideas (cards with a status, a filter and an add form, plus saved execution prompts), your rules, preferences and lessons as items with add forms, and settings and security (install check, grouped inventory with search, council seats, bundled agents). Every file keeps an "Edit as text" switch. Arabic right-to-left by default, with an English switch; dark by default, light when the system asks for it.

Safety: the server listens on `127.0.0.1` only, refuses requests without the token or from another host or origin, and makes no outbound connection. It writes only `rules.md`, `owner.md`, `lessons.md` and `ideas.md`, with a backup before each save (the last 20 are kept) and a refusal to save over a file that changed on disk. A form changes only the line it targets and leaves every other byte of the file as it was; the one other write is a rating row appended to the ledger. Standard library only. See `references/ui.md`.
