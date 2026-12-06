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
        "# Maestro\n\n**Language:** English | [العربية](README.ar.md)\n\n"
        "Latest release: **3.9.0** (2026-12-06). Changes are in the changelog.\n\n"
        "## Why\n\nIt splits work across models.\n\n"
        "251 automated tests run on Linux.\n"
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
