"""Keeps the README translations honest: fingerprints the English README and compares each translation to it.

  readme_i18n.py check    print whether each translation carries the current fingerprint; exit 1 if any differs
  readme_i18n.py update   write the current fingerprint into every translation (after they were really re-translated)

The fingerprint ignores lines that change with every release without changing the meaning: the `**Language:**`
line, the `Latest release:` line and the line with the automated test count. Standard library only.
"""

import hashlib
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "README.md"
TRANSLATIONS = ("README.ar.md", "README.fr.md", "README.es.md", "README.zh-CN.md")
HASH_LINE = re.compile(r"^<!-- source-hash: .*? -->$", re.MULTILINE)
LANGUAGES = (
    ("English", "README.md"),
    ("العربية", "README.ar.md"),
    ("Français", "README.fr.md"),
    ("Español", "README.es.md"),
    ("简体中文", "README.zh-CN.md"),
)
# Whole-line patterns: only these lines are left out of the fingerprint, and only their version, date and count
# may vary. Any other character on such a line puts the line into the fingerprint.
VOLATILE = (
    re.compile(
        r"\*\*Language:\*\* "
        + r" \| ".join(
            rf"(?:\[{re.escape(label)}\]\({re.escape(file)}\)|{re.escape(label)})" for label, file in LANGUAGES
        )
    ),
    re.compile(
        r"Latest release: \*\*\d+\.\d+\.\d+\*\* \(\d{4}-\d{2}-\d{2}\)\. "
        r"What changed in each version is in \[CHANGELOG\.md\]\(CHANGELOG\.md\)\."
    ),
    re.compile(
        r"\d+ automated tests run on Windows in GitHub Actions, plus `ruff check` and `ruff format --check`\. "
        r"The full list is in \[docs/limitations\.md\]\(docs/limitations\.md\)\."
    ),
)


def stable_lines(text):
    """The lines of the English README that count toward the fingerprint."""
    return [line for line in text.splitlines() if not any(p.fullmatch(line) for p in VOLATILE)]


def source_hash(text):
    """First 16 hex characters of the sha256 of the README text without the release-dependent lines."""
    return hashlib.sha256("\n".join(stable_lines(text)).encode("utf-8")).hexdigest()[:16]


def recorded_hash(text):
    match = re.search(r"^<!-- source-hash: (\S+) -->$", text, re.MULTILINE)
    return match.group(1) if match else None


def sections(text):
    """{heading: body} for each `##` section, outside code blocks, from the stable lines only."""
    result, current, fenced = {"(intro)": []}, "(intro)", False
    for line in stable_lines(text):
        if line.startswith("```"):
            fenced = not fenced
        if not fenced and line.startswith("## "):
            current = line
            result[current] = []
        else:
            result[current].append(line)
    return {k: "\n".join(v).strip() for k, v in result.items()}


def changed_headings(old, new):
    old_s, new_s = sections(old), sections(new)
    return [h for h in new_s if old_s.get(h) != new_s[h]] + [h for h in old_s if h not in new_s]


def last_reviewed_source():
    """The newest committed README.md whose fingerprint is the one recorded in the translations, or None."""
    recorded = {recorded_hash((REPO / n).read_text(encoding="utf-8")) for n in TRANSLATIONS}
    try:
        commits = subprocess.run(
            ["git", "log", "--format=%H", "--", "README.md"], cwd=REPO, capture_output=True, text=True, check=True
        ).stdout.split()
        for sha in commits:
            text = subprocess.run(
                ["git", "show", f"{sha}:README.md"], cwd=REPO, capture_output=True, text=True, check=True
            ).stdout
            if source_hash(text) in recorded:
                return text
    except (OSError, subprocess.CalledProcessError):
        pass
    return None


def check():
    want = source_hash(SOURCE.read_text(encoding="utf-8"))
    bad = 0
    for name in TRANSLATIONS:
        got = recorded_hash((REPO / name).read_text(encoding="utf-8"))
        ok = got == want
        bad += not ok
        print(f"{name}: {'ok' if ok else 'STALE'} (has {got}, README.md is {want})")
    return 1 if bad else 0


def update():
    new = SOURCE.read_text(encoding="utf-8")
    print("WARNING: update says the translations were reviewed against the current README.md.")
    print("Run it only after the four translations were really updated; otherwise the guard is switched off.")
    old = last_reviewed_source()
    if old is None:
        print("Could not tell which sections changed: no earlier README.md in git matches the recorded fingerprint.")
    else:
        heads = changed_headings(old, new)
        if heads:
            print("Sections changed since the version the translations were last checked against:")
            for h in heads:
                print(f"  {h}")
        else:
            print("Compared with that version: no section changed.")
    digest = source_hash(new)
    for name in TRANSLATIONS:
        path = REPO / name
        text = path.read_text(encoding="utf-8")
        if not HASH_LINE.search(text):
            print(f"{name}: no source-hash line, not changed")
            continue
        path.write_text(HASH_LINE.sub(f"<!-- source-hash: {digest} -->", text, count=1), encoding="utf-8")
        print(f"{name}: source-hash {digest}")
    return 0


def main(argv):
    if len(argv) == 2 and argv[1] == "check":
        return check()
    if len(argv) == 2 and argv[1] == "update":
        return update()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
