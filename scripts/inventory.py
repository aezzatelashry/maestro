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
  settings.json, settings.local.json hooks registered directly in them (one "settings hooks"
                                     row per file, with a short program label per hook, never the
                                     command line) and a "worth a look" block
plugins/marketplaces holds catalogs, not installs, and is never counted.

Skipped: folders whose name starts with "." (.staging, .trash), anything inside
them, cache versions named *.tmp*, and older generation copies (<id>~g2, <id>~g3)
inside one bucket: only the highest generation is counted, the rest are reported
as stale_copies. The script cannot know which copy the app actually loads.
"enabled" on a plugin comes from settings.json "enabledPlugins" when present (key name@marketplace, or
name@synced for a synced plugin; seen on a real install); a plugin without a key is counted as on,
otherwise it is null (unknown).

"worth a look" lists things that are easy to forget and that change what runs or where
traffic goes: an env var in settings that redirects the API or a proxy (api_redirect), a
user-level MCP server on a loopback address (local_mcp), settings hooks on PreToolUse or
PostToolUse, which run on every tool call (settings_hook_every_tool), and a statusLine
command (status_line). They are facts to check, not verdicts. Only program names (never a
command line or its arguments) and scheme://host:port (never a path, query or credentials)
are printed.
"""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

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


INTERPRETERS = {
    "node",
    "python",
    "python3",
    "py",
    "bash",
    "sh",
    "cmd",
    "powershell",
    "pwsh",
    "npx",
    "uv",
    "bun",
    "deno",
}
PACKAGE_RUNNERS = {"npx", "uv", "bun", "deno"}
SUBCOMMANDS = {"run", "x", "exec", "tool", "dlx", "tsx", "eval"}
INLINE_FLAGS = {"-c", "-e", "-command", "/c", "-p", "--eval"}
SCRIPT_PATH = re.compile(r"[^\n;|&<>]{1,260}\.(?:js|mjs|cjs|ts|py|sh|ps1|bat|cmd|exe|jar)$", re.IGNORECASE)
LABEL_MAX = 80
LOOPBACK = {"127.0.0.1", "::1", "localhost"}
REDIRECT_VARS = {
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_API_URL",
    "ANTHROPIC_BEDROCK_BASE_URL",
    "ANTHROPIC_VERTEX_BASE_URL",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
}
EVERY_TOOL = ("PreToolUse", "PostToolUse")


def split_command(text):
    """Tolerant splitter for a command line: double quotes group, \\" is a literal quote, any other
    backslash is kept as is (Windows paths). Single quotes group only at the start of a word."""
    tokens, cur, quote, started, i = [], [], None, False, 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and text[i + 1 : i + 2] == '"':
            cur.append('"')
            started = True
            i += 2
            continue
        if quote:
            if ch == quote:
                quote = None
            else:
                cur.append(ch)
        elif ch == '"' or (ch == "'" and not started):
            quote = ch
            started = True
        elif ch.isspace():
            if started:
                tokens.append("".join(cur))
                cur, started = [], False
        else:
            cur.append(ch)
            started = True
        i += 1
    if started:
        tokens.append("".join(cur))
    return tokens


def basename(path):
    return path.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]


def path_hint(path):
    parts = path.replace("\\", "/").split("/")
    base = parts[-1]
    if "node_modules" in parts[:-1]:
        i = len(parts) - 2 - parts[:-1][::-1].index("node_modules")  # last node_modules
        pkg = parts[i + 1 : i + 3] if parts[i + 1 : i + 2] and parts[i + 1].startswith("@") else parts[i + 1 : i + 2]
        if pkg and "/".join(pkg) != base:
            return "/".join(pkg) + "/" + base
    return base


def program_label(command, args=None):
    """Short, safe label for a hook or status line command: the program, plus a file or package hint
    for interpreters. Never the arguments, never the whole line."""
    if not isinstance(command, str) or not command.strip():
        return None
    command = command.strip()
    tokens = split_command(command)
    # an unquoted Windows or POSIX path that contains spaces: the program ends at its first extension
    if tokens and re.match(r"([A-Za-z]:[\\/]|\\\\|/)", command) and not command.startswith(('"', "'")):
        found = re.search(r"\.(?:exe|bat|cmd|ps1|sh|py|js)(?=\s|$)", command, re.IGNORECASE)
        if found and " " in command[: found.start()]:
            tokens = [command[: found.end()]] + split_command(command[found.end() :])
    if isinstance(args, list):
        tokens += [a for a in args if isinstance(a, str)]
    if not tokens:
        return None
    first = tokens[0]
    name = basename(first)
    stem = name[:-4] if name.lower().endswith(".exe") else name
    label, hint = name, None
    if stem.lower() in INTERPRETERS:
        later = tokens[1:]
        for token in later:
            if token.lower() in INLINE_FLAGS:
                break
            if SCRIPT_PATH.match(token):
                hint = path_hint(token)
                break
        if hint is None and stem.lower() in PACKAGE_RUNNERS:
            for token in later:
                if not token.startswith("-") and token.lower() not in SUBCOMMANDS:
                    hint = token if len(token) <= 60 and not re.search(r"\s", token) else None
                    break
        if hint:
            label = f"{name} {hint}"
    has_sep = "/" in first or "\\" in first
    if len(command) > 200 and not has_sep and hint is None:
        return f"inline script ({len(command)} chars)"
    return label[:LABEL_MAX]


def settings_hooks(data):
    """{event: [program labels]} for hooks registered in a settings file's "hooks" mapping."""
    hooks = data.get("hooks")
    found = {}
    if not isinstance(hooks, dict):
        return found
    for event, entries in hooks.items():
        if not isinstance(event, str) or not isinstance(entries, list) or not entries:
            continue
        labels = found.setdefault(event, [])
        for entry in entries:
            inner = entry.get("hooks") if isinstance(entry, dict) else None
            for hook in inner if isinstance(inner, list) else []:
                if isinstance(hook, dict):
                    label = program_label(hook.get("command"), hook.get("args"))
                    if label:
                        labels.append(label)
    return found


