# Changelog

## Unreleased

### Ledger lock follow-up

- **No second row for one executor.** The `SubagentStop` hook checked for an existing row with the same `agent_id` before taking the lock, so two runs at the same moment wrote two rows and the tokens were counted twice. The check that decides now runs inside the lock.
- **No write to the ledger without the lock.** After the 5 second timeout, `ledger.py add` and the hook used to append the row anyway; on Windows that can overwrite or tear another process's row. The row is now saved in a file of its own next to the ledger (`ledger.jsonl.spill.<time>.<pid>.<random>`), and the next write that gets the lock moves it in, in time order, dropping a row whose `agent_id` is already there.
- **You are told when rows are waiting:** the hook's message, the output of `add` (`waiting:` instead of `logged:`), and the session-start banner (a count).
- **`LockTimeout`:** callers now tell "could not get the lock" apart from a timeout raised by the write itself, which no longer leads to a second write.
- `ledger.py rate` works when the only copy of a row is still waiting.
- **Review:** an independent review of the first version found that a waiting row could be deleted when its rename failed, that rows moved in were not checked for duplicates, and that nothing told the user. All three were fixed; the fixes themselves were not reviewed independently again.
- **Known limits:** a waiting row does not show in reports until the next locked write; if the lock can never be had, spill files pile up without a limit; a waiting row without an `agent_id` can be written twice if its file can be neither deleted nor emptied; the number of files moved in one go is not capped. Tested on Linux, and by the checks on a Windows runner; a real lock timeout on Windows was not produced.
- `stop_nudge` and `export-store` still write `state.json` without the lock after a timeout.

### Token diet

- **`SKILL.md` is 8,211 bytes, down from 27,707** (limit 10,000, pinned by a test). It keeps the purpose, the request-size ladder, the savings rules, the model-choice summary, the review principle, what the user sees and a pointer table. The rest moved word for word into `references/`: new `plan.md`, `learning.md`, `before-dispatch.md`, `status-file.md`, `hooks.md`, `modes.md`; the model table and run limits into `routing.md`, the brief order into `briefs.md`, the review steps into `verify.md`.
- **Rules that save tokens:** small work (under about 15 minutes or 3 files or fewer) is done by the main session, because the measured runs in `delegation-cost.md` showed delegating small parts cost more; an independent review only for sensitive work (money, data integrity, auth and security, hooks, migrations, anything sent outside or irreversible), ordinary work gets one review round at most; simulations only when you ask; the run counter shows when a phase closes, not in every reply.
- **`every-message.md`** opens with a 7-line summary (the three tiers, the status line, one goal at a time, the scope guard) that is enough for a question or a small change; the rest is read for a build or when a goal is open.
- The every-message hook reminder was already cut from 367 to 198 characters (commit 36687a0).
- The request-size table in `SKILL.md` now agrees with the savings rules: the independent Opus review in the large-or-sensitive row is for sensitive work, and medium work goes to one executor for the whole job, not one per task.
- These are instruction-size numbers, not a measured saving in dollars; a real run was not compared before and after.

## 3.10.1 (2026-12-07)

The ledger no longer loses rows when several processes write at once on Windows, the session-start text now stays inside its limit with long paths, and every pull request is checked on Windows. It also carries what was merged after 3.10.0: plain Egyptian Arabic writing with two email modes, a council that shows its work, a delivery section in the prompt template, and the first token measurements of delegation. No ledger row format changed.

### Fixed

