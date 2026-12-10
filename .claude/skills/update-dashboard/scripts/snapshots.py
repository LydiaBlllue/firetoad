"""The copy an import keeps of findata/ so it can be undone — `.undo/<time>/` — in one place.

An import (update.py) takes the copy before its first write (`take`), puts it back if the write
fails (`restore`), and, once it has finished, notes what findata/ looks like (`stamp`). Undo puts
the newest finished copy back only while findata/ is still what that note says: anything changed
since would be thrown away with it, so Undo refuses.

What belongs with the import follows it (`follow`): the answers to its questions (confirm.py),
a merchant filed again (confirm.refile), AI suggestions for its merchants (ai.py) and the exchange
rates fetched when the app opens (rates.py). Each of those writes moves the note along for the
files it changed, so Undo still works afterwards and takes them back too — the panel asks "put
everything back as it was before the last import?". A file the user changed some other way (a
setting, a typed balance) is left out of the note, and Undo keeps refusing. Until 2026-12-10
only the rates followed: every answer given on step 3 took Undo away, and the button on step 4
then did nothing a user could see.
"""
import datetime
import hashlib
import json
import os
import shutil

KEEP = 3          # finished copies kept; the oldest go


def _load(p):
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _save(p, obj):
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


def findata_hashes(root):
    """Every file under findata/ by its path there, and its sha256."""
    base = os.path.join(root, "findata")
    out = {}
    for d, _, fs in os.walk(base):
        for f in fs:
            if not f.startswith("."):
                p = os.path.join(d, f)
                with open(p, "rb") as fh:
                    out[os.path.relpath(p, base)] = hashlib.sha256(fh.read()).hexdigest()
    return out


def take(root, moved, deleted):
    """findata/ as it is, and the files the run will move (`moved`: (from, to) pairs) or delete,
    copied before the first write. Returns the copy's folder."""
    top = os.path.join(root, ".undo")
    d = os.path.join(top, datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    shutil.copytree(os.path.join(root, "findata"), os.path.join(d, "findata"))
    os.makedirs(os.path.join(d, "deleted"))
    for p in deleted:
        shutil.copy2(p, os.path.join(d, "deleted", os.path.basename(p)))
    rel = lambda p: os.path.relpath(p, root)
    _save(os.path.join(d, "undo.json"), {"moved": [[rel(s), rel(t)] for s, t in moved],
                                         "deleted": [rel(p) for p in deleted], "after": None})
    for old in sorted(os.listdir(top))[:-KEEP]:
        shutil.rmtree(os.path.join(top, old), ignore_errors=True)
    return d


def stamp(root, d):
    """The import finished: note findata/ as it left it."""
    p = os.path.join(d, "undo.json")
    m = _load(p)
    m["after"] = findata_hashes(root)
    _save(p, m)


def newest(root):
    """The newest finished copy's folder, or None."""
    top = os.path.join(root, ".undo")
    if not os.path.isdir(top):
        return None
    for d in sorted(os.listdir(top), reverse=True):
        if (_load(os.path.join(top, d, "undo.json")) or {}).get("after"):
            return os.path.join(top, d)
    return None


def edited(root, d):
    """The files under findata/ changed since the import that left copy `d` finished."""
    after, now = _load(os.path.join(d, "undo.json"))["after"], findata_hashes(root)
    return sorted(k for k in set(after) | set(now) if after.get(k) != now.get(k))


def follow(root, before):
    """A write that belongs with the last import has just been made; `before` is findata_hashes()
    from just before it. Every file it changed that was still as the import left it follows in
    the import's note; a file already changed some other way is left alone, so Undo still
    refuses over it. True when the note moved."""
    d = newest(root)
    if d is None:
        return False
    p = os.path.join(d, "undo.json")
    m = _load(p)
    after, now, moved = m["after"], findata_hashes(root), False
    for k in set(before) | set(now):
        if before.get(k) == now.get(k) or after.get(k) != before.get(k):
            continue
        if k in now:
            after[k] = now[k]
        else:
            after.pop(k, None)
        moved = True
    if moved:
        _save(p, m)
    return moved


def restore(root, d):
    """Put findata/ back from the copy, and every moved or deleted file back in inbox/."""
    m = _load(os.path.join(d, "undo.json"))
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