def settings_files(home):
    return [(name, read_json(home / name)) for name in ("settings.json", "settings.local.json")]


def host_port(value):
    """(scheme, host, port) of a URL-ish value, or None. Never returns a path, query or userinfo."""
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value.strip() if "://" in value else "//" + value.strip())
        host, port = parts.hostname, parts.port
    except ValueError:
        return None
    if not host:
        return None
    return (parts.scheme if "://" in value else ""), host, port


def show_host(parsed):
    scheme, host, port = parsed
    shown = f"[{host}]" if ":" in host else host
    return (f"{scheme}://" if scheme else "") + shown + (f":{port}" if port else "")


def warnings_for(home, settings, user_servers):
    found = []
    for where, data in settings:
        env = data.get("env")
        for var, value in sorted(env.items()) if isinstance(env, dict) else []:
            if not isinstance(var, str) or var.upper() not in REDIRECT_VARS:
                continue
            parsed = host_port(value)
            if parsed:
                what = f"{var} points to {show_host(parsed)}" + (" (local)" if parsed[1] in LOOPBACK else "")
            else:
                what = f"{var} is set (value not shown)"
            found.append({"kind": "api_redirect", "what": what, "where": where})
        events = settings_hooks(data)
        every = []
        for event in EVERY_TOOL:
            if event in events:
                every.append(f"{event}: {', '.join(sorted(set(events[event]))) or 'no command'}")
        if every:
            found.append({"kind": "settings_hook_every_tool", "what": "; ".join(every), "where": where})
        status = data.get("statusLine")
        label = program_label(status.get("command"), status.get("args")) if isinstance(status, dict) else None
        if label:
            found.append({"kind": "status_line", "what": label, "where": where})
    for name, server in sorted(user_servers.items()) if isinstance(user_servers, dict) else []:
        parsed = host_port(server.get("url")) if isinstance(server, dict) else None
        if isinstance(name, str) and parsed and parsed[1] in LOOPBACK:
            found.append(
                {"kind": "local_mcp", "what": f"{name} at {show_host(('',) + parsed[1:])}", "where": ".claude.json"}
            )
    return found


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
    enabled_map = read_json(home / "settings.json").get("enabledPlugins")
    if not isinstance(enabled_map, dict):
        enabled_map = {}
    synced = home / "plugins" / "synced"
    for bucket in safe_dirs(synced):
        for folder, base, stale in newest_generations(safe_dirs(bucket)):
            name = plugin_name(folder, base)
            flag = enabled_map.get(f"{name}@synced")  # the key Claude Code writes for a synced plugin
            extra = {"stale_copies": stale, "enabled": flag if isinstance(flag, bool) else None}
            sources.append(("plugin", name, folder, extra))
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
    for name, data in settings_files(home):
        events = settings_hooks(data)
        if events:
            counts = defaultdict(int)
            for labels in events.values():
                for label in set(labels):
                    counts[label] += 1
            programs = [{"program": p, "events": n} for p, n in sorted(counts.items())]
            rows.append(row("settings hooks", name, [], sorted(events), [], {"hook_programs": programs}))
    user_servers = read_json(home.parent / ".claude.json").get("mcpServers")
    if isinstance(user_servers, dict) and user_servers:
        rows.append(row("user mcp", "user settings", [], [], sorted(n for n in user_servers if isinstance(n, str)), {}))
    for name, data in settings_files(home):
        servers = data.get("mcpServers")
        if isinstance(servers, dict) and servers:
            rows.append(row("user mcp", name, [], [], sorted(n for n in servers if isinstance(n, str)), {}))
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
        "hook_programs": [],
    }
    base.update(extra)
    return base


