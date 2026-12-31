#!/usr/bin/env python3
r"""build.py — the double-clickable app: this tool, its Python and the demo, in one folder.

    python3 build/build.py                      # dist/FIRE Toad.app (macOS) or dist/FIRE Toad/ (Windows, Linux)
    python build/build.py                       # on Windows: dist/FIRE-Toad-<ver>-Setup.exe too (Inno Setup)
    python3 build/build.py --sign "Developer ID Application: …" --notarize <keychain profile>
    python3 build/build.py --no-dmg             # skip the .dmg / .zip
    python3 build/build.py --arch x86_64        # macOS: the app for Intel Macs (FIRE-Toad-<ver>-Intel.dmg)

What goes in: app.py as the entry, the tool's copy exactly as tools/sync.py copies it into a
workspace (SYNCED — the skills, templates, tools, tests, the governing documents), and
nothing else: *Create my folder* starts a folder holding only the tool and a profile.json that says
it is not set up yet, and the setup writes the user's own data. The interpreter is PyInstaller's
(one folder, not one file). The app runs its own copy of the tool, in this process, and never a
second Python: not the core's scripts (afterwrite.py), not a conversion (convert.py), and never
the copy in the user's folder, which is the chat's (layout.tool_dir, 2026-12-12). pypdf and, on macOS, the
PyObjC bindings for the app's own window (appwindow.py, WebKit) come along. No text recognition or
Pillow: nothing reads a screenshot (2026-12-18), and the disk image's picture brings its own
Pillow (draw_background).

What never goes in: a workspace. The build refuses to run from a checkout whose findata/ is not
the demo (profile.json `demo: true`), a sign it is someone's folder, and it adds no inbox/,
archive/, .private/, product/ or feedback/: the same lines the privacy guard draws for a commit.

Signing: a release is built with --sign and --notarize, so any Mac opens it with a double-click.
Without --sign the app is ad-hoc signed: a local build that runs on this Mac only. With --sign (a Developer ID Application identity) every library is signed inside out with
the hardened runtime, then the app with build/entitlements.plist; --sign - does the same ad hoc,
a local test that the app still runs hardened. With --notarize (a notarytool keychain profile)
the app is sent to Apple and stapled, then the disk image: what a public download needs.

Signing for real, once per Mac:
  1. An Apple Developer Program membership (developer.apple.com/programs, as an individual).
  2. Xcode → Settings → Accounts → the Apple ID → Manage Certificates → + → Developer ID
     Application. `security find-identity -v -p codesigning` then lists it.
  3. An app-specific password (account.apple.com → Sign-In and Security), then
     xcrun notarytool store-credentials firetoad --apple-id <the Apple ID> --team-id <team>
     which asks for that password and keeps it in the Keychain under the profile "firetoad".
  4. python3 build/build.py --sign "Developer ID Application: <name> (<team>)" --notarize firetoad

Python: with uv installed, PyInstaller runs on uv's own CPython (PYTHON, for the --arch chip),
never whatever python3 the Mac has: the interpreter goes into the app, and the oldest macOS the
app opens on is the oldest that interpreter supports. Xcode's Python 3.9 once went in and made
macOS 14 the minimum (2026-11-17). Without uv, this interpreter's.

Windows (2026-12-12): the same folder of PyInstaller's, with pywebview for the app's own window
(winwindow.py), then an installer made by Inno Setup (ISCC.exe, jrsoftware.org): installed for
the user who runs it, in their own AppData\Local\Programs — no administrator's password —
with a Start-menu entry and an entry in Settings › Apps to uninstall it; uninstalling never
touches the FIRE Toad folder. x64 only: a Windows on ARM runs it translated. Not signed yet:
Windows shows "Windows protected your PC" once, and More info › Run anyway opens it. Without
Inno Setup the folder is zipped instead, as before.

Two Macs, two apps (2026-11-17): uv's Pythons are built for one chip each, so a single app for
both is not possible from them. --arch arm64 (the default) is the app for Apple silicon,
FIRE-Toad-<ver>.dmg; --arch x86_64 is the app for Intel Macs, FIRE-Toad-<ver>-Intel.dmg, built
in dist/intel/ so the two never overwrite each other. An Apple-silicon Mac with Rosetta builds
and runs both.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(TOOL, "tools"))
sys.path.insert(0, HERE)   # dmg_art.py, the disk image window
import sync  # noqa: E402  SYNCED: the one list of what the tool is

NAME = "FIRE Toad"
PYTHON = "3.12"     # uv's CPython for the app: one version, for both chips
ARCH_UV = {"arm64": "aarch64", "x86_64": "x86_64"}
APP_ID = "{{6C1E2F0B-8E7A-4C33-9B57-2F0D7A1C5E44}"   # the installer's id for this app: never changed
DATA_EXTRA = ("LICENSE", "README.md",   # beside SYNCED: what a reader expects, and
              "docs/how-it-works.md")   # what sync.py markers() reads. No findata/: Create my folder
# starts a folder with no one's data in it (2026-11-08), so the demo user has no reason to ship
EXCLUDE_DIRS = {"__pycache__", ".DS_Store"}


def die(msg):
    print("  ✗ " + msg); sys.exit(1)


def guard():
    """Never built from a user's folder: the checkout's findata/ has to be the demo's."""
    for p in ("findata/register/profile.json", "findata/profile.json"):
        fp = os.path.join(TOOL, p)
        if os.path.exists(fp):
            if not json.load(open(fp, encoding="utf-8")).get("demo"):
                die(f"{p} is not the demo's (no `demo: true`): this checkout holds someone's data and is not built")
            return
    die("no findata/ profile.json: build from the tool's own checkout")


