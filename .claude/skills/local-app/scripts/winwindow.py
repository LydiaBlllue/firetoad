"""winwindow.py — the packaged Windows app's own window: the panel and the dashboard in one
window, as appwindow.py is on a Mac (2026-12-12, the Windows app's second step).

One window, pywebview over Microsoft's WebView2 — the Edge engine Windows 11 carries, and most
Windows 10 computers too. What appwindow.py does with AppKit, done here:

  links          the local server's own pages open in the window; every other address (the
                 website, GitHub, Privacy & Terms, a mail to the maintainer) opens in the default
                 browser or mail app — the same rule, appwindow.where
  files          <input type=file> and a file dragged onto the window are WebView2's own
  dialogs        confirm() and alert() are WebView2's own; the question when the window is
                 closed while something is being written is a Windows task dialog, with the
                 Mac's two buttons (ask)
  one window     opening the app again while it runs brings its window forward and starts
                 nothing (another_running)
  remembered     the pages' own settings (the sidebar folded, a toggle) between launches:
                 WebView2 keeps its storage in the app's support folder, not a private session

Without WebView2 (an old Windows 10) the app opens the browser, as it did before (app.py
own_window). The question dialog and "one window" are the system's own calls through ctypes,
as host.py's are; the rules that need no window — which address goes where, which question a
running verb asks — are appwindow.py's, with their tests.
"""
import os
import sys
import threading
import time
import webbrowser

import appwindow
import strings

SIZE, MIN_SIZE = appwindow.SIZE, appwindow.MIN_SIZE
WEBVIEW2 = "{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"   # the Evergreen WebView2 Runtime's id
MUTEX = "Local\\FIRE Toad window"                     # one per signed-in user
ERROR_ALREADY_EXISTS = 183

# Run in every page once it has loaded: the window says it is the window, and a link to anywhere
# but this server goes to the default browser (a click, a target=_blank, a window.open) — the
# Mac's decidePolicyForNavigationAction, done in the page because pywebview has no such hook.
PAGE_JS = r"""
(function(){
  if (window.__firetoadWindow) return; window.__firetoadWindow = true;
  window.FIRETOAD_WINDOW = true;
  function mine(u){ try { var x = new URL(u, location.href);
    return x.hostname === location.hostname && x.port === location.port; } catch (e) { return false; } }
  function out(u){ if (window.pywebview && window.pywebview.api) window.pywebview.api.open(String(u)); }
  document.addEventListener('click', function(e){
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a || e.defaultPrevented) return;
    var u = a.href;
    if (/^mailto:/i.test(u) || (/^https?:/i.test(u) && !mine(u))) { e.preventDefault(); out(u); }
    else if (a.target === '_blank' && mine(u)) { e.preventDefault(); location.href = u; }
  }, true);
  var open = window.open;
  window.open = function(u){ if (u && mine(u)) { location.href = u; return window; } if (u) out(u); return null; };
})();
"""