- **Lost ledger rows on Windows.** On `windows-latest` (GitHub Actions), `test_concurrent_adds_and_rates_lose_nothing` lost between 1 and 5 rows in every run, on Python 3.10, 3.12 and 3.14, in 4 runs in a row. Every ledger write now goes through one lock in `scripts/hooks/hooklib.py` (`file_lock`). On Windows it is the operating system byte lock (`msvcrt.locking`) on a `<name>.lock` file that stays in place; the system releases it when the process dies. Elsewhere it is a lock file created with `O_EXCL`, with a 5 second timeout, and a lock older than 30 seconds is removed.
- **What the lock covers:** `ledger.py add`, `ledger.py rate`, the `SubagentStop` hook, writes to `hooks.log`, and the `state.json` edits made by `ledger.py goal`. After 5 seconds without the lock, `add` and the hook write the row without it and log a warning; `rate` exits with 1 and writes nothing.
- **A goal lost from `state.json`.** The `Stop` hook (`stop_nudge`) and `ledger.py export-store` used to read the file, change one key and write it back without the lock, so a goal set by another session in between was wiped. Both now take the same lock as `ledger.py goal` and read the file again inside it. After 5 seconds without the lock they write anyway and leave a warning.
- **`state.json` on Windows while another process has it open.** The write is tried up to 5 times when Windows refuses it, and no temporary file is left behind when it fails.
- **A cut-off last line** in the ledger no longer spoils the next row: the append starts with a newline when the file does not end with one.
- **Session-start text over its limit with long paths.** The plugin path is written once (`ROOT = ...`, then `REF = ROOT/skills/maestro/references`) and the sentences use `REF/...`, and the user's share of the text is reserved before the fixed part.
- **Windows test failures found by the first run of the checks (2026-12-06, `57 failed`).** Four causes were in the tests (calling `npm` by name, `python3` instead of `py -3` in an expected text, and reading output with the system encoding in two places), one was in the code (the ledger, above), and a sixth appeared after 3.10.0 (the session-start text, above).

### Added

- **Checks on every pull request** (`.github/workflows/checks.yml`): `ruff check`, `ruff format --check`, the test suite on Python 3.10, 3.12 and 3.14, and a job with playwright installed so the browser tests run instead of being skipped. All jobs run on `windows-latest` only, by the project owner's decision; Linux and macOS are not in the checks.
- **A step that repeats the concurrency tests 20 times**, also after a failed test step.
- **`scripts/tests/test_ledger_lock.py`**: the lock, the timeout, a stale lock, a Windows-style split append, and hook, `add` and `rate` writing in parallel.

- **`references/writing.md`:** nine writing rules for plain, short Egyptian Arabic (the humanizer idea with Arabic signs), the «ايميل» mode (subject, greeting, request first, 2 to 4 sentences, a dated ask, at most 3 notes), and the «ايميل مراوغ» mode (a defensive email: facts with source and date, no admission, no denial of what is documented, no invented fact; an opponent check by a read-only reviewer). Emails go to the smallest model unless they are important.
- **`scripts/writing_check.py`:** flags phrases that make Arabic read like a machine wrote it, plus a word limit that counts the email only. A warning, not a verdict.
- **The council board** in `references/council.md`: header, seat table, contrarian, three alternatives, disagreement, one recommendation, what was not tried, and a file with the full reports.
- **A delivery section** (`## التسليم`) in `references/templates/prompt.md`, and ordered phases with dependencies in the build section. The template has nine headings now.
- **`references/delegation-cost.md`:** measured cost of delegating. Same task, same model, one run per cell: Sonnet 0.135 USD direct against 0.558 delegated; Opus 0.478 against 0.810; a larger six-module task on Sonnet 0.355 against 0.816. Tests passed in every run.

### Changed

- **Session-start limit:** 4000 characters (was 3000), and the owner file's share 1400 (was 900).
- The lock tests no longer assume that the lock file is deleted or aged.
- The Windows entries in the README (five languages), `docs/limitations.md`, `docs/hooks.md` and `docs/ledger.md` (and their Arabic twins) describe what was run and what was not. The README test-count line now says the tests run on Windows in GitHub Actions.

- The default council size is now quick (no agents). Standard and full are offered in one line and need your yes.
- The banner at session start now explains in plain Egyptian Arabic how Maestro works.
- Every expert brief asks for a plain Egyptian Arabic report with short sentences and a reason for each decision.

### Verification and known limitations