def run(cmd, **kw):
    print("  $ " + " ".join(cmd if isinstance(cmd, list) else [cmd]))
    return subprocess.run(cmd, check=True, **kw)


def version():
    import re
    t = open(os.path.join(TOOL, "templates", "dashboards", "finance_dashboard.html"), encoding="utf-8").read()
    m = re.search(r'const VERSION = "([^"]+)"', t)
    return m.group(1) if m else "0"


def set_bundle_version(app, ver):
    """PyInstaller writes 0.0.0 into Info.plist, which is what Finder's Get Info showed; the
    app's version is the page's `const VERSION`, the same one the dmg is named after. And the
    app's own window (appwindow.py) loads the local server's pages over plain http on
    127.0.0.1: App Transport Security is told that local addresses are allowed, and nothing
    else — the web still needs https, and every other address opens in the browser anyway.
    CFBundleLocalizations lists the languages the app speaks in full (languages.py), so macOS
    names the app's menus and dialogs in the user's language when it is one of them."""
    import plistlib
    sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
    import languages
    p = os.path.join(app, "Contents", "Info.plist")
    with open(p, "rb") as fh:
        info = plistlib.load(fh)
    info["CFBundleShortVersionString"] = ver
    info["CFBundleVersion"] = ver
    info["NSAppTransportSecurity"] = {"NSAllowsLocalNetworking": True}
    info["CFBundleDevelopmentRegion"] = languages.LANGS[languages.BASE]["mac"]
    info["CFBundleLocalizations"] = [languages.LANGS[c]["mac"] for c in languages.full()]
    with open(p, "wb") as fh:
        plistlib.dump(info, fh)
    print(f"  Info.plist: version {ver}, local addresses allowed, languages {', '.join(info['CFBundleLocalizations'])}")


def has_webkit(app):
    """True when PyObjC's WebKit bindings are inside the app: without them the app opens the
    browser, as before 2026-12-06 (app.py own_window), so a release without them is refused."""
    for _, _, fs in os.walk(os.path.join(app, "Contents")):
        if any(f.startswith("_WebKit.") and f.endswith(".so") for f in fs):
            return True
    return False


