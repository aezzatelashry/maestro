"""SessionStart context: bundled agents line, first-message menu rule, size cap."""

import json
from pathlib import Path

from helpers import hook, install_plugin

LIMIT, OWNER_CAP = 4000, 1400


def long_root(tmp_path, length):
    """A plugin root whose path is exactly `length` characters, built from folders of at most 100 characters."""
    parent = tmp_path
    missing = length - len(str(tmp_path / "plugin"))
    while missing > 0:
        name = "d" * min(missing - 1, 100) if missing > 1 else "d"
        parent = parent / name
        missing -= len(name) + 1
    return parent / "plugin"


def plugin_with_menu(tmp_path, menu=True, amplify=True, every=True, root=None):
    root = root or tmp_path / "plugin"
    scripts = install_plugin(root)
    if menu:
        ref = root / "skills" / "maestro" / "references"
        ref.mkdir(parents=True)
        (ref / "menu.md").write_text("# menu\n", encoding="utf-8")
    if amplify:
        ref = root / "skills" / "maestro" / "references"
        ref.mkdir(parents=True, exist_ok=True)
        (ref / "amplify.md").write_text("# amplify\n", encoding="utf-8")
    if every:
        ref = root / "skills" / "maestro" / "references"
        ref.mkdir(parents=True, exist_ok=True)
        (ref / "every-message.md").write_text("# every message\n", encoding="utf-8")
    project = tmp_path / "proj"
    project.mkdir()
    return root, scripts, project


def context(scripts, project):
    r = hook("session_start", {}, project, scripts=scripts)
    assert r.returncode == 0
    return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]


def test_agents_line_names_all_four(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path, menu=False)
    ctx = context(scripts, project)
    assert "`elashry-maestro:runner` (Haiku, long commands)" in ctx
    assert "`elashry-maestro:builder` (Sonnet)" in ctx
    assert "`elashry-maestro:reviewer` (Sonnet, ordinary review)" in ctx
    assert "`elashry-maestro:deep-reviewer` (Opus, risky review)" in ctx


def test_menu_sentence_uses_relative_path_when_file_exists(tmp_path):
    root, scripts, project = plugin_with_menu(tmp_path)
    ctx = context(scripts, project)
    assert "show the menu from references/menu.md as pick-an-option choices" in ctx
    skill = (root / "skills" / "maestro").resolve()
    assert f"Maestro skill folder: {skill} (the references/ paths below are relative to it)." in ctx
    assert "if it is a concrete task, do the task." in ctx
    assert "not a concrete task (a greeting, 'continue', something vague)" in ctx


def test_menu_sentence_omitted_without_file(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path, menu=False)
    ctx = context(scripts, project)
    assert "show the menu from" not in ctx and "concrete task" not in ctx


def test_size_cap_with_menu_and_long_owner(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path)
    data = project / "_home" / ".claude" / "maestro"
    data.mkdir(parents=True)
    (data / "owner.md").write_text("\n".join(f"- owner {i} " + "o" * 90 for i in range(200)) + "\n", encoding="utf-8")
    (data / "rules.md").write_text("R" * 4000, encoding="utf-8")
    (data / "lessons.md").write_text("\n".join(f"lesson {i} " + "z" * 100 for i in range(20)) + "\n", encoding="utf-8")
    (data / "ledger.jsonl").write_text(
        json.dumps({"outcome": "unrated", "agent_id": "a", "kind": "builder", "tokens": 1}) + "\n", encoding="utf-8"
    )
    ctx = context(scripts, project)
    assert len(ctx) <= 4000
    assert "elashry-maestro:deep-reviewer" in ctx and "show the menu from" in ctx
    assert "owner 199" in ctx and "owner 0 " not in ctx
    assert "Unrated dispatches: 1" in ctx  # the tail is never cut off


def amplify_sentence():
    return (
        "Before executing a request that builds something new, apply references/amplify.md; "
        "skip it for fixes and small edits, and when the user tells you to run it as asked («زي ما قلت», «بس نفّذ», «كما هو», `as is`)."
    )


def test_amplify_sentence_present_with_relative_path(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path)
    assert amplify_sentence() in context(scripts, project)


