"""UserPromptSubmit hook: remind the model of the every-message rule and the current goal.

Reports, never blocks: it prints context and exits 0 in every case. Privacy: the message text is read
only to look for the opt-out phrase; it is never written to a file, a log or state.json, and never
truncated or measured. Nothing here logs errors, so an exception cannot carry the text anywhere.
"""

import json
import sys

import hooklib as h

RULE = (
    "Maestro, every message: (1) classify this message as question, small or build "
    "(references/every-message.md). (2) Start the reply with the status line. (3) Stay inside the "
    "current goal; before work outside it that the user did not request, stop and say why («خروج عن السياق»). (4) A build "
    "request while a goal is open is queued as a prompt, not started."
)
OPT_OUT = ("من غير مايسترو", "no maestro")
NAME_CAP = 80


def read_stdin_json():
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    data = json.loads(raw) if raw.strip() else None
    return data if isinstance(data, dict) else None


def clean(value):
    return " ".join(str(value).split())[:NAME_CAP]


def whole(value, default=0):
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def goal_line(state, key):
    """The 'Current goal' line for this project from state.json, or '' when it has no open goal."""
    all_goals = state.get("goals")
    goals = all_goals.get(key) if isinstance(all_goals, dict) else None
    if not isinstance(goals, dict) or not isinstance(goals.get("current"), dict):
        return ""
    cur = goals["current"]
    name = clean(cur.get("name", ""))
    if not name:
        return ""
    phase = whole(cur.get("phase"), 1)
    if cur.get("paused") is True:
        return f"Current goal: {name} · paused at phase {phase}"
    queue = goals.get("queue")
    queued = len(queue) if isinstance(queue, list) else 0
    total = whole(cur.get("phases"))
    where = f"phase {phase} of {total}" if total > 0 else f"phase {phase}"
    return f"Current goal: {name} · {where} · queued: {queued}"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not h.is_plugin_layout() and not (h.hooks_dir() / "VERSION").is_file():
        return 0
    payload = read_stdin_json()
    if payload is None:
        return 0
    prompt = payload.get("prompt")
    if isinstance(prompt, str) and any(k in prompt.lower() for k in OPT_OUT):
        return 0
    cdir = h.data_dir(h.project_dir(payload))
    if h.read_config(cdir).get("every_message") is False:
        return 0
    lines = [RULE]
    goal = goal_line(h.read_state(cdir), h.project_key(h.project_dir(payload)))
    if goal:
        lines.append(goal)
    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:  # noqa: BLE001
        code = 0
    sys.exit(code)