def same_plugin_twice(rows):
    """Plugin names present in more than one source (for example synced and terminal-installed)."""
    seen = defaultdict(list)
    for r in rows:
        if r["kind"] in ("plugin", "cli plugin") and r["enabled"] is not False:
            seen[r["name"]].append(r["kind"])
    return {name: sorted(kinds) for name, kinds in sorted(seen.items()) if len(kinds) > 1}


def duplicates(rows):
    """Skill names found in more than one source that is not switched off (an off plugin loads nothing)."""
    seen = defaultdict(set)
    for row in rows:
        if row["enabled"] is False:
            continue
        for skill in row["skill_names"]:
            seen[skill.lower()].add(row["name"])
    return {skill: sorted(owners) for skill, owners in sorted(seen.items()) if len(owners) > 1}


def main(argv=None):
    parser = argparse.ArgumentParser(description="inventory of installed skills, plugins and hooks")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--home", default=str(Path.home() / ".claude"), help="Claude config directory")
    args = parser.parse_args(argv)

    home = Path(args.home)
    rows = collect(home)
    user_servers = read_json(home.parent / ".claude.json").get("mcpServers")
    warnings = warnings_for(home, settings_files(home), user_servers)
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
    on = [r for r in rows if r["enabled"] is not False]  # None means settings do not say: counted as on
    totals["on"] = {k: sum(r[k] for r in on) for k in ("skills", "desc_chars", "mcp_servers")}
    totals["switched_off"] = sorted(r["name"] for r in rows if r["enabled"] is False)
    if args.json:
        print(
            json.dumps(
                {
                    "totals": totals,
                    "sources": rows,
                    "duplicates": dupes,
                    "same_plugin_twice": twice,
                    "warnings": warnings,
                },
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
        if r["hook_programs"]:
            print("    programs: " + ", ".join(f"{p['program']} ({p['events']})" for p in r["hook_programs"]))
    print(f"{'TOTAL':<34} {'':<15} {totals['skills']:>6} {totals['desc_chars']:>10} {totals['mcp_servers']:>4}")
    if totals["switched_off"]:
        on_t = totals["on"]
        print(
            f"{'not switched off':<34} {'':<15} {on_t['skills']:>6} {on_t['desc_chars']:>10} {on_t['mcp_servers']:>4}"
        )
        print(f"\nswitched off in settings ({len(totals['switched_off'])}): {', '.join(totals['switched_off'])}")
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
    print(f"\nworth a look ({len(warnings)})")
    for w in warnings:
        print(f"  {w['kind']}: {w['what']}  [{w['where']}]")
    print("\nThe totals are what is on disk. How much of it the app loads into each session is not visible from here.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
