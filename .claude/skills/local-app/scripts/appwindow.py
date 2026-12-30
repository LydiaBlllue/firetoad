"""appwindow.py — the packaged Mac app's own window: the panel and the dashboard in one window,
not in a browser tab (2026-12-06: every click on the Dock icon opened another tab,
and closing the tab left the app running until it was quit from the Dock).

One window, a WKWebView on the local server's address. Clicking the Dock icon again brings
that window forward; closing it quits the app; ⌘Q and Quit in the Dock quit as before. When an
import, the setup or a save is still writing, quitting asks first: quit when it finishes, or
keep using the app — never a write stopped halfway.

What the browser used to do, done here:

  links          the local server's own pages open in the window; every other address (the
                 website, GitHub, Privacy & Terms, a newer version's download, a merchant
                 looked up) opens in the default browser, and so does a target=_blank or
                 window.open to one. A local page asked for in a new window opens in this one
  files          <input type=file> gets the system's Open panel; a file dragged onto the window
                 reaches the page as in a browser
  dialogs        confirm() and alert() as sheets on the window (the panel's Undo asks first)
  the menu bar   File (Close Window ⌘W, Print ⌘P), Edit (copy and paste in every field), View
                 (Actual Size ⌘0, Zoom In ⌘+, Zoom Out ⌘−, Reload ⌘R), History (Back ⌘[,
                 Forward ⌘]) and Window, in the system's language
  remembered     the window's size and place, and the zoom, in the app's own preferences

The pages learn they are in the window from `window.FIRETOAD_WINDOW`, set before their own
scripts run: the notes a browser tab needs — "opened again in another tab", "FIRE Toad is
closed" — are not shown there, since there is one window and closing it is quitting. The
server does not quit by itself after five idle minutes while the window is its client
(server.serve idle_exit=None): the window is how the app is closed.

`python3 app.py` (Claude Code's way in), `--no-browser`, the online demo and the website keep
the browser. The rules that need no window — which address goes where, the zoom steps, which
question a running verb asks, the menu — are plain functions here and have their unit tests
(tests/test_appwindow.py); the window itself needs AppKit and WebKit (PyObjC), and is checked
by opening the packaged app.
"""
import threading
import time
import urllib.parse

import strings

ZOOMS = (0.5, 0.67, 0.75, 0.8, 0.9, 1.0, 1.1, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)
MARK = "window.FIRETOAD_WINDOW = true;"   # read by the panel and the dashboard
BACK = "window.dispatchEvent(new Event('focus'));"   # the app come back to (Shell.came_back)
FRAME_NAME = "FIRE Toad"                  # the window's saved frame, in the app's preferences
ZOOM_KEY = "FIRETOADPageZoom"
SIZE, MIN_SIZE = (1280, 880), (820, 560)

# a verb that is running → what the question says it would stop (server.App.busy names the verb)
BUSY = {"import": "quit_busy_import", "account": "quit_busy_import", "setup": "quit_busy_setup"}


def where(url, port):
    """Where an address opens: `here` (this server's own pages, and the page's own data:,
    blob: and about: addresses), `browser` (the web and mail, in the system's default app) or
    `ignore` (anything else — a file:, a javascript:, another local port)."""
    try:
        p = urllib.parse.urlsplit(url or "")
        scheme, host, at = p.scheme.lower(), p.hostname, p.port
    except ValueError:
        return "ignore"
    if scheme in ("about", "data", "blob"):
        return "here"
    if scheme in ("http", "https") and host == "127.0.0.1":
        return "here" if port and at == port else "ignore"
    if scheme in ("http", "https", "mailto"):
        return "browser"
    return "ignore"


def update_url(url):
    """The dashboard's Software Update section, from the address the app opened (…/t/<token>/open)."""
    p = urllib.parse.urlsplit(url)
    path = p.path[:-len("open")] if p.path.endswith("/open") else p.path.rsplit("/", 1)[0] + "/"
    return urllib.parse.urlunsplit((p.scheme, p.netloc, path, "", "p=set&ss=update"))


