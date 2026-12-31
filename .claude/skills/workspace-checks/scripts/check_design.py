#!/usr/bin/env python3
"""Check the FIRE Toad dashboard against the rules in DESIGN.md.

Only the mechanical rules live here. Anything needing judgement (is this page
worth its own entry? does this grouping match how the user thinks?) stays with the
human -- a linter that guesses at taste just trains you to ignore it.

Usage:  python3 check_design.py <file.html> [more.html ...] [--release]
Exit:   0 clean or notes only, 1 if any ERROR

--release (checks.py --level release) turns S14 from a note into an error.
"""
import re, sys, os, json

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "update-dashboard", "scripts"))
import layout                                                   # where each findata file lives
from rebuild import DECL                                        # how the page declares a built constant
import languages                                                # the languages every string table holds

RELEASE = False     # set by --release: S14 is an error only before a release

# ---------------------------------------------------------------- helpers
# S14: what the pictures of the app on the website and in README are taken from (2026-12-07). The
# demo's built page draws the page shots, the crops and the top video; the panel's template and
# its two scripts draw the panel views. tools/demo.py writes this fingerprint beside the pictures
# when it has taken all of them, and S14 compares it with the files as they are now.
SCREEN_SOURCES = ("dashboards/finance_dashboard.html", "templates/panel/panel.html",
                  ".claude/skills/local-app/scripts/panel.py", ".claude/skills/local-app/scripts/strings.py")
SCREEN_STAMP = "docs/screens-made-from.json"   # beside docs/screens/; the sync copies neither into a workspace

def screens_fingerprint(root):
    import hashlib
    h = hashlib.sha256()
    for rel in SCREEN_SOURCES:
        h.update(rel.encode() + b"\0")
        with open(os.path.join(root, rel), "rb") as f:
            h.update(f.read())
    return h.hexdigest()

