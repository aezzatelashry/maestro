"""SessionStart hook: show that Maestro is on and brief the model."""

import sys
from pathlib import Path

import hooklib as h

LIMIT = 3000
RULES_CAP, OWNER_CAP, LESSONS_CAP = 600, 900, 500
RULES_HEAD = "User rules (take precedence over the skill defaults):"
OWNER_HEAD = "Owner profile (follow without being reminded):"
LESSONS_HEAD = "Lessons from past runs:"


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


def menu_path():
    return Path(__file__).resolve().parents[2] / "skills" / "maestro" / "references" / "menu.md"


def menu_line():
    """The first-message rule, or "" when the menu file is not shipped (per-project layout)."""
    path = menu_path()
    if not path.is_file():
        return ""
    return (
        "If the user's first message is not a concrete task (a greeting, 'continue', something vague), "
        f"show the menu from {path} as pick-an-option choices; if it is a concrete task, do the task."
    )


def amplify_path():
    return Path(__file__).resolve().parents[2] / "skills" / "maestro" / "references" / "amplify.md"


def amplify_line():
    """The idea-amplifier rule, or "" when the file is not shipped (per-project layout)."""
    path = amplify_path()
    if not path.is_file():
        return ""
    return (
        f"Before executing a request that builds something new, apply {path}; "
        "skip it for fixes and small edits, and when the user tells you to run it as asked («زي ما قلت», «بس نفّذ», «كما هو», `as is`)."
    )


def every_message_path():
    return Path(__file__).resolve().parents[2] / "skills" / "maestro" / "references" / "every-message.md"


def every_message_line():
    """The every-message rule, or "" when the file is not shipped (per-project layout)."""
    path = every_message_path()
    if not path.is_file():
        return ""
    return (
        "On every message, classify it, start the reply with the status line and stay inside the "
        f"current goal (one goal at a time, new builds are queued), as in {path}; skip it when the user says «من غير مايسترو»."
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
    msg = f"{msg}\n{en}"

    front = [x for x in (intro(), AGENTS, menu_line(), amplify_line(), every_message_line()) if x]
    tail = [f"Unrated dispatches: {unrated} (run `{h.ledger_cmd()} unrated`)"] if unrated else []
    used = len("\n\n".join([*front, *tail]))

    rules = read(cdir / "rules.md").strip()
    owner = [x.rstrip() for x in read(cdir / "owner.md").splitlines() if x.startswith("- ")]
    lessons = [x.strip() for x in read(cdir / "lessons.md").splitlines() if x.strip()][-5:]

    def room(head, cap):
        return min(cap, LIMIT - used - len(head) - 3)

    blocks = {}
    for key, head, cap in (
        ("rules", RULES_HEAD, RULES_CAP),
        ("owner", OWNER_HEAD, OWNER_CAP),
        ("lessons", LESSONS_HEAD, LESSONS_CAP),
    ):
        budget = room(head, cap)
        if budget <= 0:
            continue
        if key == "rules":
            body = rules[:budget].rstrip()
        else:
            body = "\n".join(newest_within(owner if key == "owner" else lessons, budget))
            if key == "owner":
                body = with_settings(body, owner, budget)
        if body:
            blocks[key] = f"{head}\n{body}"
            used += len(blocks[key]) + 2

    parts = [*front, *(blocks[k] for k in ("rules", "owner", "lessons") if k in blocks), *tail]
    context = "\n\n".join(parts)[:LIMIT]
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
