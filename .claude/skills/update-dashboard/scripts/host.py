"""host.py — what the core asks of the system it runs on, in one place.

Four things the core cannot do with files and arithmetic alone: move a file to the Trash, keep a
secret (an AI service's key), say which languages the user prefers, and read the text in a
picture. Each needs the operating system, and each is done differently by whatever is hosting the
core: this Python on a Mac or Windows for `python3 app.py`, the packaged app and the chat, and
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


# ── secrets ───────────────────────────────────────────────────────────────────────────────────
# The macOS Keychain through `security`; elsewhere there is none, and the caller keeps the
# secret its own way (ai.py: an owner-only file).

def secret_get(service, account):
    """The secret kept for (service, account), or None."""
    if sys.platform != "darwin":
        return None
    import subprocess
    r = subprocess.run(["security", "find-generic-password", "-s", service, "-a", account, "-w"],
                       capture_output=True, text=True)
    return (r.stdout.strip() or None) if r.returncode == 0 else None


def secret_set(service, account, value):
    """Keep `value` for (service, account), replacing any; True when it was kept."""
    if sys.platform != "darwin":
        return False
    import subprocess
    r = subprocess.run(["security", "add-generic-password", "-U", "-s", service, "-a", account, "-w", value],
                       capture_output=True, text=True)
    return r.returncode == 0


def secret_delete(service, account):
    """Forget the secret for (service, account); nothing when there is none."""
    if sys.platform != "darwin":
        return
    import subprocess
    subprocess.run(["security", "delete-generic-password", "-s", service, "-a", account], capture_output=True)


# ── languages ─────────────────────────────────────────────────────────────────────────────────

def languages():
    """The system's preferred languages as tags ("zh-Hans-CA", "en-CA"), most preferred first.
    macOS keeps them in AppleLanguages; elsewhere the locale's environment."""
    tags = []
    if sys.platform == "darwin":
        import subprocess
        try:
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True).stdout
            tags = re.findall(r"[A-Za-z]{2,3}(?:[-_][\w-]+)?", out)
        except OSError:
            pass
    if not tags:
        import locale
        tags = [os.environ.get("LC_ALL") or os.environ.get("LANG") or (locale.getlocale()[0] or "")]
    return tags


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
