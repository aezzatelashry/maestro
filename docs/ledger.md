[Back to README](../README.md)

# Ledger and report

Every subagent run is logged automatically by a hook (see [Hooks](hooks.md)) as one `unrated` row in `~/.claude/maestro/ledger.jsonl`: model, role, kind, tokens, duration and project, plus the session id when the hook has it, and the first 80 characters of the task unless you turn that off. The ledger counts subagent work only; Maestro's own tokens are not in it (see `/usage`).

```
ledger.py report [--prices FILE]
ledger.py unrated
ledger.py rate --agent-id ID --outcome pass|rework|escalated|fail
ledger.py export-store
```

`report` summarises by model and kind, by project, and with a cost estimate if you give it a price file. `unrated` lists rows nobody has judged yet. `rate` does not rewrite the ledger: it **appends a rating row**, and every reader merges it with the dispatch row, so a rating can never drop a row that a hook is appending at the same moment. `export-store` prints JSON batches for a shared dashboard store.

Two additions in the report: **Fable coverage** (how many sessions with two or more dispatches included an agent on the strongest model; it counts agent rows, not whether a decision was followed, and reads zero when the session itself runs on the strongest model or uses the advisor) and **priorities** (up to five model-and-kind groups ordered by rework rate, among those with enough rated runs). Plugin only. The full path of `ledger.py` is printed in the hook messages.

## Goals and estimates

Two commands support the [every-message rule](modes.md#every-message). Both are for the plugin.

```
ledger.py goal set --name NAME --phases N [--phase i] [--prompt PATH] [--project PATH]
ledger.py goal phase i [--project PATH]
ledger.py goal queue --name NAME [--phases N] [--prompt PATH] [--project PATH]
ledger.py goal done [--project PATH]
ledger.py goal switch [--project PATH]
ledger.py goal show [--json] [--project PATH]
ledger.py estimate --model M --role R [--kind K] [--json] [--file FILE]
```

`goal` keeps the current goal, the queue and the stopped goals in `state.json`, per project: the key is the full path of the project folder, which is `--project`, or `CLAUDE_PROJECT_DIR`, or the current folder. A goal of one project does not show in another.

- `set` starts the current goal. It refuses a different name while a goal is already open (use `queue`, or `switch` if you asked to change), and starting a goal that is in the queue or stopped takes it from there. `phase` moves the current goal to another phase and cannot go past its number of phases.
- `queue` lines a goal up behind the current one; a name that is already there is not added twice.
- `done` closes the current goal and names the next one in the queue without starting it.
- `switch` stops the current goal at its phase and makes the head of the queue current; with an empty queue the current goal is only marked stopped.
- `show` prints the current goal, the queue and the stopped goals.
- Each write takes the lock on `state.json` first (the write lock described in the next section, 5 second timeout); if it cannot get it, nothing is written and the command exits with 1. Names are cut to 80 characters.

`estimate` reads the ledger and prints the average, minimum and maximum of `tokens` (and of `duration_ms` when enough rows have it) for one model and role, and optionally one kind. Below 5 rows with a token count it prints `not enough data (n=...)` and no average: the rules then use the default table, marked as a guess. `--json` prints the same as one JSON object.

## Write lock

Since 3.10.1 every write to the ledger goes through one lock (`file_lock` in `scripts/hooks/hooklib.py`), because on Windows two processes appending at once lost rows (1 to 5 rows per run in the tests on a GitHub Actions Windows runner before the fix).

- **What is locked:** `ledger.py add`, `ledger.py rate`, the `SubagentStop` hook, writes to `hooks.log`, and the `state.json` edits of `ledger.py goal`. The ledger and the log are locked through `ledger.jsonl.lock` and `hooks.log.lock`; `state.json` through `state.json.lock`.
- **The `.lock` file stays on Windows.** The lock there is the system byte lock on that file, so the file is never deleted and its presence does not mean a lock is held. Windows releases the lock when the process ends. On other systems the lock file is removed after the write, and one older than 30 seconds is removed as left by a dead process.
- **Timeout, 5 seconds:** for `add` and the hook, the row is not written to the ledger: it is saved in a file of its own next to it (`ledger.jsonl.spill.<time>.<pid>.<random>`), a warning is logged, and the next write that gets the lock moves it into the ledger. Until then the row does not show in reports. `add` prints `waiting:` instead of `logged:`, and the session-start banner shows how many such files are waiting. `rate` exits with 1 and writes nothing.
- **One row per `agent_id`:** the hook checks for an existing row inside the lock, and a waiting row whose `agent_id` is already in the ledger is dropped when it is moved in.
- **Also locked since 3.10.1:** `stop_nudge` and `ledger.py export-store`, for their `state.json` writes (see [Known limitations](limitations.md)).
- A line that is cut off at the end of the ledger no longer spoils the next row: the append starts with a newline when the file does not end with one.
