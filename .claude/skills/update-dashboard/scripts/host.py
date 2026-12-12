"""host.py — what the core asks of the system it runs on, in one place.

Four things the core cannot do with files and arithmetic alone: move a file to the Trash, keep a
secret (an AI service's key), say which languages the user prefers, and read the text in a
picture. Each needs the operating system, and each is done differently by whatever is hosting the
core: this Python on a Mac or Windows for `python3 app.py`, the packaged app and the chat — the
macOS commands there, Windows' own calls through ctypes (the Recycle Bin, the Credential Manager,
the display languages; 2026-12-12) — and
Swift in the native app, where a sandbox and iOS refuse the commands below (2026-12-12). So the
core asks this module, never the system, and a host that does it its own way hands its functions
in with `provide` before the first call:

    import host
    host.provide(trash=my_trash, secret_get=my_get)

Every function a host does not provide is the default here. The rules about *whether* to ask —
a key in the environment, FIRETOAD_AI_NO_KEYCHAIN in a test — stay with the caller (`ai.py`);
this module only does what it is asked.
"""
import os
import re
import sys

NAMES = ("trash", "secret_get", "secret_set", "secret_delete", "languages", "text_boxes")


def provide(**fns):
    """Replace any of NAMES with a host's own function; returns the ones replaced, so a test can
    hand them back. An unknown name raises, so a misspelt one is not silently the default."""
    bad = sorted(set(fns) - set(NAMES))
    if bad:
        raise TypeError(f"host.provide: no such function {', '.join(bad)} (one of {', '.join(NAMES)})")
    g = globals()
    old = {k: g[k] for k in fns}
    g.update(fns)
    return old


# ── the Trash ─────────────────────────────────────────────────────────────────────────────────

def trash(path):
    """Move `path` to the system's Trash and return where it went (None when the system does not
    say). Raises OSError when there is no Trash to reach from here; never deletes for good."""
    if sys.platform.startswith("win"):
        return _win_recycle(path)
    if sys.platform != "darwin":
        raise OSError("this system's Trash cannot be reached from here; delete the file yourself")
    try:
        from Foundation import NSURL, NSFileManager
    except ImportError:
        NSFileManager = None
    if NSFileManager is not None:
        ok, where, err = NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(
            NSURL.fileURLWithPath_(path), None, None)
        if not ok:
            raise OSError(str(err.localizedDescription()) if err is not None else "the file could not be moved to the Trash")
        return str(where.path()) if where is not None else None
    # no PyObjC (a plain python3 app.py): the user's own Trash folder
    return into_folder(path, os.path.expanduser("~/.Trash"))


def into_folder(path, bin_):
    """Move `path` into the folder `bin_` under a name that is free there ("name 2.pdf" for a
    second one, as Finder numbers them) and return where it went. Never over a file already
    there: the name is taken with a hard link, which fails when it exists, since macOS may not
    let a program see what its Trash folder holds. A folder on another disk, or one that cannot
    be written, raises OSError and moves nothing."""
    if not os.path.isdir(bin_):
        raise OSError("the Trash folder is not there; delete the file yourself")
    stem, ext = os.path.splitext(os.path.basename(path))
    for n in range(1, 1000):
        dest = os.path.join(bin_, stem + ext if n == 1 else f"{stem} {n}{ext}")
        try:
            os.link(path, dest)
        except FileExistsError:
            continue
        os.remove(path)
        return dest
    raise OSError("no free name in the Trash folder; delete the file yourself")


def _win_recycle(path):
    """Into the Recycle Bin, where Restore puts it back. Only from a local disk: a network drive
    or a USB stick has no Recycle Bin, and Windows would delete the file for good, so that is
    refused and nothing moves. Windows does not say where the file went."""
    import ctypes
    from ctypes import wintypes
    path = os.path.abspath(path)
    if not os.path.exists(path):
        raise OSError(f"{path} is not there")
    k = ctypes.WinDLL("kernel32")
    k.GetDriveTypeW.argtypes = (wintypes.LPCWSTR,)
    if k.GetDriveTypeW(os.path.splitdrive(path)[0] + "\\") != 3:       # DRIVE_FIXED
        raise OSError("this disk has no Recycle Bin; delete the file yourself")

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
                    ("pTo", wintypes.LPCWSTR), ("fFlags", wintypes.WORD), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", wintypes.LPVOID), ("lpszProgressTitle", wintypes.LPCWSTR)]
    FO_DELETE = 3
    # allow undo (the Recycle Bin), no "are you sure", no progress, no error boxes; and if the
    # file is too big for the bin, Windows asks before deleting it for good instead of doing it
    flags = 0x0040 | 0x0010 | 0x0004 | 0x0400 | 0x4000
    names = ctypes.create_unicode_buffer(path + "\0")     # a list of names, ended by an empty one
    op = SHFILEOPSTRUCTW(None, FO_DELETE, ctypes.cast(names, wintypes.LPCWSTR), None, flags, False, None, None)
    sh = ctypes.WinDLL("shell32")
    sh.SHFileOperationW.argtypes = (ctypes.POINTER(SHFILEOPSTRUCTW),)
    rc = sh.SHFileOperationW(ctypes.byref(op))
    if rc or op.fAnyOperationsAborted or os.path.exists(path):
        raise OSError(f"the file could not be moved to the Recycle Bin (code {rc})")
    return None


# ── secrets ───────────────────────────────────────────────────────────────────────────────────
# The macOS Keychain through `security`; Windows' Credential Manager (generic credentials, this
# user only); elsewhere there is none, and the caller keeps the secret its own way (ai.py: an
# owner-only file — which Windows does not honour, so there the Credential Manager is the way).

