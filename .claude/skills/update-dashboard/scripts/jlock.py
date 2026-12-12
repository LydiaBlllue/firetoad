"""jlock.py — one writer at a time, for both doors.

A lock file in the workspace (`.firetoad.lock`: pid, verb, since), taken with O_EXCL so two
processes cannot both think they have it, and stale when its pid is dead. The local app takes
it around every verb it runs; the core's own writers — update, confirm, balance, the wizard —
refuse to write while another live process holds it, so an import started in this chat cannot
run under one the app is running, or the other way round (2026-11-07; until then the lock was
the server's alone). The same pid may re-enter: the app calls the core in-process.
"""
import datetime
import json
import os
import sys

NAME = ".firetoad.lock"
NAME_WAS = ".jade.lock"       # the name until 1.0.5: a live holder under it is still a holder


def _alive(pid):
    try:
        pid = int(pid)
    except (ValueError, TypeError):
        return False
    if pid <= 0:
        return False
    if sys.platform.startswith("win"):
        return _alive_windows(pid)
    try:
        os.kill(pid, 0)          # signal 0 only asks, on macOS and Linux
    except OSError:
        return False
    return True


def _alive_windows(pid):
    """Whether process `pid` is still running, asked of Windows itself. Never os.kill there:
    signal 0 is CTRL_C_EVENT on Windows, so the same call that only asks on a Mac would send the
    holder a Ctrl+C. A process Windows will not let us open is there, so it is alive."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k.OpenProcess.restype = wintypes.HANDLE
    k.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    k.GetExitCodeProcess.restype = wintypes.BOOL
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    QUERY_LIMITED, STILL_ACTIVE, ACCESS_DENIED = 0x1000, 259, 5
    h = k.OpenProcess(QUERY_LIMITED, False, pid)
    if not h:
        return ctypes.get_last_error() == ACCESS_DENIED
    try:
        code = wintypes.DWORD()
        if not k.GetExitCodeProcess(h, ctypes.byref(code)):
            return True
        return code.value == STILL_ACTIVE
    finally:
        k.CloseHandle(h)


def path(root):
    return os.path.join(os.path.abspath(root), NAME)


def holder(root):
    """{pid, verb, since} of a live holder, or None (a dead holder's file is removed)."""
    for p in (path(root), os.path.join(os.path.abspath(root), NAME_WAS)):
        try:
            h = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if _alive(h.get("pid")):
            return h
        try:
            os.remove(p)
        except OSError:
            pass
    return None


def held_by_other(root):
    """The verb another live process is running, or None. The same pid is not 'other'."""
    h = holder(root)
    if h and h.get("pid") != os.getpid():
        return h.get("verb") or "something"
    return None


def acquire(root, verb):
    """Take the lock for this pid; returns the other holder's verb when it cannot."""
    other = held_by_other(root)
    if other:
        return other
    if holder(root):           # ours already: re-entered
        return None
    try:
        fd = os.open(path(root), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return held_by_other(root) or "something"
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump({"pid": os.getpid(), "verb": verb, "since": datetime.datetime.now().isoformat(timespec="seconds")}, fh)
    return None


def release(root):
    try:
        if (json.load(open(path(root), encoding="utf-8")) or {}).get("pid") == os.getpid():
            os.remove(path(root))
    except (OSError, ValueError):
        pass


def refusal(other):
    return f"  ✗ {other} is running in another window (the local app, or this chat) — wait for it, then run again. Nothing was written."
