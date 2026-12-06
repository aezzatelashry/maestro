[Back to README](../README.md)

# Requirements and install

## Requirements

- Claude Code, because Maestro relies on the `Agent` and `SendMessage` tools and on worktrees.
- Works best with Fable for planning. Without it, Opus takes that role.
- Python 3.10 or newer, for the hooks and scripts (plugin install only; the standalone skill has none). The code targets 3.10 and the release checks run on 3.12. Standard library only, nothing to install.
- On Windows, where this README shows `python3`, use the `py -3` launcher. The hook commands fall back to it by themselves.

## Install

Two ways. Pick one, not both

### A. As a plugin (recommended)

Inside Claude Code:

```
/plugin marketplace add aezzatelashry/maestro
/plugin install elashry-maestro@maestro
```

Update later:

```
/plugin marketplace update maestro
```

Run: `/elashry-maestro:maestro`

### B. As a standalone skill

The standalone skill is called **Elashry Pro Maestro-skill** (`elashry-pro-maestro-skill`). Download `elashry-pro-maestro-skill.zip` from the [latest release](https://github.com/aezzatelashry/maestro/releases/latest) and unzip it into `~/.claude/skills/`, or run the commands below.

To update, delete `~/.claude/skills/elashry-pro-maestro-skill` and repeat.

macOS / Linux:

```bash
curl -L -o /tmp/elashry-pro-maestro-skill.zip https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip
mkdir -p ~/.claude/skills && unzip -o /tmp/elashry-pro-maestro-skill.zip -d ~/.claude/skills
```

Windows (PowerShell):

```powershell
Invoke-WebRequest https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip -OutFile "$env:TEMP\elashry-pro-maestro-skill.zip"
Expand-Archive "$env:TEMP\elashry-pro-maestro-skill.zip" "$HOME\.claude\skills" -Force
```

Run: `/elashry-pro-maestro-skill`