def secret_get(service, account):
    """The secret kept for (service, account), or None."""
    if sys.platform.startswith("win"):
        return _win_cred("get", service, account)
    if sys.platform != "darwin":
        return None
    import subprocess
    r = subprocess.run(["security", "find-generic-password", "-s", service, "-a", account, "-w"],
                       capture_output=True, encoding="utf-8", errors="replace")
    return (r.stdout.strip() or None) if r.returncode == 0 else None


def secret_set(service, account, value):
    """Keep `value` for (service, account), replacing any; True when it was kept."""
    if sys.platform.startswith("win"):
        return _win_cred("set", service, account, value)
    if sys.platform != "darwin":
        return False
    import subprocess
    r = subprocess.run(["security", "add-generic-password", "-U", "-s", service, "-a", account, "-w", value],
                       capture_output=True, encoding="utf-8", errors="replace")
    return r.returncode == 0


def secret_delete(service, account):
    """Forget the secret for (service, account); nothing when there is none."""
    if sys.platform.startswith("win"):
        return _win_cred("delete", service, account)
    if sys.platform != "darwin":
        return
    import subprocess
    subprocess.run(["security", "delete-generic-password", "-s", service, "-a", account], capture_output=True)


def _win_cred(what, service, account, value=None):
    """One generic credential in Windows' Credential Manager, named "<service>:<account>", kept
    for this user on this computer; the secret is stored as UTF-8."""
    import ctypes
    from ctypes import wintypes

    class CREDENTIALW(ctypes.Structure):
        _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                    ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                    ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_char)),
                    ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", wintypes.LPVOID),
                    ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    GENERIC, PERSIST_LOCAL = 1, 2
    target = f"{service}:{account}"
    if what == "get":
        adv.CredReadW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                  ctypes.POINTER(ctypes.POINTER(CREDENTIALW)))
        adv.CredFree.argtypes = (wintypes.LPVOID,)
        p = ctypes.POINTER(CREDENTIALW)()
        if not adv.CredReadW(target, GENERIC, 0, ctypes.byref(p)):
            return None
        try:
            c = p.contents
            return ctypes.string_at(c.CredentialBlob, c.CredentialBlobSize).decode("utf-8") or None
        finally:
            adv.CredFree(p)
    if what == "set":
        blob = value.encode("utf-8")
        buf = ctypes.create_string_buffer(blob, len(blob))
        c = CREDENTIALW(Type=GENERIC, TargetName=target, CredentialBlobSize=len(blob),
                        CredentialBlob=ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)),
                        Persist=PERSIST_LOCAL, UserName=account)
        adv.CredWriteW.argtypes = (ctypes.POINTER(CREDENTIALW), wintypes.DWORD)
        return bool(adv.CredWriteW(ctypes.byref(c), 0))
    adv.CredDeleteW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD)
    adv.CredDeleteW(target, GENERIC, 0)
    return None


# ── languages ─────────────────────────────────────────────────────────────────────────────────

def languages():
    """The system's preferred languages as tags ("zh-Hans-CA", "en-CA"), most preferred first.
    macOS keeps them in AppleLanguages, Windows hands them out (GetUserPreferredUILanguages);
    elsewhere the locale's environment."""
    tags = []
    if sys.platform.startswith("win"):
        tags = _win_languages()
    elif sys.platform == "darwin":
        import subprocess
        try:
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, encoding="utf-8", errors="replace").stdout
            tags = re.findall(r"[A-Za-z]{2,3}(?:[-_][\w-]+)?", out)
        except OSError:
            pass
    if not tags:
        import locale
        tags = [os.environ.get("LC_ALL") or os.environ.get("LANG") or (locale.getlocale()[0] or "")]
    return tags


def _win_languages():
    """The user's display languages in Windows, most preferred first ("zh-CN", "en-US")."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    f = k.GetUserPreferredUILanguages
    f.argtypes = (wintypes.DWORD, ctypes.POINTER(wintypes.ULONG), wintypes.LPWSTR, ctypes.POINTER(wintypes.ULONG))
    NAMES = 0x8                                       # MUI_LANGUAGE_NAME
    n, size = wintypes.ULONG(), wintypes.ULONG()
    if not f(NAMES, ctypes.byref(n), None, ctypes.byref(size)) or not size.value:
        return []
    buf = ctypes.create_unicode_buffer(size.value)
    if not f(NAMES, ctypes.byref(n), buf, ctypes.byref(size)):
        return []
    return [t for t in ctypes.wstring_at(buf, size.value).split("\0") if t]


# ── text in a picture ─────────────────────────────────────────────────────────────────────────

def text_boxes(image_path, languages=("zh-Hans", "en-US")):
    """The text boxes in an image: [{text, conf, x, y, w, h}], y from the top, all as fractions,
    in reading order. Apple's Vision through `ocrmac`; raises ImportError when it is not there."""
    from ocrmac import ocrmac as _o   # pip3 install --user ocrmac (macOS)
    res = _o.OCR(image_path, language_preference=list(languages), recognition_level="accurate").recognize()
    out = []
    for text, conf, (x, y, w, h) in res:
        out.append({"text": text, "conf": round(float(conf), 3), "x": round(float(x), 4),
                    "y": round(1 - float(y) - float(h), 4), "w": round(float(w), 4), "h": round(float(h), 4)})
    out.sort(key=lambda b: (b["y"], b["x"]))
    return out
