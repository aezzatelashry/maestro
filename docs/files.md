[Back to README](../README.md)

# Files and private files

## Files

| Path | Contents |
|---|---|
| `skills/maestro/SKILL.md` | Core rules |
| `skills/maestro/references/documents.md` | Document mode |
| `skills/maestro/references/evidence.md` | Evidence for each kind of task |
| `skills/maestro/references/routing.md`, `briefs.md`, `verify.md` | Routing, briefs and verification details |
| `skills/maestro/references/council.md`, `council-roster.md` | Council mode and its seats |
| `skills/maestro/references/watch.md`, `dashboard.md`, `audit.md` | Spend and quality, live dashboard, audit of installed skills |
| `skills/maestro/references/menu.md`, `owner.md`, `evolve.md`, `capabilities.md` | Menu, owner profile, updating from evidence, what the environment offers |
| `skills/maestro/references/ui.md` | The control page: tabs, what it can write, safety |
| `agents/` | Bundled agents: `runner`, `builder`, `reviewer`, `deep-reviewer`, `expert` (plugin only) |
| `scripts/ui.py`, `scripts/ui/index.html` | Local control page on 127.0.0.1: today, usage, ideas, your rules, settings and security (plugin only) |
| `scripts/inventory.py` | Read-only inventory of installed skills, plugins, MCP servers and hooks |
| `skills/maestro/references/templates/` | Empty templates for lessons and the run log |
| `hooks/hooks.json`, `scripts/` | Hooks and the local ledger scripts (plugin only) |
| `.claude/hooks/session-start.sh` | SessionStart hook for Claude Code cloud sessions of this repository: installs `pytest` and `ruff` when missing (for development, not part of the plugin) |
| `examples/` | Fictional examples: feature plan, tender plan, executor brief, status file |

## Your private files

On first run Maestro creates `~/.claude/maestro/` with:

- **`rules.md`:** your overrides, such as the model table, run limits and where your skill library lives.
- **`lessons.md`:** lessons from past runs.
- **`runs.md`:** a log of tasks, models and outcomes.

These files stay on your machine and are never uploaded.