- **Tests:** 359 automated tests, plus `ruff check` and `ruff format --check`. The Windows figures below are from before the writing and council changes were merged in, when the suite had 344.
- **On GitHub Actions, `windows-latest`, 2026-12-07, after the fix (commit `422fc8a`):** the full run gave `319 passed, 25 skipped` on Python 3.10, 3.12 and 3.14; the 20-times concurrency step passed 20 of 20 on all three; the browser job gave `344 passed` with nothing skipped, the first time the browser tests ran on Windows; lint passed. The same commit was run a second time and every job passed again.
- **The checks turn red:** a temporary commit with `assert False` failed the test step in all four jobs, and was reverted.
- **The 25 skipped tests** in the test jobs are skipped with `the node playwright module is not installed (npm root -g)`; the browser job runs them.
- **Review of the lock:** an independent review of the first lock found a race when removing an old lock file, a return of the defect when a lock file outlived a dead process, warnings that were lost, and a cut-off line that spoiled the next one. All four were addressed, the first two by moving to the system lock on Windows. The move to the system lock was then reviewed independently by reading the code (nothing was run on Windows in that review): no defect was found in the Windows lock. It left these open: the write without the lock after a timeout can overwrite or tear another process's row on Windows, not only interleave with it; the duplicate `agent_id` check in the `SubagentStop` hook runs outside the lock, so a hook that fires twice at the same moment can write two rows.
- **Not tried:** a real Windows machine in daily use (what ran was a GitHub runner); a folder on OneDrive or a network share; an antivirus that holds files; macOS.
- **Not Windows:** the stale lock file race remains on other systems (the effect there is smaller because appends are atomic).
- **`state.json`:** the tests for the two fixes above ran on Linux with `os.replace` replaced by a stand-in; a real refusal by Windows was not produced. The test for `export-store` proves the fresh read, not the lock.
- **Flaky on Linux:** `test_ui.py::test_concurrent_ratings_and_saves_lose_nothing` sometimes fails (the server accepts 5 waiting connections and the test opens 20). The checks do not run on Linux.
- **Session-start text:** when space is very tight, the rules from `rules.md` are shortened before the list of executors, and the writing line is the first of the fixed lines to go after the every-message line.
- **Cloud sessions** do not record executor rows; the cause is not known.
- **Delegation has not been shown to save tokens.** The three measurements above point the other way, and each is a single run. Work of hours or with many files read and analysed was not measured.
- Dollar cost depends on the cache: the same run varied up to five times. Compare runs made close together.
- The writing rules are instructions to the model, not enforcement. They were tried on ten emails with the smallest model; in two defensive emails it added facts nobody gave it, which a rule now forbids. Not tried on Windows. The Arabic legal phrasing is general and needs a lawyer's review.

## 3.10.0 (2026-12-06)

Maestro now reminds the model of its rules on every message you send: each message is classified, each reply starts with a status line, work stays inside one current goal, and execution carries a counter with the source of every estimate.

### Added

- **A fourth hook, `UserPromptSubmit`** (`scripts/hooks/user_prompt.py`, registered in `hooks/hooks.json` with a 5 second timeout). On every message it prints a fixed reminder of 60 words and, when the project has an open goal, one line with the goal, its phase and the queue length. It reads the text of the message only to look for the opt-out phrase and never writes it anywhere. It reports and never blocks: on any error it prints nothing and exits with 0.
- **The rules file `skills/maestro/references/every-message.md`.** Sections: the ladder (question, small, build), the status line, the specialist lens (the existing council seats), the current goal and the queue, the context guard, the goal map, the counter, the opt-out, and the limits.
- **`ledger.py goal`** (`set`, `phase`, `queue`, `done`, `switch`, `show`). Goals are kept per project in `state.json`, keyed by the full project path. `set` refuses a different goal while one is open, and every write takes a lock on `state.json`.
- **`ledger.py estimate --model M --role R`**, which prints the average, minimum and maximum of `tokens` and `duration_ms` from the ledger. It gives no average below 5 valid runs and prints `not enough data` instead.
- **Counter columns in the prompt template** (`references/templates/prompt.md`): status, token estimate and time estimate, with a total line. The eight section headings are unchanged.
- **Opt-out:** `{"every_message": false}` in `config.json`, or the phrase «من غير مايسترو» (or `no maestro`) in a message for that message only.

### Changed

- `write_state` in `scripts/hooks/hooklib.py` writes through a temporary file with a unique name, so two processes no longer share one.
- The first line of a session now points to the every-message rules.
- `PRIVACY.md` describes the new hook (what it reads, that it saves nothing) and the goal and queue names now kept in `state.json`.
- The README in five languages, `docs/modes.md`, `docs/hooks.md`, `docs/ledger.md` and `docs/limitations.md` (and their Arabic twins) describe the feature; the hook count is now four.
- The control page screenshots were regenerated so that they show 3.10.0.