def available():
    """True on Windows with pywebview and the WebView2 runtime: the packaged app has the first,
    Windows 11 the second. Otherwise the browser, as before."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import webview  # noqa: F401
    except Exception:  # noqa: BLE001  any import failure means: no window, the browser instead
        return False
    return bool(webview2_version())


def webview2_version():
    """The installed WebView2 runtime's version, from where Microsoft documents it is recorded
    (per machine, either view of the registry, or per user), or None."""
    import winreg
    key = rf"SOFTWARE\Microsoft\EdgeUpdate\Clients\{WEBVIEW2}"
    for hive, path in ((winreg.HKEY_LOCAL_MACHINE, rf"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{WEBVIEW2}"),
                       (winreg.HKEY_LOCAL_MACHINE, key), (winreg.HKEY_CURRENT_USER, key)):
        try:
            with winreg.OpenKey(hive, path) as k:
                v, _ = winreg.QueryValueEx(k, "pv")
        except OSError:
            continue
        if v and v != "0.0.0.0":
            return v
    return None


# ---------------------------------------------------------------- one window
_mutex = None


def another_running(pid_file):
    """True when this user already has the app open: its window is brought forward and this
    launch should end — the Dock's "opened again" on a Mac. Otherwise this process holds the
    name from now on and writes its id where the next launch will look."""
    global _mutex
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = wintypes.HANDLE
    k32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    h = k32.CreateMutexW(None, False, MUTEX)
    if h and ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        k32.CloseHandle(h)
        try:
            with open(pid_file, encoding="utf-8") as f:
                pid = int(f.read().strip())
        except (OSError, ValueError):
            return True
        bring_forward(pid)
        return True
    _mutex = h                       # held until the process ends; Windows lets it go then
    os.makedirs(os.path.dirname(pid_file), exist_ok=True)
    with open(pid_file, "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))
    return False


def bring_forward(pid):
    """The visible top-level window of process `pid`, restored if minimised, in front."""
    import ctypes
    from ctypes import wintypes
    u32 = ctypes.WinDLL("user32", use_last_error=True)
    found = []
    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def each(hwnd, _):
        owner = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and u32.IsWindowVisible(hwnd):
            found.append(hwnd)
            return False
        return True
    u32.EnumWindows(proc(each), 0)
    if found:
        u32.ShowWindow(found[0], 9)          # SW_RESTORE
        u32.SetForegroundWindow(found[0])
    return bool(found)


# ---------------------------------------------------------------- a question with the app's buttons
def ask(text, buttons, title="FIRE Toad"):
    """`text` with one button per entry of `buttons`, in a Windows task dialog; the chosen button's
    text comes back, None when the dialog is closed. Where the dialog cannot be shown, the first
    button, which is always the safe one — as before this window existed."""
    try:
        i = _task_dialog(text, buttons, title)
    except (OSError, AttributeError):
        return buttons[0]
    return buttons[i] if i is not None else None


def _task_dialog(text, buttons, title):
    import ctypes
    from ctypes import wintypes

    class BUTTON(ctypes.Structure):
        _pack_ = 1
        _fields_ = [("id", ctypes.c_int), ("text", wintypes.LPCWSTR)]

    class CONFIG(ctypes.Structure):          # TASKDIALOGCONFIG, packed to one byte as in commctrl.h
        _pack_ = 1
        _fields_ = [("cbSize", wintypes.UINT), ("hwndParent", wintypes.HWND), ("hInstance", wintypes.HINSTANCE),
                    ("dwFlags", ctypes.c_int), ("dwCommonButtons", ctypes.c_int), ("pszWindowTitle", wintypes.LPCWSTR),
                    ("pszMainIcon", wintypes.LPCWSTR), ("pszMainInstruction", wintypes.LPCWSTR),
                    ("pszContent", wintypes.LPCWSTR), ("cButtons", wintypes.UINT), ("pButtons", ctypes.POINTER(BUTTON)),
                    ("nDefaultButton", ctypes.c_int), ("cRadioButtons", wintypes.UINT), ("pRadioButtons", ctypes.c_void_p),
                    ("nDefaultRadioButton", ctypes.c_int), ("pszVerificationText", wintypes.LPCWSTR),
                    ("pszExpandedInformation", wintypes.LPCWSTR), ("pszExpandedControlText", wintypes.LPCWSTR),
                    ("pszCollapsedControlText", wintypes.LPCWSTR), ("pszFooterIcon", wintypes.LPCWSTR),
                    ("pszFooter", wintypes.LPCWSTR), ("pfCallback", ctypes.c_void_p), ("lpCallbackData", ctypes.c_void_p),
                    ("cxWidth", wintypes.UINT)]

    first = 100
    arr = (BUTTON * len(buttons))(*[BUTTON(first + i, b) for i, b in enumerate(buttons)])
    cfg = CONFIG()
    cfg.cbSize = ctypes.sizeof(CONFIG)
    cfg.dwFlags = 0x8                         # TDF_ALLOW_DIALOG_CANCELLATION: Esc and × answer "none"
    cfg.pszWindowTitle = title
    cfg.pszContent = text
    cfg.cButtons = len(buttons)
    cfg.pButtons = arr
    cfg.nDefaultButton = first
    pressed = ctypes.c_int()
    fn = ctypes.WinDLL("comctl32").TaskDialogIndirect   # AttributeError without Common Controls 6
    fn.restype = ctypes.c_long
    hr = fn(ctypes.byref(cfg), ctypes.byref(pressed), None, None)
    if hr != 0:
        raise OSError(f"TaskDialogIndirect: {hr:#x}")
    i = pressed.value - first
    return i if 0 <= i < len(buttons) else None


# ---------------------------------------------------------------- the window
class Api:
    """What a page may ask of the window: `window.pywebview.api.open(url)`, for an address that
    is not this server's — the default browser or mail app, and nothing else."""

    def __init__(self, shell):
        self._shell = shell

    def open(self, url):
        if appwindow.where(url, self._shell.port) == "browser":
            webbrowser.open(url)
            self._shell.say("window: %s opened outside", url.split(":", 1)[0])
            return True
        return False


