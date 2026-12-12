#!/usr/bin/env python3
"""afterwrite.py — what follows every write to findata/, in this process (2026-12-12).

A verb that has written — a balance, a setting, a skipped month, an answer, a closed account, a
role, the import itself — then rebuilds the page, re-points preflight's fingerprint at its own
write, and runs the money checks. Each verb used to start those as `sys.executable <script>`,
and six of them carried their own copy of the sequence; four of the copies dropped the rebuild's
exit code and said "the page is rebuilt" over a rebuild that had failed (close_account.py had
learnt not to, 2026-12-07). Starting a second interpreter is also what the native app cannot do:
iOS has no processes, and inside an app `sys.executable` is the app, not a Python.

So the three steps are functions here, each asked whether it finished, and `run` is the one
sequence every verb calls. A step that raises or exits did not finish; that is said, never taken
for success.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKS = os.path.join(os.path.dirname(os.path.dirname(HERE)), "workspace-checks", "scripts")
sys.path.insert(0, HERE)


def _why(e):
    if isinstance(e, SystemExit):
        return str(e.code) if e.code not in (None, 0, 1) else f"exit {e.code}"
    return f"{type(e).__name__}: {e}"


def _last(lines, rc):
    return next((l.strip() for l in reversed(lines) if l and l.strip()), f"exit {rc}")


def rebuild(root):
    """(finished, lines): rebuild.py --write. `lines` carries the reason when it did not finish."""
    import rebuild as rb
    try:
        r = rb.run(root, write=True)
    except (Exception, SystemExit) as e:  # noqa: BLE001  a rebuild that broke is said, not raised
        return False, [_why(e)]
    return r["rc"] == 0, r["lines"] if r["rc"] == 0 else [_last(r["lines"], r["rc"])]


def reseed(root):
    """(finished, why): preflight --reseed."""
    import preflight
    try:
        preflight.reseed(root)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        return False, _why(e)
    return True, ""


def money(root):
    """(finished, findings): check_data --money, its findings as the lines it prints."""
    if CHECKS not in sys.path:
        sys.path.insert(0, CHECKS)
    import check_data
    try:
        _, findings = check_data.check_money(root)
    except (Exception, SystemExit) as e:  # noqa: BLE001
        return False, [_why(e)]
    return True, findings


def run(root, res, emit):
    """Rebuild, re-point the fingerprint, check the money; say what happened. Sets res["rebuilt"]
    and res["findings"] and returns the verb's exit code: 2 when anything is ✗, else 0."""
    res["rebuilt"], out = rebuild(root)
    failed = [] if res["rebuilt"] else [f"✗ the rebuild failed: {out[-1]}"]
    ok, why = reseed(root)
    if not ok:
        failed.append(f"✗ preflight.py did not finish: {why}")
    ok, found = money(root)
    res["findings"] = failed + (found if ok else [f"✗ check_data.py did not finish: {found[-1]}"])
    emit(("  written; the page is rebuilt." if res["rebuilt"] else "  written; the page is NOT rebuilt.")
         + ("" if not res["findings"] else "\n  the checkers found:" if res["rebuilt"] and not failed else "\n  what went wrong:"))
    for f in res["findings"]:
        emit("  " + f)
    return 2 if any(f.startswith("✗") for f in res["findings"]) else 0
