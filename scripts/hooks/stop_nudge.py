"""Stop hook: once per batch of new ledger rows, ask the model to rate them and sync the dashboard."""

import sys

import hooklib as h


def mark_nudged(cdir, total):
    """Set nudged_lines on a fresh read of state.json, under the state lock. The state, or None if already nudged."""

    def update():
        state = h.read_state(cdir)
        if total <= state.get("nudged_lines", 0):
            return None
        state["nudged_lines"] = total
        h.write_state(cdir, state)
        return state

    try:
        with h.file_lock(cdir / "state.json.lock"):
            return update()
    except h.LockTimeout as e:
        # a hook must not hang or fail: a write that may race beats no write
        h.log_error(cdir, f"{e}; wrote state.json without the lock")
        return update()


def main(payload, cdir):
    if payload.get("stop_hook_active"):
        return
    if h.read_config(cdir).get("nudge") is False:
        return
    lines = h.ledger_lines(cdir)
    if lines is None:
        return
    total = len(lines)
    state = mark_nudged(cdir, total)
    if state is None:
        return
    unrated = h.count_unrated(lines)
    dashboard = (cdir / "dashboard.md").is_file() and total > state.get("synced_lines", 0)
    if not unrated and not dashboard:
        return
    cmd = h.ledger_cmd()
    reason = "Maestro housekeeping (one short step, then stop; do not start other work): "
    if unrated:
        reason += (
            f"rate the {unrated} unrated dispatches shown by `{cmd} unrated`, judging for "
            "each whether its result was accepted first time (pass), after correction "
            "(rework), after moving to a stronger model (escalated) or not at all (fail): "
            f"`{cmd} rate --agent-id ID --outcome <value>`. "
        )
    if dashboard:
        reason += (
            f"Then run `{cmd} export-store`, and write each printed line, which is a JSON "
            "list, as the `writes` of one ArtifactData batch call to the dashboard address "
            f"in {cdir / 'dashboard.md'}."
        )
    h.emit({"decision": "block", "reason": reason.rstrip()})


if __name__ == "__main__":
    sys.exit(h.run_hook(main))