class Shell:
    """The window. `menu_lang` is the system's language, `busy()` names the verb writing right now
    or None (server.App.busy), `store` is the app's support folder (WebView2's storage goes in
    it), `log` the app's log. `load` may be called from any thread."""

    def __init__(self, menu_lang, busy, store, log=None):
        self.lang = menu_lang
        self.busy = busy
        self.store = store
        self.log = log
        self.port = self.url = None
        self.window = None
        self.quitting = False

    def say(self, msg, *a):
        if self.log:
            self.log.info(msg, *a)

    def load(self, url):
        """The server's address, once it listens; from the server's thread."""
        import urllib.parse
        self.port = urllib.parse.urlsplit(url).port
        self.url = url
        self.window.load_url(url)
        self.say("window: opened")

    def loaded(self):
        """Every page, once loaded: the links rule, and the title in the page's language."""
        try:
            self.window.evaluate_js(PAGE_JS)
            self.lang = appwindow.lang_of(self.window.evaluate_js("document.documentElement.lang") or "")
            self.window.set_title(strings.t(self.lang, "win_title"))
        except Exception as e:  # noqa: BLE001  a page that went away while loading: nothing to do
            self.say("window: after load: %s", e)

    def closing(self):
        """False keeps the window open: something is being written. The question, then "quit
        when it finishes" waits on a thread and closes the window then."""
        verb = None if self.quitting else self.busy()
        if not verb:
            return True
        self.say("quit asked while %s runs", verb)
        when, keep = strings.t(self.lang, "quit_when_done"), strings.t(self.lang, "quit_keep")
        if ask(strings.t(self.lang, appwindow.busy_key(verb)), [when, keep], strings.t(self.lang, "win_title")) == when:
            self.quit_when_idle()
        return False

    def quit_when_idle(self):
        def wait():
            while self.busy():
                time.sleep(0.5)
            self.quitting = True
            self.say("the running verb ended; quitting as asked")
            self.window.destroy()
        threading.Thread(target=wait, name="firetoad-quit-after", daemon=True).start()

    def run(self, serve):
        """The window on this thread, the server on another; the app quits when the window is
        closed, and when the server stops. Returns the server's exit code."""
        import webview
        rc = {}
        self.window = webview.create_window(strings.t(self.lang, "win_title"), html="", js_api=Api(self),
                                            width=SIZE[0], height=SIZE[1], min_size=MIN_SIZE,
                                            text_select=True, zoomable=True)
        self.window.events.loaded += self.loaded
        self.window.events.closing += self.closing

        def work():
            try:
                rc["rc"] = serve()
            except BaseException as e:           # the app must not outlive its server
                rc["rc"] = 1
                print(f"  ✗ {type(e).__name__}: {e}", flush=True)
            self.quitting = True
            try:
                self.window.destroy()
            except Exception:  # noqa: BLE001  already closed
                pass

        webview.start(work, gui="edgechromium", private_mode=False,
                      storage_path=os.path.join(self.store, "window"))
        return rc.get("rc", 0)
