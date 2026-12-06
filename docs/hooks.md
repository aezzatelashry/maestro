[Back to README](../README.md)

# Hooks

Since 2.3.0 the plugin ships small local Python scripts that Claude Code runs itself, so logging does not depend on the model remembering it. There are four hooks:

- **Session start:** a banner (`المايسترو شغّال هنا`, with an English line for terminals that do not render right-to-left text), and your rules, owner profile and last lessons are added to the context.
- **Each subagent stops:** one line (model, role, new work, cache reads, duration), and one `unrated` row is appended to `~/.claude/maestro/ledger.jsonl`.
- **End of a run:** a one-time reminder to rate the new rows and, if `dashboard.md` exists, to sync the dashboard.
- **Each message you send** (`UserPromptSubmit`, since 3.10.0): a fixed reminder of about 60 words, plus one line with the current goal if the project has one. It tells the model to classify the message, start the reply with the status line, stay inside the current goal and queue a build request while a goal is open (see [Every message](modes.md#every-message)). It reads the text of your message only to look for the opt-out phrase; it does not save it, in any file or log, not even shortened. It reports and never blocks: on any error it prints nothing and exits with 0. It adds about 60 words to the context of every message; what that costs in tokens has not been measured.

Each hook command tries `python3`, then `python`, then the `py -3` launcher. The commands are in [Ledger and report](ledger.md).

**Install note:** hooks work only when installed as the plugin, not as the standalone skill.

**Turn off or limit:**

- `MAESTRO_HOME`: environment variable that moves the data directory.
- `config.json` in the data directory: `{"every_message": false}` turns off the per-message hook (the phrase «من غير مايسترو» or `no maestro` in a message turns it off for that message only); `{"nudge": false}` stops the end-of-run reminder; `{"log_task_text": false}` stops storing the first 80 characters of each agent's prompt.

**Optional status line** (a plugin cannot ship one, so add it to your own settings):

```json
{"statusLine":{"type":"command","command":"python3 \"<path to plugin>/scripts/hooks/statusline.py\""}}
```

On Windows the launcher is `py -3`: `"command":"py -3 \"<path to plugin>/scripts/hooks/statusline.py\""`.

**Windows:** the hooks, the session-start line, ledger rating and the inventory were each exercised on one Windows 11 machine with Claude Code 2.1.332. Details and what remains unverified are in [Known limitations](limitations.md).
