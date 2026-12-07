"""Idea amplifier: the reference file, its wiring in the skill, council, owner file and README."""

import re

from helpers import REPO
from test_docs import missing_paths

REF = REPO / "skills" / "maestro" / "references"


def text(path):
    return path.read_text(encoding="utf-8")


def test_amplify_is_wired_and_its_paths_exist():
    skill = text(REPO / "skills" / "maestro" / "SKILL.md")
    modes = text(REF / "modes.md")
    assert "`references/modes.md`" in skill
    assert "`references/amplify.md`" in modes and "| التطوير |" in modes
    assert "`references/amplify.md`" in text(REF / "before-dispatch.md")
    assert len(skill.encode("utf-8")) <= 10_000
    assert missing_paths(REF / "amplify.md") == []
    assert text(REF / "amplify.md").startswith("<!-- Maestro · Copyright")


def test_amplify_has_levels_skips_moves_filter_labels_and_cost():
    a = text(REF / "amplify.md")
    for level in ("**نفّذ على طول**", "**خفيف**", "**عميق**"):
        assert level in a, level
    for skip in ("زي ما قلت", "بس نفّذ", "كما هو", "as is"):
        assert skip in a, skip
    for move in ("اطلع للهدف", "شيل قيد", "استلف آلية", "شغّل اللي عندك"):
        assert move in a, move
    assert "## الفلتر" in a and "مختلفة في النوع" in a
    for label in ("نمط معروف متطبّق هنا", "سابقة الأعمال ما اتبحثتش", "اتبحث"):
        assert label in a, label
    assert "قول التكلفة قبل الصرف" in a and "197 ألف" in a
    assert "ideas.md" in a and "parked" in a
    assert "- التطوير: خفيف" in a and "مقفول" in a
    assert "وسّع أكتر" in a


def test_amplify_pins_the_rules_that_decide_behaviour():
    a = text(REF / "amplify.md")
    # when two rows apply
    assert "ناتج لمرة واحدة" in a and "نفّذ على طول، حتى لو هو «مستند»" in a
    assert "بيكسب على خفيف" in a
    assert "العميق ما يبدأش لوحده غير لو الإعداد الافتراضي `عميق`" in a
    assert "اختار «خفيف»" in a
    # a skip word is an instruction, not a reference to earlier talk
    assert "مش لما يكون إشارة لكلام فات" in a
    # cost is stated and the user chooses before agents run
    assert "قول التكلفة قبل الصرف واستنى اختياره" in a
    # the searched label needs a source, and the light level never searches
    assert "«اتبحث» ومعاه المصدر" in a and "الخفيف ما بيبحثش" in a
    assert "قول قبله إن فيه بحث ويب" in a
    # the council does not amplify twice
    assert "فما تطوّرش مرتين" in a
    assert 50 <= len(a.splitlines()) <= 100


def test_owner_file_documents_the_default_setting():
    owner = text(REF / "owner.md")
    assert "- التطوير: خفيف" in owner and "amplify.md" in owner
    assert missing_paths(REF / "owner.md") == []


def test_council_step_one_applies_the_amplifier():
    council = text(REF / "council.md")
    step1 = council.split("### 1.")[1].split("### 2.")[0]
    assert "amplify.md" in step1 and "اطلع للهدف" in step1
    assert "شيل قيد" in step1 and "استلف آلية" in step1
    assert missing_paths(REF / "council.md") == []


def test_forbidden_claims_are_never_used_as_a_promise():
    for path in [*REF.glob("*.md"), REPO / "skills" / "maestro" / "SKILL.md", REPO / "README.md"]:
        for n, line in enumerate(text(path).splitlines(), 1):
            for word in ("عبقري", "أكبر من تصورك"):
                if word in line:
                    assert path.name == "amplify.md" and "ممنوع" in line, f"{path.name}:{n}"
    for path in [REPO / "README.md", REPO / "CHANGELOG.md"]:
        assert not re.search(r"brilliant|genius", text(path), re.IGNORECASE), path.name


def test_readme_lists_the_mode_in_both_languages():
    readme = text(REPO / "README.md")
    assert "Idea amplifier" in readme and "references/amplify.md" in readme
    # the Arabic README carries the mode table too
    assert "التطوير" in text(REPO / "README.ar.md")
