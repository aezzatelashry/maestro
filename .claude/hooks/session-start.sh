#!/bin/bash
# SessionStart hook for Claude Code cloud sessions: make sure the tools the checks need are there.
# The repo has no dependency manifest; CI installs exactly these two (see .github/workflows).
set -euo pipefail

if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}"

# Install only what is missing, so a session that already has them starts at once.
missing=()
python3 -m pytest --version >/dev/null 2>&1 || missing+=(pytest)
command -v ruff >/dev/null 2>&1 || missing+=(ruff)

if [ "${#missing[@]}" -gt 0 ]; then
  python3 -m pip install --quiet "${missing[@]}" 2>/dev/null \
    || python3 -m pip install --quiet --break-system-packages "${missing[@]}"
fi
