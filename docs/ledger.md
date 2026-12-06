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
