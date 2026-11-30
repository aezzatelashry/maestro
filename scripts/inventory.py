"""Inventory of the skills, plugins, MCP servers and hooks installed for Claude Code on this machine.

  inventory.py [--json] [--home DIR]

Read-only. It lists every source with its skill count, the size of its skill
descriptions (which are loaded into every session), the hook events it
registers and how many MCP servers it declares, then the skill names that appear
in more than one place and the plugins installed twice. It never writes,
disables, edits, deletes or runs anything, and it never contacts an MCP server:
only server names are read, never a command, argument, environment value or URL.

Where it looks (all under the config directory, --home):
  plugins/synced/<bucket>/<folder>   app-synced plugins ("plugin")
  plugins/installed_plugins.json     terminal-installed plugins ("cli plugin"); if that
                                     file is missing or odd, plugins/cache/<market>/<plugin>/<version>
  skills/<folder>                    personal skills
  ../.claude.json                    user-level MCP servers (one "user mcp" row)
plugins/marketplaces holds catalogs, not installs, and is never counted.

Skipped: folders whose name starts with "." (.staging, .trash), anything inside
them, cache versions named *.tmp*, and older generation copies (<id>~g2, <id>~g3)
inside one bucket: only the highest generation is counted, the rest are reported
as stale_copies. The script cannot know which copy the app actually loads.
"enabled" on a cli plugin comes from settings.json "enabledPlugins" when present,
otherwise it is null (unknown).
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

DESCRIPTION = re.compile(r"^description:\s*(.*?)(?=^[A-Za-z][\w-]*:|^---)", re.DOTALL | re.MULTILINE)
NAME = re.compile(r"^name:\s*(.+)$", re.MULTILINE)


def read_json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


TEMP_DIRS = {".trash", ".staging"}
GENERATION = re.compile(r"^(.+)~g(\d+)$")


def safe_glob(folder, pattern):
    try:
        found = sorted(folder.rglob(pattern))
    except OSError:
        return []
    return [p for p in found if not TEMP_DIRS.intersection(p.relative_to(folder).parts)]


def safe_dirs(folder):
    """Sub-directories, without hidden ones (temporary folders such as .staging and .trash)."""
    try:
        return sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith("."))
    except OSError:
        return []


def plugin_name(folder, fallback=None):
    for candidate in (
        folder / "plugin.json",
        folder / ".claude-plugin" / "plugin.json",
    ):
        name = read_json(candidate).get("name")
        if isinstance(name, str) and name:
            return name
    meta = read_json(folder.with_name(folder.name + ".meta.json"))
    for key in ("name", "plugin_name"):
        if isinstance(meta.get(key), str) and meta[key]:
            return meta[key]
    return fallback or folder.name


def skills_in(folder):
    found = []
    for skill in safe_glob(folder, "SKILL.md"):
        try:
            text = skill.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        head = text.split("\n---", 1)[0] + "\n---"
        desc = DESCRIPTION.search(head)
        name = NAME.search(head)
        found.append(
            {
                "name": name.group(1).strip().strip("\"'") if name else skill.parent.name,
                "desc_chars": len(" ".join(desc.group(1).split())) if desc else 0,
            }
        )
    return found


def hook_events(folder):
    events = set()
    for hooks in safe_glob(folder, "hooks.json"):
        data = read_json(hooks).get("hooks", {})
        if isinstance(data, dict):
            events.update(event for event, value in data.items() if value)
    return sorted(events)


def newest_generations(folders):
    """One folder per plugin: a trailing ~gN marks a generation copy, the plain name is generation 1.

    Returns (folder, base_name, stale_count) for the highest generation of each plugin.
    """
    groups = defaultdict(list)
    for folder in folders:
        match = GENERATION.match(folder.name)
        base, generation = (match.group(1), int(match.group(2))) if match else (folder.name, 1)
        groups[base].append((generation, folder))
    return [(max(group, key=lambda g: g[0])[1], base, len(group) - 1) for base, group in sorted(groups.items())]


def version_key(folder):
    return ([int(n) for n in re.findall(r"\d+", folder.name)], folder.name)


def installed_paths(home):
    """installPath entries of installed_plugins.json as {plugin id: folder}, or None if the file is unusable."""
    plugins = read_json(home / "plugins" / "installed_plugins.json").get("plugins")
    if not isinstance(plugins, dict):
        return None
    found = {}
    for key, entries in plugins.items():
        if not isinstance(key, str) or not isinstance(entries, list):
            return None
        for entry in entries:
            path = entry.get("installPath") if isinstance(entry, dict) else None
            if not isinstance(path, str) or not path:
                return None
            folder = Path(path) if Path(path).is_absolute() else home / path
            if folder.is_dir():
                found.setdefault(key, folder)
                break
    return found or None


def cached_plugins(home):
    """Fallback: plugins/cache/<marketplace>/<plugin>/<version>, newest usable version only."""
    found = {}
    cache = home / "plugins" / "cache"
    for market in safe_dirs(cache):
        for plugin in safe_dirs(market):
            versions = [v for v in safe_dirs(plugin) if ".tmp" not in v.name]
            if versions:
                versions.sort(key=version_key)
                found[f"{plugin.name}@{market.name}"] = (versions[-1], len(versions) - 1)
    return found


def mcp_from(data):
    """Server names in an .mcp.json style mapping: {"mcpServers": {...}} or the mapping itself."""
    if isinstance(data.get("mcpServers"), dict):
        data = data["mcpServers"]
    return {name for name, value in data.items() if isinstance(name, str) and isinstance(value, dict)}


def mcp_names(folder):
    """Names (only) of the MCP servers a plugin folder declares. Nothing is started or contacted."""
    names = mcp_from(read_json(folder / ".mcp.json"))
    for manifest in (folder / "plugin.json", folder / ".claude-plugin" / "plugin.json"):
        declared = read_json(manifest).get("mcpServers")
        if isinstance(declared, dict):
            names.update(name for name in declared if isinstance(name, str))
        elif isinstance(declared, str) and declared:
            target = folder / declared
            try:
                inside = target.resolve().is_relative_to(folder.resolve())
            except (OSError, ValueError):
                inside = False
            if inside:
                names |= mcp_from(read_json(target))
    return sorted(names)


def collect(home):
    home = Path(home)
    sources = []  # (kind, name, folder, extra row fields)
    synced = home / "plugins" / "synced"
    for bucket in safe_dirs(synced):
        for folder, base, stale in newest_generations(safe_dirs(bucket)):
            sources.append(("plugin", plugin_name(folder, base), folder, {"stale_copies": stale}))
    enabled_map = read_json(home / "settings.json").get("enabledPlugins")
    if not isinstance(enabled_map, dict):
        enabled_map = {}
    installed = installed_paths(home)
    cli = {k: (v, 0) for k, v in installed.items()} if installed else cached_plugins(home)
    for key, (folder, other) in sorted(cli.items()):
        flag = enabled_map.get(key)
        extra = {"enabled": flag if isinstance(flag, bool) else None, "other_versions": other}
        sources.append(("cli plugin", key.split("@")[0], folder, extra))
    for folder in safe_dirs(home / "skills"):
        kind = "profile skills" if folder.name == "synced" else "personal skill"
        sources.append((kind, folder.name, folder, {}))
    rows = []
    for kind, name, folder, extra in sources:
        skills = skills_in(folder)
        events = hook_events(folder)
        servers = mcp_names(folder)
        if not skills and not events and not servers:
            continue
        rows.append(row(kind, name, skills, events, servers, extra))
    user_servers = read_json(home.parent / ".claude.json").get("mcpServers")
    if isinstance(user_servers, dict) and user_servers:
        rows.append(row("user mcp", "user settings", [], [], sorted(n for n in user_servers if isinstance(n, str)), {}))
    return sorted(rows, key=lambda r: (-r["desc_chars"], r["name"]))


def row(kind, name, skills, events, servers, extra):
    base = {
        "kind": kind,
        "name": name,
        "skills": len(skills),
        "desc_chars": sum(s["desc_chars"] for s in skills),
        "hooks": events,
        "skill_names": sorted(s["name"] for s in skills),
        "mcp_servers": len(servers),
        "mcp_names": servers,
        "stale_copies": 0,
        "enabled": None,
        "other_versions": 0,
    }
    base.update(extra)
    return base


def same_plugin_twice(rows):
    """Plugin names present in more than one source (for example synced and terminal-installed)."""
    seen = defaultdict(list)
    for r in rows:
        if r["kind"] in ("plugin", "cli plugin"):
            seen[r["name"]].append(r["kind"])
    return {name: sorted(kinds) for name, kinds in sorted(seen.items()) if len(kinds) > 1}


def duplicates(rows):
    seen = defaultdict(set)
    for row in rows:
        for skill in row["skill_names"]:
            seen[skill.lower()].add(row["name"])
    return {skill: sorted(owners) for skill, owners in sorted(seen.items()) if len(owners) > 1}


def main(argv=None):
    parser = argparse.ArgumentParser(description="inventory of installed skills, plugins and hooks")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--home", default=str(Path.home() / ".claude"), help="Claude config directory")
    args = parser.parse_args(argv)

    rows = collect(Path(args.home))
    dupes = duplicates(rows)
    twice = same_plugin_twice(rows)
    # a plugin switched off in settings does not run its hooks
    starters = [r["name"] for r in rows if "SessionStart" in r["hooks"] and r["enabled"] is not False]
    stale = sum(r["stale_copies"] for r in rows)
    totals = {
        "sources": len(rows),
        "skills": sum(r["skills"] for r in rows),
        "desc_chars": sum(r["desc_chars"] for r in rows),
        "mcp_servers": sum(r["mcp_servers"] for r in rows),
        "session_start_hooks": len(starters),
    }
    if args.json:
        print(
            json.dumps(
                {"totals": totals, "sources": rows, "duplicates": dupes, "same_plugin_twice": twice},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    print(f"{'source':<34} {'kind':<15} {'skills':>6} {'desc chars':>10} {'mcp':>4}  hooks")
    for r in rows:
        label = r["name"][:27] + (" (off)" if r["enabled"] is False else "")
        print(
            f"{label:<34} {r['kind']:<15} {r['skills']:>6} {r['desc_chars']:>10} {r['mcp_servers']:>4}  "
            + ", ".join(r["hooks"])
        )
    print(f"{'TOTAL':<34} {'':<15} {totals['skills']:>6} {totals['desc_chars']:>10} {totals['mcp_servers']:>4}")
    if stale:
        print(
            f"\n{stale} older generation copies (~gN) were skipped; which copy the app loads is not visible from here."
        )
    print(f"\nrun at every session start ({len(starters)}): {', '.join(starters) or 'none'}")
    print(f"\nplugins installed more than once ({len(twice)})")
    for name, kinds in twice.items():
        print(f"  {name}: {', '.join(kinds)}")
    print(f"\nskill names found in more than one source ({len(dupes)})")
    for skill, owners in dupes.items():
        print(f"  {skill}: {', '.join(owners)}")
    print("\nThe totals are what is on disk. How much of it the app loads into each session is not visible from here.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