def zoom_step(z, step):
    """The next zoom level from `z`: step +1 bigger, -1 smaller, 0 back to 100 %."""
    if step == 0:
        return 1.0
    if step > 0:
        return next((x for x in ZOOMS if x > z + 1e-6), ZOOMS[-1])
    return next((x for x in reversed(ZOOMS) if x < z - 1e-6), ZOOMS[0])


def busy_key(verb):
    """The strings.py key of the question asked when the app is closed while `verb` writes."""
    return BUSY.get(verb, "quit_busy_save")


def lang_of(html_lang):
    """The page's <html lang> as one of the app's languages (languages.py), else English."""
    return strings.languages.of_tag(html_lang)


# the menu bar: (title key, [(item key, action, key, modifiers, to the shell?)]); None is a line.
# An action not sent to the shell goes to whatever has focus (the page, a field, the window).
MENU = [
    (None, [("m_about", "orderFrontStandardAboutPanel:", "", "", False),
            ("m_check_updates", "checkForUpdates:", "", "", True), None,
            ("m_hide", "hide:", "h", "cmd", False), ("m_hide_others", "hideOtherApplications:", "h", "cmd+opt", False),
            ("m_show_all", "unhideAllApplications:", "", "", False), None,
            ("m_quit", "terminate:", "q", "cmd", False)]),
    ("m_file", [("m_close", "performClose:", "w", "cmd", False), None,
                ("m_print", "printPage:", "p", "cmd", True)]),
    ("m_edit", [("m_undo", "undo:", "z", "cmd", False), ("m_redo", "redo:", "z", "cmd+shift", False), None,
                ("m_cut", "cut:", "x", "cmd", False), ("m_copy", "copy:", "c", "cmd", False),
                ("m_paste", "paste:", "v", "cmd", False), ("m_select_all", "selectAll:", "a", "cmd", False)]),
    ("m_view", [("m_actual", "actualSize:", "0", "cmd", True), ("m_zoom_in", "zoomIn:", "+", "cmd", True),
                ("m_zoom_out", "zoomOut:", "-", "cmd", True), None,
                ("m_reload", "reload:", "r", "cmd", False)]),
    ("m_history", [("m_back", "goBack:", "[", "cmd", False), ("m_forward", "goForward:", "]", "cmd", False)]),
    ("m_window", [("m_minimize", "performMiniaturize:", "m", "cmd", False), ("m_zoom", "performZoom:", "", "", False), None,
                  ("m_front", "arrangeInFront:", "", "", False)]),
]
# pressed without Shift, ⌘= is Zoom In too, as in every browser: a second item, not shown
HIDDEN_KEYS = [("m_zoom_in", "zoomIn:", "=", "cmd", True)]


def available():
    """True when this Python has AppKit and WebKit (PyObjC): the packaged app has both."""
    try:
        import AppKit  # noqa: F401
        import WebKit  # noqa: F401
        from PyObjCTools import AppHelper  # noqa: F401
        return True
    except Exception:  # noqa: BLE001  any import failure means: no window, the browser instead
        return False


_CLASSES = {}


