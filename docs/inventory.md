[Back to README](../README.md)

# Inventory

```
python3 scripts/inventory.py [--json] [--home DIR]
```

On Windows use `py -3`. Say «جرد الإضافات» and Maestro runs it and builds a keep, disable or your-call table from the output; it never disables or removes anything itself. The script is **read-only**: it prints to the terminal, writes nothing and never contacts an MCP server.

It lists plugins (synced from the app, installed from the terminal, and switched off in settings), personal skills, MCP servers per source (names only), hooks registered in `settings.json`, the size of the skill descriptions loaded into every session, skill names that appear in more than one place, and plugins installed twice.

A **«worth a look»** block at the end flags things that are easy to forget: an environment setting that redirects the API or sets a proxy, a user-level MCP server that points at the local machine, settings hooks that run on every tool call, and a status-line command. These are facts to check, not verdicts. Only program names and `scheme://host:port` are printed; a command line, argument, environment value, path or credential never is. See `references/audit.md`.
