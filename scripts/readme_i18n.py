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
VOLATILE = ("**Language:**", "Latest release:", "automated tests")


def stable_lines(text):
    """The lines of the English README that count toward the fingerprint."""
    return [line for line in text.splitlines() if not any(mark in line for mark in VOLATILE)]


def source_hash(text):
    """First 16 hex characters of the sha256 of the README text without the release-dependent lines."""
    return hashlib.sha256("\n".join(stable_lines(text)).encode("utf-8")).hexdigest()[:16]


def recorded_hash(text):
    match = re.search(r"^<!-- source-hash: (\S+) -->$", text, re.MULTILINE)
    return match.group(1) if match else None


def sections(text):
    """{heading: body} for each `##` section, outside code blocks, from the stable lines only."""
    result, current, fenced = {}, None, False
    for line in stable_lines(text):
        if line.startswith("```"):
            fenced = not fenced
        if not fenced and line.startswith("## "):
            current = line
            result[current] = []
        elif current is not None:
            result[current].append(line)
    return {k: "\n".join(v).strip() for k, v in result.items()}


def changed_headings(old, new):
    old_s, new_s = sections(old), sections(new)
    return [h for h in new_s if old_s.get(h) != new_s[h]] + [h for h in old_s if h not in new_s]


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
    try:
        old = subprocess.run(
            ["git", "show", "HEAD:README.md"], cwd=REPO, capture_output=True, text=True, check=True
        ).stdout
        heads = changed_headings(old, new)
        print(
            "Sections changed since the last commit of README.md:" if heads else "No `##` section changed since HEAD."
        )
        for h in heads:
            print(f"  {h}")
    except (OSError, subprocess.CalledProcessError):
        print("git is not available here, so the changed sections cannot be listed.")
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