def _delegate_class():
    """The one Objective-C class the window needs, made once per process (an Objective-C class
    name can be registered only once)."""
    if "D" in _CLASSES:
        return _CLASSES["D"]
    from AppKit import (NSAlert, NSAlertFirstButtonReturn, NSApplication, NSModalResponseOK, NSObject, NSOpenPanel,
                        NSTerminateCancel, NSTerminateNow, NSWorkspace)
    from WebKit import WKNavigationActionPolicyAllow, WKNavigationActionPolicyCancel

    # no `protocols=`: PyObjC takes each method's signature (and its blocks') from the
    # frameworks' own metadata; declaring the protocols made it refuse the Python bools
    class FireToadWindowDelegate(NSObject):
        # -- the app
        def applicationShouldHandleReopen_hasVisibleWindows_(self, app, visible):
            self.shell.front(again=True)
            return False

        def applicationDidBecomeActive_(self, note):
            self.shell.came_back()

        def applicationShouldTerminate_(self, app):
            return NSTerminateNow if self.shell.may_quit() else NSTerminateCancel

        # -- the window: closing it is quitting
        def windowShouldClose_(self, win):
            NSApplication.sharedApplication().terminate_(None)
            return False

        # -- where an address opens
        def webView_decidePolicyForNavigationAction_decisionHandler_(self, wv, action, handler):
            url = action.request().URL()
            to = where(str(url.absoluteString()) if url else "", self.shell.port)
            if to == "here":
                handler(WKNavigationActionPolicyAllow)
                return
            if to == "browser":
                NSWorkspace.sharedWorkspace().openURL_(url)
            handler(WKNavigationActionPolicyCancel)

        def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(self, wv, cfg, action, feats):
            url = action.request().URL()
            to = where(str(url.absoluteString()) if url else "", self.shell.port)
            if to == "browser":
                NSWorkspace.sharedWorkspace().openURL_(url)
            elif to == "here" and url is not None:
                wv.loadRequest_(action.request())     # one window: a local page opens in it
            return None

        def webView_didFinishNavigation_(self, wv, nav):
            self.shell.retitle()

        def webViewWebContentProcessDidTerminate_(self, wv):
            wv.reload()                               # the page's process gone: load it again

        # -- what a browser shows for the page
        def webView_runOpenPanelWithParameters_initiatedByFrame_completionHandler_(self, wv, params, frame, handler):
            p = NSOpenPanel.openPanel()
            p.setCanChooseFiles_(True)
            p.setCanChooseDirectories_(bool(params.allowsDirectories()))
            p.setAllowsMultipleSelection_(bool(params.allowsMultipleSelection()))
            p.beginSheetModalForWindow_completionHandler_(
                self.shell.window, lambda r: handler(p.URLs() if r == NSModalResponseOK else None))

        def webView_runJavaScriptAlertPanelWithMessage_initiatedByFrame_completionHandler_(self, wv, msg, frame, handler):
            a = NSAlert.alloc().init()
            a.setMessageText_(msg or "")
            a.addButtonWithTitle_(strings.t(self.shell.lang, "win_ok"))
            a.beginSheetModalForWindow_completionHandler_(self.shell.window, lambda r: handler())

        def webView_runJavaScriptConfirmPanelWithMessage_initiatedByFrame_completionHandler_(self, wv, msg, frame, handler):
            a = NSAlert.alloc().init()
            a.setMessageText_(msg or "")
            a.addButtonWithTitle_(strings.t(self.shell.lang, "win_ok"))
            a.addButtonWithTitle_(strings.t(self.shell.lang, "win_cancel"))
            a.beginSheetModalForWindow_completionHandler_(self.shell.window,
                                                          lambda r: handler(r == NSAlertFirstButtonReturn))

        # -- the menu's own actions (the rest go to whatever has focus)
        def zoomIn_(self, sender):
            self.shell.zoom(+1)

        def zoomOut_(self, sender):
            self.shell.zoom(-1)

        def actualSize_(self, sender):
            self.shell.zoom(0)

        def printPage_(self, sender):
            self.shell.print_page()

        def checkForUpdates_(self, sender):
            self.shell.check_for_updates()

    _CLASSES["D"] = FireToadWindowDelegate
    return FireToadWindowDelegate


