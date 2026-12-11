#!/usr/bin/env python3
"""skip_month.py — leave a month out of a usual month, or count it again (FINANCE.md §3a).

A month with a holiday, a move or a one-off repair makes every comparison with it wrong: the
usual month, a category's usual, the average the planning figure is checked against. Until
2026-12-10 the only way to say so was out loud in a chat, which wrote plan.json `skipMonths` by
hand; the app had no way at all. This is that word, as a verb both doors use — the Year page's
chart posts to it through the app (`POST /api/month/skip`), a chat calls the same script:

    python3 .claude/skills/update-dashboard/scripts/skip_month.py . 2026-06            # say what would change
    python3 .claude/skills/update-dashboard/scripts/skip_month.py . 2026-06 --write
    python3 .claude/skills/update-dashboard/scripts/skip_month.py . 2026-06 --undo --write

Skipping writes one entry in plan.json `skipMonths`: the month, with `{"t": "usual.skip_user"}` as
its reason (the page says it in the user's language); a reason the user gave in words stays as
they gave it. Undoing takes the entry away, with its translations. The day goes beside it in
plan.json `changed`. Refused, with the reason: a month that is not YYYY-MM, a month not over
yet, a month already left out, and an undo of a month the user never left out — the months the
tool leaves out by itself (a first statement covering part of a month, a gap between statements)
are rebuild's, and stay out.

Then the page is rebuilt and the money checks run, as after every write.
"""
import argparse
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import clock  # noqa: E402
import layout  # noqa: E402
import jlock  # noqa: E402  one writer at a time, both doors
import verbs  # noqa: E402
from update import jload, jsave  # noqa: E402

CHECKS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "workspace-checks", "scripts")
MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
USER = {"t": "usual.skip_user"}
KEY = "skipMonths"


def why_not(month, skip, today, undo):
    """The reason this cannot be done, or None."""
    if not MONTH.match(month or ""):
        return f"{month!r} is not a month (YYYY-MM)"
    if undo:
        return None if month in skip else f"{month} is not a month you left out"
    if month >= today[:7]:
        return f"{month} is not over yet"
    if month in skip:
        return f"{month} is already left out"
    return None


def run(root, month, undo=False, write=False, say=None):
    """Leave one month out, or count it again (verbs.py). Returns rc, lines, and `month`, `skipped`
    (after), `written`, `findings` (the money checks' ✗ / ⚠ lines)."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    path = layout.path(root, "plan.json")
    plan = jload(path, {})
    skip = plan.get(KEY) or {}
    if not isinstance(skip, dict):
        skip = {}
    today = clock.clock(root)[0].isoformat()
    res = {"month": month, "skipped": month in skip, "written": False, "findings": []}
    why = why_not(month, {k: v for k, v in skip.items() if k != "translations"}, today, undo)
    if why:
        emit(f"  ✗ {why}")
        return verbs.result(res, 1, lines)

    if undo:
        skip.pop(month, None)
        for tr in (skip.get("translations") or {}).values():
            if isinstance(tr, dict):
                tr.pop(month, None)
        if "translations" in skip and not any(skip["translations"].values()):
            skip.pop("translations")
    else:
        skip[month] = dict(USER)
    res["skipped"] = not undo
    emit(f"=== {month} — " + ("counted in a usual month again" if undo else "left out of a usual month") + " ===")
    if not write:
        emit("\n  nothing written. Run with --write to apply.")
        return verbs.result(res, 0, lines)

    other = jlock.held_by_other(root)
    if other:
        emit(jlock.refusal(other))
        return verbs.result(res, 1, lines)
    plan[KEY] = skip
    plan.setdefault("changed", {})[KEY] = today
    jsave(path, plan)
    res["written"] = True
    for script, args in ((os.path.join(HERE, "rebuild.py"), [".", "--write"]),
                         (os.path.join(HERE, "preflight.py"), [".", "--reseed"])):
        subprocess.run([sys.executable, script] + args, cwd=root, capture_output=True, text=True)
    out = subprocess.run([sys.executable, os.path.join(CHECKS, "check_data.py"), ".", "--money"],
                         cwd=root, capture_output=True, text=True).stdout
    res["findings"] = [l.strip() for l in out.splitlines() if l.strip().startswith(("✗", "⚠"))]
    emit("  written; the page is rebuilt." + ("" if not res["findings"] else "\n  the checkers found:"))
    for f in res["findings"]:
        emit("  " + f)
    return verbs.result(res, 2 if any(f.startswith("✗") for f in res["findings"]) else 0, lines)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("month", help="YYYY-MM")
    ap.add_argument("--undo", action="store_true", help="count the month again")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    return run(a.root, a.month, undo=a.undo, write=a.write, say=print)["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
