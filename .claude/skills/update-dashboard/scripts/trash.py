#!/usr/bin/env python3
"""trash.py — take one file out of inbox/: it goes to the computer's Trash.

    python3 .claude/skills/update-dashboard/scripts/trash.py . "<file in inbox>"

A file dropped by mistake — somebody else's statement, a second copy, an account the user does
not keep here — had no way out of the folder from the panel. For a while there was a mark
instead ("not to be imported", kept in .firetoad/identified.json): the file stayed in inbox/,
listed apart, and each reader of the folder had to leave it out. The maintainer (2026-12-08):
delete the file, and keep only that. So there is one way to take a file away, and it is this.

The file is not destroyed: it is moved to the system's Trash, where the user can put it back.
On a Mac that is the Trash Finder shows (with *Put Back* when PyObjC is there, as it is in the
packaged app). Where the system's Trash cannot be reached, nothing is moved and the run says so:
this never deletes for good.

Only a file under inbox/. Nothing in findata/ or archive/ is touched, and nothing is remembered
about the file: the next statement of the same account is read like any other. Refused while an
import or another write is running in another window (jlock.py), since an import is reading the
folder.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402  the system's Trash, or the host app's
import jlock  # noqa: E402
import verbs  # noqa: E402


def run(root, name, say=None):
    """Move inbox/<name> to the Trash (verbs.py). Returns rc, lines, and `file`, `trashed`, and
    `why` when it was not: "busy" (another window is writing), "missing", "trash" (no Trash)."""
    emit, lines = verbs.speaker(say)
    root = os.path.abspath(root)
    res = {"file": name, "trashed": False, "why": None}
    inbox = os.path.realpath(os.path.join(root, "inbox"))
    path = os.path.realpath(os.path.join(inbox, str(name or "")))
    if not name or not path.startswith(inbox + os.sep) or not os.path.isfile(path):
        emit(f"  ✗ no file {name!r} in inbox/")
        return verbs.result(dict(res, why="missing"), 1, lines)
    other = jlock.held_by_other(root)
    if other:
        emit(jlock.refusal(other))
        return verbs.result(dict(res, why="busy", busy=other), 1, lines)
    # FIRETOAD_TEST_TRASH: a folder that stands in for the Trash, set by the selftest for every
    # copy it starts, so a check never reaches the computer's own (as tests/_paths.py does for
    # the unit tests). Whether to use the Trash is the caller's rule, as FIRETOAD_AI_NO_KEYCHAIN
    # is ai.py's: host.py only does what it is asked.
    stand_in = os.environ.get("FIRETOAD_TEST_TRASH")
    try:
        host.into_folder(path, stand_in) if stand_in else host.trash(path)
    except OSError as ex:
        emit(f"  ✗ {name}: {ex}")
        return verbs.result(dict(res, why="trash"), 1, lines)
    emit(f"  ✓ {name} is in the Trash; put it back from there if it was the wrong one")
    return verbs.result(dict(res, trashed=True), 0, lines)


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    return run(argv[0], argv[1], say=print)["rc"]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
