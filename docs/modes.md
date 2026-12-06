[Back to README](../README.md)

# What it does and how to use it

## What it does

- **Sizes the request** (small, medium, large or sensitive). The size decides which steps run, so a small edit does not get a full plan.
- **Writes a plan** as a task table: model, files, skills and the evidence that proves each task is done.
- **Routes by kind of work**, and tunes the routing over time from a log of real outcomes.
- **Writes a complete brief** for every executor, since the executor knows only what the brief says.
- **Reviews the work itself.** An executor's report is not evidence: Maestro reads the diff and runs the checks.
- **For large work**, writes a pre-mortem before dispatch and sends the result to an independent reviewer with a fresh context.
- **Has run limits.** If a task still fails after moving to a bigger model, or the plan grows too much, it stops and asks you.
- **Keeps state** in `docs/STATUS.md`, so a new session picks up where the last one stopped.
- **Handles documents too:** tender responses, submittals, project reports, decks and BOQs. Every figure is traced to its source, and nothing is invented.
- **Learns.** Lessons and the run log live in `~/.claude/maestro/`, outside the plugin, so updates do not erase them.
- **Council mode:** turns an idea into three alternatives and an execution prompt. See [Council mode](council.md).
- **Bundled agents** with a pinned model: `runner` (Haiku), `builder`, `reviewer` and `expert` (Sonnet), `deep-reviewer` (Opus, for money, data, auth, security, migrations and concurrency).
- **Modes**, picked in plain words: a menu of choices, plan only, spend and quality (watch), a live dashboard of the ledger, an audit of installed skills and plugins, and an update of the plugin from evidence.
- **Control page** and **inventory of your setup:** two local tools, described in [control page](control-page.md) and [inventory](inventory.md).
- **Owner profile.** Your corrections and standing preferences are kept as dated lines in `~/.claude/maestro/owner.md`; you can show, edit or delete them.

## Use

Say "maestro" or «المايسترو», or run the command for the way you installed it

```
/elashry-maestro:maestro       # plugin
/elashry-pro-maestro-skill     # standalone skill
```

Everything else is plain words, no command to remember

| Say or type | What happens |
|---|---|
| maestro, «المايسترو» | With a task, it runs it. With a greeting or nothing specific, it shows a menu of choices |
| «القائمة» | The menu: new idea, new work (plan first), continue where you stopped, spend and maintenance |
| «فكرة: ...» or `idea: ...`, «مجلس» | Council mode: three alternatives and an execution prompt, then it stops for approval |
| Any request that builds something new; «وسّع» to go deeper | Idea amplifier: your request as asked, a bigger version and a different angle, each with the move that produced it, as choices; «زي ما قلت» runs it as asked (`references/amplify.md`) |
| A medium or large request; «حسّن الطلب» | Request sharpener: «فهمت طلبك كده» in four lines (goal, output, limits, what done means) with written assumptions; it is written to stop only when a wrong assumption would mean redoing the work, sending something outside, or something irreversible (instructions for the model, not yet tried on real use). Brief wording rules and a per-model table (`references/sharpen.md`) |
| After choosing in the idea amplifier; or an idea with no order to execute («عندي فكرة»، «إيه رأيك لو») | Instant prompt: an execution prompt file in a fixed template (eight sections, assumptions marked «افتراض:»), without a council and without a second stop; the file says there was no independent critique (instructions for the model, not yet tried on real use) (`references/templates/prompt.md`) |
| «هات أفكار» | Five ideas for the current project, ranked by value over effort |
| «ورّيني الخطة الأول» | Plan only: the task table and routing, no executors until you approve |
| «صرفنا قد إيه» | Spend and quality report from the ledger |
| «ورّيني اللوحة» | Live dashboard of the ledger (built with the Claude artifact tool) |
| «لوحة الإدارة» | Starts the local control page |
| «جرد الإضافات» | Runs the inventory and proposes what to keep or disable |
| «ورّيني ملفي» | Shows your owner profile; you can edit or delete lines |
| «حدّث المايسترو» | Updates the plugin from evidence |
