# Changelog

## 3.5.1 (2026-11-30)

- **Inventory:** the lists of skill names found in more than one source, and of plugins installed more than once, now leave out plugins that are switched off (they load nothing). On the owner's machine 9 of the 11 duplicates listed came from switched-off plugins.
- **3.5.0 on Windows, tried once** (owner's machine): the `settings hooks` row listed `orca-agent-hook.exe` on 16 events and `rtk` on one; «worth a look» reported the hooks that run on every tool call and the status-line script, and no API redirect and no local MCP server (both had been removed earlier that day); the six switched-off plugins were marked. Not switched off after the day's cleanup: 228 skills, 81,060 description characters and 8 MCP servers, down from 433, 144,795 and 49 on disk in the morning. These are counts on disk, not a token measurement.

## 3.5.0 (2026-11-30)

- **The inventory now looks at `settings.json` itself**, where the things that mattered most on the owner's machine were hiding. A new row lists the hooks registered there, by event, with short program labels (for example `orca-agent-hook.exe`, `node billion-context/claude-native-bootstrap.js`); a full command line is never printed. A new block, «worth a look», reports: an environment setting that redirects API traffic or sets a proxy (variable name and scheme, host and port only), a user-level MCP server that points at this computer (name, host and port), hooks in settings that run on every tool call, and a status-line command. A forgotten tool that had routed all API traffic through a local proxy would have been listed by this block.
- **Switched-off plugins:** the inventory reads `enabledPlugins` for synced plugins too (key `name@synced`, the shape seen on the owner's machine), marks them `(off)`, and prints a second total for what is not switched off. MCP servers declared in `settings.json` are counted.
- **3.4.2 on Windows, tried once** (owner's machine): the inventory listed terminal-installed plugins, counted MCP servers and skipped stale copies. After the owner moved 111 personal skills to an archive folder and switched off six plugins, the skills on disk went from 433 to 322 and the plugin MCP servers loaded by the app from 38 to 5 (the app's own reload line). These are counts, not a token measurement.
- **Tested** on fake config folders, including one built from the owner's real examples; 10 new tests, among them that a password, a query key and a token planted in a URL and a hook command never reach the output.
- **Not verified:** this version on Windows; single-quoted and PowerShell-style hook commands (the label may fall back to the first word); plugins without an `enabledPlugins` key are counted as on, which is an assumption.

## 3.4.2 (2026-11-30)

- **Inventory accuracy** (`scripts/inventory.py`, found on the owner's Windows machine). It no longer counts temporary folders (`.staging`, `.trash`) as plugins, and older generation copies of one plugin (`~g2`, `~g3`) are counted once, with the number skipped; before, five plugins showed twice and the session-start hook count was doubled. It now also sees plugins installed from the terminal (under `plugins/cache`, through `installed_plugins.json` when it is there), marks them on or off from `settings.json` when that says so, lists plugins that are installed from two sources, and counts MCP servers per source by name only (no command, argument, environment value or address is ever printed). Marketplace catalogs are never counted. Still read-only.
- **Tested** on fake config folders, including one laid out like the owner's listing; 9 new tests, among them that nothing under the config folder is created or changed and that a secret placed in a server definition never reaches the output.
- **Not verified:** the real shapes of `installed_plugins.json` and `enabledPlugins`, and of plugin MCP declarations, on a real install (the script falls back or reports unknown when they differ); which generation copy the app actually loads; Windows.

## 3.4.1 (2026-11-30)

- **Choices, not typing.** The owner asked that anything the Maestro offers be a clickable choice, not a sentence to type back. The rule in `SKILL.md` section 6 now says so explicitly (every question and every offered next step goes through the structured question tool, recommendation first; numbered choices when the tool is not available), and the session-start hook puts the same instruction in the model's context at the start of every session. One test checks both texts.
- **Not verified:** that the model follows it in a real session. It is an instruction, not an enforcement: a hook cannot make the model use a tool.

## 3.4.0 (2026-11-30)

- **Ratings no longer lose rows.** `ledger.py rate` used to rewrite the whole `ledger.jsonl`, so a row appended at the same moment by the SubagentStop hook or `ledger.py add` was dropped (measured on the old code: 200 concurrent adds with 20 ratings lost 8 to 11 rows in each of three runs; the new code lost none). A rating is now an appended row (`type: rating`, with the target's line, time stamp and agent id) and the ledger file is never rewritten.
- **One merged view** (`hooklib.merge_ledger`) used by every reader: `report`, `unrated`, `rate`, `export-store`, the session-start banner, the stop reminder, the SubagentStop duplicate check and the control page. A rating row is not a dispatch and is never counted or exported as one. The first rating of a row wins; a rating whose target time stamp or agent id does not match its line is ignored, so it cannot land on another row after a hand edit. Ledgers whose rows were rated in place by earlier versions read as before (compared against 3.3.0 output on four files).
- **`export-store`:** a row rated after it was synced is exported again under its original document id.
- **`rate` under contention:** when two ratings race for one row, only the one the ledger kept reports `1 row(s) changed`; the other says the row is already rated.
- **`session_id`** from the hook payload is stored in each hook row when present. Nothing reads it yet.
- **Tests rewritten on purpose** (they asserted the in-place edit): `test_rate_appends_rating_rows_and_never_rewrites` (was `test_rate_changes_only_unrated_and_preserves_bytes`), `test_plugin_layout_hooks_end_to_end`, `test_ledger_missing_then_report_and_rate`, `test_concurrent_ratings_and_saves_lose_nothing`. 25 new tests in `test_ratings.py`.
- **How it was made:** the plan came from a full council and was reviewed by the strongest model before any code; the build was done by a Sonnet agent, reviewed by an Opus agent for data integrity and concurrency (sound, with notes; two fixed here), and judged by the strongest model.
- **Tried once on Windows** (owner's machine, Claude Code 2.1.332, session on Opus, plugin loaded with `--plugin-dir`, Windows Terminal): the session-start line showed 3.4.0 in Arabic and English; one agent run on Fable was logged by the SubagentStop hook with `model: fable`, `source: hook` and a `session_id`; `rate` appended a rating row with the target time stamp and `report` showed the row as passed. One run, one dispatch.
- **Not verified:** concurrent appends on Windows (not guaranteed atomic there; this was already true of the hook and `add`); network file systems. Known and not fixed: a `state.json` written by an older version for a ledger whose task text contains unusual line-separator characters can make one re-export be skipped; the hook and `add` glue a new row to the last line if a hand-edited ledger has no final newline (as before).
- **Fable coverage in `ledger.py report`** (text and `--json`): of the sessions with two or more dispatches, how many had a Fable agent row, plus the count and tokens of Fable rows and the rows without a session id. It always prints one fixed caveat: it counts Fable agent rows, not whether a decision was followed, and a session that itself runs on Fable, or uses the advisor, shows none.
- **Priorities in `ledger.py report`:** up to five (model, kind) groups with at least four rated dispatches, highest rework-or-worse rate first, with tokens per pass.
- **`SKILL.md`, section 5:** for the plan, a change of approach and the final verdict of a multi-step task, the Maestro names the gate and how the strongest model took part, in one line.
- These three were built after the owner's trial run above showed a Fable agent row logged by the hook. They have not been run on Windows, and the coverage ratio has not been seen on a real ledger with several sessions (the owner's ledger has one dispatch).

## 3.3.0 (2026-11-30)

- **Control page** (`scripts/ui.py`, `scripts/ui/index.html`, `skills/maestro/references/ui.md`): a local web page to see and manage Maestro, started with `python3 scripts/ui.py` (`py -3 scripts\ui.py` on Windows) or by saying «لوحة الإدارة». Tabs: status (is it running: version, hooks, Python launcher, data folder, other plugins that run at session start), usage (the ledger, with filters and rating of unrated rows), council and ideas (edit `ideas.md`, read saved execution prompts), seats, your rules (edit `rules.md`, `owner.md`, `lessons.md`), agents and plugin inventory. Arabic right-to-left by default with an English switch.
- **Local and narrow by design:** standard library only; the server listens on 127.0.0.1, needs a random token in the link, checks host and origin, sends a strict content-security policy, makes no outbound connection, writes only the four files above (a backup of the last 20 versions is kept before each save) and changes the ledger only by rating an unrated row through `ledger.py rate`.
- **Tested:** 24 new tests (token, host and origin checks, file whitelist and traversal, symlink, non-UTF-8 files, backups, concurrent saves and ratings, rate, roster, plans, no outbound code), screenshots of every tab in both languages in Chromium on Linux, and one end-to-end run in the browser (save, backup, new file, rating, search). An independent security review found no critical issue; its findings were fixed here (one write at a time inside the page, UTF-8 output from the child scripts so the usage tab does not fail on Windows code pages, writes go through a symlink, a non-UTF-8 file is refused instead of overwritten, a negative request length is rejected).
- **Second review (the strongest model, read-only)** found more, fixed here: an empty ledger no longer returns an error; the usage tab shows the last 500 rows (the report itself returns only 50) and the unrated count of the whole ledger; saving a file that changed on disk after it was opened is refused with a message instead of overwriting it; a file that failed to load cannot be saved over; unsaved edits ask before a tab or language switch; saving keeps the file's permissions; a broken symlink and a file over the size limit are refused; rating a row that is already rated or missing says so; the server no longer reuses its port address (Windows); the status tab is now worded as a files-and-commands check, and shows the last dispatch logged by the hook, because the real proof that the plugin is loaded is the session-start line. The tests now also catch removing the Host check on the page, the referrer policy, `unsafe-inline` in the script policy, and network code in `ledger.py` and `inventory.py`.
- **Known, not fixed:** `ledger.py rate` and the SubagentStop hook can still overwrite each other when they run at the same instant (read-modify-write with no file lock). It was already so in 3.2.0; the page only adds a way to trigger it by hand.
- **Not verified:** Windows (the page and `ui.py` have not been run there); a long session with the server left open; more than one project's ledger; the page in browsers other than Chromium.

## 3.2.0 (2026-11-29)

- **Office seats** in `council-roster.md`, under «شغل المكتب»: submittals reviewer, consultant follow-up, ICT and low-current engineer, technical-office engineer, field user. The tender, client-evaluator and contracts seats already existed under documents and tenders and were not duplicated. A test checks that every seat has a question and no seat name repeats.
- **Windows hook fallback:** each hook command is now `python3 … || python … || py -3 …`. The test for the command shape is updated. The hook language is unchanged. **Windows: tried once** (Claude Code 2.1.332, `claude --plugin-dir`, Windows Terminal and the VS Code terminal): the session-start line appeared by itself, so the hook ran through the `py -3` fallback. Only one machine, one run; the stop and subagent hooks were not looked at.
- **English line:** the session-start message now has a second line, `Maestro 3.2.0 is on · N dispatches logged` (plus the unrated count), so it reads in terminals that do not handle right-to-left text. Not re-checked on Windows after this change.
- **Hook messages on Windows:** the numbers in the visible hook lines no longer carry invisible direction marks, which showed as boxes in the VS Code terminal. The command put in the model's context for `ledger.py` now uses `py -3` on Windows (`python3` elsewhere); `SKILL.md` says the same for the commands in `references/`. Tested on the command choice only. Re-checked on the same machine after the change (VS Code terminal): the boxes are gone and «3.2.0» reads cleanly, but the Arabic words still show in reversed order with unjoined letters, which is the terminal's right-to-left handling, not something the hook controls.
- **Measured council cost** (one run on one idea, on 2026-11-29, cloud session without hooks; figures from each agent's result, logged by hand into an isolated ledger): standard 3 agents, 197,154 tokens, about 15 s; full 5 agents (4 Sonnet + Opus contrarian), 335,448 tokens, about 37 s; quick not measured. About 65.7k tokens per agent for a single reply with no tool calls, so most of it is probably base context (inference, not measured). Written in `council.md`.
- **Pick-an-alternative step, tried once** (standard council on «submittals tracker», 3 seats, 2026-11-29): the three alternatives were shown as clickable options with the recommendation first, and an answer came back. The first click was «unconventional»; the user then interrupted and asked for the recommended one («strong»), so the final choice was typed, not clicked. The execution prompt was written with «strong» and the two others went to `ideas.md`. Not shown: the «other» free-text box; one run only; the council ran in a cloud session whose files are outside the repo.
- **Weekly ideas round:** the full text of the scheduled task is in `council.md` (proposal only, no writes). Nothing is scheduled; the user decides.
- **Not verified:** Windows beyond the two runs above (the Arabic line in a terminal with right-to-left support such as Windows Terminal, the stop and subagent hooks, a Windows machine without `py`); the full size's acceptance reviewer (no build in the measurement); the quick size's cost; the cost with the real `expert` agent and hooks; the weekly task has not been created or run.

## 3.1.0 (2026-11-29)

- **Council mode** (`skills/maestro/references/council.md`), picked by a message that starts with «فكرة:» or `idea:`, by «مجلس», or from the menu. It sharpens the idea into five lines, seats specialists chosen for the task, collects their proposals independently, criticises them, and returns three alternatives (safe, strong, unconventional) with one recommendation. The chosen one becomes an execution prompt with numbered acceptance criteria and the usual routing table, and the run stops there for approval. After the build, each criterion is checked against evidence.
- **Three sizes:** quick (the main model alone, no agents), standard (3 seats on Sonnet, the default) and full (4 seats on Sonnet, then an independent contrarian on Opus, a prior-art step and an acceptance reviewer; asks before spending). Without the bundled agents (standalone skill) it uses a plain Sonnet agent with the report format pasted in, or the quick size.
- **Seats** in `skills/maestro/references/council-roster.md`: three fixed seats (contrarian, user advocate, cost keeper) and seats for product and engineering, design, documents and tenders, business, and data and AI. The user can add seats in `rules.md`.
- **New bundled agent** `elashry-maestro:expert` (Sonnet, read-only, may search the web): one council seat, with a fixed report format.
- **Ideas bank** in `~/.claude/maestro/ideas.md`: alternatives that were not chosen and side ideas, with a status, so a rejected idea is not offered again. An **ideas round** («هات أفكار») proposes five ideas for the project, ranked by value over effort.
- **Menu:** the first choice is now «فكرة جديدة (المجلس)»; spend and maintenance share the fourth choice.
- **Session start hook:** the context now names the council trigger and the new agent.
- **Not verified:** the full size, the prior-art step, the ideas round and the acceptance review have not been run end to end; a recurring ideas round is described but nothing schedules it. Token cost per size is not measured yet.

## 3.0.0 (2026-11-25)

- **One tool.** Everything the standalone `fable-conductor` skill (2.4.0) had is merged into Maestro, which is now the single tool. `fable-conductor` is retired.
- **Modes**, picked in plain words: a menu of choices, plan only, watch (spend and quality), a live dashboard of the ledger, audit of installed skills and plugins, owner profile, and evolve (update the plugin from evidence). Section 10 of `SKILL.md` lists them.
- **New references** in `skills/maestro/references/`: `routing.md`, `briefs.md`, `verify.md`, `watch.md`, `menu.md`, `owner.md`, `dashboard.md`, `audit.md`, `evolve.md`, `capabilities.md`. `SKILL.md` keeps its own model table, run limits, 7-part brief and independent review, and only points to them.
- **Bundled agents** with a pinned model: `elashry-maestro:runner` (Haiku), `elashry-maestro:builder` and `elashry-maestro:reviewer` (Sonnet), `elashry-maestro:deep-reviewer` (Opus).
- **`scripts/inventory.py`:** read-only inventory of installed skills, plugins and hooks, used by the audit mode.
- **Owner profile** in `~/.claude/maestro/owner.md`, and an optional dashboard address in `~/.claude/maestro/dashboard.md`.
- **Privacy:** PRIVACY.md now says the dashboard sync is done by the model through the Claude artifact tool, and that `inventory.py` only reads local configuration and prints to the terminal.
- **Not verified:** the modes that are model instructions (menu, plan only, watch, dashboard, audit, owner, evolve) have not been run end to end; how the desktop and web apps display hook messages; the status line outside the terminal; Windows; hooks and bundled agents installed through a cloud plugin install; `export-store` against a real dashboard store. `capabilities.md` comes from fable-conductor 2.4.0 (2026-11-22) and has not been re-checked in a Maestro session.
- **Migration:** the standalone skill form (`elashry-pro-maestro-skill`) has no hooks and no bundled agents. If you used `fable-conductor`, uninstall it and use this plugin. Your files in `~/.claude/maestro/` are kept.

## 2.3.0 (2026-11-25)

- **Hooks and an automatic ledger.** Three hooks (session start, subagent stop, stop) run local Python scripts, so usage is logged from real transcripts instead of relying on the model to remember. Each subagent run adds one `unrated` row to `~/.claude/maestro/ledger.jsonl`; the Maestro only rates the rows. The scripts are in `scripts/`, the hook list in `hooks/hooks.json`.
- **What a completion notice's token figure is.** It is only the size of the agent's last request, not its work. Matched exactly against five real transcripts, the real work was several times larger. Hook rows count input + output + cache writes as `tokens` and keep cache reads separately.
- **`ledger.py`:** `rate`, `unrated`, `export-store`, and `report --prices` with per-category prices (input, output, cache write, cache read). Rows now carry the project folder name, and `report` shows a by-project table when they do.
- **Opt-in status line:** `scripts/hooks/statusline.py`. A plugin cannot ship a status line, so it is added by hand (see the README).
- **Data directory rule:** `MAESTRO_HOME` if set; else `~/.claude/maestro` when the scripts sit in the plugin; else `<project>/.claude/conductor`. `config.json` there accepts `{"nudge": false}` and `{"log_task_text": false}`.
- **New privacy surface:** scripts that run on your machine, read agent transcripts and write `~/.claude/maestro/ledger.jsonl`, in every project. Nothing is sent anywhere. See PRIVACY.md.
- The standalone skill form has no hooks.
- **Not verified:** how the desktop and web apps display hook messages; the status line outside the terminal; Windows; installing these hooks through a cloud plugin install; `export-store` against a real dashboard store.

## 2.2.3 (2026-11-24)

- New README banner: gold Maestro name beside the baton mark.

## 2.2.2 (2026-11-24)

- Badges are now SVG files in `assets/badges/`, so they show even when shields.io is slow.

## 2.2.1 (2026-11-24)

- README: English banner in the icon's style, badges for license, version and Claude Code, and a diagram of how Maestro routes and reviews work.

## 2.2.0 (2026-11-24)

- The standalone skill is renamed **Elashry Pro Maestro-skill** (`elashry-pro-maestro-skill`) so it does not clash with other skills named maestro. Run it with `/elashry-pro-maestro-skill`.
- Release asset renamed to `elashry-pro-maestro-skill.zip`, with one-line download commands in the README.
- The plugin keeps its name, `elashry-maestro`, and its command, `/elashry-maestro:maestro`.

## 2.1.0 (2026-11-24)

- Can also be installed as a standalone skill in `~/.claude/skills/maestro`, run with `/maestro`.
- `maestro-skill.zip` attached to each release, with LICENSE and NOTICE inside.
- Template paths in the skill work in both plugin and standalone installs.

## 2.0.2 (2026-11-24)

- Privacy policy added (PRIVACY.md): the plugin collects and sends no data.

## 2.0.1 (2026-11-24)

- Support and documentation links added to the plugin manifest.

## 2.0.0 (2026-11-24)

- Plugin renamed from `maestro` to `elashry-maestro`, because the directory reserves "maestro" for an existing listing.
- Install with `/plugin install elashry-maestro@maestro`. The command is now `/elashry-maestro:maestro`.
- If you installed 1.x, run `/plugin uninstall maestro@maestro` first. Your files in `~/.claude/maestro/` are kept.

## 1.0.3 (2026-11-24)

- Plugin icon added: a conductor's baton sweeping an arc through three notes.

## 1.0.2 (2026-11-24)

- Author's name in Arabic added to the README and NOTICE.

## 1.0.1 (2026-11-24)

- License changed from MIT to Apache License 2.0, with a NOTICE file naming the author.
- Copyright line added at the top of each skill file.
- README laid out side by side: English and Arabic in two columns.

## 1.0.0 (2026-11-23)

First public release.

- Request sizing (small, medium, large or sensitive) that decides which steps run.
- Task plan with model, files, skills and evidence for each task.
- Model routing table, tuned over time from a run log.
- Executor brief in seven fixed parts.
- Review by the planning model, plus an independent fresh-context reviewer for large or sensitive work.
- Pre-mortem before dispatching large work.
- Run limits: parallel executors, attempts per model, model escalations and plan growth.
- Session state in `docs/STATUS.md`.
- Document mode for tenders, submittals, reports, decks and BOQs.
- Evidence table for each kind of task.
- Learning files kept in `~/.claude/maestro/`, outside the plugin folder.