def luminance(hex_):
    c = [int(hex_[i:i+2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]

def contrast(a, b):
    x, y = luminance(a), luminance(b)
    return round((max(x, y) + .05) / (min(x, y) + .05), 2)

def style_block(src):
    m = re.search(r'<style>(.*?)</style>', src, re.S)
    return m.group(1) if m else ""

def css_var(css, name, default=None):
    m = re.search(re.escape(name) + r'\s*:\s*(#[0-9a-fA-F]{6}|[^;\n]+)', css)
    return m.group(1).strip() if m else default

def js_strings(src):
    """String literals that can reach the screen. Skips the giant data constants."""
    body = re.sub(DECL + r'(SPENDING|ACCT_ROWS|INVEST|DATA|WSINC|WSDEP|SUBMITTED) = .*?;$',
                  '', src, flags=re.M | re.S)
    out = []
    for m in re.finditer(r'"((?:[^"\\\n]|\\.){8,})"|\'((?:[^\'\\\n]|\\.){8,})\'|`((?:[^`\\]|\\.){8,}?)`', body):
        s = m.group(1) or m.group(2) or m.group(3)
        line = body[:m.start()].count("\n") + 1
        out.append((line, s))
    return out

def line_literals(line):
    """The string literals on one line of script -- '…', "…" and the part of a `…` on this line --
    up to a // comment. Read a line at a time because js_strings, reading the whole script, loses
    step at a regex or a template literal and pairs the wrong quotes from there on."""
    out, i, n = [], 0, len(line)
    while i < n:
        c = line[i]
        if c == "/" and line[i + 1:i + 2] == "/":
            break
        if c in "'\"`":
            j = i + 1
            while j < n and line[j] != c:
                j += 2 if line[j] == "\\" else 1
            out.append(line[i + 1:j])
            i = j + 1
        else:
            i += 1
    return out

def english_words(s):
    """Two English words in a row in what a literal or a text node would put on screen, once its
    markup, attributes, inline styles and ${…} are taken out; None for a selector or a piece of
    code a line's quotes happened to enclose."""
    if re.match(r"\s*[.#\[]", s):
        return None                                   # a CSS selector
    t = re.sub(r"<[^>]*(?:>|$)|^[^<>]*>|\$\{[^}]*\}|&\w+;", " ", s)
    t = re.sub(r"""[\w-]+=\s*["'][^"']*["']?|[\w-]+:[^;]+;""", " ", t)
    if re.search(r"[(){};=]|&&|\|\|", t):
        return None
    m = re.search(r"\b[A-Za-z][a-z]+ [a-z]{2,}\b", t)
    return m.group(0) if m else None

# ---------------------------------------------------------------- rules
def _data_file(root, tok):
    """A findata file this user may simply not have -- a workspace with no broker has no
    holdings export, and S4 called the pointers to it broken on a first import (2026-10-28).
    It counts when it is named where layout puts it (or bare) and a script of the
    tool reads it by that name, so a typo or a path into the wrong folder still fails."""
    name = os.path.basename(tok)
    if "/" in tok and tok != layout.rel(name):
        return False
    if not re.search(r'\.(csv|json)$', name):
        return False
    for d, _, files in os.walk(os.path.join(root, ".claude", "skills")):
        for f in files:
            if f.endswith(".py") and f'"{name}"' in open(os.path.join(d, f), encoding="utf-8").read():
                return True
    return False


def _exists_somewhere(root, filename):
    """Is this bare filename anywhere in the workspace? Prose mentions it without a path."""
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in {"archive", "node_modules", ".git", "share"}]
        if filename in files or filename in dirs:
            return True
    return False



# ===== categories =====
# The five questions these checks answer. Added 2026-09-08 after the maintainer pointed out that the
# script had stopped being a linter: a broken balance chain and a stale README link were coming
# out through the same channel, with the same mark, at the same severity. The category rides on
# each FINDING rather than on the rule, because one rule legitimately produces more than one kind
# of problem -- D14 reports both "this registry contradicts itself" (rules) and "the page is
# stale" (build), and calling those the same thing is what the split is meant to stop.
CATS = [("reconcile", "does the money add up on its own terms"),
        ("rules",     "is a rule in FINANCE.md being broken"),
        ("build",     "is the artefact current with findata/"),
        ("hygiene",   "is the data itself clean"),
        ("conform",   "does it still follow DESIGN.md")]
CAT_ORDER = [c[0] for c in CATS]


def render(title, F, verbose=False):
    """Group by category, most consequential first. Money that does not add up outranks a
    documentation link that has rotted, and the output has to say so without being read closely."""
    print(f"\n=== {title} ===")
    bad = 0
    if not F:
        print("  \u2713 nothing to check here")
        return 0
    for cat in CAT_ORDER:
        rows = [f for f in F if f[3] == cat]
        if not rows:
            continue
        errs = [r for r in rows if r[0] == "ERROR"]
        warns = [r for r in rows if r[0] == "WARN"]
        bad += len(errs)
        mark = "\u2717" if errs else ("\u26a0" if warns else "\u2713")
        tally = (f"{len(errs)} problem" + ("s" if len(errs) != 1 else "")) if errs \
                else (f"{len(warns)} to look at" if warns else f"{len(rows)} checks")
        print(f"  {cat:<10} {mark} {tally}")
        for sev, rule, msg, _ in errs + warns:
            m2 = "\u2717" if sev == "ERROR" else "\u26a0"
            print(f"     {m2} [{rule}] {msg}")
        if verbose:
            for _, rule, msg, _c in [r for r in rows if r[0] == "NOTE"]:
                print(f"     \u00b7 [{rule}] {msg}")
    return bad

def check(path):
    src = open(path, encoding="utf-8").read()
    css = style_block(src)
    # Everything this file checks is form: pixel heights, contrast, line width, media queries,
    # self-containment, and whether DESIGN.md still describes the navigation it claims to. That
    # is one category, and unlike its sibling this script really is a linter.
    F = []          # (severity, rule, message, category)
    def err(r, m):  F.append(("ERROR", r, m, "conform"))
    def warn(r, m): F.append(("WARN", r, m, "conform"))
    def note(r, m): F.append(("NOTE", r, m, "conform"))

    # -- S10 (1.0.1): a card or a table is drawn by its component, never by hand -------
    # Nine copies of the card helper and tables aligning each heading by hand were where UI
    # changes kept breaking (2026-11-05). StatCard and DataTable are the only places their markup
    # is written; a grouped table not yet moved says so on its line ("S10:").
    # A stat card is a card whose label is followed by a big number, built in a script string.
    hand_cards = len(re.findall(r"""'<div class="card"><div class="lab">.{0,200}?big num""", src))
    if hand_cards > 1:
        err("S10", f"{hand_cards - 1} stat card(s) written by hand — draw them with StatCard()")
    for ln in src.split("\n"):
        if "<th style=" in ln and "S10:" not in ln:
            err("S10", "a table heading aligned by hand — draw the table with DataTable(): " + ln.strip()[:70])
            break

    # -- §4 desktop-only layout -------------------------------------------
    body = re.search(r'\bbody\s*\{([^}]*)\}', css)
    bodycss = body.group(1) if body else ""
    if "min-width:800px" not in bodycss.replace(" ", ""):
        err("L1", "body is missing min-width:800px (DESIGN.md §4: below 1120px cards stack and tables drop their .opt columns)")
    # The cap is on the content column, never on body (2026-12-12): a capped body is centred in a
    # wide window, and the sidebar leaves the window's left edge with blank page beside it.
    if re.search(r'max-width\s*:', bodycss):
        err("L1", "body has a max-width — in a window wider than it the sidebar leaves the window's left edge; "
                  "cap .main-col instead (DESIGN.md §4)")
    col = re.search(r'\.main-col\s*\{([^}]*)\}', css)
    mw = re.search(r'max-width:\s*(\d+)px', col.group(1)) if col else None
    if not mw:
        err("L1", ".main-col is missing a max-width (§4 expects 1640px)")
    elif int(mw.group(1)) < 1600:
        warn("L1", f".main-col max-width is {mw.group(1)}px; §4 has it at 1640px for the 32\" screen")
    # One width query is the design (2026-11-03): below 1120px what would run past the page
    # collapses. Any other is a second layout nobody checks.
    for m in re.finditer(r'@media([^{]*)\{', css):
        q = m.group(1)
        if "width" not in q or q.replace(" ", "") == "(max-width:1119px)":
            continue    # prefers-reduced-motion and friends are fine, and so is the one collapse block
        warn("L2", f"@media ({q.strip()}) at style line {css[:m.start()].count(chr(10))+1} — "
                   "the only width query §4 allows is (max-width:1119px), the collapse below 1120px")
    if "col-hide-sm" in src:
        warn("L3", "col-hide-sm is a leftover narrow-screen class; §4 removed responsive column hiding")

    # -- §4 charts must scale with width, not be pinned by height ----------
    fixed_h = {}
    for m in re.finditer(r'([^{}]+)\{([^}]*height\s*:\s*(\d+)px[^}]*)\}', css):
        for sel in m.group(1).split(","):
            fixed_h[sel.strip()] = m.group(3)
    for m in re.finditer(r'<svg\b([^>]*)>', src):
        attrs = m.group(1)
        if "viewBox" not in attrs:
            continue
        line = src[:m.start()].count("\n") + 1
        sid = (re.search(r'id="([^"]+)"', attrs) or [None, "?"])[1]
        if re.search(r'style="[^"]*height\s*:\s*\d+px', attrs):
            err("C1", f"line {line}: <svg id={sid}> has an inline pixel height. "
                      "viewBox + meet + fixed height scales to the height and centres, so a wider "
                      "window only adds blank gutters (§4). Use width:100%; height:auto.")
        for cls in re.findall(r'class="([^"]+)"', attrs):
            for c in cls.split():
                if "." + c in fixed_h:
                    err("C1", f"line {line}: <svg id={sid}> uses .{c}, which sets "
                              f"height:{fixed_h['.'+c]}px. Same trap — use height:auto.")

    # -- §5d text is capped so long prose stays readable -------------------
    caps = {".meta": 720, ".say": 820, ".note-box": 900, ".pgsub": 620}
    for sel, want in caps.items():
        rule = re.search(re.escape(sel) + r'\s*\{([^}]*)\}', css)
        if rule and "max-width" not in rule.group(1):
            warn("T1", f"{sel} has no max-width; §5d caps it at {want}px so lines stay 60–90 characters")
    # The two dashboards name their long-prose row differently; check whichever one is present
    # rather than hard-coding the main dashboard's markup.
    prose = [(r'\.alert-row\s*>\s*span:last-child', ".alert-row > span:last-child"),
             (r'\.rule\s+\.det', ".rule .det")]
    for pat, label in prose:
        if re.search(pat.replace("\\s*>", "") .replace("\\s+", " ").replace("\\.", "."), src.replace('"', "'")) or re.search(pat, css):
            if not re.search(pat + r'\s*\{[^}]*max-width', css):
                err("T2", f"long prose rows ({label}) are uncapped. This was the worst offender in "
                          "the 2026-09-06 review: 242 characters on one 1252px line, 2.7× the "
                          "comfortable limit (§5d).")

    # -- §5d muted grey has to stay legible at 10.5–11.5px -----------------
    muted, surf, page = css_var(css, "--muted"), css_var(css, "--surface"), css_var(css, "--page")
    for bg, label in ((surf, "--surface"), (page, "--page")):
        if muted and bg and muted.startswith("#") and bg.startswith("#"):
            c = contrast(muted, bg)
            if c < 4.5:
                err("K1", f"--muted {muted} on {label} {bg} is {c}:1, below AA 4.5. "
                          "It carries the 10.5–11.5px .lab/.cap text (§5d).")
            else:
                note("K1", f"--muted on {label}: {c}:1 ✓")

    # -- §4 a page is a NAV entry plus a section, and nothing else ---------
    keys = set(re.findall(r'\{k:"([a-z]+)"', src))
    secs = set(re.findall(r'<section data-pg="([a-z]+)"', src))
    for k in sorted(keys - secs):
        err("S1", f'NAV has "{k}" but there is no <section data-pg="{k}">')
    for k in sorted(secs - keys):
        err("S1", f'<section data-pg="{k}"> exists but nothing in NAV points to it')

    # -- §4 the documents that describe this file have to still be true ----
    # Docs rot fastest right after a refactor, and a stale spec is worse than none: the next
    # session trusts it. S4 covers DESIGN.md (the page table, the two body widths, --headh)
    # and README.md (the entry points it advertises, and every path it hands you). Both are
    # checked from the main dashboard -- it is the one they tabulate, and the investment
    # dashboard is read off disk from here.
    root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(path)), ".."))
    b_min = re.search(r'min-width:\s*(\d+)px', bodycss)
    nav = re.search(r'const NAV = \[(.*?)\n\];', src, re.S)
    if nav:
        # The names are read through T("key") (2026-11-25, the page in two languages): the
        # documents describe the English page, so each key is read as its `en` in strings.json.
        nav_src = nav.group(1)
        sp = os.path.join(root, "templates", "dashboards", "strings.json")
        strs = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
        for k in re.findall(r'T\("([^"]+)"\)', nav_src):
            if k not in strs:
                err("S4", f'NAV reads T("{k}"), which strings.json does not have')
        nav_src = re.sub(r'T\("([^"]+)"\)',
                         lambda m: json.dumps((strs.get(m.group(1)) or {}).get("en", m.group(1)), ensure_ascii=False),
                         nav_src)
        real, top = {}, []
        for sec, items in re.findall(r'\{sec:"([^"]*)",\s*items:\[(.*?)\]\}', nav_src, re.S):
            names = re.findall(r'n:"([^"]+)"', items)
            # A group with no heading (Home at the top, the Glossary at the foot) is its pages.
            real[sec or "—"] = real.get(sec or "—", []) + names
            top += names if not sec else [sec]
        n_pages = len(re.findall(r'\{k:"', nav.group(1)))
        n_secs = len([k for k in real if k != "—"])   # Home sits above the section list

        design = os.path.join(root, "DESIGN.md")
        if os.path.exists(design):
            spec = open(design, encoding="utf-8").read()
            # The count lives in a marker, not in the sentence beside it: S4 used to read it out
            # of the sentence beside it, so rewording -- or translating -- that line turned this
            # check off without a word. 2026-09-09.
            m = re.search(r'<!--\s*LINT:PAGES\s+pages=(\d+)\s+sections=(\d+)\s*-->', spec)
            if not m:
                warn("S4", "DESIGN.md has no <!-- LINT:PAGES pages=N sections=M --> marker, so its "
                           "page table is no longer checked against NAV")
            elif int(m.group(1)) != n_pages or int(m.group(2)) != n_secs:
                err("S4", f"DESIGN.md §4 says {m.group(1)} pages in {m.group(2)} sections; "
                          f"NAV actually has {n_pages} pages in {n_secs} named sections")
            for sec, names in real.items():
                if sec == "—":
                    continue
                row = re.search(r'\|\s*' + re.escape(sec) + r'\s*\|([^|]*)\|', spec)
                if not row:
                    err("S4", f'DESIGN.md §4 has no row for the "{sec}" section')
                else:
                    listed = [x.strip() for x in row.group(1).split("·")]
                    if listed != names:
                        err("S4", f'DESIGN.md §4 lists {sec} as "{" · ".join(listed)}" '
                                  f'but NAV has "{" · ".join(names)}"')
            d_w = re.search(r'`body` is `min-width:\s*(\d+)px`.*?`\.main-col` is `max-width:\s*(\d+)px`', spec, re.S)
            if d_w and b_min and mw and (d_w.group(1), d_w.group(2)) != (b_min.group(1), mw.group(1)):
                err("S4", f"DESIGN.md §4 says body is at least {d_w.group(1)}px and .main-col at most {d_w.group(2)}px; "
                          f"this file has {b_min.group(1)}px and {mw.group(1)}px")
            d_h, f_h = re.search(r'--headh:\s*(\d+)px', spec), css_var(css, "--headh")
            if d_h and f_h and d_h.group(1) + "px" != f_h:
                err("S4", f"DESIGN.md §5a says --headh:{d_h.group(1)}px; this file has {f_h}. "
                          "The two divider lines only align because both blocks read that variable.")

        # README.md is the front door; README.zh.md is the same door in Chinese (2026-09-11) and
        # is held to the same markers, paths and images, so a translation cannot go stale unseen.
        MARKED = {"README.md": ("README.md", "docs/how-it-works.md"),
                  "README.zh.md": ("README.zh.md", "docs/zh/how-it-works.md")}
        for rname in ("README.md", "README.zh.md"):
            readme = os.path.join(root, rname)
            if not os.path.exists(readme):
                continue
            rd = open(readme, encoding="utf-8").read()

            # -- S6 "N planted faults" is derived, never typed ---------------
            # 2026-09-09: README said 22 in English and 22 in Chinese, release.py said 22 in one
            # place and 24 in another, and the table actually held 26. A number that describes the
            # code belongs to the code; the marker is language-free so a translation cannot hide it.
            # -- S7 the "N constants" claim, and the names beside it -------------
            # Same disease as S6: CLAUDE.md said 15, the public CLAUDE.md said 16, rebuild.py
            # derived 17. The list of names drifts the same way, so both are read from the script.
            rb = os.path.join(root, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py")
            # The constants list moved from CLAUDE.md to .claude/rules/developing.md (2026-12-14);
            # CLAUDE.md stays in the loop so a list put back there is checked too.
            for doc in ("CLAUDE.md", ".claude/rules/developing.md", "README.md"):
                dp = os.path.join(root, doc)
                if not (os.path.exists(rb) and os.path.exists(dp)):
                    continue
                names = set(re.findall(r'out\["(\w+)"\]', open(rb, encoding="utf-8").read()))
                dt = open(dp, encoding="utf-8").read()
                cm = re.search(r'<!--\s*LINT:CONSTS\s+n=(\d+)\s*-->', dt)
                if cm and int(cm.group(1)) != len(names):
                    err("S7", f"{doc} says rebuild.py derives {cm.group(1)} constants; it derives "
                              f"{len(names)}")
                if cm:
                    missing = sorted(n for n in names if n not in dt)
                    if missing:
                        err("S7", f"{doc} lists the constants rebuild.py derives but omits "
                                  + ", ".join(missing))

            # S9 (2026-11-04): the banks page is written from the tool's own table, and a CSV map
            # is confirmed only where the table says a real file was read. A status changed in one
            # place and not the other is a page telling a user something the tool does not know.
            sk = os.path.join(root, ".claude", "skills", "update-dashboard")
            if os.path.exists(os.path.join(sk, "parsers", "support.py")):
                sys.path.insert(0, sk)
                import importlib
                import parsers.support as support_, parsers.csv_bank as csv_bank_
                importlib.reload(support_); importlib.reload(csv_bank_)
                for lang, rel in (("en", "docs/banks.md"), ("zh", "docs/zh/banks.md")):
                    bp = os.path.join(root, rel)
                    if os.path.exists(bp) and open(bp, encoding="utf-8").read() != support_.render(lang):
                        err("S9", f"{rel} differs from the table in parsers/support.py — run tools/banks.py")
                for r_ in support_.SUPPORT:
                    prof = r_.get("profile")
                    if prof and prof in csv_bank_.PROFILES and csv_bank_.PROFILES[prof]["verified"] != (r_["status"] == "confirmed"):
                        err("S9", f"{r_['bank']} CSV is '{r_['status']}' in support.py but its map says verified="
                                  f"{csv_bank_.PROFILES[prof]['verified']} in csv_bank.py")

            # The numbers about the tool (2026-12-30): the two markers moved from the READMEs, the
            # front door, to docs/how-it-works.md and its Chinese twin, where the checkers are
            # described. A README that still carries them (a user's, written before) is held to
            # the same numbers, so either place is checked; a language with neither is warned.
            marked = [(n, open(os.path.join(root, n), encoding="utf-8").read()) for n in MARKED[rname]
                      if os.path.exists(os.path.join(root, n))]
            st = os.path.join(root, ".claude", "skills", "workspace-checks", "scripts", "selftest.py")
            if os.path.exists(st):
                real = len(re.findall(r'^\s*\("[A-Z]\d+",\s*"',
                                      open(st, encoding="utf-8").read(), re.M))
                # CLAUDE.md advertises the same numbers and was not covered when S6 was written:
                # it still said 21 and 24 an hour after the table reached 26 (2026-09-09).
                # A separate variable: `rd` is what S4 resolves paths out of further down, and
                # folding CLAUDE.md into it made every backticked word in that file a README path.
                # Since 2026-12-14 the tool's own notes are in .claude/rules/developing.md, read too.
                adv = "\n".join(t for _, t in marked)
                for extra in (os.path.join(root, "CLAUDE.md"),
                              os.path.join(root, ".claude", "rules", "developing.md")):
                    if os.path.exists(extra):
                        adv += "\n" + open(extra, encoding="utf-8").read()
                fms = [(n, m) for n, t in marked for m in [re.search(r'<!--\s*LINT:FAULTS\s+n=(\d+)\s*-->', t)] if m]
                if not fms:
                    warn("S6", f"neither {' nor '.join(MARKED[rname])} has a <!-- LINT:FAULTS n=N --> marker; "
                               "the number of planted faults it advertises is unchecked")
                elif any(int(fm.group(1)) != real for _, fm in fms):
                    for n, fm in fms:
                        if int(fm.group(1)) != real:
                            err("S6", f"{n} says selftest plants {fm.group(1)} faults; the table has {real}")
                else:
                    for m in re.finditer(r'(\d+)\s*(?:specific\s+)?(?:planted\s+)?faults?|种下\s*(\d+)\s*个故障', adv):
                        n = m.group(1) or m.group(2)
                        if n and int(n) != real:
                            err("S6", f"{' / '.join(MARKED[rname])} say {n} faults somewhere in prose; the table has {real}")
            # `inv=N` is optional since 2026-09-10: the investment dashboard was merged into the
            # main page, and a README that still advertises one is checked only if the file exists.
            navs = [(n, t, m) for n, t in marked
                    for m in [re.search(r'<!--\s*LINT:NAV\s+main=(\d+)/(\d+)(?:\s+inv=(\d+))?'
                                        r'\s+minwidth=(\d+)\s*-->', t)] if m]
            if not navs:
                warn("S4", f"neither {' nor '.join(MARKED[rname])} has a <!-- LINT:NAV main=P/S inv=P minwidth=W --> "
                           "marker. The numbers it advertises are unchecked -- and this check used to read "
                           "them out of Chinese prose, so a translation would have silenced it.")
            for mname, mtext, nav_m in navs:
                if (int(nav_m.group(1)), int(nav_m.group(2))) != (n_pages, n_secs):
                    err("S4", f"{mname} says the main dashboard is {nav_m.group(1)} pages / "
                              f"{nav_m.group(2)} sections; NAV has {n_pages} / {n_secs}")
                if b_min and nav_m.group(4) != b_min.group(1):
                    err("S4", f"{mname} tells the reader the window has to be at least "
                              f"{nav_m.group(4)}px; body min-width is {b_min.group(1)}px")
                # The sidebars a reader is actually shown: the "·" lines following the marker.
                bullets = [l for l in mtext[nav_m.end():].split("\n## ", 1)[0].splitlines()
                           if "·" in l]
                inv = os.path.join(root, "dashboards", "investment_dashboard.html")
                inames = []
                if os.path.exists(inv):
                    inav = re.search(r'const INAV = \[(.*?)\n\];',
                                     open(inv, encoding="utf-8").read(), re.S)
                    if inav:
                        inames = re.findall(r'n:"([^"]+)"', inav.group(1))
                        if nav_m.group(3) is not None and int(nav_m.group(3)) != len(inames):
                            err("S4", f"{mname} says the investment dashboard is "
                                      f"{nav_m.group(3)} pages; INAV has {len(inames)}")
                for got, wanted, what in ((bullets[0] if bullets else None, top, "sidebar"),
                                          (bullets[1] if len(bullets) > 1 else None, inames,
                                           "investment dashboard")):
                    if got is None or not wanted:
                        continue
                    listed = [x.strip() for x in got.split("·")]
                    if listed != wanted:
                        err("S4", f'{mname} lists the {what} as "{" · ".join(listed)}" '
                                  f'but the file has "{" · ".join(wanted)}"')
            # Every path README hands you has to resolve. A front door that points at a file
            # which moved is worse than one that says nothing -- 2026-09-06 it shipped with
            # `friend_ledger.csv` instead of `findata/friend_ledger.csv`.
            for tok in re.findall(r'`([^`\n]+)`', re.sub(r'```.*?```', '', rd, flags=re.S)):
                if " " in tok or "<" in tok:
                    continue                       # a filename pattern, not a path
                if "/" not in tok and not re.search(r'\.(md|html|csv|json|py)$', tok):
                    continue                       # `data`, `-2` and friends are just words
                if tok.startswith(("~", "/", "http")):
                    continue                       # not a path inside the workspace, so resolving
                                                   # it against root is meaningless (2026-09-09:
                                                   # the README naming the release output outside
                                                   # the repo was reported as a broken link)
                if os.path.exists(os.path.join(root, tok)):
                    continue
                # A bare filename is a prose mention ("check_data.py owns the numbers"), so it counts
                # as resolved if it still exists anywhere in the tree. A token with a slash
                # in it is a path the reader is meant to follow, and has to be exact.
                # 2026-09-08: this used to walk a hardcoded "skills/" folder, which stopped
                # existing the day the skills moved to .claude/skills/ -- so the checker that
                # guards against stale paths broke on a stale path of its own. Walk the tree.
                if "/" not in tok and _exists_somewhere(root, tok):
                    continue
                if _data_file(root, tok):
                    continue
                err("S4", f"{rname} points at `{tok}`, which does not exist")

            # Images too: the hero and the pipeline diagram are handed to the reader by an <img>
            # or a ![](), neither of which is backticked, so the sweep above never saw them.
            # A README whose first impression is a broken-image icon is exactly what S4 is for.
            for img in set(re.findall(r'<img[^>]+src="([^"]+)"', rd)
                           + re.findall(r'!\[[^\]]*\]\(([^)]+)\)', rd)):
                if img.startswith(("http://", "https://", "data:")):
                    continue
                if not os.path.exists(os.path.join(root, img.split("#")[0])):
                    err("S4", f"{rname} shows the image `{img}`, which does not exist")

            # And its links: the short README hands the reader on by [text](path) (2026-10-30).
            for link in set(re.findall(r'(?<!!)\[[^\]]*\]\(([^)\s]+)\)', rd)):
                if link.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                if not os.path.exists(os.path.join(root, link.split("#")[0])):
                    err("S4", f"{rname} links to `{link}`, which does not exist")

    # -- S4 / S6 for the documents the model reads --------------------------------------
    # The three SKILL.md files are the instructions Claude follows on every import and setup, and
    # nothing checked them: on 2026-09-13 the import skill still told the run to check
    # `dashboards/ly_finance_dashboard.html` three days after the page was renamed, and the checks
    # skill said the selftest plants "fifteen" faults when the table held 42. A path in a skill has
    # to resolve the way a README path does -- exactly against the workspace, against the skill's
    # own folder, or, for a bare name or a folder mentioned in passing, anywhere in the tree. The
    # scripts and pages a fenced command runs are held to the same rule, because those are the
    # lines the model copies. A skill's "N faults" is read from the selftest table like README's.
    skills = os.path.join(root, ".claude", "skills")
    st = os.path.join(skills, "workspace-checks", "scripts", "selftest.py")
    real = len(re.findall(r'^\s*\("[A-Z]\d+",\s*"', open(st, encoding="utf-8").read(), re.M)) \
        if os.path.exists(st) else None
    for sk in (sorted(os.listdir(skills)) if os.path.isdir(skills) else []):
        sp = os.path.join(skills, sk, "SKILL.md")
        if not os.path.exists(sp):
            continue
        doc = f".claude/skills/{sk}/SKILL.md"
        text = open(sp, encoding="utf-8").read()
        fences = "\n".join(re.findall(r'```.*?```', text, flags=re.S))
        prose = re.sub(r'```.*?```', '', text, flags=re.S)
        toks = set(re.findall(r'`([^`\n]+)`', prose))
        # in a command, only the scripts and pages it names: a .json it writes may not exist yet
        toks |= set(re.findall(r'(?<![\w/$])((?:[\w.-]+/)*[\w.-]+\.(?:py|html))\b', fences))
        ignored = [l.strip().lstrip("!") for l in open(os.path.join(root, ".gitignore"), encoding="utf-8")
                   if l.strip() and not l.startswith("#")] if os.path.exists(os.path.join(root, ".gitignore")) else []
        for tok in sorted(toks):
            if any(c in tok for c in " <*{$[]") or tok.startswith(("~", "/", "http", "..")):
                continue                       # a pattern, a placeholder, or outside the workspace
            if "/" not in tok and not re.search(r'\.(md|html|csv|json|py)$', tok):
                continue                       # `type`, `--verify` and friends are just words
            if re.fullmatch(r'[\w.-]+/', tok):
                continue                       # `decisions/`: a folder named, not a path to follow
            cand = tok.rstrip("/")
            if any(g.rstrip("/") == cand or os.path.basename(g.rstrip("/")) == os.path.basename(cand)
                   for g in ignored):
                continue                       # written by a user, deliberately not shipped
            # A user's copy may still carry the `ly_` name (CLAUDE.md, first paragraph); the
            # tool's skills name the page as the template does.
            alias = os.path.join(root, "dashboards", "ly_" + os.path.basename(cand)) \
                if cand.startswith("dashboards/") else ""
            if (os.path.exists(os.path.join(root, cand)) or os.path.exists(os.path.join(skills, sk, cand))
                    or (alias and os.path.exists(alias))
                    or _exists_somewhere(root, os.path.basename(cand)) or _data_file(root, cand)):
                continue
            err("S4", f"{doc} points at `{tok}`, which does not exist")
        if real is not None:
            fm = re.search(r'<!--\s*LINT:FAULTS\s+n=(\d+)\s*-->', text)
            if fm and int(fm.group(1)) != real:
                err("S6", f"{doc} says selftest plants {fm.group(1)} faults; the table has {real}")
            for m in re.finditer(r'(\d+)\s*(?:specific\s+)?(?:planted\s+)?faults?', prose):
                if int(m.group(1)) != real:
                    err("S6", f"{doc} says {m.group(1)} faults somewhere in prose; the table has {real}")

    # -- S5 the sidebar wordmark must still have both halves ----------------
    # DESIGN.md §5a: the top of the sidebar is a mark plus the brand text. On 2026-09-09 an
    # edit gave the <span> the same id as its parent <button>, so setting textContent on the
    # id wiped the button's children -- the mark vanished on load and every checker still
    # passed, because none of them looked for it.
    # Only the main dashboard carries a wordmark; DESIGN.md §5a gives the investment one a
    # link back instead, so `const NAV` is what says which file this is.
    if re.search(r'^const NAV = \[', src, re.M):
        brand = re.search(r'<button class="brand"[^>]*>(.*?)</button>', src, re.S)
        if not brand:
            err("S5", "the sidebar has no .brand button (DESIGN.md §5a)")
        else:
            inner = brand.group(1)
            if "<svg" not in inner:
                err("S5", "the sidebar wordmark has no mark in it (DESIGN.md §5a)")
            ids = re.findall(r'id="([^"]+)"', brand.group(0))
            if len(ids) != len(set(ids)):
                err("S5", f"duplicate id inside the wordmark: {ids}. Writing textContent to a "
                          "shared id wipes the mark.")

    # -- §5a the two header rules must land on the same line ---------------
    if ".pghead" in css:
        # the wordmark block is .brand on the main dashboard and .side .head on the investment one
        # the base rule, at the start of a rule: not a state's ("body.side-mini .side .brand{"),
        # which may come first and sets no height
        wm = re.search(r'(?:^|\})\s*\.(?:side\s+\.head|side\s+\.brand|brand)\s*\{([^}]*)\}', css, re.M)
        head = re.search(r'\.pghead\s*\{([^}]*)\}', css)
        both = (wm and "var(--headh)" in wm.group(1)) and (head and "var(--headh)" in head.group(1))
        if not both:
            warn("S2", "the sidebar wordmark and .pghead should both take their height from "
                       "var(--headh); otherwise their divider lines drift apart per page (§5a)")

    # -- §5d auto-fit with a fixed max silently drops a column -------------
    for m in re.finditer(r'repeat\(auto-fit,\s*minmax\(\s*\d+px\s*,\s*(\d+)px\s*\)\)', css):
        err("S3", f"grid auto-fit with a fixed {m.group(1)}px max sizes tracks at that max, so it "
                  "fits fewer cards than the row can hold and wraps the rest. §5d switched the "
                  "stat rows to flex with flex:1 1 190px; max-width.")

    # -- §4 self-contained, no network --------------------------------------
    for m in re.finditer(r'<(?:script|link)\b[^>]*(?:src|href)="(https?:)?//[^"]+"', src):
        err("X1", f"external resource {m.group(0)[:70]}… — dashboards must be self-contained (§4)")

    # -- §5b the page talks about the user's money, never about itself (S8) -------------
    # 2026-09-10, the maintainer: "the UI language has too much AI in it." The tells: the page saying
    # "I", explaining how it knows ("worked out from your data"), rule numbers, file names and
    # checker vocabulary on screen. Scanned on the page CODE -- the template when there is one --
    # because the prose in tasks.json or rules.json is the user's own and is theirs to write.
    is_main = bool(re.search(r'^const NAV = \[', src, re.M))
    tpl = os.path.join(root, "templates", "dashboards",
                       "finance_dashboard.html" if is_main else os.path.basename(path))
    code = open(tpl, encoding="utf-8").read() if os.path.exists(tpl) \
        else re.sub(DECL + r'[A-Z_]+ = .*;$', '', src, flags=re.M)
    code = re.sub(r'^\s*//.*$', '', code, flags=re.M)            # comments are for the maintainer
    code = re.sub(r'<style>.*?</style>', lambda m: "\n" * m.group(0).count("\n"), code, flags=re.S)
    # `I` followed by a dot is a JavaScript object (INVEST is `I` in the code), not a pronoun.
    VOICE = [(r"\bI\b(?![.\w])|\bI[\u2019']", "the page speaks in the first person"),
             (r'\b[Rr]ule \d', "a rule number"),
             (r'\b\w+\.(?:json|csv)\b|\bfindata\b', "a file name"),
             (r'\b(?:lint(?:er)?|checker|constant|denominator)\b', "tool vocabulary"),
             (r'\b(?:worked out from|not written by hand|derived from|re-?derives?)\b',
              "an explanation of how the page knows")]
    texts = [(l, s) for l, s in js_strings(code)
             if not re.search(r'\n\s*(?://|const |let |function |\}\))', s)]   # a literal that swallowed code
    html = re.sub(r'<script>.*?</script>', lambda m: "\n" * m.group(0).count("\n"), code, flags=re.S)
    texts += [(html[:m.start()].count("\n") + 1, m.group(1).strip())
              for m in re.finditer(r'>([^<>]{3,})<', html)]
    where = "template" if os.path.exists(tpl) else "page"
    for line, s in texts:
        for pat, why in VOICE:
            m = re.search(pat, s)
            if m:
                err("S8", f'{where} line {line}: "{s[:80]}" — {why} ({m.group(0)!r}). The page talks '
                          "about your money, never about itself (DESIGN.md §5b).")
                break

    # -- S11 every sentence in every language (2026-11-25; any number of languages 2026-12-06) ----
    # The page's words live in templates/dashboards/strings.json, {"key": {"en", "zh", "fr"…}},
    # read through T() / TN() / data-t. A key the code reads that the table lacks shows the key
    # itself on screen; a row missing in a full language (languages.py) shows English on that
    # language's page; a placeholder in one language and not the other drops a number. A draft
    # language may miss rows (they show in English) and is counted, never failed. The table's
    # English is page copy too, so the S8 tells are read on it as well.
    sp = os.path.join(root, "templates", "dashboards", "strings.json")
    if is_main and os.path.exists(sp) and os.path.exists(tpl):
        strs = json.load(open(sp, encoding="utf-8"))
        used = set()
        for kind, k in re.findall(r'\b(T|TN)\(\s*"([^"]+)"\s*[,)]', code):
            if kind == "TN":
                forms = [k + "_one", k + ".one", k + "_many", k + ".many", k]
                if not any(f in strs for f in forms):
                    err("S11", f'the page reads TN("{k}", …), and strings.json has no {k}_one / {k}_many / {k}')
                used.update(f for f in forms if f in strs)
            else:
                if k not in strs:
                    err("S11", f'the page reads T("{k}"), which strings.json does not have')
                used.add(k)
        for k in re.findall(r'data-t(?:-title|-aria|-ph)?="([^"]+)"', code):
            if k not in strs:
                err("S11", f'data-t="{k}" names a key strings.json does not have')
            used.add(k)
        ph = lambda t: sorted(languages.placeholders(t))
        for k, row in strs.items():
            en = (row or {}).get("en")
            if en is None:
                err("S11", f'strings.json "{k}" has no English')
                continue
            for lang in sorted(set(row) - set(languages.CODES)):
                err("S11", f'strings.json "{k}" is written in "{lang}", which languages.py does not have')
            for lang in languages.CODES:
                other = row.get(lang)
                if other is None:
                    if lang in languages.full():
                        err("S11", f'strings.json "{k}" has no {languages.LANGS[lang]["name"]}')
                    continue
                if not languages.same_placeholders(k, en, other):
                    err("S11", f'strings.json "{k}": the English fills {ph(en)}, {languages.LANGS[lang]["name"]} {ph(other)}')
            if "仪表盘" in (row.get("zh") or ""):
                err("S11", f'strings.json "{k}": 仪表盘 — the dashboard is 看板 (NAMES.md, 2026-11-24)')
            for pat, why in VOICE:
                m = re.search(pat, en)
                if m:
                    err("S8", f'strings.json "{k}": "{en[:80]}" — {why} ({m.group(0)!r}). The page talks '
                              "about your money, never about itself (DESIGN.md §5b).")
                    break
        # The table only holds what goes through it: a sentence typed straight into the page code
        # shows in English on the Chinese page, and nothing above sees it (2026-12-06: three
        # summary lines and a sources table had been, unseen only because their elements were gone).
        # Every string literal in the script and every text node in markup with no data-t is
        # read; a literal that is data, never shown, says so on its line ("S11:").
        in_script = False
        for no, ln in enumerate(code.split("\n"), 1):
            if "<script" in ln:
                in_script = True
            if "</script>" in ln:
                in_script = False
            if not in_script or "S11:" in ln:
                continue
            for s in line_literals(ln):
                w = english_words(s)
                if w:
                    err("S11", f'template line {no}: "{s[:70]}" — English typed into the page code ({w!r}); '
                               "the Chinese page would show it as is. Put the sentence in strings.json and read it with T().")
        for m in re.finditer(r"<(\w+)([^<>]*)>([^<>]+)<", html):
            w = None if "data-t" in m.group(2) else english_words(m.group(3))
            if w:
                err("S11", f'template line {html[:m.start()].count(chr(10)) + 1}: "{m.group(3).strip()[:70]}" — '
                           f"markup text with no data-t ({w!r}); the Chinese page would show it in English.")

        # The other tables of words — the panel's and the setup's (strings.py), the categories'
        # names (categories.py), the settings' names (settings.py) — hold to the same: every full
        # language, no language languages.py lacks, the English placeholders.
        tables = []
        try:
            sys.path.insert(0, os.path.join(root, ".claude", "skills", "local-app", "scripts"))
            import importlib
            import strings as strings_
            import categories as categories_
            import settings as settings_
            for mod in (strings_, categories_, settings_):
                importlib.reload(mod)
            tables += [("strings.py", strings_.S), ("strings.py", strings_.W)]
            names = {c: n for c, n, *_ in categories_.TABLE}
            tables.append(("categories.py", {c: {"en": n, **{l: t.get(c) for l, t in categories_.LABELS.items() if t.get(c)}}
                                             for c, n in names.items()}))
            for r in settings_.TABLE:
                tables.append(("settings.py", {r["key"] + ".name": r["name"], r["key"] + ".why": r["why"]}))
        except ImportError:
            pass
        for where, table in tables:
            for k, row in table.items():
                for lang in languages.CODES:
                    other = row.get(lang)
                    if other is None:
                        if lang in languages.full():
                            err("S11", f'{where} "{k}" has no {languages.LANGS[lang]["name"]}')
                    elif not languages.same_placeholders(k, row.get("en") or "", other):
                        err("S11", f'{where} "{k}": {languages.LANGS[lang]["name"]} fills other placeholders than the English')
                for lang in sorted(set(row) - set(languages.CODES)):
                    err("S11", f'{where} "{k}" is written in "{lang}", which languages.py does not have')
        for lang in languages.CODES:
            if lang not in languages.full():
                n = len(languages.gaps(strs, lang))
                note("S11", f"{languages.LANGS[lang]['name']} is a draft: {len(strs) - n} of {len(strs)} page strings "
                            + ("written; the rest show in English" if n else "written, all of them")
                            + ", and it is not in the language list until languages.py marks it full")

        # A page asks what a language's row says, never which language it is: `LANG === "zh"`
        # was how the page held two languages, and a third would have needed every one of those
        # branches again (2026-12-06). The dashboard, the panel and the setup, and the scripts
        # behind them, are read for a comparison with a language's code.
        branch = re.compile(r"""\b(?:LANG|lang)\s*[!=]==?\s*["'][a-z]{2,3}(?:-[A-Za-z]+)?["']|["'][a-z]{2,3}(?:-[A-Za-z]+)?["']\s*[!=]==?\s*(?:LANG|lang)\b""")
        readers = [tpl, os.path.join(root, "templates", "panel", "panel.html"), os.path.join(root, "templates", "panel", "setup.html"),
                   os.path.join(root, "app.py")]
        for d in ("local-app", "update-dashboard", "setup"):
            sd = os.path.join(root, ".claude", "skills", d, "scripts")
            if os.path.isdir(sd):
                readers += [os.path.join(sd, f) for f in sorted(os.listdir(sd)) if f.endswith(".py")]
        for f in readers:
            if not os.path.exists(f):
                continue
            for no, ln in enumerate(open(f, encoding="utf-8").read().split("\n"), 1):
                m = branch.search(ln)
                if m:
                    err("S11", f"{os.path.relpath(f, root)} line {no}: {m.group(0)!r} — code that asks which language it "
                               "is; read the language's row (languages.py) or a string instead (DESIGN.md §5b″)")

        # Keys reached by a computed name (T("nav." + k)) are not seen here, so an unused key is a note.
        unused = sorted(k for k in strs if k not in used)
        if unused:
            note("S11", f"{len(unused)} key(s) in strings.json are not read by name in the page "
                        f"(some are reached by a computed name): {', '.join(unused[:8])}" + (" …" if len(unused) > 8 else ""))

        # -- S12 nothing technical in Settings; every agreement in PRIVACY.md (2026-11-29) ----
        # A switch says what it does in one plain sentence; who receives a request, the internet
        # address and the counting schedule are written only in PRIVACY.md / PRIVACY.zh.md, which
        # About FIRE Toad, Software Update and AI assist link to. AI assist may name the companies: choosing one is
        # the setting.
        for k, row in strs.items():
            if not k.startswith(("set.about.", "set.update.", "set.ai.", "set.privacy.")):
                continue
            for lang in languages.CODES:
                m = re.search(TECH, (row or {}).get(lang) or "", re.I)
                if m:
                    err("S12", f'strings.json "{k}" ({lang}): {m.group(0)!r} — Settings says what a switch does in '
                               "plain words; who receives what, and when, is written only in PRIVACY.md (DESIGN.md Settings).")
                    break

    # -- S13 no currency named as home in the page's code (the multi-currency plan, 2026-12-06) --
    # The home currency is profile.json's `home`, which reaches the page as HOME; a "CAD" typed
    # into the page code or into rebuild.py is a total that silently stops being right the day a
    # workspace's home is another currency (a balance compared with "CAD", a figure labelled it).
    # A currency named as data -- a sign in the SIGNS table, an account id's suffix -- is not a
    # quoted literal and is not read here. The literals are read the way each language reads them
    # (line_literals for the page, Python's own tokenizer for rebuild.py), so a "//" inside a URL
    # or a "#" inside a string hides nothing after it, and a `CAD` in backticks counts too.
    if is_main and os.path.exists(tpl):
        rb = os.path.join(root, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py")
        hits = [("template", no) for no, ln in enumerate(code.split("\n"), 1) if "CAD" in line_literals(ln)]
        if os.path.exists(rb):
            import ast, io, tokenize
            with open(rb, encoding="utf-8") as f:
                for t in tokenize.generate_tokens(io.StringIO(f.read()).readline):
                    if t.type == tokenize.STRING and "CAD" in t.string:
                        try:
                            if ast.literal_eval(t.string) == "CAD":
                                hits.append(("rebuild.py", t.start[0]))
                        except (ValueError, SyntaxError):
                            pass                      # an f-string: built, not typed
        for where, no in hits:
            err("S13", f'{where} line {no}: "CAD" typed into the code — the home currency is HOME on the page and '
                       'd["rates"].home in rebuild.py (profile.json `home`, money.py)')

    # -- S14 the pictures of the app are taken from the page as it is (2026-12-07) --------
    # The website's top picture went unretaken from 1.2.0 to 1.6.0 because nothing asked for it.
    # Only in the tool's own repository: a user's workspace gets tools/demo.py from the sync but
    # never docs/screens/, and its page is built from its own data. A note at the page level, since
    # a page change between releases is normal, and an error before a release.
    if (is_main and os.path.isdir(os.path.join(root, "docs", "screens"))
            and os.path.exists(os.path.join(root, "tools", "demo.py"))):
        stamp = os.path.join(root, SCREEN_STAMP)
        try:
            made = json.load(open(stamp, encoding="utf-8")).get("fingerprint")
        except (OSError, ValueError):
            made = None
        if made != screens_fingerprint(root):
            (err if RELEASE else note)("S14", "the pictures in docs/screens/ were taken from an older page — "
                                       "retake them: python3 tools/demo.py . --shots-only")

    # -- S15 every change the page makes goes through the app, by one door (2026-12-16) ------
    # The page is the app's screen and may change data, but only by asking the app (CLAUDE.md, "What
    # the chat can change"): one POST in appPost, one way back to what the files say in appRefresh,
    # and one test of whether the app serves the page. Until 2026-12-16 each button wrote its own
    # request and its own reload, and the test was written out seven times; a second copy is where
    # the next change goes stale (DESIGN.md, "Changing data from the page").
    if is_main and os.path.exists(tpl):
        for what, pat, door in (('a POST', r'method:\s*"POST"', "appPost"),
                                ("location.reload()", r'location\.reload\(', "appRefresh"),
                                ("the served-by-app test", r'\\/t\\/\[\^/\]\+\\/', "servedByApp")):
            n = len(re.findall(pat, code))
            if n != 1:
                err("S15", f"{what} is written {n} times in the page code; it belongs in {door} alone, "
                           "and every change the page makes goes through it (DESIGN.md, Changing data from the page)")

    # -- §5b one fact per line, no "·" chains -------------------------------
    for line, s in js_strings(src):
        if re.search(r'<[a-z/]', s) or "class=" in s:
            continue        # markup template, not a sentence shown to the reader
        if s.count("·") >= 2 and len(s) > 45:
            note("W1", f'line {line}: "{s[:88]}" — {s.count("·")} "·" in one string. '
                       "Fine for a list of account names, wrong for a chain of facts (§5b).")
    for m in re.finditer(r'(hoverable|showTip)\s*\([^;]{0,400}?·', src, re.S):
        warn("W2", f"line {src[:m.start()].count(chr(10))+1}: a tooltip built with "
                   f"{m.group(1)}() contains '·'. §5 puts one fact per line with <br>.")
    return F

# S12: what Settings must not say, because PRIVACY.md says it (2026-11-29)
TECH = (r"GitHub|GoatCounter|internet address|adresse internet|\bIP\b|网络地址|once a day|each week|each month|"
        r"une fois par jour|chaque semaine|chaque mois|"
        r"每天一次|每天记一次|每周|每月第一次|category names|类别的名称|类别名")

# ---------------------------------------------------------------- output
def main(argv):
    global RELEASE
    v = "-v" in argv or "--verbose" in argv
    RELEASE = "--release" in argv
    argv = [a for a in argv if not a.startswith("-")]
    if not argv:
        print(__doc__); return 2
    worst = 0
    for path in argv:
        if not os.path.exists(path):
            print(f"missing: {path}"); worst = 2; continue
        if render(f"design — {os.path.basename(path)}", check(path), v):
            worst = max(worst, 1)
    return worst

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
