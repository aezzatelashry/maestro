"""inventory.py on a fake config tree: counts, duplicates, --json, read-only, robustness."""

import json
import sys

from helpers import SCRIPTS, run

sys.path.insert(0, str(SCRIPTS))
import inventory

INVENTORY = SCRIPTS / "inventory.py"


def skill(folder, name, desc):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {desc}\n---\nbody\n", encoding="utf-8")


def fake_home(tmp_path):
    home = tmp_path / "claude"
    a = home / "plugins" / "synced" / "mkt" / "alpha"
    b = home / "plugins" / "synced" / "mkt" / "beta"
    (a / ".claude-plugin").mkdir(parents=True)
    (a / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "alpha"}), encoding="utf-8")
    skill(a / "skills" / "review", "review", "12345 67890")
    skill(a / "skills" / "plan", "plan", "x" * 20)
    (a / "hooks").mkdir()
    (a / "hooks" / "hooks.json").write_text(
        json.dumps({"hooks": {"SessionStart": [{"hooks": []}], "Stop": []}}), encoding="utf-8"
    )
    (b / ".claude-plugin").mkdir(parents=True)
    (b / ".claude-plugin" / "plugin.json").write_text(json.dumps({"name": "beta"}), encoding="utf-8")
    skill(b / "skills" / "review", "Review", "y" * 10)
    skill(home / "skills" / "mine" / "s", "mine", "z" * 5)
    return home


def snapshot(root):
    return sorted((str(p.relative_to(root)), p.read_bytes() if p.is_file() else None) for p in root.rglob("*"))


