[Back to README](../README.md)

# Council mode

For an idea that is not yet a task. Start a message with «فكرة:» or `idea:`, or say «مجلس» or «هات أفكار» (an ideas round: five ideas for the current project, ranked by value over effort).

Three sizes:

- **Quick** (default): Maestro alone, three seats in one reply, no agents.
- **Standard:** three independent `expert` agents on Sonnet; the criticism and the merge are done by Maestro.
- **Full:** four `expert` agents on Sonnet, an independent contrarian on Opus, a prior-art step, and an acceptance reviewer after the build. It shows the agent count and waits for your approval before spending.

The council sharpens the idea into five lines, seats specialists chosen for it, collects their proposals independently, criticises them, and returns **three alternatives** (safe, strong, unconventional) with one recommendation. The one you pick becomes an **execution prompt** with numbered acceptance criteria and the usual routing table, saved as a file. Then it **stops for your approval**. Alternatives you did not pick go to `~/.claude/maestro/ideas.md`, so a rejected idea is not offered again.

**Cost, measured:** one run on one idea (2026-11-29), subagent tokens only: standard size, 3 agents, 197,154 tokens, about 15 seconds; full size, 5 agents, 335,448 tokens, about 37 seconds. A single measurement, not an average; the quick size was not measured.

The seats are in `references/council-roster.md`: three fixed seats (contrarian, user advocate, cost keeper) and seats by field, including office work (submittals reviewer, consultant follow-up, ICT and low-current engineer, technical-office engineer, field user). You can add your own seats in `rules.md`. Seats are roles played by the same models, not people with experience. A text for a weekly ideas round is included; nothing is scheduled for you.
