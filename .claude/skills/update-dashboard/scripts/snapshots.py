"""The copy an import keeps of findata/ while it writes — `.undo/<time>/` — so a write that fails
leaves nothing half done.

An import (update.py) takes the copy before its first write (`take`), puts it back if anything
fails before the run's record is appended (`restore`), and drops it once the run has finished
(`drop`). On 2026-10-25 a run died after the ledgers were written and before the activities
merge, and the books had to be taken apart by hand; this is why the copy exists.

Until 2026-12-10 the copies were also kept after a finished import, for an Undo button. The
questions are now answered before the write, so there is nothing to take back afterwards, and
Undo went (the answers to an import's questions had made it refuse, which a user saw as a button
that did nothing). A copy an older version left behind is cleared by the next `take`.
"""
import datetime
import json
import os
import shutil

TOP = ".undo"


def take(root, moved, deleted):
    """findata/ as it is, and the files the run will move (`moved`: (from, to) pairs) or delete,
    copied before the first write. Returns the copy's folder."""
    top = os.path.join(root, TOP)
    shutil.rmtree(top, ignore_errors=True)
    d = os.path.join(top, datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    shutil.copytree(os.path.join(root, "findata"), os.path.join(d, "findata"))
    os.makedirs(os.path.join(d, "deleted"))
    for p in deleted:
        shutil.copy2(p, os.path.join(d, "deleted", os.path.basename(p)))
    rel = lambda p: os.path.relpath(p, root)
    with open(os.path.join(d, "moved.json"), "w", encoding="utf-8") as fh:
        json.dump({"moved": [[rel(s), rel(t)] for s, t in moved], "deleted": [rel(p) for p in deleted]}, fh, indent=1)
    return d


def drop(root):
    """The run finished: the copy is not needed."""
    shutil.rmtree(os.path.join(root, TOP), ignore_errors=True)


def restore(root, d):
    """Put findata/ back from the copy, and every moved or deleted file back in inbox/."""
    with open(os.path.join(d, "moved.json"), encoding="utf-8") as fh:
        m = json.load(fh)
    for src, dst in m["moved"]:
        if os.path.exists(os.path.join(root, dst)) and not os.path.exists(os.path.join(root, src)):
            shutil.move(os.path.join(root, dst), os.path.join(root, src))
    for p in m["deleted"]:
        if not os.path.exists(os.path.join(root, p)):
            shutil.copy2(os.path.join(d, "deleted", os.path.basename(p)), os.path.join(root, p))
    # swap rather than delete-then-copy, so there is never a moment with no findata/ at all
    live, back, old = (os.path.join(root, "findata"), os.path.join(root, "findata.restoring"),
                       os.path.join(root, "findata.replaced"))
    shutil.rmtree(back, ignore_errors=True); shutil.rmtree(old, ignore_errors=True)
    shutil.copytree(os.path.join(d, "findata"), back)
    os.rename(live, old); os.rename(back, live)
    shutil.rmtree(old, ignore_errors=True)