def stage(work):
    """A clean copy of what goes in, so PyInstaller never sees the checkout's clutter."""
    src_root = os.path.join(work, "src")
    if os.path.isdir(src_root):
        shutil.rmtree(src_root)
    os.makedirs(src_root)
    for rel in list(sync.SYNCED) + list(DATA_EXTRA):
        s, d = os.path.join(TOOL, rel), os.path.join(src_root, rel)
        if not os.path.exists(s):
            print(f"  ⚠ no {rel} in the tool; skipped"); continue
        if os.path.isdir(s):
            shutil.copytree(s, d, ignore=shutil.ignore_patterns(*EXCLUDE_DIRS, "*.pyc"))
        else:
            os.makedirs(os.path.dirname(d), exist_ok=True)
            shutil.copy2(s, d)
    return src_root


def imports_of(src_root):
    """Every module the tool's own scripts import, so PyInstaller bundles them: it analyses the
    entry script only, and the core is data to it (its .py files run from the folder). The first
    build shipped without `html` and the server could not start. Names the staged tree itself
    provides (layout, verbs, a parser) are not importable from here and fall out by themselves."""
    import importlib.util
    import re
    names = set()
    for dp, _, fs in os.walk(src_root):
        for f in fs:
            if not f.endswith(".py"):
                continue
            for line in open(os.path.join(dp, f), encoding="utf-8", errors="ignore"):
                m = re.match(r"\s*(?:import|from)\s+([A-Za-z_][\w.]*)", line)
                if m:
                    names.add(m.group(1))
    # the tree's own modules (run from the folder, never bundled as code) and the page checker's
    # browser driver (check_render, a developer's check, not the app's)
    own = {os.path.splitext(f)[0] for dp, _, fs in os.walk(src_root) for f in fs if f.endswith(".py")}
    skip = own | {"playwright"}
    out = []
    for n in sorted(names):
        parts = n.split(".")
        if parts[0] in skip:
            continue
        for i in range(1, len(parts) + 1):
            dotted = ".".join(parts[:i])
            try:
                ok = importlib.util.find_spec(dotted) is not None
            except (ImportError, ValueError, AttributeError):
                ok = False
            if ok and dotted not in out:
                out.append(dotted)
    return out


def pyinstaller_cmd(arch="arm64"):
    if shutil.which("uv"):
        py = (f"cpython-{PYTHON}-macos-{ARCH_UV[arch]}-none" if sys.platform == "darwin" else PYTHON)
        return ["uv", "run", "--no-project", "--managed-python", "--python", py,
                "--with", "pyinstaller", "--with", "pypdf", "--with", "cryptography"] \
            + (["--with", "pyobjc-framework-WebKit"] if sys.platform == "darwin" else []) \
            + (["--with", "pywebview"] if sys.platform.startswith("win") else []) \
            + ["pyinstaller"]
    if sys.platform == "darwin" and arch != platform.machine():
        die(f"--arch {arch} needs uv: this Python is {platform.machine()}")
    return [sys.executable, "-m", "PyInstaller"]


