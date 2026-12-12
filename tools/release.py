#!/usr/bin/env python3
"""release.py — a release's machine steps, in order, stopping where the maintainer has to say yes.

    python3 tools/release.py prepare 1.7.0 [--dry-run]   # on the Release PR's branch
    python3 tools/release.py build [--identity TEXT] [--profile Firetoad] [--dry-run]
    python3 tools/release.py publish [--notes FILE]       # prints the command; never runs it

prepare: with the CHANGELOG entry for the version already written (by hand: the script never
writes it), sets `const VERSION` in templates/dashboards/finance_dashboard.html, rebuilds both
dashboards, retakes the website's pictures when tools/demo.py has --shots-only, and runs
`checks.py . --level release`. Then it lists what to commit for the Release PR.

build: after the Release PR is squash-merged, from a clean checkout of that commit. Fetches
(prune, force, tags), refuses unless HEAD is the "Release <version>" commit on origin/main,
then builds, signs and notarises the app twice — Apple silicon, then Intel — checks each app
and log, copies the two dmgs to the fixed names the website links to, prints their SHA-256 and
writes dist/release.json (version, the commit's full SHA, the four files and their hashes).

publish: checks dist/release.json against the files, then prints the exact `gh release create`
command with the full 40-character SHA. Publishing stays a step the maintainer confirms.

The two builds run one after the other, not at once: both run PyInstaller with --clean, which
empties PyInstaller's one shared cache (~/Library/Application Support/pyinstaller) under the
other build, and both lay out their disk image as the mounted volume "FIRE Toad", which Finder
finds by name — build.py refuses to start one while the other is mounted.

Each step prints one line; a step's full output goes to dist/release-logs/<step>.log, and the
first failure stops the run with the end of that log. Nothing here downloads a published dmg:
a download is counted, so a published file is compared by the size and digest GitHub reports.
"""
import argparse
import datetime
import glob
import hashlib
import json
import os
import plistlib
import re
import shlex
import shutil
import subprocess
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join("templates", "dashboards", "finance_dashboard.html")
REBUILD = os.path.join(".claude", "skills", "update-dashboard", "scripts", "rebuild.py")
CHECKS = os.path.join(".claude", "skills", "workspace-checks", "scripts", "checks.py")
DEMO = os.path.join("tools", "demo.py")
DIST = os.path.join(TOOL, "dist")
LOGS = os.path.join(DIST, "release-logs")
STAMP = os.path.join(DIST, "release.json")
NAME = "FIRE Toad"
PROFILE = "Firetoad"            # the notarytool keychain profile on the maintainer's Mac
VERSION_RE = re.compile(r'const VERSION = "([^"]+)"')
SEMVER = re.compile(r"^\d+\.\d+\.\d+(-beta\.\d+)?$")
# what prepare writes or a release commit carries: anything else uncommitted stops prepare
PREPARE_FILES = ("CHANGELOG.md", TEMPLATE, os.path.join("dashboards", "finance_dashboard.html"),
                 "docs/screens/", "docs/screens-made-from.json")
# a personal address only: the global git default on the maintainer's Mac is a work address that
# must never appear in this repository's history
EMAIL_OK = ("@gmail.com", "@users.noreply.github.com")
ARCHES = (("arm64", "", []), ("x86_64", "-Intel", ["--arch", "x86_64"]))   # chip, dmg suffix, build.py flag


# ── output ────────────────────────────────────────────────────────────────────────────────────

def ok(msg):
    print("  ✓ " + msg, flush=True)


def note(msg):
    print("  · " + msg, flush=True)


def die(msg, log=None):
    print("  ✗ " + msg, flush=True)
    if log and os.path.exists(log):
        tail = open(log, encoding="utf-8", errors="replace").read().splitlines()[-25:]
        print("\n".join("      " + t for t in tail))
        print(f"    full log: {log}")
    sys.exit(1)


def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=TOOL, capture_output=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        die(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()[:300]}")
    return r.stdout.strip()


