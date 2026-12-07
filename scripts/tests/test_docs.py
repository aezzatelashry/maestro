"""Packaging and documentation checks."""

import json
import re

from helpers import REPO, SCRIPTS


def test_hooks_json_shape():
    data = json.loads((REPO / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    assert list(data) == ["hooks"]
    assert set(data["hooks"]) == {"SessionStart", "SubagentStop", "Stop", "UserPromptSubmit"}
    for event, entries in data["hooks"].items():
        assert len(entries) == 1, event
        for entry in entries:
            for h in entry["hooks"]:
                assert h["type"] == "command" and h["timeout"] == (5 if event == "UserPromptSubmit" else 10)
                cmd = h["command"]
                assert "${CLAUDE_PLUGIN_ROOT}/scripts/hooks/" in cmd
                names = re.findall(r"/scripts/hooks/(\w+\.py)", cmd)
                assert len(names) == 3 and len(set(names)) == 1
                assert (SCRIPTS / "hooks" / names[0]).is_file()
                assert cmd.startswith("python3 ") and " || python " in cmd and " || py -3 " in cmd


def test_plugin_version_matches_changelog():
    plugin = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    top = re.search(r"^## (\d+\.\d+\.\d+)", (REPO / "CHANGELOG.md").read_text(encoding="utf-8"), re.MULTILINE)
    assert top and plugin["version"] == top.group(1)
    assert plugin["name"] == "elashry-maestro"
    assert {"hooks", "ledger"} <= set(plugin["keywords"])
    assert f"version: {plugin['version']}" in (REPO / "assets" / "badges" / "version.svg").read_text(encoding="utf-8")


def test_docs_mention_the_ledger():
    for name in ("PRIVACY.md", "README.md"):
        assert "ledger.jsonl" in (REPO / name).read_text(encoding="utf-8"), name
    assert "log_task_text" in (REPO / "PRIVACY.md").read_text(encoding="utf-8")


def test_skill_is_short_and_documents_hooks():
    skill = REPO / "skills" / "maestro" / "SKILL.md"
    assert len(skill.read_bytes()) <= 10_000
    text = (skill.parent / "references" / "hooks.md").read_text(encoding="utf-8")
    for needle in ("ledger.jsonl", "owner.md", "ledger.py rate", "export-store", "## 9."):
        assert needle in text, needle
    assert "references/hooks.md" in skill.read_text(encoding="utf-8")


def test_skill_is_at_most_10000_bytes():
    assert len((REPO / "skills" / "maestro" / "SKILL.md").read_bytes()) <= 10_000


def test_every_pointer_in_skill_md_exists():
    skill = (REPO / "skills" / "maestro" / "SKILL.md").read_text(encoding="utf-8")
    pointers = set(re.findall(r"`(references/[\w./-]+\.md)`", skill))
    assert len(pointers) >= 12
    for pointer in pointers:
        assert (REPO / "skills" / "maestro" / pointer).is_file(), pointer


def test_council_mode_is_wired():
    ref = REPO / "skills" / "maestro" / "references"
    skill = (REPO / "skills" / "maestro" / "SKILL.md").read_text(encoding="utf-8")
    modes = (ref / "modes.md").read_text(encoding="utf-8")
    council = (ref / "council.md").read_text(encoding="utf-8")
    assert "`references/modes.md`" in skill
    assert "`references/council.md`" in modes and "`references/council-roster.md`" in modes
    assert "«فكرة:»" in skill.split("---")[1], "the trigger must be in the description"
    assert "council.md" in (ref / "menu.md").read_text(encoding="utf-8")
    for needle in ("elashry-maestro:expert", "council-roster.md", "templates/ideas.md", "ideas.md", "معايير القبول"):
        assert needle in council, needle
    for size in ("**سريع**", "**عادي**", "**كامل**"):
        assert size in council, size
    for label in ("**الآمن**", "**القوي**", "**الخارج عن المألوف**"):
        assert label in council, label
    roster = (ref / "council-roster.md").read_text(encoding="utf-8")
    for seat in ("المعارض", "محامي المستخدم", "حارس التكلفة"):
        assert seat in roster and seat in council, seat
    assert (ref / "templates" / "ideas.md").is_file()
    step7 = council.split("### 7.")[1].split("### 8.")[0]
    assert "ideas.md" in step7, "the run stops at step 7, so the ideas bank must be written there"
    assert missing_paths(ref / "council.md") == [] and missing_paths(ref / "council-roster.md") == []


def test_every_roster_seat_has_a_question_and_no_name_repeats():
    roster = (REPO / "skills" / "maestro" / "references" / "council-roster.md").read_text(encoding="utf-8")
    names = []
    for line in roster.splitlines():
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells[0] == "المقعد" or set(cells[0]) <= {"-"}:
            continue
        assert len(cells) == 3, line
        names.append(cells[0])
        assert cells[1] and cells[2].endswith("؟"), cells[0]
    assert len(names) >= 30 and len(names) == len(set(names)), [n for n in names if names.count(n) > 1]
    assert {"مراجع submittals", "متابع الاستشاري", "مهندس مكتب فني", "مستخدم ميداني"} <= set(names)


def test_menu_has_at_most_four_choices_per_question():
    text = (REPO / "skills" / "maestro" / "references" / "menu.md").read_text(encoding="utf-8")
    for block in text.split("**السؤال")[1:]:
        table = block.split("\n\n")[1]
        rows = [r for r in table.splitlines() if r.startswith("|") and "---" not in r][1:]
        assert 2 <= len(rows) <= 4, rows


def test_no_leftover_source_paths_in_scripts():
    for path in [SCRIPTS / "ledger.py", *(SCRIPTS / "hooks").glob("*.py")]:
        assert "fable-conductor is installed" not in path.read_text(encoding="utf-8"), path
        assert not path.read_text(encoding="utf-8").startswith("#!"), path


def referenced_paths(text):
    """Backticked paths starting with references/, scripts/ or agents/ (placeholders skipped)."""
    found = re.findall(r"`((?:references|scripts|agents)/[^`\s]*)`", text)
    return [p for p in found if "<" not in p and "$" not in p]


def missing_paths(doc):
    """Referenced paths that do not exist: references/ is relative to skills/maestro/, others to the repo root."""
    text = doc.read_text(encoding="utf-8")
    base = REPO / "skills" / "maestro"
    missing = []
    for p in referenced_paths(text):
        root = base if p.startswith("references/") else REPO
        if not (root / p.rstrip("/")).exists():
            missing.append(p)
    return missing


def test_missing_paths_helper_on_a_fake_skill(tmp_path):
    doc = tmp_path / "SKILL.md"
    doc.write_text(
        "see `references/evidence.md` and `scripts/ledger.py` and `agents/runner.md`, "
        "but `references/nope.md` and `scripts/<name>.py` and `scripts/$X.py` and `agents/ghost.md`",
        encoding="utf-8",
    )
    assert missing_paths(doc) == ["references/nope.md", "agents/ghost.md"]
    ok = tmp_path / "ok.md"
    ok.write_text("`references/evidence.md` only", encoding="utf-8")
    assert missing_paths(ok) == []


def test_skill_references_exist():
    assert missing_paths(REPO / "skills" / "maestro" / "SKILL.md") == []


def test_readme_references_exist():
    assert missing_paths(REPO / "README.md") == []


def test_project_session_hook_command_survives_a_path_with_spaces():
    data = json.loads((REPO / ".claude" / "settings.json").read_text(encoding="utf-8"))
    cmd = data["hooks"]["SessionStart"][0]["hooks"][0]["command"]
    assert cmd.startswith('"$CLAUDE_PROJECT_DIR"/'), (
        "an unquoted path breaks when the user folder has a space in its name"
    )
    assert (REPO / ".claude" / "hooks" / "session-start.sh").is_file()


def test_release_notes_are_the_top_changelog_entry_plus_install():
    import release_notes

    changelog = (REPO / "CHANGELOG.md").read_text(encoding="utf-8")
    version, body = release_notes.top_entry(changelog)
    plugin = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert version == plugin["version"]
    text = release_notes.notes(changelog)
    assert text.startswith(body[:40]) and "## Install" in text and "/plugin install elashry-maestro@maestro" in text
    assert "five bundled agents" in text and len(list((REPO / "agents").glob("*.md"))) == 5
    assert not re.search(r"^## \d+\.\d+\.\d+", text, re.MULTILINE), "only one entry, without its version heading"
    fake = "# Changelog\n\n## 9.9.9 (x)\n\nnew thing\n\n## 9.9.8 (y)\n\nold thing\n"
    assert release_notes.top_entry(fake) == ("9.9.9", "new thing")
    workflow = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "scripts/release_notes.py" in workflow and "--notes-file release-notes.md" in workflow


def test_release_text_has_no_private_machine_details():
    top = (REPO / "CHANGELOG.md").read_text(encoding="utf-8").split("## 3.1.0")[0]
    for needle in ("owner's machine", "the owner moved", "forgotten"):
        assert needle not in top, needle
