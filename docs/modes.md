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

## Every message

Since 3.10.0 a fourth hook reminds the model of one rule on every message you send. The rule is in `references/every-message.md`. It works only when Maestro is installed as the plugin, and it is an instruction to the model, not enforced code: it has not been tried on real use, and a reply can come back without the status line. How to turn it off is at the end of this section; the hook itself is described in [Hooks](hooks.md).

**The ladder.** Each message is put in one of three degrees before anything else:

| Degree | What it is | What happens |
|---|---|---|
| Question | A question, a request for an opinion or a review, chat | A direct answer: no amplifier, no four lines, no file |
| Small | A clear edit in one or two files, with a one-line "done" | One "understood" sentence in the status line, then the work. No stop and no four lines |
| Build | Medium or large work, a big change, a one-off output of medium or large size, or an idea with no order to execute | The idea amplifier, then an execution prompt (instant prompt), as in [the modes above](#use) |

Two rules decide the edge cases. The size rules in `SKILL.md` decide the degree; the "execute directly" rows and the skip words (`as is`, «زي ما قلت») only decide whether the amplifier options are shown. If it is not clear which of two degrees applies, the higher one is used. A reply that is not an answer to your message, such as one after an executor report, is marked as a follow-up.

**The status line.** The first line of every reply, always in this Arabic form. An illustrative example, with the parts that do not apply left out:

```
المايسترو · بناء · العدسة: برمجة · فهمت: أضيف تصدير CSV للفواتير · الهدف الحالي: تصدير الفواتير، المرحلة 2 من 5 · في الطابور: 1
```

Fields in order: degree, lens (the domain the prompt is written for, one of the existing council seats in `references/council-roster.md`; «(افتراض)» is added when it was a guess), the one-sentence understanding, the current goal with its phase, and the number waiting in the queue. With no open goal, the goal and queue fields are left out. If the goal is stopped because of a message outside it, the line says it is stopped at its phase.

**One goal at a time, and the queue.** The current goal is kept per project in `state.json` with `ledger.py goal` (see [Ledger and report](ledger.md)). While a goal is open, a new build request gets its execution prompt written and is queued behind the current goal; it does not start. The queue answers the question of order, and you decide it. To change the order say «بدّل» or «وقّف الحالي»: the current goal is recorded as stopped at its phase and the head of the queue becomes current. Questions and small edits inside the current goal run normally, and Maestro never starts a goal of its own.

**The context guard.** Before any work outside the phases of the current goal that your message did not ask for (an executor, a file, a research task, a diagnosis), Maestro stops and writes «خروج عن السياق» in four lines: what it is, why it is needed, roughly what it costs (a number, with its source), and what happens if it is not done. Then it asks, with the recommendation first: **continue inside the goal**, **allow this exit**, or **park it in the idea bank**. The guard applies to Maestro's own initiative and its executors, not to your messages: a request of yours outside the goal is classified like any other message, and a build request is queued. Something found on the side that does not stop the goal is written as a `parked` line in `ideas.md` and mentioned in one line; it is not carried out. What the goal cannot continue without counts as part of the goal, not as an exit. The guard's stop is the only one this file adds, and it shares one options call with any other stop in the same reply.

**The counter.** In the execution prompt, the task table gets three columns (status, token estimate, time estimate), a total line and a source line. In each reply during execution there is one progress line, for example:

```
المرحلة 2 من 5 · خلص: ... · باقي: ... · tokens: 180 ألف من تقدير 420 ألف (تخمين × 1.5) · الباقي حوالي 40 دقيقة (تخمين)
```

At the end, the actual figures are shown next to the estimates. Every estimate carries its source. «من سجلك (n تشغيلة)» means `ledger.py estimate` returned an average over at least 5 runs of the same model and role that have a recorded token count. «تخمين» means it did not, and the figure comes from a default table in the rules file, which is a measurement of one session and not an average, multiplied by 1.5 because the actual figure in that session was about one and a half times the estimate. The counter covers executors only: the main session's own tokens are not in the ledger and are not counted.

**Turning it off.** Put `{"every_message": false}` in `config.json` in `~/.claude/maestro/`, and the hook prints nothing. Or write «من غير مايسترو» (or `no maestro`) in a message to skip it for that message only. When it is off, nothing in `references/every-message.md` applies, and the amplifier, the sharpener and the council work by their own rules.