def step(name, cmd, env=None):
    """Run one step with its output in dist/release-logs/<name>.log; stop on a non-zero exit."""
    os.makedirs(LOGS, exist_ok=True)
    log = os.path.join(LOGS, name + ".log")
    started = datetime.datetime.now()
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("$ " + " ".join(shlex.quote(c) for c in cmd) + "\n")
        fh.flush()
        r = subprocess.run(cmd, cwd=TOOL, stdout=fh, stderr=subprocess.STDOUT,
                           env=dict(os.environ, **(env or {})))
    secs = int((datetime.datetime.now() - started).total_seconds())
    if r.returncode != 0:
        die(f"{name} failed (exit {r.returncode}, {secs}s)", log)
    return log, secs


# ── what the checkout says ────────────────────────────────────────────────────────────────────

def current_version():
    m = VERSION_RE.search(open(os.path.join(TOOL, TEMPLATE), encoding="utf-8").read())
    if not m:
        die(f"no `const VERSION = \"…\"` in {TEMPLATE}")
    return m.group(1)


def vkey(v):
    core, _, beta = v.partition("-beta.")
    return tuple(int(x) for x in core.split(".")) + ((int(beta),) if beta else (10 ** 9,))


def changelog_entry(ver):
    """The CHANGELOG's heading for `ver` ("## 1.7.0 — 2026-12-08"), or None."""
    text = open(os.path.join(TOOL, "CHANGELOG.md"), encoding="utf-8").read()
    m = re.search(r"^## " + re.escape(ver) + r"(?: — (\d{4}-\d{2}-\d{2}))?\s*$", text, re.M)
    return m


def unreleased_left():
    """True when an "## Unreleased" section still has lines under it: they belong in the release."""
    text = open(os.path.join(TOOL, "CHANGELOG.md"), encoding="utf-8").read()
    m = re.search(r"^## Unreleased\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return bool(m and m.group(1).strip())


def check_email():
    email = git("config", "user.email", check=False)
    if not email.endswith(EMAIL_OK):
        die(f"git user.email here is {email or '(unset)'}: set the maintainer's personal address "
            f"(git config user.email …) — this project never carries the work address")


def repo_slug():
    url = git("remote", "get-url", "origin")
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", url)
    if not m:
        die(f"origin is not a GitHub remote: {url}")
    return m.group(1)


def fetch():
    git("fetch", "--prune", "--force", "--tags", "origin")


def is_ancestor(a, b):
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b], cwd=TOOL).returncode == 0


def tag_on_origin(ver):
    return bool(git("ls-remote", "--tags", "origin", f"refs/tags/v{ver}"))


def dirty(allowed=()):
    """Uncommitted paths (untracked included), less those under `allowed`."""
    r = subprocess.run(["git", "status", "--porcelain", "-z", "--untracked-files=all"],
                       cwd=TOOL, capture_output=True, encoding="utf-8", errors="replace", check=True)
    out, entries = [], iter(r.stdout.split("\0"))
    for e in entries:
        if not e:
            continue
        path = e[3:]                 # "XY path"; a rename's old path follows as its own entry
        if e[0] in "RC":
            next(entries, None)
        if not any(path == a or (a.endswith("/") and path.startswith(a)) for a in allowed):
            out.append(path)
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dmg_names(ver):
    """(versioned, fixed) for each chip; both live in dist/, the Intel one too (not dist/intel/)."""
    return [(f"FIRE-Toad-{ver}{suffix}.dmg", f"FIRE-Toad{suffix}.dmg") for _, suffix, _ in ARCHES]


# ── prepare ───────────────────────────────────────────────────────────────────────────────────