class Shell:
    """The window and its menu. `menu_lang` is the system's language (the menu bar's), `busy()`
    names the verb writing right now or None (server.App.busy), `log` is the app's log. Made on
    the main thread before the event loop; `load` may be called from any thread."""

    def __init__(self, menu_lang, busy, log=None):
        self.menu_lang = self.lang = menu_lang
        self.busy = busy
        self.log = log
        self.port = None
        self.url = None
        self.window = self.view = self.delegate = None
        self.quitting = False

    def say(self, msg, *a):
        if self.log:
            self.log.info(msg, *a)

    # -- made once, on the main thread
    def build(self):
        from AppKit import (NSApplication, NSApplicationActivationPolicyRegular, NSBackingStoreBuffered, NSMakeRect,
                            NSScreen, NSViewHeightSizable, NSViewWidthSizable, NSWindow, NSWindowStyleMaskClosable,
                            NSWindowStyleMaskMiniaturizable, NSWindowStyleMaskResizable, NSWindowStyleMaskTitled)
        from WebKit import (WKUserScript, WKUserScriptInjectionTimeAtDocumentStart, WKWebView,
                            WKWebViewConfiguration)
        app = NSApplication.sharedApplication()
        app.setActivationPolicy_(NSApplicationActivationPolicyRegular)   # a bare python3 too (--window)
        self.delegate = _delegate_class().alloc().init()
        self.delegate.shell = self
        app.setDelegate_(self.delegate)
        self.build_menu(app)
        vis = (NSScreen.mainScreen() or NSScreen.screens()[0]).visibleFrame()
        w, h = min(SIZE[0], vis.size.width - 40), min(SIZE[1], vis.size.height - 40)
        style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable
        win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(NSMakeRect(0, 0, w, h), style,
                                                                            NSBackingStoreBuffered, False)
        win.setReleasedWhenClosed_(False)
        win.setMinSize_(MIN_SIZE)
        try:
            win.setTabbingMode_(2)               # NSWindowTabbingModeDisallowed: no tab bar, one window
        except AttributeError:
            pass
        if not win.setFrameUsingName_(FRAME_NAME):
            win.center()
        win.setFrameAutosaveName_(FRAME_NAME)    # moved or resized: saved, and used next launch
        win.setTitle_(strings.t(self.lang, "win_title"))
        cfg = WKWebViewConfiguration.alloc().init()
        cfg.userContentController().addUserScript_(
            WKUserScript.alloc().initWithSource_injectionTime_forMainFrameOnly_(MARK, WKUserScriptInjectionTimeAtDocumentStart, True))
        wv = WKWebView.alloc().initWithFrame_configuration_(win.contentView().bounds(), cfg)
        wv.setAutoresizingMask_(NSViewWidthSizable | NSViewHeightSizable)
        wv.setAllowsBackForwardNavigationGestures_(True)
        wv.setNavigationDelegate_(self.delegate)
        wv.setUIDelegate_(self.delegate)
        win.setContentView_(wv)
        win.setDelegate_(self.delegate)
        self.window, self.view = win, wv
        self.set_zoom(self.saved_zoom())
        self.front()

    def build_menu(self, app):
        from AppKit import (NSEventModifierFlagCommand, NSEventModifierFlagOption, NSEventModifierFlagShift, NSMenu,
                            NSMenuItem)
        mods = {"cmd": NSEventModifierFlagCommand, "opt": NSEventModifierFlagOption, "shift": NSEventModifierFlagShift}
        bar = NSMenu.alloc().init()

        def item(spec, hidden=False):
            key, action, ch, mod, mine = spec
            mi = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(strings.t(self.menu_lang, key), action, ch)
            mask = 0
            for m in filter(None, mod.split("+")):
                mask |= mods[m]
            if ch:
                mi.setKeyEquivalentModifierMask_(mask)
            if mine:
                mi.setTarget_(self.delegate)
            if hidden:
                mi.setHidden_(True)
                mi.setAllowsKeyEquivalentWhenHidden_(True)
            return mi

        for title, items in MENU:
            top = NSMenuItem.alloc().init()
            sub = NSMenu.alloc().initWithTitle_(strings.t(self.menu_lang, title) if title else strings.t(self.menu_lang, "brand"))
            for spec in items:
                sub.addItem_(NSMenuItem.separatorItem() if spec is None else item(spec))
            if title == "m_view":
                for spec in HIDDEN_KEYS:
                    try:
                        sub.addItem_(item(spec, hidden=True))
                    except AttributeError:       # allowsKeyEquivalentWhenHidden: macOS 13 and later
                        pass
            if title == "m_window":
                app.setWindowsMenu_(sub)
            top.setSubmenu_(sub)
            bar.addItem_(top)
        app.setMainMenu_(bar)

    # -- what the app and the menu do
    def load(self, url):
        """The server's address, once it listens; from the server's thread."""
        from PyObjCTools import AppHelper
        self.port = urllib.parse.urlsplit(url).port
        self.url = url
        AppHelper.callAfter(self._load, url)

    def check_for_updates(self):
        """FIRE Toad › Check for Updates…: Settings › Software Update on the dashboard, as an
        iPhone has Settings › General › Software Update (2026-12-06). Nothing is checked until the
        user presses Check for Updates there."""
        if self.url:
            self._load(update_url(self.url))
            self.front()

    def _load(self, url):
        from Foundation import NSURL, NSURLRequest
        self.view.loadRequest_(NSURLRequest.requestWithURL_(NSURL.URLWithString_(url)))
        self.say("window: opened")

    def front(self, again=False):
        from AppKit import NSApplication
        if again:
            self.say("opened again; the window brought forward")
        if self.window.isMiniaturized():
            self.window.deminiaturize_(None)
        self.window.makeKeyAndOrderFront_(None)
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)

    def came_back(self):
        """The app come back to: the page is told as a browser tells it, by a focus event, on which
        it looks for a newer version and for a new day (panel.update_watch, the dashboard's
        dayBehind). WebKit's own depends on where the keyboard focus is; twice is the same as once."""
        if self.view:
            self.view.evaluateJavaScript_completionHandler_(BACK, None)

    def retitle(self):
        def got(value, error):
            self.lang = lang_of(value)
            self.window.setTitle_(strings.t(self.lang, "win_title"))
        self.view.evaluateJavaScript_completionHandler_("document.documentElement.lang", got)

    def may_quit(self):
        """True when nothing is being written, or the user already chose to quit when it ends.
        Otherwise the question; "quit when it finishes" waits on a thread and quits then."""
        verb = None if self.quitting else self.busy()
        if not verb:
            return True
        from AppKit import NSAlert, NSAlertFirstButtonReturn
        self.say("quit asked while %s runs", verb)
        a = NSAlert.alloc().init()
        a.setMessageText_(strings.t(self.lang, busy_key(verb)))
        a.addButtonWithTitle_(strings.t(self.lang, "quit_when_done"))
        a.addButtonWithTitle_(strings.t(self.lang, "quit_keep"))
        if a.runModal() == NSAlertFirstButtonReturn:
            self.quit_when_idle()
        return False

    def quit_when_idle(self):
        from AppKit import NSApplication
        from PyObjCTools import AppHelper

        def wait():
            while self.busy():
                time.sleep(0.5)
            self.quitting = True
            self.say("the running verb ended; quitting as asked")
            AppHelper.callAfter(NSApplication.sharedApplication().terminate_, None)
        threading.Thread(target=wait, name="firetoad-quit-after", daemon=True).start()

    def saved_zoom(self):
        from Foundation import NSUserDefaults
        z = NSUserDefaults.standardUserDefaults().doubleForKey_(ZOOM_KEY)
        return z if ZOOMS[0] <= z <= ZOOMS[-1] else 1.0

    def set_zoom(self, z):
        if self.view.respondsToSelector_("setPageZoom:"):      # macOS 11 and later
            self.view.setPageZoom_(z)
        else:
            self.view.setMagnification_(z)

    def zoom(self, step):
        from Foundation import NSUserDefaults
        now = self.view.pageZoom() if self.view.respondsToSelector_("pageZoom") else self.view.magnification()
        z = zoom_step(now, step)
        self.set_zoom(z)
        NSUserDefaults.standardUserDefaults().setDouble_forKey_(z, ZOOM_KEY)

    def print_page(self):
        from AppKit import NSPrintInfo
        if not self.view.respondsToSelector_("printOperationWithPrintInfo:"):
            return
        op = self.view.printOperationWithPrintInfo_(NSPrintInfo.sharedPrintInfo())
        op.setShowsPrintPanel_(True)
        op.setShowsProgressPanel_(True)
        op.view().setFrame_(self.view.bounds())   # without a frame WebKit prints blank pages
        op.runOperationModalForWindow_delegate_didRunSelector_contextInfo_(self.window, None, None, None)

    # -- the whole run
    def run(self, serve):
        """The window on the main thread, the server on another; the app quits when the window
        is closed, and when the server stops. Returns the server's exit code."""
        from AppKit import NSApplication
        from PyObjCTools import AppHelper
        rc = {}
        self.build()

        def work():
            try:
                rc["rc"] = serve()
            except BaseException as e:           # the app must not outlive its server
                rc["rc"] = 1
                print(f"  ✗ {type(e).__name__}: {e}", flush=True)
            self.quitting = True
            AppHelper.callAfter(NSApplication.sharedApplication().terminate_, None)

        threading.Thread(target=work, name="firetoad-serve", daemon=True).start()
        AppHelper.runEventLoop()
        return rc.get("rc", 0)