def build(args):
    guard()
    intel = sys.platform == "darwin" and args.arch == "x86_64"
    work = os.path.join(TOOL, "build", "work-intel" if intel else "work")
    dist = os.path.join(TOOL, "dist", "intel") if intel else os.path.join(TOOL, "dist")
    src_root = stage(work)
    sep = ";" if sys.platform.startswith("win") else ":"
    cmd = pyinstaller_cmd(args.arch) + [
        "--noconfirm", "--clean", "--onedir", "--windowed", "--name", NAME,
        "--distpath", dist, "--workpath", os.path.join(work, "pyi"), "--specpath", work,
        "--collect-all", "pypdf", "--hidden-import", "cryptography",
    ]
    if sys.platform == "darwin":
        cmd += ["--hidden-import", "objc",
                "--hidden-import", "AppKit", "--hidden-import", "PyObjCTools.AppHelper",   # app.py run_as_mac_app
                "--hidden-import", "Foundation", "--collect-all", "WebKit",   # appwindow.py, the app's own window
                "--osx-bundle-identifier", "app.firetoad.local"]
    if sys.platform.startswith("win"):
        # winwindow.py, the app's own window: pywebview, its WebView2 loader and .NET bridge
        cmd += ["--collect-all", "webview", "--hidden-import", "clr",
                "--hidden-import", "webview.platforms.winforms", "--hidden-import", "webview.platforms.edgechromium"]
    icon = os.path.join(HERE, "icon.icns" if sys.platform == "darwin" else "icon.ico")
    if os.path.exists(icon):
        cmd += ["--icon", icon]
    # --add-data's destination is a folder: a directory keeps its name, a file goes to "." (the
    # first build put CLAUDE.md at CLAUDE.md/CLAUDE.md). app.py comes along too, as data, so the
    # bundled tool copy has everything sync.py copies into a workspace.
    for rel in sorted(os.listdir(src_root)):
        full = os.path.join(src_root, rel)
        cmd += ["--add-data", f"{full}{sep}{rel if os.path.isdir(full) else '.'}"]
    mods = imports_of(src_root)
    print(f"  {len(mods)} modules the scripts import, bundled as hidden imports")
    for n in mods:
        cmd += ["--hidden-import", n]
    cmd += [os.path.join(src_root, "app.py")]
    run(cmd)

    out = os.path.join(dist, NAME + ".app") if sys.platform == "darwin" else os.path.join(dist, NAME)
    if sys.platform == "darwin":
        set_bundle_version(out, version())   # before signing: the signature seals Info.plist
        if not has_webkit(out):
            msg = "no WebKit bindings in the app (pip install pyobjc-framework-WebKit): it would open the browser, not its window"
            if args.notarize:
                die(msg)
            print("  ⚠ " + msg)
        if args.sign:
            sign_app(out, args.sign)
        else:
            run(["codesign", "--force", "--deep", "--sign", "-", out])
        run(["codesign", "--verify", "--deep", "--strict", out])
        if args.notarize:
            # the app first, its ticket stapled to it: once copied out of the disk image it
            # carries its own proof and opens with no network (the dmg's ticket stays on the dmg)
            z = os.path.join(dist, NAME + ".zip")
            run(["ditto", "-c", "-k", "--keepParent", out, z])
            notarize(z, args.notarize)
            os.remove(z)
            run(["xcrun", "stapler", "staple", out])
    ver = version()
    if not args.no_dmg:
        if sys.platform == "darwin":
            dmg = os.path.join(TOOL, "dist", f"FIRE-Toad-{ver}{'-Intel' if intel else ''}.dmg")
            if os.path.exists(dmg):
                os.remove(dmg)
            make_dmg(out, dmg, strict=bool(args.notarize))
            if args.sign:
                run(["codesign", "--force", "--timestamp=none" if args.sign == "-" else "--timestamp", "--sign", args.sign, dmg])
            if args.notarize:
                notarize(dmg, args.notarize)
                run(["xcrun", "stapler", "staple", dmg])
                run(["spctl", "--assess", "--type", "open", "--context", "context:primary-signature", "-v", dmg])
            print(f"\n  ✓ {dmg}")
        elif sys.platform.startswith("win"):
            if not has_webview(out):
                print("  ⚠ no pywebview in the app (pip install pywebview): it would open the browser, not its window")
            iscc = find_iscc()
            if iscc:
                iss = os.path.join(work, "setup.iss")
                with open(iss, "w", encoding="utf-8-sig") as fh:     # Inno Setup reads UTF-8 by its mark
                    fh.write(inno_script(ver, out, dist, os.path.join(HERE, "icon.ico")))
                run([iscc, "/Q", iss])
                print(f"\n  ✓ {os.path.join(dist, installer_name(ver))}")
            else:
                print("  ⚠ no Inno Setup (ISCC.exe): the folder is zipped instead of an installer")
                z = shutil.make_archive(os.path.join(dist, f"FIRE-Toad-{ver}-windows"), "zip", dist, NAME)
                print(f"\n  ✓ {z}")
        else:
            z = shutil.make_archive(os.path.join(dist, f"FIRE-Toad-{ver}-{platform.system().lower()}"), "zip", dist, NAME)
            print(f"\n  ✓ {z}")
    how = ("  (notarised: any Mac opens it with a double-click)" if args.notarize else
           "  (hardened, ad-hoc: a local test of the signed build)" if args.sign == "-" else
           "  (signed, not notarised: another Mac still asks once)" if args.sign else
           "  (ad-hoc signed: this Mac runs it; another asks for System Settings → Privacy & Security → Open Anyway once)")
    print(f"  ✓ {out}" + (how if sys.platform == "darwin" else ""))   # the signing words are a Mac's
    return 0