def test_amplify_sentence_is_short():
    assert len(amplify_sentence()) < 300


def test_amplify_sentence_omitted_without_file(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path, amplify=False)
    assert "builds something new" not in context(scripts, project)


def test_amplify_sentence_survives_huge_files_and_cap(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path)
    data = project / "_home" / ".claude" / "maestro"
    data.mkdir(parents=True)
    (data / "rules.md").write_text("R" * 9000, encoding="utf-8")
    (data / "owner.md").write_text("\n".join(f"- owner {i} " + "o" * 90 for i in range(300)) + "\n", encoding="utf-8")
    ctx = context(scripts, project)
    assert len(ctx) <= 4000
    assert amplify_sentence() in ctx


def test_owner_setting_reaches_the_context(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path)
    data = project / "_home" / ".claude" / "maestro"
    data.mkdir(parents=True)
    (data / "owner.md").write_text("# owner\n\n- التطوير: مقفول\n", encoding="utf-8")
    assert "- التطوير: مقفول" in context(scripts, project)


def test_owner_setting_survives_many_newer_owner_lines(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path)
    data = project / "_home" / ".claude" / "maestro"
    data.mkdir(parents=True)
    newer = "\n".join(f"- owner {i} " + "o" * 90 for i in range(60))
    (data / "owner.md").write_text(f"# owner\n\n- التطوير: مقفول\n{newer}\n", encoding="utf-8")
    ctx = context(scripts, project)
    assert "- التطوير: مقفول" in ctx
    assert "- owner 59 " in ctx
    assert len(ctx) <= 4000


def test_hook_skip_words_are_the_ones_in_the_reference_file():
    import re

    ref = Path(__file__).resolve().parents[2] / "skills" / "maestro" / "references" / "amplify.md"
    words = re.findall(r"«([^»]+)»", amplify_sentence())
    assert words == ["زي ما قلت", "بس نفّذ", "كما هو"]
    text = ref.read_text(encoding="utf-8")
    for word in [*words, "as is"]:
        assert word in text, word


def every_message_sentence():
    return (
        "On every message, classify it, start the reply with the status line and stay inside the "
        "current goal (one goal at a time, new builds are queued), as in references/every-message.md; skip it when the user says «من غير مايسترو»."
    )


def test_every_message_sentence_present_with_relative_path(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path)
    assert every_message_sentence() in context(scripts, project)


def test_every_message_sentence_omitted_without_file(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path, every=False)
    assert "On every message" not in context(scripts, project)


def test_every_message_sentence_survives_huge_files_and_cap(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path)
    data = project / "_home" / ".claude" / "maestro"
    data.mkdir(parents=True)
    (data / "rules.md").write_text("R" * 9000, encoding="utf-8")
    ctx = context(scripts, project)
    assert len(ctx) <= 4000
    assert every_message_sentence() in ctx


def write_user_files(project, owner_lines=200, lessons=5, rules=4000, unrated=False, owner_text=None):
    data = project / "_home" / ".claude" / "maestro"
    data.mkdir(parents=True)
    if owner_text is None:
        owner_text = "\n".join(f"- owner {i} " + "o" * 90 for i in range(owner_lines)) + "\n"
    (data / "owner.md").write_text(owner_text, encoding="utf-8")
    (data / "rules.md").write_text("R" * rules, encoding="utf-8")
    (data / "lessons.md").write_text(
        "\n".join(f"lesson {i} " + "z" * 100 for i in range(lessons)) + "\n", encoding="utf-8"
    )
    if unrated:
        (data / "ledger.jsonl").write_text(
            json.dumps({"outcome": "unrated", "agent_id": "a", "kind": "builder", "tokens": 1}) + "\n", encoding="utf-8"
        )


def owner_tail(count=200):
    """The owner lines that fit OWNER_CAP, newest last, as the hook keeps them."""
    lines = [f"- owner {i} " + "o" * 90 for i in range(count)]
    kept, size = [], 0
    for line in reversed(lines):
        if size + len(line) + 1 > OWNER_CAP:
            break
        kept.append(line)
        size += len(line) + 1
    return list(reversed(kept))