### Verification and known limitations

- **Tests:** 324 automated tests on Linux, plus `ruff check` and `ruff format --check`.
- **Instructions, not enforcement:** the rules are instructions to the model. The hook reminds it and cannot block, so a reply can come back without the status line.
- **Not tried in a real Claude Code session.** That the hook payload carries the message in `prompt` and that the hook's output reaches the model rest on the Claude Code documentation read on 2026-12-06. Not tried on Windows.
- **Independent review of the hook and the two commands for privacy:** it found no leak of the message text and five defects. They were fixed and their cases run again.
- **Independent review of the texts for contradictions:** 8 findings, all addressed.
- **Simulation:** 4 messages were run through an executor with a fresh context, not a session with the plugin installed. Three matched what the rules expect. The fourth showed that a large one-off job was classified as small and did not go to the queue. The rule text was fixed, and that case was **not simulated again**.
- **The counter** covers executors only; the main session's own tokens have no source and are not counted. The default estimates are a measurement of one session, not an average.
- **No lock on two writers:** `stop_nudge` and `export-store` write `state.json` without the lock that `ledger.py goal` takes.
- **Cost:** the hook adds about 60 words to every message. What that costs in tokens has not been measured.

## 3.9.1 (2026-12-06)

The repository page is rewritten as a short README in five languages, with the long sections moved to `docs/`, and a test now catches translations that fall behind the English page.

### Added

- **README in five languages** with a language switcher: English (`README.md`), Arabic (`README.ar.md`), French (`README.fr.md`), Spanish (`README.es.md`) and Simplified Chinese (`README.zh-CN.md`). The French, Spanish and Chinese pages carry a line saying they are machine translations and that the English page is the reference.
- **Translation guard.** `scripts/readme_i18n.py check` compares a fingerprint of `README.md` with the one recorded in each translation and exits with 1 on a difference. The fingerprint ignores the language switcher, the latest-release line and the test-count line, which change with every release. `scripts/readme_i18n.py update` writes the current fingerprint into the four translations; it prints a warning first, and lists the sections that changed since the last commit when git is available, because running it without re-translating switches the guard off.
- **`scripts/tests/test_readme_i18n.py`**: the fingerprint of each translation, identical command blocks in all five pages, the Mermaid diagram identical apart from its quoted labels, the same headings in the same order and at the same level, a switcher with all five languages and existing links, the machine-translation notice, existing paths in the READMEs and in `docs/`, and an English and Arabic twin for every file in `docs/`.
- **`scripts/readme_assets.py`** generates the two control page screenshots (`assets/dashboard.png` and `assets/dashboard.ar.png`) from the sample data in `assets/sample/`, with a visible "Sample data" bar on the image.
- **A diagram** in the README showing how a request moves through Maestro: a fix or small change goes straight to planning, a medium or large request goes through the amplifier and sharpener to a saved execution prompt, and the council writes the same prompt and then waits for your approval.
- **A line in the Install section** saying that the hooks (which write the ledger) and the five bundled agents come only with the plugin, not with the standalone skill.

### Changed

- `README.md` is down from 546 lines to 158. The long sections moved to `docs/` (English) and `docs/ar/` (Arabic) without removing any text. Links that pointed to README section anchors no longer work; use the files in `docs/` instead.
- `test_amplify.py` now reads the Arabic mode table from `README.ar.md`.
- **Guard made stricter.** Only whole lines of the exact release-line, test-count and language-switcher form are left out of the fingerprint, so an extra sentence on those lines, or a limitation that mentions automated tests, now changes it. Text before the first `##` counts as a section named `(intro)`. `update` compares with the newest committed `README.md` whose fingerprint matches the recorded one, and says so when it cannot find one. New tests check that every relative link and image in the five READMEs and in `docs/` points to an existing file.
- References such as "above" and "below" in `docs/` and `docs/ar/` that pointed to sections moved to other pages are now links.
- **Preventive fix, not seen on GitHub:** in the Arabic README and `docs/ar/`, code blocks (including the install commands) now sit outside the right-to-left container, so commands display left to right. This was done to avoid commands rendering with punctuation in the wrong place; the actual rendering has not been checked.
- The control page screenshots were regenerated so that they show 3.9.1.

