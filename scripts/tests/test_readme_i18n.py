"""The README translations must not fall behind README.md or drift from it in structure or commands."""

import re

import pytest
import readme_i18n
from helpers import REPO
from test_docs import missing_paths

ENGLISH = "README.md"
TRANSLATIONS = ("README.ar.md", "README.fr.md", "README.es.md", "README.zh-CN.md")
ALL = (ENGLISH, *TRANSLATIONS)
LANGUAGES = {
    "README.md": "English",
    "README.ar.md": "العربية",
    "README.fr.md": "Français",
    "README.es.md": "Español",
    "README.zh-CN.md": "简体中文",
}


def read(name):
    return (REPO / name).read_text(encoding="utf-8")


def code_blocks(text):
    """[(language, body)] for each fenced block."""
    return re.findall(r"^```(\S*)\n(.*?)^```", text, re.MULTILINE | re.DOTALL)


def headings(text):
    """[(level, ...)] of `##` and `###` headings outside code blocks."""
    result, fenced = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and re.match(r"#{2,3} ", line):
            result.append(len(line) - len(line.lstrip("#")))
    return result


def without_quoted_text(mermaid):
    return re.sub(r'"[^"]*"', '""', mermaid)


@pytest.mark.parametrize("name", TRANSLATIONS)
def test_translation_carries_the_current_source_hash(name):
    want = readme_i18n.source_hash(read(ENGLISH))
    assert readme_i18n.recorded_hash(read(name)) == want, (
        f"{name} is behind README.md: translate the change, then run `python3 scripts/readme_i18n.py update`"
    )


def test_code_blocks_match_in_all_five():
    base = code_blocks(read(ENGLISH))
    assert base
    for name in TRANSLATIONS:
        other = code_blocks(read(name))
        assert len(other) == len(base), name
        for (lang_a, body_a), (lang_b, body_b) in zip(base, other, strict=True):
            assert lang_a == lang_b, name
            if lang_a == "mermaid":
                assert without_quoted_text(body_a) == without_quoted_text(body_b), name
            else:
                assert body_a == body_b, f"{name}: a command block differs from README.md"


def test_headings_have_the_same_count_order_and_level():
    base = headings(read(ENGLISH))
    assert base
    for name in TRANSLATIONS:
        assert headings(read(name)) == base, name


@pytest.mark.parametrize("name", ALL)
def test_language_switcher_lists_five_languages_and_links_exist(name):
    line = next(x for x in read(name).splitlines() if x.startswith("**Language:**"))
    for file, label in LANGUAGES.items():
        if file == name:
            assert f"[{label}]" not in line and label in line, (name, label)
        else:
            assert f"[{label}]({file})" in line, (name, label)
            assert (REPO / file).is_file(), file


@pytest.mark.parametrize("name", ["README.fr.md", "README.es.md", "README.zh-CN.md"])
def test_machine_translations_say_so_and_point_to_the_english_page(name):
    after_switcher = read(name).split("**Language:**", 1)[1].split("\n## ", 1)[0]
    quotes = [x for x in after_switcher.splitlines() if x.startswith(">")]
    assert any("README" in q and "(README.md)" in q for q in quotes), name


@pytest.mark.parametrize("name", ALL)
def test_readme_paths_exist(name):
    assert missing_paths(REPO / name) == []


def test_every_doc_page_references_existing_paths():
    pages = [*sorted((REPO / "docs").glob("*.md")), *sorted((REPO / "docs" / "ar").glob("*.md"))]
    assert pages
    for page in pages:
        assert missing_paths(page) == [], page.name


def test_source_hash_ignores_release_lines_but_not_real_text():
    base = (
        "# Maestro\n\n"
        "**Language:** English | [العربية](README.ar.md) | [Français](README.fr.md) | [Español](README.es.md) | "
        "[简体中文](README.zh-CN.md)\n\n"
        "Latest release: **3.9.0** (2026-12-06). What changed in each version is in [CHANGELOG.md](CHANGELOG.md).\n\n"
        "## Why\n\nIt splits work across models.\n\n"
        "251 automated tests run on Windows in GitHub Actions, plus `ruff check` and `ruff format --check`. "
        "The full list is in [docs/limitations.md](docs/limitations.md).\n"
    )
    h = readme_i18n.source_hash(base)
    assert len(h) == 16
    bumped = base.replace("3.9.0** (2026-12-06)", "4.0.0** (2027-01-01)").replace("251 automated", "300 automated")
    assert bumped != base and readme_i18n.source_hash(bumped) == h
    assert readme_i18n.source_hash(base.replace("splits", "divides")) != h


def test_every_doc_has_a_twin_in_the_other_language():
    english = {p.name for p in (REPO / "docs").glob("*.md")}
    arabic = {p.name for p in (REPO / "docs" / "ar").glob("*.md")}
    assert english and english == arabic, sorted(english ^ arabic)


def test_extra_text_on_a_release_line_changes_the_hash():
    base = "## Why\n\nText.\n\nLatest release: **3.9.1** (2026-12-06). What changed in each version is in [CHANGELOG.md](CHANGELOG.md).\n"
    h = readme_i18n.source_hash(base)
    assert readme_i18n.source_hash(base.replace("3.9.1", "4.0.0").replace("2026-12-06", "2027-01-02")) == h
    assert readme_i18n.source_hash(base.rstrip("\n") + " This release deletes your ledger.\n") != h


def test_a_limitation_that_mentions_automated_tests_changes_the_hash():
    base = "## Limits\n\n273 automated tests run on Windows in GitHub Actions, plus `ruff check` and `ruff format --check`. The full list is in [docs/limitations.md](docs/limitations.md).\n"
    h = readme_i18n.source_hash(base)
    assert readme_i18n.source_hash(base.replace("273", "300")) == h
    assert readme_i18n.source_hash(base + "- The hooks run without automated tests on Windows.\n") != h
    assert readme_i18n.source_hash(base.replace("Windows", "Windows and macOS")) != h


def test_a_changed_intro_is_reported_as_a_section():
    old = "# Title\n\nIntro text.\n\n## One\n\nBody.\n"
    assert readme_i18n.changed_headings(old, old.replace("Intro text", "New intro")) == ["(intro)"]
    assert readme_i18n.changed_headings(old, old.replace("Body", "Other")) == ["## One"]
    assert readme_i18n.changed_headings(old, old) == []


def local_targets(path):
    text = re.sub(r"^```.*?^```", "", path.read_text(encoding="utf-8"), flags=re.MULTILINE | re.DOTALL)
    text = re.sub(r"`[^`\n]*`", "", text)
    found = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'src="([^"]+)"', text)
    return [t for t in found if not re.match(r"[a-z][a-z0-9+.-]*:", t) and not t.startswith("#")]


def test_every_relative_link_and_image_exists():
    pages = [REPO / n for n in ALL] + sorted((REPO / "docs").glob("*.md")) + sorted((REPO / "docs" / "ar").glob("*.md"))
    broken = []
    for page in pages:
        for target in local_targets(page):
            if not (page.parent / target.split("#")[0]).exists():
                broken.append(f"{page.relative_to(REPO)} -> {target}")
    assert not broken, broken