def test_json_shape_counts_and_duplicates(tmp_path):
    home = fake_home(tmp_path)
    before = snapshot(home)
    r = run(INVENTORY, "--json", "--home", home, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert set(data) == {"totals", "sources", "duplicates", "same_plugin_twice"}
    by = {s["name"]: s for s in data["sources"]}
    assert set(by) == {"alpha", "beta", "mine"}
    assert by["alpha"]["skills"] == 2 and by["alpha"]["desc_chars"] == 11 + 20
    assert by["alpha"]["hooks"] == ["SessionStart"]  # Stop has no entries
    assert by["beta"]["hooks"] == [] and by["mine"]["kind"] == "personal skill"
    assert data["totals"] == {
        "sources": 3,
        "skills": 4,
        "desc_chars": 11 + 20 + 10 + 5,
        "mcp_servers": 0,
        "session_start_hooks": 1,
    }
    assert data["duplicates"] == {"review": ["alpha", "beta"]}
    assert data["sources"][0]["name"] == "alpha"  # largest descriptions first
    assert snapshot(home) == before  # read-only


def test_text_output_ends_with_the_disclaimer(tmp_path):
    home = fake_home(tmp_path)
    out = run(INVENTORY, "--home", home, cwd=tmp_path).stdout
    assert "run at every session start (1): alpha" in out
    assert "skill names found in more than one source (1)" in out and "review: alpha, beta" in out
    last = out.strip().splitlines()[-1]
    assert "on disk" in last and "not visible from here" in last


def test_missing_home_and_odd_files(tmp_path):
    r = run(INVENTORY, "--json", "--home", tmp_path / "nothing", cwd=tmp_path)
    assert json.loads(r.stdout)["totals"]["sources"] == 0
    home = fake_home(tmp_path)
    odd = home / "plugins" / "synced" / "mkt" / "alpha"
    (odd / "hooks" / "hooks.json").write_text("{not json", encoding="utf-8")
    (odd / "plugin.json").write_text("[1, 2]", encoding="utf-8")
    (odd / "skills" / "bin").mkdir()
    (odd / "skills" / "bin" / "SKILL.md").write_bytes(b"\xff\xfe\x00 not utf8")
    (odd / "skills" / "dirlike" / "SKILL.md").mkdir(parents=True)  # a directory named SKILL.md
    (home / "plugins" / "synced" / "stray.txt").write_text("x", encoding="utf-8")
    r = run(INVENTORY, "--json", "--home", home, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    by = {s["name"]: s for s in json.loads(r.stdout)["sources"]}
    assert by["alpha"]["hooks"] == [] and by["alpha"]["skills"] >= 2


def test_collect_directly(tmp_path):
    rows = inventory.collect(fake_home(tmp_path))
    assert [r["name"] for r in rows] == ["alpha", "beta", "mine"]


SECRET = "sk-SECRET-VALUE-123"


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def hooked(folder, event="SessionStart"):
    put(folder / "hooks" / "hooks.json", {"hooks": {event: [{"hooks": []}]}})


def inv(tmp_path, home, *args):
    r = run(INVENTORY, *args, "--home", home, cwd=tmp_path)
    assert r.returncode == 0, r.stderr
    return r.stdout


def rows_of(tmp_path, home):
    data = json.loads(inv(tmp_path, home, "--json"))
    return data, {(s["kind"], s["name"]): s for s in data["sources"]}


def test_hidden_folders_skipped(tmp_path):
    home = tmp_path / "claude"
    bucket = home / "plugins" / "synced" / "mkt"
    skill(bucket / "real" / "skills" / "a", "a", "d")
    skill(bucket / ".staging" / "x" / "skills" / "b", "b", "d")
    skill(bucket / ".trash" / "y" / "skills" / "c", "c", "d")
    skill(home / "skills" / ".hidden" / "s", "h", "d")
    skill(bucket / "real" / ".trash" / "old" / "SKILLS" / "z", "z", "d")  # inside .trash of a plugin
    _, by = rows_of(tmp_path, home)
    assert set(by) == {("plugin", "real")}
    assert by[("plugin", "real")]["skills"] == 1


def test_generation_copies_collapsed(tmp_path):
    home = tmp_path / "claude"
    bucket = home / "plugins" / "synced" / "mkt"
    skill(bucket / "tool" / "skills" / "one", "one", "d")
    skill(bucket / "tool~g2" / "skills" / "two", "two", "d")
    skill(bucket / "tool~g3" / "skills" / "three", "three", "d")
    skill(bucket / "tool~g3" / "skills" / "four", "four", "d")
    hooked(bucket / "tool")
    hooked(bucket / "tool~g3")
    data, by = rows_of(tmp_path, home)
    row = by[("plugin", "tool")]
    assert len(by) == 1 and row["stale_copies"] == 2 and row["skills"] == 2
    assert row["skill_names"] == ["four", "three"]
    assert data["totals"]["session_start_hooks"] == 1
    out = inv(tmp_path, home)
    assert "2 older generation copies" in out and "not visible from here" in out


def test_cli_plugins_from_installed_plugins_json(tmp_path):
    home = tmp_path / "claude"
    a = home / "plugins" / "cache" / "mk" / "alpha" / "1.0.0"
    b = home / "plugins" / "cache" / "mk" / "beta" / "2.0.0"
    skill(a / "skills" / "s", "s", "d")
    skill(b / "skills" / "t", "t", "d")
    skill(home / "plugins" / "marketplaces" / "mk" / "catalog" / "skills" / "u", "u", "d")
    put(
        home / "plugins" / "installed_plugins.json",
        {"version": 2, "plugins": {"alpha@mk": [{"installPath": str(a)}], "beta@mk": [{"installPath": str(b)}]}},
    )
    put(home / "settings.json", {"enabledPlugins": {"alpha@mk": True, "beta@mk": False}})
    _, by = rows_of(tmp_path, home)
    assert set(by) == {("cli plugin", "alpha"), ("cli plugin", "beta")}
    assert by[("cli plugin", "alpha")]["enabled"] is True and by[("cli plugin", "beta")]["enabled"] is False
    assert "beta (off)" in inv(tmp_path, home)


def test_cli_plugins_cache_fallback(tmp_path):
    home = tmp_path / "claude"
    base = home / "plugins" / "cache" / "mk" / "alpha"
    skill(base / "1.9.0" / "skills" / "old", "old", "d")
    skill(base / "1.10.0" / "skills" / "new", "new", "d")
    skill(base / "2.0.0.tmp~2eb55225" / "skills" / "tmp", "tmp", "d")
    skill(home / "plugins" / "marketplaces" / "mk" / "cat" / "skills" / "u", "u", "d")
    put(home / "plugins" / "installed_plugins.json", "{broken")
    for odd in ({"plugins": []}, {"plugins": {"a@mk": "x"}}, {"plugins": {"a@mk": [{"path": "x"}]}}):
        put(home / "plugins" / "installed_plugins.json", odd)
        _, by = rows_of(tmp_path, home)
        assert set(by) == {("cli plugin", "alpha")}
        row = by[("cli plugin", "alpha")]
        assert row["skill_names"] == ["new"] and row["other_versions"] == 1
        assert row["enabled"] is None  # no settings.json: unknown


def test_enabled_unknown_when_settings_odd(tmp_path):
    home = tmp_path / "claude"
    skill(home / "plugins" / "cache" / "mk" / "alpha" / "1.0.0" / "skills" / "s", "s", "d")
    put(home / "settings.json", {"enabledPlugins": ["alpha@mk"]})
    assert rows_of(tmp_path, home)[1][("cli plugin", "alpha")]["enabled"] is None
    put(home / "settings.json", "{nope")
    assert rows_of(tmp_path, home)[1][("cli plugin", "alpha")]["enabled"] is None


def test_same_plugin_twice(tmp_path):
    home = tmp_path / "claude"
    skill(home / "plugins" / "synced" / "mkt" / "maestro" / "skills" / "s", "s", "d")
    skill(home / "plugins" / "cache" / "mk" / "maestro" / "3.0.0" / "skills" / "s2", "s2", "d")
    skill(home / "plugins" / "cache" / "mk" / "solo" / "1.0.0" / "skills" / "s3", "s3", "d")
    data, _ = rows_of(tmp_path, home)
    assert data["same_plugin_twice"] == {"maestro": ["cli plugin", "plugin"]}
    assert "plugins installed more than once (1)" in inv(tmp_path, home)


def test_mcp_counts_without_leaking_secrets(tmp_path):
    home = tmp_path / "claude"
    server = {"command": "node", "args": [SECRET], "env": {"TOKEN": SECRET}, "url": f"https://x/{SECRET}"}
    bucket = home / "plugins" / "synced" / "mkt"
    put(bucket / "wrapped" / ".mcp.json", {"mcpServers": {"w1": server, "w2": server}})
    put(bucket / "flat" / ".mcp.json", {"f1": server})
    put(bucket / "manifest" / ".claude-plugin" / "plugin.json", {"name": "manifest", "mcpServers": {"m1": server}})
    put(bucket / "pathy" / "plugin.json", {"name": "pathy", "mcpServers": "./servers.json"})
    put(bucket / "pathy" / "servers.json", {"mcpServers": {"p1": server, "p2": server, "p3": server}})
    put(bucket / "escape" / "plugin.json", {"name": "escape", "mcpServers": "../flat/.mcp.json"})
    put(bucket / "broken" / ".mcp.json", "{nope")
    put(home.parent / ".claude.json", {"mcpServers": {"u1": server}, "projects": {"p": {"mcpServers": {"no": server}}}})
    data, by = rows_of(tmp_path, home)
    assert {k[1]: v["mcp_servers"] for k, v in by.items()} == {
        "wrapped": 2,
        "flat": 1,
        "manifest": 1,
        "pathy": 3,
        "user settings": 1,
    }
    assert by[("plugin", "wrapped")]["mcp_names"] == ["w1", "w2"]
    assert by[("user mcp", "user settings")]["mcp_names"] == ["u1"]
    assert data["totals"]["mcp_servers"] == 8
    assert SECRET not in inv(tmp_path, home, "--json") and SECRET not in inv(tmp_path, home)
    assert "mcp" in inv(tmp_path, home).splitlines()[0]


def test_malformed_json_everywhere(tmp_path):
    home = tmp_path / "claude"
    folder = home / "plugins" / "synced" / "mkt" / "p"
    skill(folder / "skills" / "s", "s", "d")
    for f in (".mcp.json", "plugin.json", ".claude-plugin/plugin.json", "hooks/hooks.json"):
        put(folder / f, "{nope")
    put(home / "settings.json", "[1")
    put(home / "plugins" / "installed_plugins.json", "nope")
    put(home.parent / ".claude.json", "nope")
    _, by = rows_of(tmp_path, home)
    assert set(by) == {("plugin", "p")}
    assert inv(tmp_path, home).strip().splitlines()[-1].endswith("not visible from here.")


def test_read_only_with_everything_present(tmp_path):
    home = tmp_path / "claude"
    skill(home / "plugins" / "cache" / "mk" / "alpha" / "1.0.0" / "skills" / "s", "s", "d")
    skill(home / "plugins" / "synced" / "mkt" / "p~g2" / "skills" / "s", "s", "d")
    put(home / "plugins" / "synced" / "mkt" / "p" / ".mcp.json", {"a": {}})
    put(home / "settings.json", {"enabledPlugins": {"alpha@mk": True}})
    put(home.parent / ".claude.json", {"mcpServers": {"u": {}}})
    before = snapshot(tmp_path)
    inv(tmp_path, home)
    inv(tmp_path, home, "--json")
    assert snapshot(tmp_path) == before