def has_webview(out):
    """True when the Windows app carries pywebview (its own window, winwindow.py)."""
    return any(os.path.isdir(os.path.join(out, d, "webview")) for d in ("_internal", "."))


def find_iscc():
    """Inno Setup's compiler: on PATH, or where its installer puts it."""
    found = shutil.which("iscc") or shutil.which("ISCC")
    if found:
        return found
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        for sub_ in ("Inno Setup 6", os.path.join("Programs", "Inno Setup 6")):
            p = os.path.join(base or "", sub_, "ISCC.exe")
            if base and os.path.exists(p):
                return p
    return None


def installer_name(ver):
    return f"FIRE-Toad-{ver}-Setup.exe"


def inno_script(ver, app_dir, out_dir, icon):
    """The installer's script: per user (no administrator), x64, a Start-menu entry, an optional
    desktop one, uninstalled from Settings › Apps. The FIRE Toad folder is the user's, in their
    Documents: nothing here installs or removes it."""
    exe = NAME + ".exe"
    return rf"""; made by build/build.py — FIRE Toad {ver}
[Setup]
AppId={APP_ID}
AppName={NAME}
AppVersion={ver}
AppVerName={NAME} {ver}
AppPublisher={NAME}
DefaultDirName={{localappdata}}\Programs\{NAME}
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={out_dir}
OutputBaseFilename={installer_name(ver)[:-4]}
SetupIconFile={icon}
UninstallDisplayIcon={{app}}\{exe}
UninstallDisplayName={NAME}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"

[Tasks]
Name: "desktopicon"; Description: "{{cm:CreateDesktopIcon}}"; GroupDescription: "{{cm:AdditionalIcons}}"; Flags: unchecked

[Files]
Source: "{app_dir}\*"; DestDir: "{{app}}"; Flags: recursesubdirs createallsubdirs ignoreversion

[InstallDelete]
; the previous version's files, so nothing it had and this one dropped stays behind
Type: filesandordirs; Name: "{{app}}\_internal"

[Icons]
Name: "{{userprograms}}\{NAME}"; Filename: "{{app}}\{exe}"
Name: "{{userdesktop}}\{NAME}"; Filename: "{{app}}\{exe}"; Tasks: desktopicon

[Run]
Filename: "{{app}}\{exe}"; Description: "{{cm:LaunchProgram,{NAME}}}"; Flags: nowait postinstall skipifsilent
"""


