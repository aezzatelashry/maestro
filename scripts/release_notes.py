"""Release notes for the GitHub release: the top entry of CHANGELOG.md, then how to install.

  release_notes.py [CHANGELOG.md]

Prints Markdown to stdout. Used by .github/workflows/release.yml. Standard library only.
"""

import re
import sys
from pathlib import Path

REPO = "aezzatelashry/maestro"
INSTALL = f"""## Install

**As a plugin (recommended: includes the hooks, the ledger and the five bundled agents)**

```
/plugin marketplace add {REPO}
/plugin install elashry-maestro@maestro
```

To update an existing install: `/plugin marketplace update maestro`.

**As a standalone skill (no hooks, no bundled agents):** download `elashry-pro-maestro-skill.zip` below, unzip it into `~/.claude/skills/`, then run `/elashry-pro-maestro-skill`. LICENSE and NOTICE are inside the zip.

Full history: [CHANGELOG.md](https://github.com/{REPO}/blob/main/CHANGELOG.md)."""


def top_entry(changelog):
    """(version, body) of the first `## X.Y.Z` section; body without the heading, trimmed."""
    match = re.search(r"^## (\d+\.\d+\.\d+)[^\n]*\n(.*?)(?=^## \d|\Z)", changelog, re.MULTILINE | re.DOTALL)
    if not match:
        raise ValueError("no `## X.Y.Z` entry in the changelog")
    return match.group(1), match.group(2).strip()


def notes(changelog):
    _, body = top_entry(changelog)
    return f"{body}\n\n{INSTALL}\n"


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    path = Path(args[0]) if args else Path(__file__).resolve().parents[1] / "CHANGELOG.md"
    sys.stdout.write(notes(path.read_text(encoding="utf-8")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
