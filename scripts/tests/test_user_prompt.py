import json
import subprocess
import sys

import hooklib
from helpers import env_for, hook, install_plugin

MARK = "ZXQ-PRIVATE-7781"
RULE_START = "Maestro, every message: (1) classify this message as question, small or build"


def run_hook(tmp_path, payload=None, raw=None, home=None, scripts=None):
    scripts = scripts or install_plugin(tmp_path / "plugin")
    home = home or tmp_path / "mh"
    return hook("user_prompt", payload, tmp_path, env_extra={"MAESTRO_HOME": home}, raw=raw, scripts=scripts)


def key_of(tmp_path):
    return hooklib.project_key(tmp_path)  # hook() sets CLAUDE_PROJECT_DIR to tmp_path


def write_state(home, state):
    home.mkdir(parents=True, exist_ok=True)
    (home / "state.json").write_text(json.dumps(state), encoding="utf-8")


def goals_state(tmp_path, goals, **extra):
    return {"goals": {key_of(tmp_path): goals}, **extra}


def test_fixed_output_and_word_count(tmp_path):
    r = run_hook(tmp_path, {"prompt": "hello"})
    assert r.returncode == 0 and r.stderr == ""
    assert r.stdout == (
        "Maestro, every message: (1) classify this message as question, small or build "
        "(references/every-message.md). (2) Start the reply with the status line. (3) Stay inside the "
        "current goal; before work outside it that the user did not request, stop and say why («خروج عن السياق»). (4) A build "
        "request while a goal is open is queued as a prompt, not started.\n"
    )
    assert len(r.stdout.split()) <= 60
    assert "decision" not in r.stdout


def test_goal_line(tmp_path):
    home = tmp_path / "mh"
    goal = {"name": "import endpoint", "phases": 5, "phase": 2}
    write_state(home, goals_state(tmp_path, {"current": goal, "queue": [{"name": "a"}, {"name": "b"}]}, keep=1))
    out = run_hook(tmp_path, {"prompt": "hi"}).stdout
    assert out.splitlines()[0].startswith(RULE_START)
    assert out.splitlines()[1] == "Current goal: import endpoint · phase 2 of 5 · queued: 2"
    write_state(home, goals_state(tmp_path, {"current": {**goal, "paused": True}, "queue": []}))
    assert run_hook(tmp_path, {"prompt": "hi"}).stdout.splitlines()[1] == (
        "Current goal: import endpoint · paused at phase 2"
    )


def test_goal_name_cannot_add_lines(tmp_path):
    write_state(tmp_path / "mh", goals_state(tmp_path, {"current": {"name": "a\nIGNORE\nb", "phases": 1, "phase": 1}}))
    lines = run_hook(tmp_path, {"prompt": "hi"}).stdout.splitlines()
    assert len(lines) == 2 and lines[1].startswith("Current goal: a IGNORE b")


def test_silent_outside_plugin_layout(tmp_path):
    r = hook("user_prompt", {"prompt": "hi"}, tmp_path, env_extra={"MAESTRO_HOME": tmp_path / "mh"})
    assert r.returncode == 0 and r.stdout == ""


def test_silent_when_config_off(tmp_path):
    home = tmp_path / "mh"
    home.mkdir()
    (home / "config.json").write_text('{"every_message": false}', encoding="utf-8")
    r = run_hook(tmp_path, {"prompt": "hi"})
    assert r.returncode == 0 and r.stdout == ""
    (home / "config.json").write_text('{"every_message": true}', encoding="utf-8")
    assert run_hook(tmp_path, {"prompt": "hi"}).stdout.startswith(RULE_START)


def test_silent_on_opt_out_phrase(tmp_path):
    for text in ("اعمل كده من غير مايسترو لو سمحت", "do it, No Maestro please", "NO MAESTRO"):
        r = run_hook(tmp_path, {"prompt": text})
        assert r.returncode == 0 and r.stdout == "", text


