"""SessionStart context: bundled agents line, first-message menu rule, size cap."""

import json
from pathlib import Path

from helpers import hook, install_plugin


def plugin_with_menu(tmp_path, menu=True, amplify=True, every=True):
    root = tmp_path / "plugin"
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


def test_menu_sentence_uses_absolute_path_when_file_exists(tmp_path):
    root, scripts, project = plugin_with_menu(tmp_path)
    ctx = context(scripts, project)
    menu = (root / "skills" / "maestro" / "references" / "menu.md").resolve()
    assert f"show the menu from {menu} as pick-an-option choices" in ctx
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
    assert len(ctx) <= 3000
    assert "elashry-maestro:deep-reviewer" in ctx and "show the menu from" in ctx
    assert "owner 199" in ctx and "owner 0 " not in ctx
    assert "Unrated dispatches: 1" in ctx  # the tail is never cut off


def amplify_sentence(root):
    path = (root / "skills" / "maestro" / "references" / "amplify.md").resolve()
    return (
        f"Before executing a request that builds something new, apply {path}; "
        "skip it for fixes and small edits, and when the user tells you to run it as asked («زي ما قلت», «بس نفّذ», «كما هو», `as is`)."
    )


def test_amplify_sentence_present_with_absolute_path(tmp_path):
    root, scripts, project = plugin_with_menu(tmp_path)
    assert amplify_sentence(root) in context(scripts, project)


def test_amplify_sentence_is_short():
    sentence = amplify_sentence(Path("/x"))
    assert len(sentence) - len("/x/skills/maestro/references/amplify.md") + len("{path}") < 300


def test_amplify_sentence_omitted_without_file(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path, amplify=False)
    assert "builds something new" not in context(scripts, project)


def test_amplify_sentence_survives_huge_files_and_cap(tmp_path):
    root, scripts, project = plugin_with_menu(tmp_path)
    data = project / "_home" / ".claude" / "maestro"
    data.mkdir(parents=True)
    (data / "rules.md").write_text("R" * 9000, encoding="utf-8")
    (data / "owner.md").write_text("\n".join(f"- owner {i} " + "o" * 90 for i in range(300)) + "\n", encoding="utf-8")
    ctx = context(scripts, project)
    assert len(ctx) <= 3000
    assert amplify_sentence(root) in ctx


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
    assert len(ctx) <= 3000


def test_hook_skip_words_are_the_ones_in_the_reference_file():
    import re

    ref = Path(__file__).resolve().parents[2] / "skills" / "maestro" / "references" / "amplify.md"
    words = re.findall(r"«([^»]+)»", amplify_sentence(Path("/x")))
    assert words == ["زي ما قلت", "بس نفّذ", "كما هو"]
    text = ref.read_text(encoding="utf-8")
    for word in [*words, "as is"]:
        assert word in text, word


def every_message_sentence(root):
    path = (root / "skills" / "maestro" / "references" / "every-message.md").resolve()
    return (
        "On every message, classify it, start the reply with the status line and stay inside the "
        f"current goal (one goal at a time, new builds are queued), as in {path}; skip it when the user says «من غير مايسترو»."
    )


def test_every_message_sentence_present_with_absolute_path(tmp_path):
    root, scripts, project = plugin_with_menu(tmp_path)
    assert every_message_sentence(root) in context(scripts, project)


def test_every_message_sentence_omitted_without_file(tmp_path):
    _, scripts, project = plugin_with_menu(tmp_path, every=False)
    assert "On every message" not in context(scripts, project)


def test_every_message_sentence_survives_huge_files_and_cap(tmp_path):
    root, scripts, project = plugin_with_menu(tmp_path)
    data = project / "_home" / ".claude" / "maestro"
    data.mkdir(parents=True)
    (data / "rules.md").write_text("R" * 9000, encoding="utf-8")
    ctx = context(scripts, project)
    assert len(ctx) <= 3000
    assert every_message_sentence(root) in ctx
