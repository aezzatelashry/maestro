"""SessionStart hook: show that Maestro is on and brief the model."""

import sys
from pathlib import Path

import hooklib as h

LIMIT = 4000
REF_LINE = "REF = ROOT/skills/maestro/references"
RULES_CAP, OWNER_CAP, LESSONS_CAP = 600, 1400, 500
RULES_HEAD = "User rules (take precedence over the skill defaults):"
OWNER_HEAD = "Owner profile (follow without being reminded):"
LESSONS_HEAD = "Lessons from past runs:"


GUIDE = (
    "إزاي بيشتغل معاك:\n"
    "• سؤال: بيرد على طول.\n"
    "• تعديل صغير: بينفّذ ويقولك «تم».\n"
    "• شغل جديد: الأول بيقولك فهم إيه في 4 سطور (الهدف، الناتج، الحدود، إمتى نعتبره خلص)، وبعدين يبدأ.\n"
    "• فكرة: ابدأ بـ «فكرة:» وهيطلّعلك 3 بدائل ورأي معارض وبرومبت جاهز.\n"
    "• ايميل: اكتب «ايميل» ومعاها الطلب، وهيطلع جاهز ومختصر، ومعاه 3 ملاحظات تتعلّم منها. «ايميل مراوغ» بيحميك من غير كدب.\n"
    "• التوفير: الشغل الكبير على موديل أرخص، والأقوى للتخطيط والمراجعة.\n"
    "• تقفله: اكتب «من غير مايسترو»."
)


def intro():
    return (
        "The Maestro plugin (elashry-maestro) is active. For any request with two or more "
        "substantial pieces of work use its `maestro` skill on your own. When a message starts with "
        "«فكرة:» or `idea:`, or asks for a council («مجلس») or for ideas, use the skill's council mode. Subagent runs are "
        "logged automatically by a hook: do not log them by hand; rate them with "
        f"`{h.ledger_cmd()} rate --agent-id ID --outcome pass|rework|escalated|fail` once you "
        "have judged them. Whenever you ask the user anything or offer a next step (merge, run, delete, continue), "
        "use the structured question tool with clickable choices, the recommended one first, instead of asking "
        "them to type a reply; if that tool is unavailable, number the choices."
    )


AGENTS = (
    "Bundled agents: `elashry-maestro:runner` (Haiku, long commands), `elashry-maestro:builder` (Sonnet), "
    "`elashry-maestro:reviewer` (Sonnet, ordinary review), `elashry-maestro:deep-reviewer` (Opus, risky review), "
    "`elashry-maestro:expert` (Sonnet, one council seat)."
)


SKILL_REL = Path("skills") / "maestro"
SKILL_POINTER = "The rest of Maestro's instructions are in skills/maestro/SKILL.md of the plugin."


def skill_dir():
    return Path(__file__).resolve().parents[2] / SKILL_REL


def ref_exists(name):
    return (skill_dir() / "references" / name).is_file()


def files_line():
    """The one place the plugin path is written; the sentences below say REF/... and ROOT/... instead."""
    return f"ROOT = {skill_dir().parents[1]}\n{REF_LINE}"


def menu_line():
    """The first-message rule, or "" when the menu file is not shipped (per-project layout)."""
    if not ref_exists("menu.md"):
        return ""
    return (
        "If the user's first message is not a concrete task (a greeting, 'continue', something vague), "
        "show the menu from REF/menu.md as pick-an-option choices; if it is a concrete task, do the task."
    )


def amplify_line():
    """The idea-amplifier rule, or "" when the file is not shipped (per-project layout)."""
    if not ref_exists("amplify.md"):
        return ""
    return (
        "Before executing a request that builds something new, apply REF/amplify.md; "
        "skip it for fixes and small edits, and when the user tells you to run it as asked («زي ما قلت», «بس نفّذ», «كما هو», `as is`)."
    )


def every_message_line():
    """The every-message rule, or "" when the file is not shipped (per-project layout)."""
    if not ref_exists("every-message.md"):
        return ""
    return (
        "On every message, classify it, start the reply with the status line and stay inside the "
        "current goal (one goal at a time, new builds are queued), as in REF/every-message.md; skip it when the user says «من غير مايسترو»."
    )


def writing_line():
    """The writing rule, or "" when the file is not shipped (per-project layout)."""
    if not ref_exists("writing.md"):
        return ""
    return (
        "Write for the user in plain, short Egyptian Arabic, no filler (REF/writing.md; open it only for "
        "emails or long text). «ايميل» / «ايميل مراوغ» = its email sections. Checker: ROOT/scripts/writing_check.py"
    )


def compact_intro():
    """Only what must survive a very long install path: that Maestro is on and the ledger command."""
    return (
        "The Maestro plugin (elashry-maestro) is active. Subagent runs are logged automatically by a hook: "
        f"do not log them by hand; rate them with `{h.ledger_cmd()} rate --agent-id ID --outcome "
        "pass|rework|escalated|fail` once you have judged them."
    )