### Verification and known limitations

- **Tests:** 277 automated tests on Linux, plus `ruff check` and `ruff format --check`.
- **Translations:** the French, Spanish and Chinese pages are machine translations that nobody who speaks those languages has reviewed. The Arabic page has not had an independent review either.
- **What the guard covers:** it detects a translation that is behind the English page, a different page structure, and a different command block. It does not check that a sentence means the same thing in each language.
- **Not detected by the guard:** a change to a page in `docs/` that is not mirrored in its Arabic twin, and a change to the wording of one translation outside code blocks. `update` only prints a warning; it does not stop anyone from refreshing the fingerprint without translating.
- **Screenshot:** the control page image uses sample data, not real usage, and says so on the image.
- **GitHub rendering** (right-to-left text, the Mermaid diagram in dark mode, mobile width) has not been checked.
- **Independent review:** one round, by a reviewer that saw only the change, the original request and the sources. It found no lost text, no changed command and no reversed meaning in the warnings and limitations of the three machine translations. Its findings (the diagram overstating the path, fingerprint exclusions that were too wide, the update command's section report, command blocks inside right-to-left blocks, stale cross-references) were fixed; the fixes were checked by tests and not sent back for a second round.

## 3.9.0 (2026-12-06)

An idea, once chosen in the amplifier, now ends in a written execution prompt with a fixed template, without a council and without a second stop.

### Added

- **Instant prompt.** After the user chooses in the idea amplifier for a medium or large request, or when a message states an idea with no order to execute («عندي فكرة»، «إيه رأيك لو»)، or for each idea in a regular ideas round (the scheduled round writes a short prompt in the reply only), the main session writes an execution prompt file. Small requests with an order to execute, the "execute directly" rows and skip words, and «فكرة:» (the council writes its own) do not get one. The rule is the "instant prompt" paragraph in step 7 of `references/council.md`.
- **Prompt template** in `references/templates/prompt.md`: a header line and eight sections in a fixed order (idea and chosen alternative, what was checked and what was not, fixed constraints, what to build, acceptance criteria, out of scope, task and model table, three ways it can fail in practice).
- Rules for the file: assumptions are marked «افتراض:» and may cover audience, format, file name and place, size, the success number and the order of phases, but never claims about project code or data, figures or commitments in a document, or anything sent outside or irreversible. A budget of five read-only reads or commands applies before writing; what was not checked is written as such and becomes "phase 0: verify", the executor's first task. No options call is added beyond the amplifier's; a risky assumption becomes a second question inside that same call, and one found later is marked in the reply and in phase 0. The existing exception in `references/sharpen.md` (something sent outside or irreversible) still applies. For an idea with no order to execute, and for an ideas round, the reply ends with the next steps (execute now, park it, send it to the council, edit an assumption) written as plain numbered lines, not as a second options call. A request with an order to execute inside a project is written to `docs/plans/` and the work continues; an idea without an order, or an ideas round, goes to `~/.claude/maestro/councils/`.

### Changed

- Step 7 of `references/council.md` now lists the template sections; the stop after it is stated as the council's own. `references/amplify.md` and `references/sharpen.md` link to the rule, and the four lines of the sharpener become the first section of the file rather than being shown again on their own. The standalone «ما يبقاش فيه وقفتين ورا بعض» sentence is unchanged.
- When the setting is «مقفول» there are no amplifier choices, so the file is written without them. A chosen idea gets the next-step lines instead of entering the council directly; if it does enter the council, the council overwrites the same file and updates the header. The template header also records the project's last commit, and the first section carries the sharpener's four lines. The ideas round writes a full prompt file per idea. The weekly scheduled text asks for a short prompt (twelve lines at most) under each idea and says the full file is written when the user chooses; its first sentence, which forbids editing project files, is unchanged.
- `SKILL.md`: the amplifier row mentions the prompt file on the same line; the line count stays 209.

### Verification and known limitations

- **Tests:** 251 automated tests on Linux, plus `ruff check` and `ruff format --check`. The new ones are text-level: they pin the template headings and their order, the sentences of the step 7 rules, the links from the amplifier and sharpener, the skill file row and line count, and the weekly text including its safety sentence.
- **Instant prompt:** the rule is instructions for the model, not enforced by a hook, and it has not been tried on real use. The four requests listed in the plan (an idea without an order, a medium request with the larger option, a small spelling fix, and an ideas round) were run once each as a simulation: a fresh agent read the skill files and answered the message in a scratch project, with numbered choices instead of the options tool and without hooks. In that run the file was written where and when the rule says, with the header line and the eight sections, and no file was written for the small fix. The same four requests have not been run in a session with the plugin installed.
- **No independent critique:** a prompt written this way has not been through a council, so nothing independent has challenged it. Its header says so, and the "what was checked" section is the place to see how much it rests on assumptions.
- **Review:** an independent review of the new text for contradictions with the amplifier, the sharpener and the skill file was done in two rounds, and its findings were fixed in the text. The last point it raised, a second options call after the amplifier's choice for an idea with no order to execute, was resolved by writing the next steps as plain lines; that last change was not sent back for another review round.

## 3.8.0 (2026-12-04)

A request is restated with its assumptions before it runs, and briefs sent to agents follow a short set of wording rules.

### Added

- **Request sharpener.** For a medium or large request, the main session writes «فهمت طلبك كده» in four lines before executing: the goal and why, the output and its form, the limits, and what "done" means. Anything the user did not say is filled with a written assumption marked «افتراض:». It stops and asks with clickable choices only when a wrong assumption would mean redoing the work, sending something to someone outside, or doing something that cannot be undone; otherwise it shows the four lines and continues, and the user can say «عدّل». It does not ask twice in a row: if the idea amplifier already asked, the four lines follow the choice with no second stop, except before something sent outside or irreversible. A small request sent to an agent gets only the brief rules. Small requests, questions, requests with specifications and acceptance criteria, and messages saying «زي ما قلت» or `as is` skip it. The rule is in `references/sharpen.md`.
- **Brief wording rules** (same file, part two): one line each, with its reason. They include giving the reason with a constraint, saying what to do rather than only what not to do, three to five varied examples inside `<example>` tags when the form of the output matters, XML tags to separate long material, plain wording without capital-letter warnings, and naming irreversible actions in the limits.
- **Per-model table** for Haiku, Sonnet and Opus agents: two to four brief adjustments per model, taken from each model's own prompting page in Anthropic's documentation (read on 2026-12-04), with the page linked in the row.

### Changed

- `SKILL.md` points to the sharpener from the understanding step and from the brief section, and lists it in the modes table; two lines were merged to stay within the length limit. `references/briefs.md` points to part two, and `references/amplify.md` says sharpening comes after the choice, without a second stop.

### Verification and known limitations

- **Tests:** 243 automated tests on Linux, plus `ruff check` and `ruff format --check`. The new ones are text-level: they pin the sentences that decide when it runs and when it stops, the four line names, the assumption marker, the rule against two stops in a row, that the skip words are the same set as in `references/amplify.md`, and that each model row has its page link.
- **Request sharpener:** the rule is instructions for the model, not enforced by a hook, and it has not been tried on real use. Four hand-run requests listed in the plan (a request with assumptions and a stop, a small fix, a clear medium request, and a request with «بس نفّذ») have not been run.
- **Model table:** it comes from one reading of three documentation pages on one date. The aliases haiku, sonnet and opus can point to another version later, and the pages can change.
- **Review:** an independent review of the new text for contradictions with the amplifier and the skill file has not been done yet.

## 3.7.0 (2026-12-01)

The control page is redesigned around what its owner needs to see first, and the four personal files become items with forms instead of raw text boxes.

### Added

- **Today page.** The control page opens on three cards: spend and first-time pass rate, what is waiting for a decision (unrated rows and parked ideas), and what is worth a look in the setup. Each card has one number, one sentence and one button, and loads on its own, so a failed source does not blank the page.
- **Ideas as cards.** Each idea shows its date, status and reason. A filter counts ideas per status, one click changes a status, and a short form adds an idea. Saved execution prompts stay listed below.
- **Rules, preferences and lessons as items**, each with an add form (text, scope, and for a preference an optional interpretation). The date is filled in. Every file keeps an "Edit as text" switch.
- **Usage charts.** Tokens per model and tokens per week, drawn as plain SVG with the numbers also available as a table, next to the strongest-model coverage line and the priorities from `ledger.py report`. A chart is never drawn from a single data point: one model or one week shows the number and a sentence.
- **Grouped inventory with search.** Sources are grouped by kind and collapsed, switched-off sources have their own group, and a search box filters by name across all groups.
- **Idea amplifier.** A request that builds something new (a tool, sheet, template, page, document, tracker, automation) is first offered as asked, a bigger version and a different angle, each labelled with the named move that produced it, as clickable choices. A deeper level, asked for with «وسّع», sends three independent agents with one move each, after stating the cost. Questions, fixes, small edits, requests with specifications and messages saying «زي ما قلت» or `as is` run as asked; a line in `owner.md` such as `- التطوير: مقفول` turns it off. Ideas not chosen are parked in `ideas.md`. The rule is in `references/amplify.md`; the session-start hook adds one sentence pointing to it, and the council applies it in its first step.
- **A note above the bundled agents** saying that planning, routing and the final verdict come from the main session on the strongest available model; the table lists execution only.

### Changed

- **Five entries instead of six tabs:** Today, Usage, Ideas, My rules, Settings and security. Council seats and bundled agents moved under Settings and security. Old links (`#status`, `#seats`, `#agents`, `#council`) open the section that replaced them.
- **Dark design that follows the system light setting,** with larger headings and designed empty, loading and error states. An empty state says what will appear and when; it never shows sample numbers.
- **Files are saved byte for byte.** `PUT /api/file` no longer converts Windows line endings, and a structured change rewrites only the line it targets: a status change touches the status cell, an added item adds one line. Any line the page does not recognise with confidence is kept as it is, in place. After every save the page reads the file back and compares; a difference is reported as an error with the name of the backup.
- **Mixed-direction text.** Text that comes from data is isolated, so an English description, a Windows path, an ISO date or a large number reads correctly inside the Arabic page, and long unbroken paths wrap instead of pushing the page off screen.
- **Weekly ideas round text** (`references/council.md`): a scheduled run that starts without the project clones it read-only first, each idea cites its evidence from a project file, and the run says so when it cannot see the ideas bank.

### Fixed

- A backup file name in a save message could render as a placeholder instead of the name.
- Text typed in the raw editor while another save was in flight could be discarded without a prompt.
- A list of warning kinds on the Today page could show its words out of order.

### Verification and known limitations

- **Tests:** 234 automated tests on Linux, plus `ruff check` and `ruff format --check`. They include an in-page self test of the document model on 20 or more sample files (tables with escaped pipes, text between tables, Windows and mixed line endings, a byte-order mark, no final newline, free-form lines), browser tests that compare files on disk byte for byte after form actions, and a layout check at three window widths.
- **Idea amplifier:** the rule is instructions for the model, not enforced by a hook, and it has not been tried on real use; the checks are text-level tests on the files and the hook sentence. The prior-art step read search-result summaries, not the full studies, and the studies concern writing and design, not engineering office work; no evidence was found that the named moves increase variety with current models. The deep level's cost (about 197 thousand tokens for three agents) is one measurement from one council run.
- **Review:** the structured editing was reviewed independently for data integrity twice, including generated inputs; the second review found no data loss, and its display findings were fixed before release. The idea amplifier text was reviewed independently for ambiguity and contradictions, and those findings were fixed too.
- **Windows:** the Today, Usage, Ideas (empty state), My rules and Settings pages of the new design were opened on one Windows 11 machine. The add forms, status changes, charts and inventory search have not been tested on Windows.
- **Not verified:** browsers other than Chromium; the page with a large ledger or a very long session; charts with more than a handful of models; screen readers.
- **By design:** the page still writes only `rules.md`, `owner.md`, `lessons.md` and `ideas.md`, through the same endpoint, with a backup before each save and a refusal when the file changed on disk. Existing item text is edited through "Edit as text"; the forms add items and change an idea's status. The ledger carries tokens, not money, so no cost figure is shown.

## 3.6.0 (2026-11-30)

The first release since 3.1.0. It adds a local control page, makes the dispatch ledger safe under concurrent use, measures the council, and turns the inventory into a real picture of what a Claude Code setup loads.

### Added

- **Control page.** `python3 scripts/ui.py` (`py -3 scripts\ui.py` on Windows), or say «لوحة الإدارة», opens a local page with six tabs: install status, usage (the ledger, with filters and rating of unrated rows), council ideas and saved execution prompts, council seats, your rules files, and bundled agents with the plugin inventory. Arabic right-to-left by default, with an English switch. Standard library only. The server listens on 127.0.0.1, needs a random token, checks host and origin, sends a strict content-security policy and makes no outbound connection. It writes only `rules.md`, `owner.md`, `lessons.md` and `ideas.md`, keeps the last 20 versions of each, and refuses a save when the file changed on disk after it was opened.
- **Council seats for office work** (`references/council-roster.md`): submittals reviewer, consultant follow-up, ICT and low-current engineer, technical-office engineer, field user.
- **Weekly ideas round:** the full text of a scheduled task that only proposes ideas and changes nothing (`references/council.md`). Nothing is scheduled for you.
- **Fable coverage and priorities in `ledger.py report`:** how many sessions with two or more dispatches included an agent on the strongest model, and up to five (model, kind) groups ordered by rework rate. The coverage line always states its limit: it counts agent rows, not whether a decision was followed.
- **Inventory** (`scripts/inventory.py`, read-only) now covers plugins installed from the terminal, plugins switched off in settings, MCP servers per source, and hooks registered directly in `settings.json`. A «worth a look» block reports an environment setting that redirects API traffic or sets a proxy, a user-level MCP server that points at the local machine, settings hooks that run on every tool call, and a status-line command. Only program names and host and port are shown; a command line, argument, environment value or address path is never printed.
- **English line in the session-start message**, for terminals that do not render right-to-left text.
- **SessionStart hook for Claude Code cloud sessions** (`.claude/hooks/session-start.sh`): installs `pytest` and `ruff` when they are missing.

### Changed

- **Ratings are appended rows.** `ledger.py rate` no longer rewrites `ledger.jsonl`; it appends a rating row, and every reader (`report`, `unrated`, `export-store`, the hooks, the control page) uses one merged view. Ledgers written by earlier versions read as before. `export-store` re-exports a row rated after it was synced, under its original document id.
- **Choices instead of typing.** Every question and every offered next step goes through the structured question tool, with the recommendation first; the session-start hook gives the model the same instruction.
- **Gate naming** (`SKILL.md`, section 5): for the plan, a change of approach and the final verdict of a multi-step task, the Maestro states how the strongest model took part.
- **Hook rows carry `session_id`** when the hook payload has it.

### Fixed

- **Lost ledger rows.** Rating a row while another process appended one could drop the new row. In a test with 200 concurrent appends and 20 ratings the previous code lost 8 to 11 rows per run; this release lost none.
- **Hooks on Windows.** Hook commands fall back to the `py -3` launcher when `python3` and `python` are not available, the commands shown to the model use the launcher that exists on the platform, and a project path with a space in it no longer breaks the cloud SessionStart hook.
- **Hook messages** no longer contain invisible direction marks, which some terminals showed as boxes.
- **Inventory counts.** Temporary folders and older generation copies of a plugin are no longer counted as separate plugins, and duplicate lists leave out plugins that are switched off.

### Measured

- **Council cost**, one run on one idea (2026-11-29), subagent tokens only: standard size, 3 agents, 197,154 tokens, about 15 seconds; full size, 5 agents, 335,448 tokens, about 37 seconds. A single measurement, not an average; the quick size was not measured.

### Verification and known limitations

- **Tests:** 156 automated tests on Linux, plus `ruff check` and `ruff format --check`.
- **Windows:** the hooks, the session-start line, ledger rating and the inventory were each exercised on one Windows 11 machine with Claude Code 2.1.332. The control page has not been tested on Windows. Concurrent appends to the ledger from several processes are not guaranteed to be atomic on Windows.
- **Not verified:** the control page in browsers other than Chromium or over a long session; the acceptance reviewer of the full council size; the coverage figure on a ledger with many sessions; hook commands written in PowerShell syntax or with single quotes in the inventory (the label may fall back to the first word); the SessionStart hook in a fresh cloud session.
- **By design:** hooks record and inform, they cannot make the model use a tool or follow a rule. The coverage line reads zero when the session itself runs on the strongest model or uses the advisor.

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