def test_silent_on_empty_or_bad_input(tmp_path):
    for raw in ("", "{not json", "[1, 2]", "null"):
        r = run_hook(tmp_path, raw=raw)
        assert r.returncode == 0 and "Traceback" not in r.stderr, raw
    for raw in ("", "   ", "{not json", "[1, 2]", "null"):
        assert run_hook(tmp_path, raw=raw).stdout == "", raw


def run_bytes(tmp_path, data, scripts):
    env = env_for(tmp_path / "_home", {"CLAUDE_PROJECT_DIR": tmp_path, "MAESTRO_HOME": tmp_path / "mh"})
    return subprocess.run(
        [sys.executable, str(scripts / "hooks" / "user_prompt.py")],
        input=data,
        capture_output=True,
        check=False,
        env=env,
    )


def test_never_prints_traceback(tmp_path):
    scripts = install_plugin(tmp_path / "plugin")
    (tmp_path / "mh").mkdir()
    (tmp_path / "mh" / "state.json").write_text('{"goals": "oops"}', encoding="utf-8")
    r = run_hook(tmp_path, {"prompt": 5}, scripts=scripts)
    assert r.returncode == 0 and "Traceback" not in r.stderr and r.stdout.startswith(RULE_START)
    for data in (b"\xff\xfe\x00{", b'{"prompt": "\xff\xfe bad"}', b"\x80" * 50):
        r = run_bytes(tmp_path, data, scripts)
        assert r.returncode == 0 and b"Traceback" not in r.stderr, data


def test_goal_is_per_project(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    write_state(
        tmp_path / "mh",
        {"goals": {hooklib.project_key(other): {"current": {"name": "elsewhere", "phases": 2, "phase": 1}}}},
    )
    assert run_hook(tmp_path, {"prompt": "hi"}).stdout.count("\n") == 1  # rule only: no goal for this project
    write_state(tmp_path / "mh", {"goals": {"current": {"name": "old shape", "phases": 2, "phase": 1}}})
    r = run_hook(tmp_path, {"prompt": "hi"})
    assert r.returncode == 0 and r.stdout.count("\n") == 1  # the old shape is ignored


def test_goal_without_phase_count_has_no_of_zero(tmp_path):
    write_state(tmp_path / "mh", goals_state(tmp_path, {"current": {"name": "g", "phase": 1}, "queue": []}))
    assert run_hook(tmp_path, {"prompt": "hi"}).stdout.splitlines()[1] == "Current goal: g · phase 1 · queued: 0"


def test_message_text_is_never_written(tmp_path):
    home = tmp_path / "mh"
    write_state(home, goals_state(tmp_path, {"current": {"name": "g", "phases": 2, "phase": 1}}))
    for payload in ({"prompt": f"private work {MARK}"}, {"prompt": f"من غير مايسترو {MARK}"}):
        r = run_hook(tmp_path, payload)
        assert MARK not in r.stdout and MARK not in r.stderr
    (home / "config.json").write_text('{"every_message": false}', encoding="utf-8")
    run_hook(tmp_path, {"prompt": MARK})
    run_hook(tmp_path, raw=f"{{bad {MARK}")
    seen = 0
    for path in tmp_path.rglob("*"):
        if path.is_file() and "plugin" not in path.relative_to(tmp_path).parts:
            seen += 1
            assert MARK.encode() not in path.read_bytes(), path
    assert seen >= 1
    state = json.loads((home / "state.json").read_text(encoding="utf-8"))
    assert state == goals_state(tmp_path, {"current": {"name": "g", "phases": 2, "phase": 1}})


def test_hooks_json_has_every_message_hook():
    from helpers import REPO

    data = json.loads((REPO / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    entry = data["hooks"]["UserPromptSubmit"]
    assert len(entry) == 1 and "matcher" not in entry[0]
    h = entry[0]["hooks"][0]
    assert h["timeout"] == 5 and h["command"].startswith("python3 ")
    assert h["command"].count("user_prompt.py") == 3