def read(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def newest_within(lines, cap):
    kept, size = [], 0
    for line in reversed(lines):
        if size + len(line) + 1 > cap:
            break
        kept.append(line)
        size += len(line) + 1
    return list(reversed(kept))


SETTING = "- التطوير:"


def with_settings(body, owner, budget):
    """A setting line is kept even when newer owner lines fill the budget."""
    kept = body.splitlines()
    for line in owner:
        if line.startswith(SETTING) and line not in kept and len(line) <= budget:
            while kept and len("\n".join([*kept, line])) > budget:
                kept.pop(0)
            kept.append(line)
    return "\n".join(kept)


def main(payload, cdir):
    if not h.is_plugin_layout() and not (h.hooks_dir() / "VERSION").is_file():
        return
    lines = h.ledger_lines(cdir) or []
    total = len(h.ledger_rows(lines))
    unrated = h.count_unrated(lines)
    msg = f"المايسترو شغّال هنا · الإصدار {h.ltr(h.version())} · {h.ltr(total)} تكليف مسجّل"
    en = f"Maestro {h.version()} is on · {total} dispatches logged"
    if unrated:
        msg += f", {h.ltr(unrated)} بدون تقييم"
        en += f", {unrated} unrated"
    spilled = h.spill_count(cdir / "ledger.jsonl")
    if spilled:
        msg += f", {h.ltr(spilled)} صف مستني في ملف مؤقت"
        en += f", {spilled} spilled row file(s) waiting"
    msg = f"{msg}\n{en}\n{GUIDE}"

    rules = read(cdir / "rules.md").strip()
    owner = [x.rstrip() for x in read(cdir / "owner.md").splitlines() if x.startswith("- ")]
    lessons = [x.strip() for x in read(cdir / "lessons.md").splitlines() if x.strip()][-5:]
    tail = [f"Unrated dispatches: {unrated} (run `{h.ledger_cmd()} unrated`)"] if unrated else []

    # The user's share (rules, owner profile, lessons) is reserved first, at its own caps, and the fixed
    # text shrinks to make room. Order, cheapest loss first:
    #   1. lessons (a hint, not an instruction);
    #   2. the every-message line (its full text stays in SKILL.md, which the pointer line names);
    #   3. user rules, as much as needed (a prefix is kept, as before);
    #   4. the writing line, the idea-amplifier line, then the menu line (and the ROOT line with the last
    #      of them), then the bundled-agents list;
    #   5. the long intro, cut to the ledger command alone;
    #   6. the owner profile, only when nothing else is left (an absurdly long plugin path).
    # Why the every-message line goes before the others: existing tests pin the agents list, the menu and
    # the amplifier sentence next to a full-size owner file and full-size rules, so those three stay while
    # the rules still have something to give.
    caps = {"rules": RULES_CAP, "owner": OWNER_CAP, "lessons": LESSONS_CAP}

    def block(key):
        head = {"rules": RULES_HEAD, "owner": OWNER_HEAD, "lessons": LESSONS_HEAD}[key]
        if caps[key] <= 0:
            return None
        if key == "rules":
            body = rules[: caps[key]].rstrip()
        else:
            body = "\n".join(newest_within(owner if key == "owner" else lessons, caps[key]))
            if key == "owner":
                body = with_settings(body, owner, caps[key])
        return f"{head}\n{body}" if body else None

    optional = {
        "agents": AGENTS,
        "menu": menu_line(),
        "amplify": amplify_line(),
        "every": every_message_line(),
        "writing": writing_line(),
    }
    dropped = set()
    state = {"compact": False}

    def assemble():
        def live(name):
            return optional[name] if name not in dropped else ""

        files = files_line() if any(live(n) for n in ("menu", "amplify", "every", "writing")) else ""
        cut = state["compact"] or dropped & {"menu", "amplify", "every", "writing"}
        first = compact_intro() if state["compact"] else intro()
        user = [block(k) for k in ("rules", "owner", "lessons")]
        parts = [first, live("agents"), files, live("menu"), live("amplify"), live("every"), live("writing")]
        parts += [SKILL_POINTER if cut else "", *user, *tail]
        return "\n\n".join(x for x in parts if x)

    def squeeze(key):
        while len(assemble()) > LIMIT and caps[key] > 0:
            caps[key] = max(0, caps[key] - (len(assemble()) - LIMIT))

    def drop(name):
        if len(assemble()) > LIMIT and optional[name]:
            dropped.add(name)

    squeeze("lessons")
    drop("every")
    squeeze("rules")
    for name in ("writing", "amplify", "menu", "agents"):
        drop(name)
    state["compact"] = len(assemble()) > LIMIT
    squeeze("owner")
    context = assemble()[:LIMIT]
    h.emit(
        {
            "systemMessage": msg,
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": context,
            },
        }
    )


if __name__ == "__main__":
    sys.exit(h.run_hook(main))