def prepare(a):
    ver = a.version
    if not SEMVER.match(ver):
        die(f"{ver} is not MAJOR.MINOR.PATCH (or -beta.N): see RELEASE-ROADMAP.md › Version numbers")
    check_email()
    fetch()
    if not is_ancestor("origin/main", "HEAD"):
        die("this branch does not contain origin/main: start the Release PR's branch from origin/main")
    if git("rev-parse", "--abbrev-ref", "HEAD") == "main":
        die("on main: make the Release PR's branch first (git switch -c release-" + ver + ")")
    if tag_on_origin(ver):
        die(f"v{ver} is already a tag on origin: that version is out")
    was = current_version()
    if vkey(ver) < vkey(was):
        die(f"{ver} is older than the page's VERSION {was}")
    other = dirty(PREPARE_FILES)
    if other:
        die("uncommitted changes outside a release's files: " + ", ".join(other[:8]))
    m = changelog_entry(ver)
    if not m:
        die(f"CHANGELOG.md has no `## {ver} — YYYY-MM-DD` entry: write it first (the script never writes it)")
    if not m.group(1):
        die(f"CHANGELOG.md's `## {ver}` heading has no date: `## {ver} — YYYY-MM-DD`")
    if unreleased_left():
        die("CHANGELOG.md still has lines under `## Unreleased`: they go into the release's entry")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    ok(f"checkout: {'detached HEAD' if branch == 'HEAD' else 'branch ' + branch} contains origin/main, "
       f"personal git email, no tag v{ver}, CHANGELOG has {ver} ({m.group(1)})")
    if m.group(1) != datetime.date.today().isoformat():
        note(f"the CHANGELOG's date is {m.group(1)}, not today: fine if that is the day it ships")
    shots = "--shots-only" in open(os.path.join(TOOL, DEMO), encoding="utf-8").read()
    if a.dry_run:
        note(f"dry run: would set VERSION {was} → {ver}, run rebuild.py . --write"
             + (", demo.py . --shots-only" if shots else " (demo.py has no --shots-only: no pictures)")
             + ", then checks.py . --level release (5 to 8 minutes)")
        return 0

    path = os.path.join(TOOL, TEMPLATE)
    text = open(path, encoding="utf-8").read()
    new = VERSION_RE.sub(f'const VERSION = "{ver}"', text, count=1)
    if new != text:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(new)
    ok(f"VERSION {was} → {ver} in {TEMPLATE}" if was != ver else f"VERSION already {ver}")
    _, secs = step("rebuild", [sys.executable, REBUILD, ".", "--write"])
    ok(f"dashboards rebuilt ({secs}s)")
    if shots:
        _, secs = step("shots", [sys.executable, DEMO, ".", "--shots-only"],
                       env={"FIRETOAD_OFFLINE": "1", "FIRETOAD_AI_NO_KEYCHAIN": "1"})
        ok(f"website pictures retaken: docs/screens/ ({secs}s)")
    else:
        note("tools/demo.py has no --shots-only here: website pictures not retaken")
    _, secs = step("checks", [sys.executable, CHECKS, ".", "--level", "release"])
    ok(f"checks.py --level release passed ({secs // 60}m{secs % 60:02d}s)")
    changed = sorted(set(dirty()))
    print(f"\n  Commit for the Release PR (title \"Release {ver}\"):")
    for p in changed:
        print("    " + p)
    print("  Then squash-merge it, and on that commit: python3 tools/release.py build")
    return 0


# ── build ─────────────────────────────────────────────────────────────────────────────────────

def signing_identity(want):
    """The Developer ID Application identity from the keychain: the only one, or the one `want` names."""
    r = subprocess.run(["security", "find-identity", "-v", "-p", "codesigning"], capture_output=True, encoding="utf-8", errors="replace")
    ids = re.findall(r'^\s*\d+\)\s+[0-9A-F]{40}\s+"(Developer ID Application: [^"]+)"', r.stdout, re.M)
    ids = sorted(set(ids))
    if want:
        ids = [i for i in ids if want in i]
    if not ids:
        die("no Developer ID Application identity in the keychain"
            + (f" matching {want!r}" if want else "") + " (security find-identity -v -p codesigning)")
    if len(ids) > 1:
        die("more than one Developer ID Application identity: pick one with --identity: " + "; ".join(ids))
    return ids[0]