def inproc_context(monkeypatch, tmp_path, length, unrated=True, **files):
    """Run the hook's main() in this process for a plugin root of `length` characters that is never created on disk.

    Nothing touches the real folder, so it works on Windows too, where a path this deep could not be used.
    """
    import session_start as ss

    root = long_root(tmp_path, length)
    assert len(str(root)) == length
    project = tmp_path / "proj"
    project.mkdir()
    write_user_files(project, unrated=unrated, **files)
    emitted = []
    monkeypatch.setattr(ss.h, "scripts_dir", lambda: root / "scripts")
    monkeypatch.setattr(ss.h, "is_plugin_layout", lambda: True)
    monkeypatch.setattr(ss.h, "emit", emitted.append)
    monkeypatch.setattr(ss, "skill_dir", lambda: root / "skills" / "maestro")
    monkeypatch.setattr(ss, "ref_exists", lambda name: True)
    ss.main({}, project / "_home" / ".claude" / "maestro")
    return root, emitted[0]["hookSpecificOutput"]["additionalContext"]


def test_owner_profile_is_kept_whole_with_a_250_character_plugin_path(monkeypatch, tmp_path):
    _, ctx = inproc_context(monkeypatch, tmp_path, 250)
    assert len(ctx) <= LIMIT
    expected = owner_tail()
    assert len(expected) >= 8
    assert "\n".join(expected) in ctx  # every line the owner cap allows, in order
    assert "Unrated dispatches: 1" in ctx


def test_short_path_keeps_everything_it_kept_before(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path)
    write_user_files(project, owner_lines=3, lessons=2, rules=200, unrated=True)
    ctx = context(scripts, project)
    assert len(ctx) <= LIMIT
    assert "\n".join(owner_tail(3)) in ctx
    assert all(f"lesson {i} " in ctx for i in range(2))
    assert ctx.count("R") >= 200
    for name in ("menu", "amplify", "every-message"):
        assert f"references/{name}.md" in ctx
    assert "Bundled agents:" in ctx and "use the structured question tool" in ctx
    assert "SKILL.md" not in ctx


def test_absurd_path_keeps_owner_and_points_to_the_skill(monkeypatch, tmp_path):
    _, ctx = inproc_context(monkeypatch, tmp_path, 600)
    assert len(ctx) <= LIMIT
    assert "\n".join(owner_tail()) in ctx
    assert "skills/maestro/SKILL.md" in ctx
    assert "Unrated dispatches: 1" in ctx
    assert "rate --agent-id ID --outcome pass|rework|escalated|fail" in ctx  # the ledger command survives


def test_ridiculous_path_still_gets_owner_and_pointer(monkeypatch, tmp_path):
    _, ctx = inproc_context(monkeypatch, tmp_path, 2100, unrated=False)
    assert len(ctx) <= LIMIT
    assert "\n".join(owner_tail()) in ctx
    assert "skills/maestro/SKILL.md" in ctx
    assert "Bundled agents:" not in ctx  # the optional lines are the first to go


def test_plugin_root_is_written_at_most_twice(monkeypatch, tmp_path):
    root, ctx = inproc_context(monkeypatch, tmp_path, 250, unrated=False, owner_lines=3, lessons=2, rules=50)
    assert ctx.count(str(root)) == 2  # the skill-folder line and the ledger command
    assert "Maestro skill folder: " in ctx
    assert str(root / "scripts" / "ledger.py") in ctx
    assert "rate --agent-id ID --outcome pass|rework|escalated|fail` once you have judged them" in ctx


def test_three_long_owner_lines_two_lessons_and_a_150_character_root_all_fit(monkeypatch, tmp_path):
    lines = ["- " + "a" * 335, "- " + "b" * 335, "- " + "c" * 336]  # 337 + 337 + 338 = 1012 characters
    assert sum(len(x) for x in lines) == 1012
    _, ctx = inproc_context(monkeypatch, tmp_path, 150, owner_text="\n".join(lines) + "\n", lessons=2, rules=200)
    assert len(ctx) <= LIMIT
    assert "\n".join(lines) in ctx
    assert all(f"lesson {i} " in ctx for i in range(2))