MACHO = (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce")


def sign_app(app, identity):
    """Sign for notarisation, inside out. `codesign --deep` only reaches code in the places a
    bundle is supposed to keep it, and PyInstaller puts a few hundred Python extensions
    (.so, .dylib) under Frameworks/ and Resources/; notarisation refuses the app if any one of
    them lacks a signature, the hardened runtime or a secure timestamp. So every Mach-O file is
    signed on its own, deepest first, then each nested bundle (Python3.framework) as a whole, then
    the app with build/entitlements.plist, which is what
    Python needs under the hardened runtime. `--sign -` runs the same path ad hoc (no timestamp
    is possible): a local test that the app still starts with the hardened runtime on."""
    ent = os.path.join(HERE, "entitlements.plist")
    ts = ["--timestamp=none"] if identity == "-" else ["--timestamp"]
    main_exe = os.path.join(app, "Contents", "MacOS", NAME)
    found = []
    for d, _, fs in os.walk(app):
        for f in fs:
            p = os.path.join(d, f)
            if os.path.islink(p) or p == main_exe:
                continue
            try:
                with open(p, "rb") as fh:
                    if fh.read(4) in MACHO:
                        found.append(p)
            except OSError:
                pass
    found.sort(key=lambda p: -p.count(os.sep))
    print(f"  $ codesign {len(found)} libraries and extensions, then the app (hardened runtime)")
    for i in range(0, len(found), 50):     # in batches: one codesign call per file is minutes
        subprocess.run(["codesign", "--force", "--options", "runtime", *ts, "--sign", identity, *found[i:i + 50]],
                       check=True, stdout=subprocess.DEVNULL)
    # a nested bundle (PyInstaller ships Python3.framework) has its own seal over what is inside
    # it: signed after its contents, as a bundle, or the app's signature calls it "modified"
    nested = []
    for d, dirs, _ in os.walk(app):
        for x in dirs:
            p = os.path.join(d, x)
            if x.endswith((".framework", ".bundle", ".app", ".xpc")) and not os.path.islink(p):
                nested.append(p)
    for p in sorted(nested, key=lambda p: -p.count(os.sep)):
        run(["codesign", "--force", "--options", "runtime", *ts, "--sign", identity, p])
    run(["codesign", "--force", "--options", "runtime", *ts, "--entitlements", ent, "--sign", identity, app])


def notarize(path, profile):
    """Send to Apple and wait; stop with Apple's own log when it is not Accepted. notarytool
    exits 0 even for an Invalid submission, so its answer is read, not its exit code."""
    print(f"  $ xcrun notarytool submit {os.path.basename(path)} --keychain-profile {profile} --wait")
    r = subprocess.run(["xcrun", "notarytool", "submit", path, "--keychain-profile", profile, "--wait",
                        "--output-format", "json"], capture_output=True, encoding="utf-8", errors="replace")
    try:
        res = json.loads(r.stdout)
    except ValueError:
        die("notarytool: " + (r.stderr or r.stdout).strip()[:400])
    if res.get("status") != "Accepted":
        log = subprocess.run(["xcrun", "notarytool", "log", res.get("id", ""), "--keychain-profile", profile],
                             capture_output=True, encoding="utf-8", errors="replace").stdout
        die(f"Apple did not accept {os.path.basename(path)} ({res.get('status')}):\n{log[:3000]}")
    print(f"  ✓ notarised: {os.path.basename(path)}")


def draw_background(out):
    """The disk image's picture (dmg_art.py) at `out`. With this Python's Pillow, else with uv's
    (the build itself may run under `uv run python`, which has none). None when drawn, else why not."""
    try:
        import dmg_art
        dmg_art.write(out)
        return None
    except Exception as e:  # noqa: BLE001
        why = str(e) or type(e).__name__
    if shutil.which("uv"):
        r = subprocess.run(["uv", "run", "--no-project", "--with", "Pillow", "python",
                            os.path.join(HERE, "dmg_art.py"), out], capture_output=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 and os.path.exists(out):
            return None
        why += f"; with uv's Pillow: {(r.stderr.strip().splitlines() or ['exit %d' % r.returncode])[-1]}"
    return why


def make_dmg(app, dmg, strict=False):
    """The disk image a person opens: the app in the middle and the instruction in both
    languages under it — double-click, and the app installs itself (app.py
    install_from_disk_image) — with the note at the foot (build/dmg_art.py, build/dmg/). No
    Applications folder to drag onto: a drag runs nothing and left a second double-click.

    Finder lays the window out itself: a writable image is mounted, AppleScript tells Finder the
    background, the icon size and where each icon sits, and the image is then compressed. A
    .DS_Store written without Finder (dmgbuild) is ignored by Finder on macOS 26: the window came
    out blank. The first build asks once for permission to control Finder. Without Finder (or
    without Pillow) the image still has all three things, in Finder's plain window — but not a
    release: `strict` (a notarised build) stops instead. 1.2.2 shipped the plain window unnoticed,
    built with `uv run python`, which has no Pillow (2026-12-02); the picture is now drawn with
    uv's Pillow when this Python has none (draw_background)."""
    import tempfile
    notes = [os.path.join(HERE, "dmg", f) for f in sorted(os.listdir(os.path.join(HERE, "dmg"))) if not f.startswith(".")]
    vol = os.path.join("/Volumes", NAME)
    if os.path.exists(vol):
        # Finder is told the disk by name; a second one would be "FIRE Toad 1" and the layout
        # would land on whichever Finder found first
        sys.exit(f'  ✗ a disk named {NAME} is mounted: eject it first (Finder, or hdiutil detach "{vol}")')
    work = tempfile.mkdtemp(prefix="firetoad-dmg-")
    stage_dir = os.path.join(work, "stage")
    os.makedirs(stage_dir)
    shutil.copytree(app, os.path.join(stage_dir, os.path.basename(app)), symlinks=True)
    for f in notes:
        shutil.copy(f, stage_dir)
    laid_out = False
    os.makedirs(os.path.join(stage_dir, ".background"))
    why = draw_background(os.path.join(stage_dir, ".background", "bg.tiff"))
    if why:                                      # no Pillow, no tiffutil: the plain window
        if strict:
            shutil.rmtree(work, ignore_errors=True)
            sys.exit(f"  ✗ the disk image's background could not be drawn ({why}): a release is not shipped without it")
        print(f"  · plain disk image (the background could not be drawn: {why})")
        dmg_art = None
    else:
        import dmg_art
    if dmg_art:
        rw = os.path.join(work, "rw.dmg")
        run(["hdiutil", "create", "-quiet", "-volname", NAME, "-srcfolder", stage_dir, "-fs", "HFS+",
             "-format", "UDRW", "-ov", rw])
        run(["hdiutil", "attach", "-quiet", "-nobrowse", "-noautoopen", rw])
        w, h = dmg_art.WINDOW["size"]
        place = [(os.path.basename(app), dmg_art.ICONS["app"])]
        place += [(os.path.basename(f), dmg_art.ICONS["note"]) for f in notes]
        where = "\n".join(f'    set position of item "{n}" of container window to {{{x}, {y}}}' for n, (x, y) in place)
        script = f"""tell application "Finder"
  tell disk "{NAME}"
    open
    set current view of container window to icon view
    set toolbar visible of container window to false
    set statusbar visible of container window to false
    set the bounds of container window to {{200, 120, {200 + w}, {120 + h + dmg_art.TITLE_BAR}}}
    set opts to the icon view options of container window
    set arrangement of opts to not arranged
    set icon size of opts to {dmg_art.WINDOW["icon_size"]}
    set text size of opts to 13
    set background picture of opts to file ".background:bg.tiff"
{where}
    update without registering applications
    delay 1
    close
  end tell
end tell"""
        r = subprocess.run(["osascript", "-"], input=script, encoding="utf-8", errors="replace", capture_output=True)
        laid_out = r.returncode == 0
        if not laid_out:
            print(f"  · plain disk image (Finder did not lay it out: {r.stderr.strip()[:160]})")
        subprocess.run(["sync"])
        run(["hdiutil", "detach", "-quiet", vol])
        if laid_out:
            run(["hdiutil", "convert", "-quiet", rw, "-format", "UDZO", "-ov", "-o", dmg])
    if not laid_out:
        if strict:
            shutil.rmtree(work, ignore_errors=True)
            sys.exit("  ✗ Finder did not lay out the disk image: a release is not shipped in the plain window")
        shutil.rmtree(os.path.join(stage_dir, ".background"), ignore_errors=True)
        run(["hdiutil", "create", "-volname", NAME, "-srcfolder", stage_dir, "-ov", "-format", "UDZO", dmg])
    shutil.rmtree(work, ignore_errors=True)

def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sign", help='a Developer ID Application identity (macOS); "-" is the same signing ad hoc, a local test')
    ap.add_argument("--notarize", help="a notarytool keychain profile; implies --sign")
    ap.add_argument("--no-dmg", action="store_true")
    ap.add_argument("--arch", choices=("arm64", "x86_64"), default="arm64",
                    help="macOS: the chip the app is for — arm64 (Apple silicon, the default) or x86_64 (Intel)")
    a = ap.parse_args(argv)
    if a.notarize and not a.sign:
        die("--notarize needs --sign")
    return build(a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