def check_app(app, arch, ver):
    """The built app is the release: its chip, its version, WebKit inside (its own window), local
    addresses allowed (the window loads the local server over http), notarised and stapled."""
    if not os.path.isdir(app):
        return f"no {app}"
    exe = os.path.join(app, "Contents", "MacOS", NAME)
    archs = subprocess.run(["lipo", "-archs", exe], capture_output=True, encoding="utf-8", errors="replace").stdout.split()
    if archs != [arch]:
        return f"{os.path.relpath(app, TOOL)} is for {' '.join(archs) or '?'}, not {arch}"
    with open(os.path.join(app, "Contents", "Info.plist"), "rb") as fh:
        info = plistlib.load(fh)
    if info.get("CFBundleShortVersionString") != ver:
        return f"Info.plist says version {info.get('CFBundleShortVersionString')}, not {ver}"
    if not (info.get("NSAppTransportSecurity") or {}).get("NSAllowsLocalNetworking"):
        return "Info.plist has no NSAllowsLocalNetworking: the app's window could not load its own pages"
    if not glob.glob(os.path.join(app, "Contents", "**", "_WebKit*.so"), recursive=True):
        return "no _WebKit*.so in the app: it would open the browser, not its own window"
    r = subprocess.run(["spctl", "--assess", "--type", "execute", "-vv", app], capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or "Notarized Developer ID" not in r.stderr:
        return "spctl does not accept it as notarised: " + r.stderr.strip()[:200]
    return None


def build(a):
    fetch()
    head = git("rev-parse", "HEAD")
    main = git("rev-parse", "origin/main")
    ver = current_version()
    subject = git("log", "-1", "--format=%s", "HEAD")
    if not is_ancestor("HEAD", "origin/main"):
        die(f"HEAD {head[:12]} is not on origin/main: build the squash-merged Release commit")
    if not subject.startswith(f"Release {ver}"):
        die(f"HEAD is \"{subject}\", not the \"Release {ver}\" commit: check out that commit "
            f"(git worktree add --detach <dir> <sha>) and build there")
    left = dirty()
    if left:
        die("the worktree is not clean: " + ", ".join(left[:8]))
    if tag_on_origin(ver):
        die(f"v{ver} is already a tag on origin")
    if not changelog_entry(ver):
        die(f"CHANGELOG.md has no `## {ver}` entry in this commit")
    if os.path.exists(os.path.join("/Volumes", NAME)):
        die(f'a disk named {NAME} is mounted: eject it first (hdiutil detach "/Volumes/{NAME}")')
    identity = signing_identity(a.identity)
    if head == main:
        ok(f"HEAD is origin/main {head}, \"{subject}\", clean, no tag v{ver}")
    else:
        n = git("rev-list", "--count", f"{head}..origin/main")
        ok(f"HEAD is {head}, \"{subject}\", on origin/main ({n} commit(s) merged since), clean, no tag v{ver}")
    ok(f"signing as {identity}, notary profile {a.profile}")
    cmds = [[sys.executable, os.path.join("build", "build.py"), "--sign", identity, "--notarize", a.profile, *flag]
            for _, _, flag in ARCHES]
    if a.dry_run:
        for c in cmds:
            note("dry run: would run " + " ".join(shlex.quote(x) for x in c))
        return 0

    names = dmg_names(ver)
    for _, fixed in names:            # a failed run never leaves last release's file under a fixed name
        p = os.path.join(DIST, fixed)
        if os.path.exists(p):
            os.remove(p)
    if os.path.exists(STAMP):
        os.remove(STAMP)
    for (arch, suffix, _), cmd, (versioned, fixed) in zip(ARCHES, cmds, names):
        label = "build-intel" if suffix else "build-arm64"
        log, secs = step(label, cmd)
        if "plain disk image" in open(log, encoding="utf-8", errors="replace").read():
            die(f"{label}: the log says \"plain disk image\": the dmg has no window art", log)
        app = os.path.join(DIST, "intel" if suffix else "", NAME + ".app")
        why = check_app(app, arch, ver)
        if why:
            die(f"{label}: {why}", log)
        src = os.path.join(DIST, versioned)
        if not os.path.exists(src):
            die(f"{label}: no dist/{versioned}", log)
        shutil.copy2(src, os.path.join(DIST, fixed))
        ok(f"{arch}: dist/{versioned} → dist/{fixed}, signed, notarised, WebKit, local networking "
           f"({secs // 60}m{secs % 60:02d}s)")
    files = {}
    for versioned, fixed in names:
        h = sha256(os.path.join(DIST, versioned))
        if sha256(os.path.join(DIST, fixed)) != h:
            die(f"dist/{fixed} differs from dist/{versioned}")
        files[versioned] = files[fixed] = h
    with open(STAMP, "w", encoding="utf-8") as fh:
        json.dump({"version": ver, "commit": head, "built": datetime.datetime.now().isoformat(timespec="seconds"),
                   "identity": identity, "files": files}, fh, indent=1)
    print("\n  SHA-256:")
    for versioned, fixed in names:
        print(f"    {fixed} and {versioned}: {files[versioned]}")
    print("  Next: python3 tools/release.py publish --notes <notes.md>")
    return 0


# ── publish ───────────────────────────────────────────────────────────────────────────────────

def publish(a):
    if not os.path.exists(STAMP):
        die("no dist/release.json: run `release.py build` first")
    stamp = json.load(open(STAMP, encoding="utf-8"))
    ver, commit = stamp["version"], stamp["commit"]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        die(f"dist/release.json's commit {commit!r} is not a full 40-character SHA")
    fetch()
    if not is_ancestor(commit, "origin/main"):
        die(f"the built commit {commit} is not on origin/main")
    if tag_on_origin(ver):
        die(f"v{ver} is already a tag on origin")
    for name, h in stamp["files"].items():
        p = os.path.join(DIST, name)
        if not os.path.exists(p):
            die(f"dist/{name} is gone")
        if sha256(p) != h:
            die(f"dist/{name} changed since the build")
    ok(f"{len(stamp['files'])} files match dist/release.json: {ver}, built from {commit}")
    notes = os.path.abspath(a.notes) if a.notes else "<notes.md>"
    if a.notes:
        text = open(a.notes, encoding="utf-8").read()
        missing = sorted({h for h in stamp["files"].values() if h not in text})
        if missing:
            die(f"{a.notes} does not carry the SHA-256 {', '.join(m[:12] + '…' for m in missing)}")
        ok(f"{a.notes} carries both SHA-256s")
    else:
        note("no --notes: write the notes in the last release's format, SHA-256s at the end, then pass --notes")
    slug = repo_slug()
    order = [n for pair in dmg_names(ver) for n in pair]
    lines = [["gh", "release", "create", f"v{ver}", "--repo", slug, "--target", commit],
             ["--title", f"FIRE Toad {ver}", "--notes-file", notes]] + [[os.path.join(DIST, n)] for n in order]
    print("\n  When the maintainer says to publish, run:\n")
    print("    " + " \\\n      ".join(" ".join(shlex.quote(c) for c in ln) for ln in lines))
    print("\n  Afterwards, compare without downloading anything:")
    print(f"    gh api repos/{slug}/releases/tags/v{ver} --jq '.assets[] | [.name, .size, .digest] | @tsv'")
    return 0


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare", help="VERSION, rebuild, pictures, checks: the Release PR's content")
    p.add_argument("version")
    p.add_argument("--dry-run", action="store_true", help="the checks before any change, and nothing else")
    b = sub.add_parser("build", help="the two signed, notarised dmgs from the merged Release commit")
    b.add_argument("--identity", help="part of the Developer ID Application name, when the keychain has more than one")
    b.add_argument("--profile", default=PROFILE, help=f"the notarytool keychain profile (default {PROFILE})")
    b.add_argument("--dry-run", action="store_true", help="the guards and the commands, no build")
    u = sub.add_parser("publish", help="print the gh release create command")
    u.add_argument("--notes", help="the release notes file; checked for both SHA-256s")
    a = ap.parse_args(argv)
    if sys.platform != "darwin" and a.cmd == "build":
        die("the release build is made on a Mac")
    return {"prepare": prepare, "build": build, "publish": publish}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
