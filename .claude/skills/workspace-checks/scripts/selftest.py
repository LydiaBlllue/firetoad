#!/usr/bin/env python3
"""Break things on purpose, and check the linters notice.

WHY. The linters are the bottom layer of this workspace: everything above them is prose someone
has to read and follow, and they are the only part that is enforced. Nothing was watching THEM.
On 2026-09-08 that cost two bugs in one afternoon, both silent:

  · check_design' S4 rule walked a hardcoded "skills/" folder to resolve bare filenames. The
    skills moved to .claude/skills/ and the rule started failing every path it was meant to check.
  · hook.py found the workspace by counting "..", so one extra directory level made ROOT point at
    .claude/. It linted a folder with no data in it, reported three ledgers "missing", exited 0,
    and went on saying everything passed.

The second is the one that matters: a checker that has stopped checking and still says OK is worse
than no checker. So each case below plants a specific fault in a COPY of the workspace and asserts
that a specific rule fires. The copy matters -- the manual version of this ran against live files
with backups, one mistake away from being the fault it was testing for.

    selftest.py [root]
"""
import sys, os, re, csv, json, shutil, tempfile, subprocess, datetime, hashlib, time
os.environ["FIRETOAD_OFFLINE"] = "1"   # the app is started many times here: never a request to GitHub (updates.py)
os.environ["PYTHONIOENCODING"] = "utf-8"   # every checker started here writes its ✗ in UTF-8, as it is read (Windows: its code page)

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "update-dashboard", "scripts"))
import layout  # where each findata file lives (schema 6)
import rebuild  # how a built page carries its constants (rebuild.baked)

HERE = os.path.dirname(os.path.abspath(__file__))


def stage(root, dst):
    """A minimal but complete copy. archive/ is reproduced as empty files: D14 reads the NAMES
    to check tags, and the real folder is megabytes of statement PDFs and screenshots."""
    # docs/ comes too: README links to docs/pipeline.svg and friends, and S4 checks that every
    # path README hands the reader resolves. Leaving it out gave every staged copy three phantom
    # S4 errors, which nobody saw because the baseline guard was broken (2026-09-09).
    # templates/ too: T1 rebuilds the pages from it and compares.
    # tools/ too: README hands the reader `tools/sync.py`, and S4 resolves every such path.
    # .private/ too, when it exists: a user's README may name its deny list and S4 resolves it.
    # build/ too (2026-11-06): the local-app skill hands the reader build/build.py, and S4 resolves it;
    # its work/ and the dist/ beside it are not copied (they are not the tool).
    for d in ("findata", "dashboards", "docs", "templates", "tools", ".private", "build"):
        if os.path.isdir(os.path.join(root, d)):
            shutil.copytree(os.path.join(root, d), os.path.join(dst, d),
                            ignore=shutil.ignore_patterns("work", "pyi", "__pycache__") if d == "build" else None)
    # .claude/ has to come too: S4 resolves the script paths README points at, and without it
    # every baseline run failed on paths that are perfectly fine in the real workspace.
    shutil.copytree(os.path.join(root, ".claude"), os.path.join(dst, ".claude"))
    # USER.md is optional (a workspace may not have written one yet); README names it.
    # .gitignore too: S4 exempts the files a user writes and the tool deliberately does not ship
    # (setup-answers.json), and it learns which those are from there (2026-09-13).
    # LICENSE, CHANGELOG.md, RELEASE-ROADMAP.md, CONTRIBUTING.md, SECURITY.md and PRIVACY(.zh).md: README links to them,
    # and S4 resolves every link.
    # app.py too (2026-11-06): the local-app skill hands the reader `python3 app.py`, and S4 resolves it.
    for f in ("CLAUDE.md", "DESIGN.md", "FINANCE.md", "README.md", "USER.md", ".gitignore", "LICENSE", "CHANGELOG.md", "RELEASE-ROADMAP.md",
              "CONTRIBUTING.md", "SECURITY.md", "PRIVACY.md", "PRIVACY.zh.md", "app.py"):
        if os.path.exists(os.path.join(root, f)):
            shutil.copy2(os.path.join(root, f), dst)
    # README names these folders in prose and S4 checks that every path it hands the reader
    # resolves, so the copy has to have them or the baseline fails on paths that are fine.
    # Empty: what is waiting in the real inbox is not this copy's. One statement named so preflight
    # could not place it stopped every update the selftest ran (2026-11).
    os.makedirs(os.path.join(dst, "inbox"))
    os.makedirs(os.path.join(dst, "archive"))
    for f in os.listdir(os.path.join(root, "archive")):
        open(os.path.join(dst, "archive", f), "w", encoding="utf-8").close()


def checker(cwd, script):
    """A checker for the folder `cwd`: the folder's own copy when it has one, as the chat runs it.
    A checker reads templates/ from its own tool (layout.tool_dir), so a fault planted in a staged
    copy's templates is seen only by the copy's checker (2026-12-12)."""
    own = os.path.join(cwd, ".claude", "skills", "workspace-checks", "scripts", script)
    return own if os.path.exists(own) else os.path.join(HERE, script)


def run(script, args, cwd):
    p = subprocess.run([sys.executable, checker(cwd, script)] + args,
                       cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    return p.stdout + p.stderr


def fired(out, rule):
    return any(re.match(r"\s*[✗⚠]\s*\[" + rule + r"\]", l) for l in out.splitlines())


def rules_seen(out):
    return set(re.findall(r"[✗⚠·]\s*\[([A-Z]\d+)\]", out))


# --- the faults, each one a mistake that has really happened or really could -------------
def m_readme_path(r):
    edit(r, "README.md", lambda s: s.replace("(docs/how-it-works.md)", "(docs/how-it-works_MOVED.md)"))
def m_design_pages(r):
    # The Stay on track row's first page swapped for one that does not exist, whatever the row lists.
    edit(r, "DESIGN.md", lambda s: re.sub(r"(\| Stay on track \| )[^·|]+·", r"\1Insights ·", s, count=1))
def m_hand_card(r):
    # a stat card written by hand beside StatCard: the copy that drifts
    edit(r, main_dash(r), lambda s: s.replace('StatCard(T("trends.total_spent_label", {span: yrSpan(viewYear, spendMonths)}), numx(fmt(spent), [], T("trends.total_spent_note")))',
         "'<div class=\"card\"><div class=\"lab\">Spent</div><div class=\"big num\">'+fmt(spent)+'</div></div>'", 1))
def m_nav_orphan(r):
    edit(r, main_dash(r),
         lambda s: s.replace('<section data-pg="acct" hidden>', '<section data-pg="acctX" hidden>'))
def m_spending_row(r):
    p = layout.path(r, "spending.csv")
    lines = open(p, encoding="utf-8").read().splitlines(True)
    open(p, "w", encoding="utf-8").writelines(lines[:-1])
def m_funds_drift(r):
    edit_json(r, layout.rel("funds.json"), lambda d: d["plan"].__setitem__("everyday", 9999))
def m_fund_no_account(r):
    # A fund on an account the register does not have: money the page would show that is nowhere.
    edit_json(r, layout.rel("funds.json"), lambda d: d.__setitem__("funds",
              [{"key": "trip", "name": "Trip", "goal": 3000, "account": "nope", "saved": {"amount": 100, "asof": "2026-09-26"}}]))
def m_fund_flow_nowhere(r):
    # A saving flow sent to a name that is no fund and no account leaves the plan for nowhere.
    edit_json(r, layout.rel("funds.json"), lambda d: d["plan"]["flows"].append(
              {"key": "x", "kind": "saving", "name": "Somewhere", "amount": 10, "to": "nowhere"}))
def m_banks_drift(r):
    # A bank marked confirmed on the page that the tool's table does not confirm.
    edit(r, "docs/banks.md", lambda t: t.replace("| [Scotiabank](#scotiabank) | — | ○ |", "| [Scotiabank](#scotiabank) | — | ✓ |", 1))
def m_acct_drift(r):
    edit_json(r, layout.rel("accounts.json"), lambda d: d["accounts"][0].__setitem__("balance", 1.0))
def m_bad_cover(r):
    edit_json(r, layout.rel("accounts.json"),
              lambda d: d["documents"][0].__setitem__("covers", ["nope"]))
def m_submitted_orphan(r):
    edit_json(r, layout.rel("accounts.json"),
              lambda d: d["documents"][1].__setitem__("key", "Renamed 999"))
def m_sources_literal(r):
    edit(r, main_dash(r),
         lambda s: s.replace("SOURCES = ACCT.documents", "SOURCES = [] || ACCT.documents"))
def m_finance_restate(r):
    # A figure of today's written into FINANCE.md's prose, as net worth was four times before
    # 2026-09-08. Planted under the first section's heading, so any FINANCE.md takes it.
    edit(r, "FINANCE.md", lambda s: re.sub(r"^(## 1\..*\n)", r"\1\nNet worth $1,234,567.\n", s, count=1, flags=re.M))
def m_figures_by_hand(r):
    # dashboards/figures.md is built with the page; a value typed into it is T1's (2026-12-15)
    edit(r, "dashboards/figures.md",
         lambda s: re.sub(r"(^\| net_worth \|[^|]*\|)[^|]*\|", r"\1 $1 |", s, count=1, flags=re.M))
# The 2026-09-09 markers. Each of these used to be a Chinese phrase inside prose, so a reword or
# a translation switched the check off without a word. A missing marker must WARN, not pass.
def m_pages_marker_wrong(r):
    edit(r, "DESIGN.md",
         lambda s: re.sub(r"(LINT:PAGES pages=)(\d+)", lambda m: m.group(1) + "99", s, count=1))
def m_pages_marker_gone(r):
    edit(r, "DESIGN.md", lambda s: s.replace("LINT:PAGES", "LINT-PAGES-was-here", 1))
def nav_doc(r):
    """The English document that carries LINT:NAV: docs/how-it-works.md in the tool since
    2026-12-30, README.md in a user's folder written before."""
    for name in ("README.md", "docs/how-it-works.md"):
        p = os.path.join(r, name)
        if os.path.exists(p) and "LINT:NAV" in open(p, encoding="utf-8").read():
            return name
    raise AssertionError("no English document carries LINT:NAV")
def m_nav_marker_wrong(r):
    edit(r, nav_doc(r),
         lambda s: re.sub(r"(LINT:NAV main=)(\d+)", lambda m: m.group(1) + "99", s, count=1))
def m_nav_marker_gone(r):
    edit(r, nav_doc(r), lambda s: s.replace("LINT:NAV", "LINT-NAV-was-here", 1))
def m_readme_sidebar(r):
    # the "·" list under the marker is what a reader is shown; it has to match the real sidebar
    edit(r, nav_doc(r),
         lambda s: s.replace(" · Set a goal · Stay on track · ", " · Set a goal · Stay on trackk · ", 1))

def m_zh_guide_figure(r):
    # Creates the file when the tree has none, so the same fault can be planted in the private
    # workspace (no guide) and in the public one (guide present).
    p = os.path.join(r, "docs", "zh", "with-claude.md")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    old = open(p, encoding="utf-8").read() if os.path.exists(p) else "# guide\n"
    open(p, "w", encoding="utf-8").write(old + "\n\u6bcf\u6708\u6295\u8d44 $700\u3002\n")

def m_chain_break(r):
    p = layout.path(r, "chequing.csv")
    lines = open(p, encoding="utf-8").read().splitlines(True)
    c = lines[3].split(","); c[3] = "99999.99"
    lines[3] = ",".join(c)
    open(p, "w", encoding="utf-8").writelines(lines)
def m_foreign_internal(r):
    edit_json(r, layout.rel("foreign.json"), lambda d: d.__setitem__("total", 1.0))
def m_foreign_no_currency(r):
    # Money abroad that does not say its currency: the rebuild valued it at nothing and the
    # accounts at face value (the multi-currency review, 2026-12-07). Its total still adds up.
    def f(d):
        d.update(currency=None, total=100.0)
        d["accounts"] = [{"inst": "Planted bank", "name": "Cash abroad", "type": "cash", "value": 100.0}]
    edit_json(r, layout.rel("foreign.json"), f)
def m_foreign_vs_dash(r):
    # "foreign.json moved but the dashboard did not" -- planted whether or not the workspace has any
    # foreign account. With none (the public build), a row the dashboard has never seen is the
    # same fault; indexing accounts[0] used to crash here (2026-09-09).
    def f(d):
        d["asof"] = "2020-01-01"
        if d["accounts"]:
            d["accounts"][0]["value"] = 1.0
        else:
            d["accounts"].append({"name": "Planted account", "type": "cash", "value": 1.0,
                                  "inst": "Test bank", "asof": "2020-01-01"})
        d["total"] = round(sum(a["value"] for a in d["accounts"]), 2)
    edit_json(r, layout.rel("foreign.json"), f)
def m_brand_half_renamed(r):
    # The real 2026-09-09 fault: profile.json was renamed and only the main dashboard followed;
    # the investment page kept the old brand. Since the two pages became one (2026-09-10) the
    # same disease is the page not following profile.json at all.
    edit_json(r, layout.rel("profile.json"), lambda d: d.__setitem__("user", "Renamed User"))


def m_readme_image_gone(r):
    # The README's hero and pipeline diagram are handed over by <img>/![](), which the backtick
    # sweep never looked at; a broken hero is the first thing a visitor sees (2026-09-09).
    for pat in ("docs/hero.png", "docs/pipeline.svg"):
        f = os.path.join(r, pat)
        if os.path.exists(f):
            os.remove(f)
            return
    raise AssertionError("no README image to remove")


# The skill docs are what the model reads before it touches anything, and nothing checked them:
# on 2026-09-13 the import skill still named `dashboards/ly_finance_dashboard.html` three days
# after the rename, and the checks skill said "fifteen" faults when the table held 42.
def m_skill_path(r):
    # Not the `ly_` name itself: a user's workspace may still have that page, and S4 accepts it.
    edit(r, ".claude/skills/setup/SKILL.md",
         lambda s: s.replace("dashboards/finance_dashboard.html", "dashboards/spending_dashboard.html", 1))

def m_skill_faults(r):
    edit(r, ".claude/skills/workspace-checks/SKILL.md",
         lambda s: re.sub(r'LINT:FAULTS n=\d+', 'LINT:FAULTS n=15', s, count=1))


# Schema 4 (2026-09-10): the register's five axes. Two faults the model makes possible and the
# checker has to catch before anything reads them.
def m_axes_illegal(r):
    # A liability given a role: the by-purpose card would count what is owed as if it were owned.
    edit_json(r, layout.rel("accounts.json"),
              lambda d: next(a for a in d["accounts"] if a.get("side") == "liability").__setitem__("role", "grow"))
def m_stated_no_asof(r):
    # A home typed in with no date: the one number nothing can re-derive, and nobody knows how old.
    def f(d):
        d["accounts"].append({"inst": "Land registry", "id": "\u2014", "name": "Home", "kind": "Property",
                              "cur": "CAD", "balance": 400000, "asof": None, "src": "none",
                              "side": "asset", "role": "none", "reach": "locked", "value": "stated",
                              "ledger": None, "feeds": "", "key": "home"})
    edit_json(r, layout.rel("accounts.json"), f)
def m_typed_as_statement(r):
    # A balance typed at setup, with no statement behind it, valued as if a statement said it:
    # the page would claim a source nothing can re-derive (2026-11-29, setup with no statement).
    def f(d):
        d["accounts"].append({"inst": "Typed bank", "id": "\u2014", "name": "Typed savings", "kind": "Savings",
                              "cur": "CAD", "balance": 100.0, "asof": "2026-11-01", "src": "banks.json",
                              "side": "asset", "role": "buffer", "reach": "today", "value": "statement",
                              "ledger": None, "feeds": "", "key": "typed-savings"})
    edit_json(r, layout.rel("accounts.json"), f)
    edit_json(r, layout.rel("banks.json"), lambda d: d["assets"].append(
        {"inst": "Typed bank", "account": "Typed savings", "balance": 100.0, "currency": "CAD", "asof": "2026-11-01"}))
def m_typed_beside_statement(r):
    # The first statement of a typed account filed as a new account beside it: one bank, one kind,
    # a typed row and a statement's row — the same money counted twice (2026-11-29).
    twin = {}
    def f(d):
        twin.update(next(a for a in d["accounts"] if a.get("value") == "statement" and a.get("src") == "banks.json"
                         and a.get("side") == "asset"))
        d["accounts"].append({"inst": twin["inst"], "id": "\u2014", "name": "Typed account", "kind": twin["kind"],
                              "cur": "CAD", "balance": 100.0, "asof": "2026-11-01", "src": "banks.json",
                              "side": "asset", "role": "buffer", "reach": "today", "value": "stated",
                              "ledger": None, "feeds": "", "key": "typed-account"})
    edit_json(r, layout.rel("accounts.json"), f)
    edit_json(r, layout.rel("banks.json"), lambda d: d["assets"].append(
        {"inst": twin["inst"], "account": "Typed account", "balance": 100.0, "currency": "CAD", "asof": "2026-11-01"}))
def with_loan(d):
    """The money-lent faults need a loan to break. A workspace with none (the demo user lends
    nobody anything since 2026-11-03) gets one that checks clean first: agreed $500 on a date,
    nothing back since, so what is owed is $500."""
    if not any(a.get("role") == "owed" for a in d["accounts"]):
        d["accounts"].append({"inst": "Owed to you", "id": "—", "name": "Alex", "kind": "Lent", "cur": "CAD",
                              "balance": 500.0, "asof": "2026-03-01", "src": None, "side": "asset", "role": "owed",
                              "reach": "lent", "value": "stated", "ledger": None, "feeds": "", "key": "loan-alex",
                              "agreed": {"amount": 500.0, "asof": "2026-03-01"}, "names": ["ALEX EXAMPLE"]})
    return d
def m_loan_axes(r):
    # Money lent left on the "today" row: it would be counted as cash you can spend.
    def f(d):
        with_loan(d)
        for a in d["accounts"]:
            if a.get("role") == "owed":
                a["reach"] = "today"
    edit_json(r, layout.rel("accounts.json"), f)
def m_loan_copy(r):
    # A loan's balance typed over by hand: the register says one thing, agreed less repaid another.
    def f(d):
        with_loan(d)
        for a in d["accounts"]:
            if a.get("role") == "owed":
                a["balance"] = round(float(a["balance"]) + 250, 2)
    edit_json(r, layout.rel("accounts.json"), f)
def m_loan_overpaid(r):
    # An agreed amount set too low: more has come back than was ever owed.
    def f(d):
        with_loan(d)
        for a in d["accounts"]:
            if a.get("role") == "owed":
                a["agreed"]["amount"] = -1000.0
                a["balance"] = -1500.0
    edit_json(r, layout.rel("accounts.json"), f)
def m_committed_missing(r):
    # A car loan declared in the plan that no ledger ever shows: the waterfall would carry a
    # payment that is a story, not a fact. D21 looks in the cash-flow ledgers; with none there
    # is nowhere for the payment to be missing from.
    acc = json.load(open(layout.path(r, "accounts.json"), encoding="utf-8"))["accounts"]
    assert any(a.get("ledger") and "Cash flow" in (a.get("feeds") or "") for a in acc), "no cash-flow ledger"
    def f(d):
        d["plan"]["flows"].append({"key": "car", "kind": "committed", "name": "Car loan",
                                   "amount": 410, "until": "2029-06", "afterFire": "drop"})
    edit_json(r, layout.rel("funds.json"), f)
def _hold_euros(r):
    # The demo holds nothing but Canadian dollars (its US-dollar rates are only for the benchmark),
    # so a currency is planted first: a euro account abroad, the way foreign.json carries one.
    def f(d):
        d.update(currency="EUR", symbol="€", total=100.0)
        d["accounts"] = [{"inst": "Planted bank", "name": "Euro cash", "type": "cash", "value": 100.0}]
    edit_json(r, layout.rel("foreign.json"), f)
def m_fx_stale(r):
    # A rate months older than the statements around it. The demo is judged against its own
    # newest data rather than the calendar (so a clone checks clean), and that clock must still
    # see a rate that rotted inside it.
    _hold_euros(r)
    edit_json(r, layout.rel("rates.json"), lambda d: d["rates"].__setitem__("EUR", [["2026-06-01", 1.5, "user"]]))
def m_rate_missing(r):
    # A currency held with no rate at all counts as nothing in every total: never 1, and said.
    _hold_euros(r)
# The setup's data guard (setup/scripts/guard.py). Runner kind "guard": the mutation makes the
# staged copy a git checkout with a remote, the way a clone of the public repository is, lets the
# setup's own step write .gitignore and the hook, and then tries to commit. The demo's profile has
# to go through (a guard that refuses everything would also "fire"); the user's has to be refused.
def m_guard_data(r):
    g = lambda *a: subprocess.run(["git", "-C", r, "-c", "user.name=Emma Roy", "-c", "user.email=emma@example.com", *a],
                                  capture_output=True, encoding="utf-8", errors="replace")
    g("init", "-q"); g("remote", "add", "origin", "https://github.com/example/firetoad.git")
    sys.path.insert(0, os.path.join(r, ".claude", "skills", "setup", "scripts"))
    import importlib
    import scaffold
    importlib.reload(scaffold)
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        scaffold.keep_private(r, "2026-11-01")
    if "findata/" not in open(os.path.join(r, ".gitignore"), encoding="utf-8").read().splitlines():
        return "setup did not add findata/ to .gitignore"
    prof = layout.rel("profile.json")
    g("add", "-f", prof)
    c = g("commit", "-q", "-m", "demo")
    if c.returncode != 0:
        return "the demo's own profile was refused too:\n" + c.stdout + c.stderr
    edit_json(r, prof, lambda d: d.pop("demo"))
    g("add", "-f", prof)
    c = g("commit", "-q", "-m", "mine")
    return c.stdout + c.stderr + ("" if c.returncode else "\n(committed — nothing refused it)")
# The parsers (update-dashboard/parsers). A fixture is one of the demo user's own statements
# rendered back into the text shape the real one has (tools/fixtures.py); the fault is a
# statement whose printed total disagrees with its rows — the parser has to say so, not
# "reconciled". Runner kind "parse": it generates the fixtures into the staged copy and runs
# parse.py on the tampered one.
def m_parse_tampered(r):
    return ("rbc_visa", "bmo_mastercard")   # whichever card the demo has; the runner does the rest
def m_class_missing(r):
    # A fund bought since anyone said what it holds, and one no starter list can say: a balanced
    # fund holds several kinds, so the asset-type split would file it nowhere.
    edit(r, layout.rel("holdings_latest.csv"), lambda s: s.replace("XAW", "VGRO"))
def m_class_unknown(r):
    # A kind of asset the page has no slice for.
    edit_json(r, layout.rel("rules.json"), lambda d: d["assetClass"].__setitem__(next(iter(d["assetClass"])), "property"))
def m_bench_other(r):
    # The user names another fund and the prices on file are still the old one's: the
    # Performance page would compare against a fund nobody chose any more.
    edit_json(r, layout.rel("rules.json"), lambda d: d["benchmark"].__setitem__("symbol", "XEQT"))
def m_prices_stale(r):
    # A fetch that failed for months: the prices stop well before the newest snapshot.
    assert json.load(open(layout.path(r, "rules.json"), encoding="utf-8")).get("benchmark"), "no benchmark"
    assert json.load(open(layout.path(r, "investment_history.json"), encoding="utf-8"))["snapshots"], "no holdings snapshot"
    edit_json(r, layout.rel("prices.json"), lambda d: d["benchmark"].__setitem__("series", d["benchmark"]["series"][:5]))
def m_returns_gap(r):
    # A year lost from the middle of the history: the backtest would run 1973 straight into 1975.
    edit_json(r, layout.rel("returns.json"), lambda d: d["years"].pop(len(d["years"]) // 2))
def m_rules_drift(r):
    # rules.json is the strategy; the page copies it. The copy going stale means the page groups
    # the portfolio by rules nobody chose any more.
    edit_json(r, layout.rel("rules.json"), lambda d: d.__setitem__("maxHoldings", 99))


def m_template_dirty(r):
    # Somebody's data typed into the template -- the one place that must hold nobody's.
    edit(r, "templates/dashboards/finance_dashboard.html",
         lambda s: s.replace("let IMPORT_DAY = 0;", "let IMPORT_DAY = 26;", 1))


def m_built_by_hand(r):
    # dashboards/ edited in place instead of rebuilt from the template: the build no longer equals
    # template + findata, which is exactly how a hand-typed constant used to slip in.
    edit(r, main_dash(r),
         lambda s: s.replace("</title>", "</title><!-- edited by hand -->", 1))


def m_filed_ghost(r):
    # A month filed for a document that does not exist: a claim with no evidence behind it.
    edit_json(r, layout.rel("filings.json"), lambda d: d["filed"].__setitem__("Ghost statement", ["2026-01"]))


# A refund is a negative spending row that has to give back a purchase on the same card (D24,
# FINANCE.md §3c). Each of these is a credit counted as a refund when it is not one.
def plant_refund(r, row):
    """Append one refund row against the last purchase in spending.csv: `row(last)` returns
    (amount, category, note) for it."""
    p = layout.path(r, "spending.csv")
    last = [x for x in csv.DictReader(open(p, encoding="utf-8")) if float(x["amount"]) > 0][-1]
    amount, category, note = row(last)
    open(p, "a", encoding="utf-8").write(f"{last['date']},{amount:.2f},{last['currency']},{category},\"{note}\"\n")
def m_dup_across(r):
    """One purchase written again under the account's other statement -- the overlap a merge
    that forgot the statement tag would leave."""
    p = layout.path(r, "spending.csv")
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    tag = lambda x: re.search(r'\[([A-Z0-9]+)/(\d{8})\]\s*$', x["note"])
    for x in rows:
        m = tag(x)
        other = next((tag(y).group(2) for y in rows if tag(y) and tag(y).group(1) == m.group(1)
                      and tag(y).group(2) != m.group(2)), None) if m else None
        if other:
            note = x["note"][:m.start(2)] + other + x["note"][m.end(2):]
            open(p, "a", encoding="utf-8").write(f"{x['date']},{x['amount']},{x['currency']},{x['category']},\"{note}\"\n")
            return
    raise AssertionError("no account with two statements in spending.csv")
def m_refund_of_nothing(r):
    plant_refund(r, lambda x: (-50, x["category"], "CASH BACK REWARD " + x["note"].rsplit(" ", 1)[-1]))
def m_refund_too_much(r):
    plant_refund(r, lambda x: (-float(x["amount"]) - 99999, x["category"], x["note"]))
def m_refund_wrong_category(r):
    plant_refund(r, lambda x: (-0.01, "Other" if x["category"] != "Other" else "Grocery", x["note"]))


def edit(r, rel, fn):
    p = os.path.join(r, rel)
    s = open(p, encoding="utf-8").read()
    n = fn(s)
    assert n != s, f"mutation did nothing: {rel}"
    open(p, "w", encoding="utf-8").write(n)


def edit_json(r, rel, fn, must_change=True):
    p = os.path.join(r, rel)
    d = json.load(open(p, encoding="utf-8"))
    before = json.dumps(d, sort_keys=True)
    fn(d)
    # A mutation that changes nothing planted nothing -- a workspace with no loan has no loan to
    # misplace -- and the rule staying quiet would then read as a checker that stopped checking
    # (2026-10-29, on a card-only workspace). Like edit(), it says so instead.
    assert not must_change or json.dumps(d, sort_keys=True) != before, f"mutation did nothing: {rel}"
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


# check_render rules were never exercised here, which is why R5 could sit broken from the day it
# was written: its regex lived in a non-raw Python string, so \b became a backspace and it matched
# nothing while reporting "clean" (found 2026-09-09). Two cases now cover it. They cost about 11
# seconds each because they drive a real browser.
def m_cashflow_left_behind(r):
    open(os.path.join(r, "findata", "ledgers", "cashflow.json"), "w", encoding="utf-8").write('{"rows": []}\n')

def m_untyped_row(r):
    p = os.path.join(r, "findata", "ledgers", "chequing.csv")
    lines = open(p, encoding="utf-8").read().splitlines()
    for i, l in enumerate(lines):
        if ",Payroll," in l:
            lines[i] = l.replace(",Payroll,", ",,", 1); break
    else:
        raise AssertionError("no Payroll row to untype")
    open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")

def m_short_header(r):
    # A ledger written by setup before 2026-10-29: five columns named, seven carried.
    p = os.path.join(r, "findata", "ledgers", "chequing.csv")
    lines = open(p, encoding="utf-8").read().splitlines(True)
    assert lines and lines[0].startswith("date,description,amount,balance,statement,type")
    lines[0] = "date,description,amount,balance,statement\n"
    open(p, "w", encoding="utf-8").writelines(lines)

def m_exclude_left_behind(r):
    edit_json(r, "findata/register/rules.json",
              lambda d: d.__setitem__("exclude", {"accounts": ["FHSA"], "why": "said twice"}))

def m_alerts_left_behind(r):
    open(layout.path(r, "alerts.json"), "w", encoding="utf-8").write('{"alerts": []}\n')

def m_chequing_no_spend_tag(r):
    edit_json(r, layout.rel("accounts.json"), lambda d: [a.pop("spendTag", None) for a in d["accounts"] if a.get("ledger")])
def m_broker_gift_no_deposit(r):
    edit_json(r, layout.rel("plan.json"), lambda d: d.update(brokerGifts=[
        {"date": "2026-02-03", "amount": 12345.67, "currency": "CAD", "why": "planted"}]))
def m_string_no_zh(r):
    # A sentence added to the page in English only: the Chinese page would show English (S11).
    def f(t):
        d = json.loads(t); d["shell.hdr_net_worth"].pop("zh", None)
        return json.dumps(d, ensure_ascii=False, indent=1)
    edit(r, "templates/dashboards/strings.json", f)
def m_typed_english(r):
    # A sentence typed into the page code instead of strings.json: the Chinese page would show
    # it in English, and the table check never sees it (S11).
    edit(r, "templates/dashboards/finance_dashboard.html",
         lambda s: s.replace("""'<div class="empty">'+T("subs.empty")+'</div>'""",
                             """'<div class="empty">Nothing is missing</div>'""", 1))
def m_settings_technical(r):
    # A Settings sentence that names who receives a request: that belongs in PRIVACY.md (S12).
    def f(t):
        d = json.loads(t); d["set.about.count_why"]["en"] += " It goes to GoatCounter once a day."
        return json.dumps(d, ensure_ascii=False, indent=1)
    edit(r, "templates/dashboards/strings.json", f)
def m_home_typed(r):
    # The home currency typed into the page code instead of read from HOME: right for a Canadian
    # workspace, silently wrong for any other (S13).
    edit(r, "templates/dashboards/finance_dashboard.html",
         lambda s: s.replace('money2(g.v, HOME)', 'money2(g.v, "CAD")', 1))
def m_page_writes_alone(r):
    # A button that sends its own request and loads the page again, beside appPost (S15): the way
    # every change was made until 2026-12-16, five times over.
    edit(r, "templates/dashboards/finance_dashboard.html",
         lambda s: s.replace('appPost("api/month/skip", {month: m, undo: !!r}).then(appRefresh)',
                             'fetch("api/month/skip", {method: "POST", body: JSON.stringify({month: m})}).then(() => location.reload())', 1))
def m_screens_stale(r):
    # The pictures of the app taken, then the page changed and the release went out with the old
    # pictures on the website (S14, an error only at --release; 2026-12-07).
    sys.path.insert(0, HERE)
    from check_design import screens_fingerprint, SCREEN_STAMP
    with open(os.path.join(r, SCREEN_STAMP), "w", encoding="utf-8") as fh:
        json.dump({"fingerprint": screens_fingerprint(r)}, fh)
    edit(r, "templates/panel/panel.html", lambda s: s + "\n<!-- changed after the pictures -->\n")
def m_statement_edited(r):
    # a statement's opening typed over in statements.csv: it no longer meets the one before it,
    # nor its own rows — and the gaps, and the months they leave out, would follow it (1.4.0)
    p = layout.path(r, "statements.csv")
    rows = list(csv.DictReader(open(p, encoding="utf-8")))
    x = next(x for x in rows[1:] if x["opening"] and x["account"] == rows[0]["account"])
    x["opening"] = f"{float(x['opening']) + 100:.2f}"
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

def m_setting_out_of_range(r):
    # A return after inflation no setting allows, typed into the file past setting.py's own check.
    edit_json(r, layout.rel("plan.json"), lambda d: d.update(growth=50))
def m_skip_month_not_a_month(r):
    # A month left out typed by hand as "2026-6": it matches no month, so nothing is left out.
    edit_json(r, layout.rel("plan.json"), lambda d: d.setdefault("skipMonths", {}).update({"2026-6": "away"}))
def m_closed_account_with_rows_after(r):
    # An account marked closed on a day before its own ledger's last rows: typed into the register
    # past close_account.py's check, it would drop money the books still show moving.
    def f(d):
        a = next(x for x in d["accounts"] if x.get("ledger"))
        a["closed"] = "2000-01-01"
    edit_json(r, layout.rel("accounts.json"), f)
def m_until_not_a_month(r):
    # A document's last month typed as a day: live.py reads it as none, so the document would be
    # asked for every month again, without a word.
    def f(d):
        next(x for x in d["documents"] if (x.get("file") or "").lower().endswith(".pdf"))["until"] = "2026-08-20"
    edit_json(r, layout.rel("accounts.json"), f)
def m_pay_does_not_add_up(r):
    # A pay stub's breakdown edited so gross less the deductions is no longer net (schema 25):
    # the page would show a gross and deductions that do not make the pay that arrives.
    def f(d):
        inc = next(x for x in d["plan"]["flows"] if x.get("kind") == "income")
        per = float(inc.get("amount") or 4000) / 2
        inc["pay"] = [{"payer": "ACME PAYROLL", "every": "twice", "per": per, "gross": per + 900, "tax": 500,
                       "cpp": 200, "ei": 60, "pension": 0, "other": 0, "net": per, "from": "typed"}]
    edit_json(r, layout.rel("funds.json"), f)
def m_decision_no_default(r):
    # An empty queue (a user with nothing waiting) gets one item planted without its default;
    # this used to index [0] and crash the whole selftest in such a workspace (2026-09-10).
    def f(d):
        if d["decisions"]:
            d["decisions"][0].pop("default", None)
        else:
            d["decisions"].append({"added": "2026-09-01", "kind": "merchant", "status": "open",
                                   "what": "A merchant seen for the first time.", "source": "a statement, line 1"})
    edit_json(r, layout.rel("decisions.json"), f)

# S8 reads the template when there is one, so the fault is planted there. The old label is the
# real sentence the maintainer rejected on 2026-09-10.
def m_first_person(r):
    edit(r, "templates/dashboards/finance_dashboard.html",
         lambda s: s.replace('<div class="lab" data-t="trends.by_category">Spending by category</div>',
                             '<div class="lab">What I saw you spend on, by category</div>', 1))

def m_brand_mark_gone(r):
    edit(r, main_dash(r),
         lambda s: re.sub(r'<svg class="coin".*?</svg>', '', s, count=1, flags=re.S))

def m_render_nan(r):
    # Anchored on INVEST.netWorth, which every build has -- the first version broke a foreign
    # fund amount, which the public build does not have, so the mutation did nothing there.
    # DELETE the field rather than nulling it: `null + number` is a number in JavaScript, so
    # nulling it produced no visible damage at all. A missing field is also the real shape of the
    # 2026-09-08 fault this rule exists for -- something was renamed and the reader was left
    # looking at "undefined".
    edit(r, main_dash(r),
         lambda s: re.sub(r'"netWorth":\s*-?[\d.]+,\s*', '', s, count=1))
def m_render_fire_drift(r):
    # The page's own FIRE sum changed and fire.py not: twenty-six years of spending, not twenty-five.
    edit(r, main_dash(r), lambda s: s.replace("  const target = PLAN_BASE * 12 * 25;\n  return {target,", "  const target = PLAN_BASE * 12 * 26;\n  return {target,", 1))
def m_render_sidebar_stuck(r):
    # the sidebar's pages lose their own scroll: in a short window they push its foot, the monthly
    # import and Settings, out of the window (2026-11-05; the pinned foot, 2026-12-11)
    edit(r, main_dash(r), lambda s: s.replace(".side #sideNav{flex:1;min-height:0;overflow-y:auto;overflow-x:hidden;", ".side #sideNav{", 1))
def m_render_account_by_key(r):
    # the Accounts page's transactions name their account by its key again, not by its one name
    # ("bmo-chq-4471" beside "Primary Chequing ·4471": four names for one account, 2026-12-11)
    edit(r, main_dash(r), lambda s: s.replace('{h:T("acct.col_account"), c: r => esc(acctName(r.acct)),', '{h:T("acct.col_account"), c: r => esc(r.acct),', 1))
def m_render_side_no_strip(r):
    # the sidebar's toggle is pressed and nothing folds: the column stays 210px and the content as narrow
    edit(r, main_dash(r), lambda s: s.replace("body.side-mini .side{width:64px;", "body.side-mini .side{width:238px;", 1))
def m_render_file_drawn(r):
    # the page opened from disk is drawn again, numbers and all, instead of the line to open the app
    edit(r, main_dash(r), lambda s: s.replace('GATE = !servedByApp && !(PROFILE.demo && location.protocol.startsWith("http"));',
                                              "GATE = false;", 1))
def m_render_strip_unnamed(r):
    # folded, the toad shows no words and nothing names it: a screen reader says "button"
    edit(r, main_dash(r), lambda s: s.replace('[[$("brand"), T("nav.home")], [tp,', '[[tp,', 1))
def body_capped(s):
    # the page capped and centred again: in a full-screen window the sidebar floats off the left edge
    return s.replace("min-width:800px;margin:0;height:100vh", "min-width:800px;max-width:1760px;margin:0 auto;height:100vh", 1)
def m_design_body_capped(r):
    edit(r, main_dash(r), body_capped)
def m_render_side_off_edge(r):
    edit(r, main_dash(r), body_capped)
def m_render_scrollbar_over_head(r):
    # the column's scrollbar back on its right edge, over the header's right-aligned figures
    edit(r, main_dash(r), lambda s: s.replace("margin-right:-28px;padding:38px 28px 72px 0", "padding:38px 0 72px", 1))
def m_render_empty_card(r):
    # Home fills a card even when it has no number for it
    edit(r, main_dash(r), lambda s: s.replace("    const html = C[k]();\n    if(html) shown.push({k, html});",
                                              '    const html = C[k]() || StatCard("Empty", null);\n    shown.push({k, html});', 1))
def m_render_spending_shown(r):
    # the Categories page no longer waits for a statement: a user with balances only opens an empty frame
    edit(r, main_dash(r), lambda s: s.replace('  cat:    () => SPENDING.length ? "" : "shell.wait_statement",\n', "", 1))
def m_render_one_plural(r):
    # a count said without looking at it: one of a thing is "1 accounts". Planted in TN, which
    # every counted sentence goes through (the Accounts card it was planted in went, 2026-12-11)
    edit(r, main_dash(r), lambda s: s.replace('const f = (L.one || [1]).includes(Number(n)) ? "one" : "many";',
                                              'const f = "many";', 1))
def m_render_this_year(r):
    # a sentence that says "this year" whatever year the page is showing
    edit(r, main_dash(r), lambda s: s.replace('T("trends.total_spent_note")', '"This year only, open months included. "', 1))
def m_render_chart_capped(r):
    edit(r, main_dash(r),
         lambda s: s.replace("year-svg{width:100%;height:auto", "year-svg{width:100%;height:190px", 1))


def main_dash(r):
    """The main dashboard's path inside a workspace: a user's copy may still carry the old
    `ly_` name, the template and any fresh workspace use `finance_dashboard.html`."""
    for n in ("ly_finance_dashboard.html", "finance_dashboard.html"):
        if os.path.exists(os.path.join(r, "dashboards", n)):
            return "dashboards/" + n
    return "dashboards/finance_dashboard.html"


def dash_args(r):
    # One file since 2026-09-10; an older workspace's second file is checked while it exists.
    inv = "dashboards/investment_dashboard.html"
    return [main_dash(r)] + ([inv] if os.path.exists(os.path.join(r, inv)) else [])
CASES = [
    ("S4", "README points at a file that moved",            m_readme_path,     "dash"),
    ("S4", "DESIGN.md page table drifts from NAV",          m_design_pages,    "dash"),
    ("S1", "a NAV entry with no matching section",          m_nav_orphan,      "dash"),
    ("S10", "a stat card written by hand",                  m_hand_card,       "dash"),
    ("D12", "a spending.csv row missing from the page",     m_spending_row,    "find"),
    ("D13", "funds.json changed but the page did not",      m_funds_drift,     "find"),
    ("D13", "a fund on an account the register lacks",      m_fund_no_account, "find"),
    ("D13", "a saving flow sent to no fund and no account", m_fund_flow_nowhere, "find"),
    ("S9",  "the banks page drifts from the tool's table",  m_banks_drift,     "dash"),
    ("D14", "accounts.json changed but the page did not",   m_acct_drift,      "find"),
    ("D19", "a liability given a role",                     m_axes_illegal,    "find"),
    ("D20", "a stated balance with no date",                m_stated_no_asof,  "find"),
    ("D19", "a typed balance valued as a statement",        m_typed_as_statement, "find"),
    ("D14", "a typed account beside its own statement's row", m_typed_beside_statement, "find"),
    ("D19", "money lent placed on the reach-today row",      m_loan_axes,       "find"),
    ("D23", "a loan's balance edited by hand",              m_loan_copy,       "find"),
    ("D23", "a borrower paid back more than was owed",      m_loan_overpaid,   "find"),
    ("D25", "an ETF held with no kind of asset",            m_class_missing,   "find"),
    ("D25", "an asset class the page has no slice for",     m_class_unknown,   "find"),
    ("D27", "the benchmark changed, the prices did not",    m_bench_other,     "find"),
    ("D27", "the benchmark's prices stop before the newest snapshot", m_prices_stale, "find"),
    ("D28", "a year is missing from the history of returns", m_returns_gap,  "find"),
    ("D21", "a committed flow the ledger never shows",      m_committed_missing, "find"),
    ("D4",  "a purchase written under two statements of one account", m_dup_across, "find"),
    ("D24", "a card credit counted as a refund of nothing", m_refund_of_nothing, "find"),
    ("D24", "a refund larger than was ever spent there",    m_refund_too_much,   "find"),
    ("D24", "a refund filed in another category than its purchase", m_refund_wrong_category, "find"),
    ("P1",  "a statement whose rows do not add up to its total", m_parse_tampered, "parse"),
    ("G1",  "real data staged for a repository with a remote", m_guard_data,     "guard"),
    ("D9",  "an exchange rate months older than the data around it", m_fx_stale, "find"),
    ("D9",  "a currency held with no exchange rate at all", m_rate_missing, "find"),
    ("D14", "a document covers an account that is gone",    m_bad_cover,       "find"),
    ("D14", "SUBMITTED key with no matching document",      m_submitted_orphan,"find"),
    ("D14", "SOURCES written out instead of derived",       m_sources_literal, "find"),
    ("D15", "a figure of today's written into FINANCE.md",  m_finance_restate, "find"),
    ("D1",  "a broken balance chain",                       m_chain_break,     "find"),
    ("D8",  "foreign.json total no longer sums to its accounts", m_foreign_internal,    "find"),
    ("D8",  "money abroad with no currency",                m_foreign_no_currency, "find"),
    ("D11", "foreign.json moved but the dashboard did not",     m_foreign_vs_dash,     "find"),
    ("S4", "DESIGN.md LINT:PAGES count is wrong",           m_pages_marker_wrong, "dash"),
    ("S4", "DESIGN.md LINT:PAGES marker deleted",           m_pages_marker_gone,  "dash"),
    ("S4", "the LINT:NAV count is wrong",                   m_nav_marker_wrong,   "dash"),
    ("S4", "the LINT:NAV marker deleted",                   m_nav_marker_gone,    "dash"),
    ("S4", "the LINT:NAV sidebar list drifts from NAV",      m_readme_sidebar,     "dash"),
    ("D16", "the Chinese guide restates a figure",          m_zh_guide_figure,    "find"),
    ("D17", "profile.json renamed but the page did not follow", m_brand_half_renamed, "find"),
    ("S4", "a README image that no longer exists",          m_readme_image_gone,  "dash"),
    ("S4", "a skill doc points at a page that was renamed", m_skill_path,        "dash"),
    ("S6", "a skill doc advertises the wrong fault count",  m_skill_faults,      "dash"),
    ("D17", "rules.json changed but the investment page did not", m_rules_drift,  "find"),
    ("T1",  "somebody's data typed into the template",          m_template_dirty, "find"),
    ("T1",  "a dashboard edited in place, not rebuilt",         m_built_by_hand,  "find"),
    ("T1",  "a value typed into dashboards/figures.md",         m_figures_by_hand, "find"),
    ("T2",  "a month filed for a document that does not exist", m_filed_ghost,    "find"),
    ("S5", "the sidebar wordmark lost its mark",            m_brand_mark_gone,    "dash"),
    ("D18", "alerts.json left behind after the migration",  m_alerts_left_behind, "find"),
    ("D19", "rules.json still carries the exclude list",    m_exclude_left_behind, "find"),
    ("D18", "cashflow.json left behind after the migration", m_cashflow_left_behind, "find"),
    ("D22", "a cash-flow ledger row with no type",            m_untyped_row,         "find"),
    ("D22", "a ledger header that does not name the type column", m_short_header,     "find"),
    ("D18", "an item to confirm with nothing assumed meanwhile", m_decision_no_default, "find"),
    ("S8",  "the page speaks in the first person",          m_first_person,       "dash"),
    ("R5", "a broken field leaves NaN on the page",         m_render_nan,         "render"),
    ("D29", "a gift declared in the broker with no such deposit", m_broker_gift_no_deposit, "find"),
    ("D30", "a chequing bill that never reached spending",  m_chequing_no_spend_tag, "find"),
    ("D31", "a setting outside the range its row allows",   m_setting_out_of_range, "find"),
    ("D32", "a statement's opening edited so it meets nothing", m_statement_edited, "find"),
    ("D33", "an account closed before its own ledger ends", m_closed_account_with_rows_after, "find"),
    ("D33", "a document's last month that is not a month", m_until_not_a_month, "find"),
    ("D34", "a pay breakdown whose gross less deductions is not net", m_pay_does_not_add_up, "find"),
    ("D35", "a month left out that is not a month",         m_skip_month_not_a_month, "find"),
    ("S11", "a page sentence with no Chinese",              m_string_no_zh,       "dash"),
    ("S11", "a sentence typed into the page code",          m_typed_english,      "dash"),
    ("S12", "a Settings sentence names who receives a request", m_settings_technical, "dash"),
    ("S13", "the home currency typed into the page code",   m_home_typed,         "dash"),
    ("S14", "the app changed after its pictures were taken", m_screens_stale,     "release"),
    ("S15", "a button that writes by its own request",      m_page_writes_alone,  "dash"),
    ("R3", "a chart pinned to a fixed height",              m_render_chart_capped,"render"),
    ("R6", "the sidebar cannot scroll in a short window",   m_render_sidebar_stuck,"render"),
    ("R11", "an account shown by its key, not its name",    m_render_account_by_key,"render"),
    ("R12", "the sidebar does not fold to a strip",          m_render_side_no_strip, "render"),
    ("R12", "a button in the strip has no name",            m_render_strip_unnamed, "render"),
    ("R13", "the page drawn when opened from disk",          m_render_file_drawn,    "render"),
    ("L1", "the page capped on body, not on the column",      m_design_body_capped, "dash"),
    ("R2", "the sidebar off the window's edge in full screen", m_render_side_off_edge, "render"),
    ("R2", "the column's scrollbar over the header",          m_render_scrollbar_over_head, "render"),
    ("R7", "Home shows a card with no number",              m_render_empty_card,  "render"),
    ("R7", "a spending page shown with no statement",       m_render_spending_shown, "render"),
    ("R7", "one of a thing, said with a plural",            m_render_one_plural,  "render"),
    ("R7", "an earlier year called this year",              m_render_this_year,   "render"),
    ("R8", "the page's FIRE sum drifts from the build's",   m_render_fire_drift,  "render"),
]


PARSE = os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "parse.py")
PROPOSE = os.path.join(os.path.dirname(HERE), "..", "setup", "scripts", "propose.py")


def parse_one(ws, path, parser):
    """Run parse.py on one file: (ok, rows, last line)."""
    r = subprocess.run([sys.executable, os.path.normpath(PARSE), path, "--parser", parser, "--json"],
                       capture_output=True, encoding="utf-8", errors="replace", cwd=ws)
    try:
        res = json.loads(r.stdout)
    except ValueError:
        return False, 0, (r.stdout or r.stderr).strip().splitlines()[-1] if (r.stdout or r.stderr).strip() else "no output"
    parts = res.get("accounts") or [res]
    return res["reconcile"]["ok"], sum(len(x["rows"]) for x in parts), res["reconcile"]["detail"]


def fixtures_for(ws):
    """The synthetic statements for a staged copy, or None when the tool's fixture writer is absent."""
    fx = os.path.join(ws, "tools", "fixtures.py")
    if not os.path.exists(fx):
        return None
    out = os.path.join(ws, "_fixtures")
    r = subprocess.run([sys.executable, fx, ws, out], capture_output=True, encoding="utf-8", errors="replace")
    try:
        return json.loads(r.stdout)
    except ValueError:
        return []


def parse_fault(ws, parser, rule):
    """Plant the fault: rewrite one fixture of `parser` with its printed purchase total off by
    ten dollars, and report the way a checker would."""
    man = fixtures_for(ws)
    if man is None:
        return None
    parsers = parser if isinstance(parser, tuple) else (parser,)
    pick = next((m for m in man if m["parser"] in parsers), None)
    # Nothing to tamper is a fault that was never planted, not one that was caught: said as
    # "✗ no fixture", it used to read as the rule firing (2026-11-03, when the demo lost its Visa).
    assert pick, f"no {' or '.join(parsers)} fixture to tamper"
    parser = pick["parser"]
    sys.path.insert(0, os.path.join(ws, "tools"))
    from pypdf import PdfReader
    import pdfgen
    lines = []
    for pg in PdfReader(pick["file"]).pages:
        lines.append([l for l in (pg.extract_text() or "").splitlines() if l.strip()])
    hit = False
    for pg in lines:
        for i, l in enumerate(pg):
            if l.startswith("Purchases & debits $"):
                v = float(l.split("$")[1].replace(",", "")) + 10
                pg[i] = f"Purchases & debits ${v:,.2f}"; hit = True
            elif l.startswith("Purchases and other charges +"):
                v = float(l.split("+")[1].replace(",", "")) + 10
                pg[i] = f"Purchases and other charges +{v:,.2f}"; hit = True
    assert hit, f"the {parser} fixture has no total line to tamper"
    pdfgen.write_pdf(pick["file"], lines)
    ok, n, detail = parse_one(ws, pick["file"], parser)
    return f"{'·' if ok else '✗'} [{rule}] {detail}"


def every_parser_check(ws, man):
    """Every parser reads an ordinary month, whatever banks the demo user happens to use. The
    round trip above covers the demo's own documents; since 2026-11-03 she banks at one bank, so
    a parser her register does not name is held here to a month rendered from rows written below."""
    if not os.path.exists(os.path.join(ws, "tools", "fixtures.py")):
        return []
    sys.path.insert(0, os.path.join(ws, "tools"))
    import fixtures
    from pdfgen import write_pdf
    have = {m["parser"] for m in (man or [])}
    s, e = datetime.date(2026, 9, 26), datetime.date(2026, 10, 25)
    bank, bal = [], 1200.0
    for ds, desc, amt in (("2026-09-30", "Payroll Deposit EXAMPLE CO", 1850.0), ("2026-10-01", "Bill Payment HYDRO", -84.20),
                          ("2026-10-01", "Contactless Interac purchase - 1234 GROCER", -42.15), ("2026-10-15", "Payroll Deposit EXAMPLE CO", 1850.0),
                          ("2026-10-20", "Online Banking transfer - 1111", -500.0)):
        bal = round(bal + amt, 2); bank.append({"date": ds, "description": desc, "amount": amt, "balance": bal})
    card = [{"date": "2026-09-28", "description": "GROCER TORONTO ON", "amount": 64.10},
            {"date": "2026-10-03", "description": "PHARMACY TORONTO ON", "amount": 18.75},
            {"date": "2026-10-09", "description": "PAYMENT - THANK YOU", "amount": -300.0},
            {"date": "2026-10-14", "description": "CAFE TORONTO ON", "amount": 7.40}]
    cases = {"rbc_banking": lambda: fixtures.rbc_banking("1234", s, e, 1200.0, bank, "Alex Example"),
             "bmo_banking": lambda: fixtures.bmo_banking("Primary Chequing", "1234", s, e, 1200.0, bank, "Alex Example"),
             "rbc_visa": lambda: fixtures.rbc_visa("1234", s, e, 300.0, card, "Alex Example"),
             "bmo_mastercard": lambda: fixtures.bmo_mastercard("1234", s, e, 300.0, card, "Alex Example")}
    out, done = [], []
    for parser, render in cases.items():
        if parser in have:
            continue
        path = os.path.join(ws, "_fixtures", f"ordinary_{parser}.pdf")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write_pdf(path, render())
        ok, n, detail = parse_one(ws, path, parser)
        # A card template also prints the payment of the previous balance, so a card month has
        # every row written here and that one more.
        want = len(bank) if parser.endswith("banking") else len(card)
        if ok and want <= n <= want + 1:
            done.append(parser)
        else:
            out.append(f"  ✗ parsers: an ordinary {parser} month: {detail} — expected {want} rows")
    if done:
        out.append(f"  ✓ parsers the demo user does not use ({', '.join(done)}): an ordinary month each, read and reconciled")
    return out


def credit_balance_check(ws):
    """A Visa paid past zero prints CREDIT BALANCE and no NEW BALANCE line. The parser once
    refused that statement outright (2026-10), and it had to be read by eye. Render one — a
    purchase, the previous balance paid, then $100 more — and expect three rows that reconcile
    to a closing balance of -$100.00."""
    if not os.path.exists(os.path.join(ws, "tools", "fixtures.py")):
        return []
    sys.path.insert(0, os.path.join(ws, "tools"))
    import fixtures
    from pdfgen import write_pdf
    path = os.path.join(ws, "_fixtures", "credit_balance.pdf")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    write_pdf(path, fixtures.rbc_visa("3306", datetime.date(2026, 9, 22), datetime.date(2026, 10, 19), 50.0,
                                      [{"date": "2026-10-04", "description": "COFFEE SHOP TORONTO ON", "amount": 12.34}],
                                      "Emma Roy", overpay=100.0))
    ok, n, detail = parse_one(ws, path, "rbc_visa")
    if ok and n == 3 and "new balance -100.00" in detail:
        out = ["  ✓ parsers: a Visa statement in credit (CREDIT BALANCE, no NEW BALANCE) read and reconciled"]
    else:
        out = [f"  ✗ parsers: a Visa statement in credit: {detail} — expected 3 rows closing at -100.00"]
    # A Mastercard prints the same thing as "Total balance $100.00 CR" (a user's card,
    # 2026-10), and the statement after it opens in credit: "Previous total balance … CR".
    got = []
    for name, start, end, prev, rows, over, want_n, want in (
            ("mc_credit.pdf", datetime.date(2026, 9, 21), datetime.date(2026, 10, 20), 50.0,
             [{"date": "2026-10-04", "description": "COFFEE SHOP", "amount": 12.34}], 100.0, 3, "-100.00"),
            ("mc_from_credit.pdf", datetime.date(2026, 10, 21), datetime.date(2026, 11, 20), -100.0,
             [{"date": "2026-11-02", "description": "BOOK STORE", "amount": 30.0}], 0.0, 1, "-70.00")):
        p = os.path.join(ws, "_fixtures", name)
        write_pdf(p, fixtures.bmo_mastercard("5518", start, end, prev, rows, "Emma Roy", overpay=over))
        ok, n, detail = parse_one(ws, p, "bmo_mastercard")
        got.append(ok and n == want_n and f"total balance {want}" in detail)
        if not got[-1]:
            out.append(f"  ✗ parsers: a Mastercard statement in credit ({name}): {detail} — expected {want_n} rows closing at {want}")
    if all(got):
        out.append("  ✓ parsers: a Mastercard closing in credit, and the next one opening in credit (balances ending in CR), read and reconciled")
    return out


def wrap_check(ws):
    """A user's chequing statements were all refused (2026-10): a long description wrapped
    so its amounts landed on the second or third line, or on a line of their own (2026-11), and
    pypdf read '1 ,215.05' and '3, 000.00'. Render a BMO and an RBC statement with both, and expect every row back, signed
    and reconciled, with the whole description."""
    if not os.path.exists(os.path.join(ws, "tools", "fixtures.py")):
        return []
    sys.path.insert(0, os.path.join(ws, "tools"))
    import fixtures
    from pdfgen import write_pdf
    rows = [{"date": "2026-10-03", "description": "PAYROLL DEPOSIT EXAMPLE CO", "amount": 3000.0, "split": ", "},
            {"date": "2026-10-09", "description": "INTERAC e-Transfer Sent SOMEONE WITH A LONG NAME CA2Kx7Q",
             "amount": -1215.05, "wrap": 2, "split": " ,"},
            {"date": "2026-10-14", "description": "Bill payment CITY OF EXAMPLE PROPERTY TAX", "amount": -82.10, "wrap": 1},
            {"date": "2026-10-20", "description": "Pre-Authorized Payment, EXAMPLE HOME SERVICES PLAN",
             "amount": -48.20, "wrap": 2, "alone": True}]
    bal = 1000.0
    for r in rows:
        bal = round(bal + r["amount"], 2); r["balance"] = bal
    start, end = datetime.date(2026, 10, 1), datetime.date(2026, 10, 31)
    out, good = [], 0
    for parser, pages in (("bmo_banking", fixtures.bmo_banking("Primary Chequing", "4471", start, end, 1000.0, rows, "Emma Roy")),
                          ("rbc_banking", fixtures.rbc_banking("1234", start, end, 1000.0, rows, "Emma Roy"))):
        p = os.path.join(ws, "_fixtures", f"wrapped_{parser}.pdf")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        write_pdf(p, pages)
        r = subprocess.run([sys.executable, os.path.normpath(PARSE), p, "--parser", parser, "--json"],
                           capture_output=True, encoding="utf-8", errors="replace", cwd=ws)
        try:
            res = json.loads(r.stdout)
        except ValueError:
            out.append(f"  ✗ parsers: a wrapped {parser} statement: {(r.stdout or r.stderr).strip().splitlines()[-1:]}")
            continue
        got = [(x["amount"], x["description"]) for x in res["rows"]]
        want = [(x["amount"], x["description"]) for x in rows]
        if res["reconcile"]["ok"] and got == want:
            good += 1
        else:
            out.append(f"  ✗ parsers: a wrapped {parser} statement: {res['reconcile']['detail']}; rows {got}")
    if good == 2:
        out.append("  ✓ parsers: chequing rows whose description wraps onto a second and third line, amounts on a line of their own, and numbers read as '1 ,215.05' and '3, 000.00' (BMO, RBC), read and reconciled")
    return out


def first_import_quiet_check(root, base):
    """What a first import is allowed to look like without an alarm (2026-10-28):
    two identical charges on one statement are two purchases, and a user with no broker has
    no holdings export for README to point at."""
    ws = os.path.join(base, "quiet")
    os.makedirs(ws); stage(root, ws)
    p = layout.path(ws, "spending.csv")
    lines = open(p, encoding="utf-8").read().splitlines(True)
    open(p, "a", encoding="utf-8").write(lines[-1])
    d4 = fired(run("check_data.py", ["."], ws), "D4")
    h = layout.path(ws, "holdings_latest.csv")
    if os.path.exists(h):
        os.remove(h)
    s4 = fired(run("check_design.py", dash_args(ws), ws), "S4")
    if d4 or s4:
        return [f"  ✗ a first import raised a false alarm: {'D4 on two identical purchases on one statement' if d4 else ''}"
                f"{'; ' if d4 and s4 else ''}{'S4 on a holdings export the user does not have' if s4 else ''}"]
    return ["  ✓ first import, quiet: two identical purchases on one statement and no holdings export raise nothing"]


def unset_check(root, base):
    """A question skipped at setup is null and reads Not set (2026-10-28: take-home
    pay of $0 and a 1990 birth year went onto the page as facts). Null out take-home, the
    investing transfer, the everyday amount, the planning figure and the birth year in a copy: it has
    to build, check clean, and say Not set in dashboards/figures.md."""
    ws = os.path.join(base, "unset")
    os.makedirs(ws); stage(root, ws)
    def flows(d):
        for f in d["plan"]["flows"]:
            if f["kind"] in ("income", "everyday") or (f["kind"] == "saving" and (f.get("to") or "broker") == "broker"):
                f["amount"] = None
    edit_json(ws, layout.rel("funds.json"), flows)
    edit_json(ws, layout.rel("plan.json"), lambda d: d.__setitem__("planBase", None))
    edit_json(ws, layout.rel("profile.json"), lambda d: d.__setitem__("born", None))
    rb = os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py")
    b = subprocess.run([sys.executable, rb, ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    out = run("check_data.py", ["."], ws)
    figp = os.path.join(ws, "dashboards", "figures.md")
    fin = open(figp, encoding="utf-8").read() if os.path.exists(figp) else ""
    page = open(os.path.join(ws, main_dash(ws)), encoding="utf-8").read()
    bad = [l.strip() for l in out.splitlines() if "✗" in l and "[" in l]
    if b.returncode or bad or fin.count("Not set") < 6 or rebuild.baked(page, "BORN") is not None:
        return [f"  ✗ answers never given: rebuild exit {b.returncode}; " + ("; ".join(bad[:3]) or
                f"{fin.count('Not set')} Not set in dashboards/figures.md, BORN {'null' if rebuild.baked(page, 'BORN') is None else 'not null'}")]
    return ["  ✓ answers never given: take-home, investing, everyday, planning figure and birth year null, built and checked clean, Not set in dashboards/figures.md"]


def ready_check(root, base):
    """setup's first step says what is missing before anything is asked (2026-10-28):
    its verdict has to follow whether the PDF reader is really there, and it has to name the
    five steps."""
    rd = os.path.join(root, ".claude", "skills", "setup", "scripts", "ready.py")
    if not os.path.exists(rd):
        return ["  ✗ setup has no ready.py: nothing checks the tools before the questions"]
    r = subprocess.run([sys.executable, rd, root], capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    try:
        import pypdf, cryptography  # noqa: F401,E401
        has = True
    except ImportError:
        has = False
    if (r.returncode == 0) != has or "five steps" not in r.stdout:
        return [f"  ✗ ready.py: exit {r.returncode} with the PDF reader {'installed' if has else 'missing'}"]
    return [f"  ✓ ready.py: the PDF reader {'found' if has else 'missing and named'}, the five steps said up front"]


def types_check(root, base):
    """The rows a chequing statement shows every month get a type without a person (2026-10-28:
    64 were left blank): a bill, money from the government, cash taken out, and a
    transfer to an account nobody registered -- typed, and asked about."""
    sys.path.insert(0, os.path.join(root, ".claude", "skills", "update-dashboard", "scripts"))
    import importlib, types
    upd = importlib.import_module("update")
    ws = types.SimpleNamespace(user="Nobody Here", broker="Somebroker", cp=None, loans=[], cp_rows=[],
                               cards=[], bank_accts=[], rent=[1500.0])
    # a bill is named by its payee; a pre-authorized debit to anyone else is a payment (spending,
    # filed by its payee); rent sent by e-Transfer is rent (2026-10-29, FINANCE.md §3a)
    want = [("PROPERTY TAX CITY", -1200, "Bill"), ("ROGERS WIRELESS PAP", -85, "Bill"),
            ("HOME INSURANCE", -140, "Bill"), ("GST/HST CREDIT CANADA", 120, "Government"),
            ("PRE-AUTHORIZED DEBIT GOODLIFE FITNESS", -45, "Payment"),
            ("INTERAC E-TRANSFER SENT A LANDLORD", -1500, "Rent"),
            ("ATM WITHDRAWAL", -60, "Cash"), ("ONLINE TRANSFER TO 1111", -980, "Transfer")]
    got = [(d, upd.type_row(ws, {}, d, a, "2026-09-12")) for d, a, _ in want]
    bad = [f"{d} → {g[0] or 'blank'}" for (d, a, t), (_, g) in zip(want, got) if g[0] != t]
    asked = got[-1][1][2]
    if bad or not asked:
        return ["  ✗ chequing types: " + ("; ".join(bad) if bad else "a transfer to an unregistered account was not asked")]
    return ["  ✓ chequing types: a bill, government money, a payment, rent by e-Transfer, cash and a transfer to an unregistered account, the last one asked"]


def spending_check(root, base):
    """Spending is what it is, not how it was paid (2026-10-29). Three things a program decides:
    which charges repeat (a plan does, at one price or after one rise; a coffee once a month does
    not; rent never is a subscription), what the calibration adds on top of measured spending
    (rent that starts at FIRE and a repayment, not rent already paid from chequing), and which
    group a category counts in, the user's moves applied."""
    sys.path.insert(0, os.path.join(root, ".claude", "skills", "update-dashboard", "scripts"))
    import importlib
    cats, fl = importlib.import_module("categories"), importlib.import_module("flows")
    rows = []
    for i, m in enumerate(["2026-0%d" % k for k in range(1, 9)]):
        rows += [{"date": m + "-04", "amount": "11.29", "category": "Entertainment", "note": "SPOTIFY P1234 [X1/1]"},
                 {"date": m + "-10", "amount": "45.00" if i < 4 else "50.00", "category": "Bills", "note": "KOODO MOBILE [X1/1]"},
                 {"date": m + "-12", "amount": "%.2f" % (5 + (i * 1.37) % 3), "category": "Dining", "note": "STARBUCKS 1100 [X1/1]"},
                 {"date": m + "-01", "amount": "1500.00", "category": "Housing", "note": "LANDLORD (chequing) [X1/1]"}]
    rec = set(cats.recurring(rows))
    plan = {"flows": [{"kind": "committed", "amount": 1500}, {"kind": "committed", "amount": 1200, "starts": "fire"},
                      {"kind": "committed", "amount": 900, "pays": "mortgage"}]}
    keep = fl.totals(plan)["committedKeep"]
    g = cats.groups({"categoryGroups": {"Transport": "bills", "Dining": "nonsense"}})
    bad = []
    if rec != {"SPOTIFY", "KOODO MOBILE"}:
        bad.append(f"repeats found {sorted(rec)}")
    if keep != 2100:
        bad.append(f"calibration adds {keep}, not 2100")
    if (g["Transport"], g["Dining"], g["Education"]) != ("bills", "everyday", "everyday") or cats.not_in_fire({}) != ["Education"] or cats.not_in_fire({"notInFire": []}) != []:
        bad.append(f"groups {g['Transport']}/{g['Dining']}/{g['Education']}")
    if bad:
        return ["  ✗ spending: " + "; ".join(bad)]
    return ["  ✓ spending: a plan repeats (and after a price rise), a coffee and rent do not; rent paid "
            "today is not added twice; a category moved by the user keeps its move"]


def confirm_check(root, base):
    """Every open question in one table, answered at once (2026-10-28: one question a
    merchant was 104 questions). Open two merchant items, answer one by name and let --ok take
    the other as filed: merchants.json, every spending row and decisions.json have to follow,
    and the data has to check clean."""
    ws = os.path.join(base, "confirm")
    os.makedirs(ws); stage(root, ws)
    cf = os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "confirm.py")
    sp = list(csv.DictReader(open(layout.path(ws, "spending.csv"), encoding="utf-8")))
    sys.path.insert(0, HERE)
    from check_data import merchant_key
    keys = []
    for r in sp:
        k = merchant_key(r["note"])
        if float(r["amount"]) > 0 and k not in keys and r["category"] != "Shopping":
            keys.append(k)
        if len(keys) == 2:
            break
    edit_json(ws, layout.rel("decisions.json"), lambda d: d["decisions"].extend(
        {"added": "2026-10-01", "kind": "merchant", "match": k, "what": f"{k}, seen for the first time.",
         "default": "Other", "source": "a statement", "status": "open"} for k in keys))
    r = subprocess.run([sys.executable, cf, ".", "--write", "--ok", "--set", f"{keys[0]}=Shopping"],
                       cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    sp2 = list(csv.DictReader(open(layout.path(ws, "spending.csv"), encoding="utf-8")))
    moved = all(x["category"] == "Shopping" for x in sp2 if merchant_key(x["note"]) == keys[0] and float(x["amount"]) > 0)
    mj = {e["match"]: e["category"] for e in json.load(open(layout.path(ws, "merchants.json"), encoding="utf-8"))["merchants"]}
    open_left = [d for d in json.load(open(layout.path(ws, "decisions.json"), encoding="utf-8"))["decisions"] if d.get("status") == "open"]
    out = run("check_data.py", ["."], ws)
    if r.returncode or not moved or mj.get(keys[0]) != "Shopping" or open_left or "✗" in out:
        return [f"  ✗ confirm.py: exit {r.returncode}, rows moved {moved}, merchants.json {mj.get(keys[0])}, "
                f"{len(open_left)} still open" + ("; the checkers then failed" if "✗" in out else "")]
    return ["  ✓ confirm.py: one table, one answer by name and the rest as filed — merchants.json, spending.csv and decisions.json follow, checks clean"]


def refile_check(root, base):
    """The move to fifteen categories re-filed only what had been Subscription, so a pharmacy
    stayed in Shopping and a dentist in Other (2026-10-30, a user's workspace). Put a
    copy back at schema 11 with a merchant the starter map files elsewhere: migrate_11to12 has to
    ask it with the better category as the suggestion and move nothing, and confirm.py --ok has
    to take the suggestion into merchants.json and every spending row."""
    ws = os.path.join(base, "refile")
    os.makedirs(ws); stage(root, ws)
    # The migrations live in the repository's tools/, which a sync never copies into a
    # workspace: there this case cannot run, as the fixture cases cannot.
    if not os.path.exists(os.path.join(ws, "tools", "migrate_11to12.py")):
        return []
    sys.path.insert(0, os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts"))
    sys.path.insert(0, HERE)
    from check_data import merchant_key
    import update
    sp = list(csv.DictReader(open(layout.path(ws, "spending.csv"), encoding="utf-8")))
    mj = json.load(open(layout.path(ws, "merchants.json"), encoding="utf-8"))
    pick = next((e for e in mj["merchants"] if update.starter_category(e["match"]) not in (None, "Other")), None)
    if pick is None:
        return []
    right = update.starter_category(pick["match"])
    wrong = "Other" if right != "Other" else "Shopping"
    edit_json(ws, layout.rel("merchants.json"), lambda d: [e.update(category=wrong) for e in d["merchants"] if e["match"] == pick["match"]])
    with open(layout.path(ws, "spending.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "amount", "currency", "category", "note"]); w.writeheader()
        w.writerows(dict(r, category=wrong) if merchant_key(r["note"]) == pick["match"] else r for r in sp)
    edit_json(ws, layout.rel("profile.json"), lambda d: d.update(schema=11))
    mig = subprocess.run([sys.executable, os.path.join(ws, "tools", "migrate.py"), ws],
                         capture_output=True, encoding="utf-8", errors="replace", timeout=120)
    dec = json.load(open(layout.path(ws, "decisions.json"), encoding="utf-8"))["decisions"]
    asked = [d for d in dec if d.get("status") == "open" and d.get("match") == pick["match"]]
    still = all(r["category"] == wrong for r in csv.DictReader(open(layout.path(ws, "spending.csv"), encoding="utf-8"))
                if merchant_key(r["note"]) == pick["match"])
    cf = os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "confirm.py")
    r = subprocess.run([sys.executable, cf, ".", "--write", "--ok"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    after = {x["category"] for x in csv.DictReader(open(layout.path(ws, "spending.csv"), encoding="utf-8"))
             if merchant_key(x["note"]) == pick["match"]}
    filed = {e["match"]: e["category"] for e in json.load(open(layout.path(ws, "merchants.json"), encoding="utf-8"))["merchants"]}
    out = run("check_data.py", ["."], ws)
    if mig.returncode or not asked or asked[0].get("suggest") != right or not still or r.returncode \
            or after != {right} or filed.get(pick["match"]) != right or "✗" in out:
        return [f"  ✗ re-filing: migrate exit {mig.returncode}, asked {[d.get('suggest') for d in asked]}, untouched before confirming "
                f"{still}, after confirming {sorted(after)} / {filed.get(pick['match'])}" + ("; the checkers then failed" if "✗" in out else "")]
    return [f"  ✓ re-filing: a merchant left in {wrong} is asked as {right} and moved only once confirmed — merchants.json and spending.csv follow"]


def chequing_setup_check(root, base):
    """A chequing account set up from its statements: a bill and a cash withdrawal are spending.
    A user's whole year of them went missing with every checker clean (2026-11): setup gave
    the account no spendTag, and the demo's register, written by hand, always had one."""
    if not demo_like(root) or not os.path.exists(os.path.join(root, "tools", "fixtures.py")):
        return []
    ws = os.path.join(base, "chqsetup")
    os.makedirs(ws); stage(root, ws)
    sys.path.insert(0, os.path.join(ws, "tools"))
    import fixtures
    from pdfgen import write_pdf
    rows = [{"date": "2026-10-03", "description": "Pre-Authorized Payment, EXAMPLE INSURANCE CO", "amount": -88.40},
            {"date": "2026-10-06", "description": "Other Bank ABM Withdrawal", "amount": -60.00},
            {"date": "2026-10-09", "description": "Direct Deposit, CANADA PRO", "amount": 25.00}]
    bal = 1000.0
    for r in rows:
        bal = round(bal + r["amount"], 2); r["balance"] = bal
    write_pdf(os.path.join(ws, "inbox", "October 13, 2026.pdf"),
              fixtures.bmo_banking("Primary Chequing", "4471", datetime.date(2026, 9, 14), datetime.date(2026, 10, 13),
                                   1000.0, rows, "Sam Lee"))
    sk = os.path.join(ws, ".claude", "skills")
    step = lambda script, *a: subprocess.run([sys.executable, os.path.join(sk, script), ".", *a],
                                              cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    r = step("setup/scripts/propose.py", "--write")
    ans_p = layout.path(ws, "setup-answers.json")
    if r.returncode or not os.path.exists(ans_p):
        return [f"  ✗ chequing setup: the draft failed ({(r.stdout + r.stderr).strip().splitlines()[-1:]})"]
    a = json.load(open(ans_p, encoding="utf-8"))
    a["user"] = "Sam Lee"; a.pop("born", None); a["_open"] = []
    json.dump(a, open(ans_p, "w", encoding="utf-8"), indent=2)
    for script, args in (("setup/scripts/scaffold.py", ("--answers", ans_p, "--write")),
                         ("update-dashboard/scripts/rebuild.py", ("--write",)),
                         ("update-dashboard/scripts/update.py", ("--write",))):
        r = step(script, *args)
        if r.returncode:
            return [f"  ✗ chequing setup: {os.path.basename(script)} exit {r.returncode}: " + " | ".join((r.stdout + r.stderr).strip().splitlines()[-2:])]
    got = sorted(float(x["amount"]) for x in csv.DictReader(open(layout.path(ws, "spending.csv"), encoding="utf-8")))
    if got != [60.0, 88.40]:
        return [f"  ✗ chequing setup: a bill and a cash withdrawal should be spending; spending.csv holds {got}"]
    return ["  ✓ chequing setup, end to end: a bill and a cash withdrawal are spending, and money in is not"]


def no_pay_check(root, base):
    """A user with no pay: income $0 and a plan above it is living off savings, not a broken
    plan. A user between jobs failed D13 on every import (2026-11), so every run exited 2
    and the selftest counted it nine more times."""
    ws = os.path.join(base, "nopay")
    os.makedirs(ws); stage(root, ws)
    fp = layout.path(ws, "funds.json")
    if not os.path.exists(fp):
        return []
    fj = json.load(open(fp, encoding="utf-8"))
    pay = [f for f in fj["plan"].get("flows") or [] if f.get("kind") == "income"]
    if not pay:
        return []
    for f in pay:
        f["amount"] = 0
    json.dump(fj, open(fp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    sk = os.path.join(ws, ".claude", "skills")
    r = subprocess.run([sys.executable, os.path.join(sk, "update-dashboard", "scripts", "rebuild.py"), ".", "--write"],
                       cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    if r.returncode:
        return [f"  ✗ no pay: rebuild exit {r.returncode}"]
    r = subprocess.run([sys.executable, os.path.join(sk, "workspace-checks", "scripts", "check_data.py"), "."],
                       cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    bad = [l.strip() for l in r.stdout.splitlines() if "[D13]" in l]
    if r.returncode or bad:
        return [f"  ✗ no pay: a plan with no pay should check clean; got exit {r.returncode} {bad[:1]}"]
    return ["  ✓ no pay: a plan drawn from savings checks clean"]


def named_by_contents_check(root, base):
    """A file is named by what it says, whatever it is called (identify.py, 1.5.0). On 2026-12-06
    the panel listed a user's 68 files as not recognised: an earlier archive had renamed them,
    and the names matched no pattern. A chequing statement under a browser's copy number, an
    archive's name, a bare date and no name at all; a card statement under the chequing
    statement's own pattern; and a broker export renamed — each has to come back as its document."""
    if not demo_like(root) or not os.path.exists(os.path.join(root, "tools", "fixtures.py")):
        return []
    ws = os.path.join(base, "named")
    os.makedirs(ws); stage(root, ws)
    sys.path.insert(0, os.path.join(ws, "tools"))
    sys.path.insert(0, os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts"))
    import importlib, fixtures, identify
    importlib.reload(identify)
    from pdfgen import write_pdf
    reg = identify.load_register(ws)
    docs = reg.get("documents", [])
    chq = next((d for d in docs if d.get("parser") == "bmo_banking" and "-2" not in (d.get("file") or "")), None)
    card = next((d for d in docs if d.get("parser") == "bmo_mastercard"), None)
    hold = next((d for d in docs if d.get("into") == "holdings_latest.csv"), None)
    if not (chq and card and hold):
        return []
    digits_of = lambda d: re.sub(r"\D", "", next(a for a in reg["accounts"] if a["key"] == d["covers"][0]).get("id") or "")[-4:]
    s_, e_ = datetime.date(2026, 9, 14), datetime.date(2026, 10, 13)
    rows = [{"date": "2026-10-03", "description": "Pre-Authorized Payment, EXAMPLE INSURANCE CO", "amount": -88.40, "balance": 911.60}]
    one = os.path.join(base, "named-files"); os.makedirs(one)
    cases = []
    for name in ("October 13, 2026 (1).pdf", f"20261013_{chq['tags'][0]}_October 13, 2026.pdf", "20261013.pdf", "statement.pdf"):
        p = os.path.join(one, name)
        write_pdf(p, fixtures.bmo_banking("Primary Chequing", digits_of(chq), s_, e_, 1000.0, rows, "Emma Roy"))
        cases.append((p, chq["key"]))
    p = os.path.join(one, "October 13, 2026 (2).pdf")
    write_pdf(p, fixtures.bmo_mastercard(digits_of(card), s_, e_, 0.0,
                                         [{"date": "2026-10-03", "description": "EXAMPLE GROCER", "amount": 42.10}], "Emma Roy"))
    cases.append((p, card["key"]))
    p = os.path.join(one, "my broker export.csv")
    with open(p, "w", encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerow(sorted(identify.EXPORTS["holdings"]["cols"]))
    cases.append((p, hold["key"]))
    for p, want in cases:
        got = identify.name_file(p, reg)["doc"]
        if got != want:
            return [f"  ✗ named by contents: {os.path.basename(p)!r} was named {got!r}, not {want!r}"]
    return [f"  ✓ named by contents: {len(cases)} files under names that say nothing, each its document"]


def csv_download_check(root, base):
    """A bank's own CSV download, end to end (2026-11-03: banks with no PDF parser here). The demo's
    newest chequing month goes back in as a TD-style download -- no header, newest first, a few
    rows of the month before repeated -- and the ledger has to come back exactly as it was, nothing
    twice. Then a card download with no running balance: the run has to stop for the balance the
    app shows, refuse a wrong one, and take the right one."""
    if not demo_like(root):
        return []
    ws = os.path.join(base, "csvdl"); os.makedirs(ws); stage(root, ws)
    sys.path.insert(0, os.path.join(root, ".claude", "skills", "update-dashboard", "scripts"))
    ap_ = layout.path(ws, "accounts.json"); reg = json.load(open(ap_, encoding="utf-8"))
    chq = next(d for d in reg["documents"] if d.get("into") == "chequing.csv")
    card = next(d for d in reg["documents"] if d.get("into") == "spending.csv" and d.get("parser"))
    chq.update(parser="csv", file="accountactivity.csv", csv={"header": False, "date": 0, "dateFormat": "%m/%d/%Y",
                                                              "description": 1, "out": 2, "in": 3, "balance": 4})
    card.update(parser="csv", file="card-activity.csv", csv={"header": False, "date": 0, "dateFormat": "%m/%d/%Y",
                                                             "description": 1, "out": 2, "in": 3})
    json.dump(reg, open(ap_, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    lp = layout.path(ws, "chequing.csv")
    rows = list(csv.DictReader(open(lp, encoding="utf-8"))); cols = list(rows[0].keys())
    newest = rows[-1]["statement"]
    first = next(i for i, r in enumerate(rows) if r["statement"] == newest)
    keep, back = rows[:first], rows[first:]
    with open(lp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(keep)
    sp = layout.path(ws, "spending.csv")
    srows = list(csv.DictReader(open(sp, encoding="utf-8"))); scols = list(srows[0].keys())
    stamp_ = newest.split("/")[1]
    srows = [r for r in srows if not (r["note"].rstrip().endswith(f"/{stamp_}]") and "(chequing)" in r["note"] or
                                      r["note"].rstrip().endswith(f"/{stamp_}]") and "(debit)" in r["note"])]
    with open(sp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=scols, lineterminator="\n"); w.writeheader(); w.writerows(srows)
    stp = layout.path(ws, "statements.csv")       # the month never arrived: no statements.csv row either
    if os.path.exists(stp):
        st_rows = list(csv.DictReader(open(stp, encoding="utf-8")))
        with open(stp, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(st_rows[0].keys())); w.writeheader()
            w.writerows([x for x in st_rows if x["statement"] != newest])
    us = lambda d: f"{d[5:7]}/{d[8:10]}/{d[:4]}"
    dl = [[us(r["date"]), r["description"], f"{-float(r['amount']):.2f}" if float(r["amount"]) < 0 else "",
           f"{float(r['amount']):.2f}" if float(r["amount"]) > 0 else "", r["balance"]] for r in keep[-4:] + back]
    with open(os.path.join(ws, "inbox", "accountactivity.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(reversed(dl))
    upd = lambda *a: subprocess.run([sys.executable, os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "update.py"),
                                     ".", "--write", *a], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    r = upd()
    got = list(csv.DictReader(open(lp, encoding="utf-8")))
    sig = lambda xs: [(x["date"], x["amount"], x["balance"], x["type"]) for x in xs]
    if r.returncode not in (0, 2) or sig(got) != sig(keep + back):
        return [f"  ✗ csv download: the chequing month did not come back as it was (exit {r.returncode}, "
                f"{len(got)} rows, expected {len(keep) + len(back)}): " + " | ".join((r.stdout + r.stderr).strip().splitlines()[-3:])]
    # A download is recorded in statements.csv like a statement (1.4.0, review of #57): D32 has
    # nothing to say about an account fed by downloads alone.
    cd = subprocess.run([sys.executable, checker(ws, "check_data.py"), "."], cwd=ws, capture_output=True, encoding="utf-8", errors="replace")
    d32 = [l.strip() for l in cd.stdout.splitlines() if "[D32]" in l and ("✗" in l or "⚠" in l)]
    if os.path.exists(stp) and d32:
        return [f"  ✗ csv download: a download-fed account after migration: {d32[0]}"]
    # the card: three purchases after the newest, no running balance
    acc = next(a for a in reg["accounts"] if card["covers"][0] == a["key"])
    acc = next(a for a in json.load(open(ap_, encoding="utf-8"))["accounts"] if a["key"] == acc["key"])
    buys = [("09/02/2026", "CORNER GROCER OTTAWA ON", 23.40), ("09/03/2026", "BOOKSHOP OTTAWA ON", 18.00),
            ("09/04/2026", "CORNER GROCER OTTAWA ON", 11.25)]
    with open(os.path.join(ws, "inbox", "card-activity.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([[d, m, f"{a:.2f}", ""] for d, m, a in buys])
    owed = round(-float(acc["balance"]) + sum(a for _, _, a in buys), 2)
    n0 = len(list(csv.DictReader(open(sp, encoding="utf-8"))))
    asked, wrong, right = upd(), upd("--balance", f"{acc['key']}={owed + 5:.2f}"), upd("--balance", f"{acc['key']}={owed:.2f}")
    n1 = len(list(csv.DictReader(open(sp, encoding="utf-8"))))
    if "--balance" not in asked.stdout or n1 - n0 != 3 or "does not reconcile" not in wrong.stdout:
        return [f"  ✗ csv download: a card download without balances (asked {'--balance' in asked.stdout}, "
                f"wrong balance refused {'does not reconcile' in wrong.stdout}, purchases added {n1 - n0} of 3)"]
    return ["  ✓ csv download: a chequing month (no header, newest first, overlapping the last) came back exactly, nothing twice, "
            "recorded in statements.csv with D32 clean; "
            "a card download without balances stopped for the app's balance, refused a wrong one, took the right one"]


def csv_layouts_check(root, base):
    """Each bank layout the csv reader starts from, as open-source importers describe it (2026-11),
    is recognised as that bank and read with money out negative; a Scotiabank download cut at 100
    rows is refused; a layout nobody described is not read at all."""
    sys.path.insert(0, os.path.join(root, ".claude", "skills", "update-dashboard"))
    import importlib
    from parsers import csv_bank, ParseError as PE
    importlib.reload(csv_bank)
    d = os.path.join(base, "csvlayouts"); os.makedirs(d)
    cases = [
        ("td_chequing.csv", "2026-10-01,PAYROLL CO,,2100.00,3100.00\n2026-10-02,RENT,1450.00,,1650.00\n", "td", [2100.0, -1450.0]),
        ("td_visa.csv", "10/02/2026,CAFE,4.50,,504.50\n10/05/2026,PAYMENT - THANK YOU,,200.00,304.50\n", "td", [-4.5, 200.0]),
        ("cibc_card.csv", '2026-10-02,"CAFE",4.50,,4500********1234\n2026-10-05,"PAYMENT",,200.00,4500********1234\n', "cibc", [-4.5, 200.0]),
        ("scotia.csv", "\ufeffFilter,Date,Description,Sub-description,Type of Transaction,Amount,Balance\n"
                       "Current statement period,2026-10-01,Deposit,PAYROLL CO,Credit,2100.00,3100.00\n,2026-10-02,POS purchase,CAFE,Debit,-4.50,3095.50\n",
         "scotia", [2100.0, -4.5]),
        ("scotia_card.csv", "Filter,Date,Description,Sub-description,Status,Type of Transaction,Amount\n"
                            ",2026-10-02,Purchase,CAFE,Posted,Debit,4.50\n,2026-10-05,Payment,PAYMENT,Posted,Credit,-200.00\n",
         "scotia_card", [-4.5, 200.0]),
        ("tangerine.csv", "Date,Transaction,Name,Memo,Amount\n10/2/2026,DEBIT,CAFE,Interac purchase,-4.50\n", "tangerine", [-4.5]),
        ("simplii.csv", "Date, Transaction Details, Funds Out, Funds In\n10/01/2026, PAYROLL CO,, 2100.00\n10/02/2026, CAFE, 4.50,\n",
         "simplii", [2100.0, -4.5]),
        # BMO: a line before the header, a section per account under its own header, codes spelled
        # out; one account downloaded, so one section has rows (the shape of a real file, 2026-11-04).
        ("bmo.csv", "Following data is valid as of 20261104000000 (Year/Month/Day/Hour/Minute/Second)\n\n\n"
                    "First Bank Card,Transaction Type,Date Posted, Transaction Amount,Description\n\n\n"
                    "'0000000000000000',CREDIT,20261002,2100.0,[DN]PAYROLL CO   PAY/PAY\n"
                    "'0000000000000000',DEBIT,20261005,-4.5,[PR]CAFE   TORONTO ON\n\n"
                    "First Bank Card,Transaction Type,Date Posted, Transaction Amount,Description\n\n\n", "bmo", [2100.0, -4.5]),
        ("bmo_card.csv", "Following data is valid as of 20261104000000:\n\n"
                         "Item #,Card #,Transaction Date,Posting Date,Transaction Amount,Description\n"
                         "1,'0000000000000000',20261002,20261003,4.5,CAFE TORONTO ON\n"
                         "2,'0000000000000000',20261005,20261005,-200.0,TRSF FROM/DE ACCT/CPT 0000-XXXX-000\n", "bmo_card", [-4.5, 200.0]),
    ]
    out = []
    for name, text, want, amts in cases:
        p = os.path.join(d, name); open(p, "w", encoding="utf-8").write(text)
        got = csv_bank.detect(p)
        rows = [r["amount"] for r in csv_bank.parse(p, csv_bank.spec_of(got))["rows"]] if got else None
        if got != want or rows != amts:
            out.append(f"  ✗ csv layouts: {name} read as {got} with {rows}, expected {want} with {amts}")
    p = os.path.join(d, "cut.csv")
    open(p, "w", encoding="utf-8").write("Filter,Date,Description,Sub-description,Type of Transaction,Amount,Balance\n"
                       + "".join(f",2026-10-01,POS purchase,SHOP{i},Debit,-1.00,{999 - i:.2f}\n" for i in range(100)))
    try:
        csv_bank.parse(p, csv_bank.spec_of("scotia")); out.append("  ✗ csv layouts: a Scotiabank download of exactly 100 rows was read")
    except PE:
        pass
    p = os.path.join(d, "bmo_two.csv")
    open(p, "w", encoding="utf-8").write("First Bank Card,Transaction Type,Date Posted, Transaction Amount,Description\n"
                       "'0',CREDIT,20261002,2100.0,[DN]PAYROLL CO\n\n"
                       "First Bank Card,Transaction Type,Date Posted, Transaction Amount,Description\n"
                       "'0',CREDIT,20261031,0.3,[IN]\n")
    try:
        csv_bank.parse(p, csv_bank.spec_of("bmo")); out.append("  ✗ csv layouts: a BMO download with two accounts' rows was read")
    except PE:
        pass
    p = os.path.join(d, "odd.csv"); open(p, "w", encoding="utf-8").write("Posted,What,Value\n2026-10-01,CAFE,-4.50\n")
    if csv_bank.detect(p):
        out.append("  ✗ csv layouts: a layout nobody described was recognised as a bank's")
    return out or [f"  ✓ csv layouts: {len(cases)} bank layouts recognised and read with money out negative; "
                   "a download cut at 100 rows refused; an unknown layout left alone"]


def write_ofx(path, accounts):
    """An OFX 1.x (SGML) download the way a bank writes one, from (id, type, cur, balance, rows)."""
    def stm(acct, kind, cur, bal, rows, card):
        trs = "".join(f"<STMTTRN>\n<TRNTYPE>{'CREDIT' if a > 0 else 'DEBIT'}\n<DTPOSTED>{d.replace('-', '')}000000.000[-5:EDT]\n"
                      f"<TRNAMT>{a}\n<FITID>{d.replace('-', '')}{i:04d}\n<NAME>{n}\n</STMTTRN>\n" for i, (d, a, n) in enumerate(rows))
        frm = f"<CCACCTFROM>\n<ACCTID>{acct}\n</CCACCTFROM>" if card else \
              f"<BANKACCTFROM>\n<BANKID>000000000\n<ACCTID>{acct}\n<ACCTTYPE>{kind}\n</BANKACCTFROM>"
        tag = "CCSTMTRS" if card else "STMTRS"
        return (f"<{tag}>\n<CURDEF>{cur}\n{frm}\n<BANKTRANLIST>\n{trs}</BANKTRANLIST>\n"
                f"<LEDGERBAL>\n<BALAMT>{bal}\n<DTASOF>20260908000000.000[-5:EDT]\n</LEDGERBAL>\n</{tag}>\n")
    bank = "".join(stm(*a, False) for a in accounts if a[1] != "CARD")
    cards = "".join(stm(*a, True) for a in accounts if a[1] == "CARD")
    open(path, "w", encoding="cp1252").write(
        "OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\n\n<OFX>\n"
        + (f"<BANKMSGSRSV1>\n<STMTTRNRS>\n{bank}</STMTTRNRS>\n</BANKMSGSRSV1>\n" if bank else "")
        + (f"<CREDITCARDMSGSRSV1>\n<CCSTMTTRNRS>\n{cards}</CCSTMTTRNRS>\n</CREDITCARDMSGSRSV1>\n" if cards else "")
        + "</OFX>\n")


def ofx_download_check(root, base):
    """An OFX download end to end (2026-11-04: one standard for every bank, with the bank's own
    balance). The demo's newest chequing month goes back in as OFX with the month before repeated,
    named by the account id inside, not the filename; the ledger has to come back exactly. A card
    in the same file takes new purchases with no balance asked, because the bank's is there. Then
    the same file with one chequing row taken out has to be refused: its balances no longer join."""
    if not demo_like(root):
        return []
    def setup(tag):
        ws = os.path.join(base, tag); os.makedirs(ws); stage(root, ws)
        ap_ = layout.path(ws, "accounts.json"); reg = json.load(open(ap_, encoding="utf-8"))
        chq = next(a for a in reg["accounts"] if a.get("ledger") == "chequing.csv")
        card = next(a for a in reg["accounts"] if a.get("side") == "liability" and a.get("spendTag"))
        chq["ofxId"], card["ofxId"] = "900000001", "900000009"
        for d in reg["documents"]:
            if {chq["key"], card["key"]} & set(d.get("covers") or []):
                d["optional"] = True
        reg["documents"].append({"key": "OFX download", "ep": chq["inst"], "file": "statement.ofx", "closes": "any time",
                                 "feeds": "Cash flow", "covers": [chq["key"], card["key"]], "tags": ["OFX"],
                                 "into": "chequing.csv", "reconcile": "the bank's balance", "parser": "ofx"})
        json.dump(reg, open(ap_, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        lp = layout.path(ws, "chequing.csv")
        rows = list(csv.DictReader(open(lp, encoding="utf-8"))); cols = list(rows[0].keys())
        newest = rows[-1]["statement"]; first = next(i for i, r in enumerate(rows) if r["statement"] == newest)
        keep, back = rows[:first], rows[first:]
        with open(lp, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows(keep)
        sp = layout.path(ws, "spending.csv")
        srows = list(csv.DictReader(open(sp, encoding="utf-8"))); scols = list(srows[0].keys())
        stamp_ = newest.split("/")[1]
        srows = [r for r in srows if not (r["note"].rstrip().endswith(f"/{stamp_}]") and ("(chequing)" in r["note"] or "(debit)" in r["note"]))]
        with open(sp, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=scols, lineterminator="\n"); w.writeheader(); w.writerows(srows)
        return ws, keep, back, card
    upd = lambda ws: subprocess.run([sys.executable, os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "update.py"),
                                     ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    buys = [("2026-09-02", -23.40, "CORNER GROCER OTTAWA ON"), ("2026-09-03", -18.00, "BOOKSHOP OTTAWA ON")]
    ws, keep, back, card = setup("ofxdl")
    tx = [(r["date"], float(r["amount"]), r["description"]) for r in keep[-3:] + back]
    owed = round(float(card["balance"]) + sum(a for _, a, _ in buys), 2)
    write_ofx(os.path.join(ws, "inbox", "statement (1).ofx"),
              [("900000001", "CHECKING", "CAD", back[-1]["balance"], tx), ("900000009", "CARD", "CAD", owed, buys)])
    sp = layout.path(ws, "spending.csv"); n0 = len(list(csv.DictReader(open(sp, encoding="utf-8"))))
    r = upd(ws)
    got = list(csv.DictReader(open(layout.path(ws, "chequing.csv"), encoding="utf-8")))
    sig = lambda xs: [(x["date"], x["amount"], x["balance"], x["type"]) for x in xs]
    added = len(list(csv.DictReader(open(sp, encoding="utf-8")))) - n0
    chq_spend = sum(1 for x in back if x["type"] in ("Rent", "Bill", "Fee", "Cash", "Payment", "Debit purchase", "Interest") and float(x["amount"]) < 0)
    if r.returncode not in (0, 2) or sig(got) != sig(keep + back) or added != len(buys) + chq_spend:
        return [f"  ✗ ofx download: did not come back as it was (exit {r.returncode}, {len(got)} of {len(keep) + len(back)} ledger rows, "
                f"{added} spending rows, expected {len(buys) + chq_spend}): " + " | ".join((r.stdout + r.stderr).strip().splitlines()[-3:])]
    ws2, keep2, back2, card2 = setup("ofxbad")
    tx2 = [(x["date"], float(x["amount"]), x["description"]) for x in keep2[-3:] + back2]
    del tx2[len(tx2) // 2]                       # one row the bank lists is missing from the file
    write_ofx(os.path.join(ws2, "inbox", "statement.ofx"), [("900000001", "CHECKING", "CAD", back2[-1]["balance"], tx2)])
    r2 = upd(ws2)
    if r2.returncode == 0 and "Nothing written" not in r2.stdout and "by hand" not in r2.stdout:
        return ["  ✗ ofx download: a file with a row missing was taken in"]
    # RBC's shape: tags indented, & written &amp;, a description in NAME and MEMO, an id that ends
    # in the account number the register already has (so no ofxId is needed).
    sys.path.insert(0, os.path.join(root, ".claude", "skills", "update-dashboard"))
    from parsers import ofx as ofx_
    p = os.path.join(base, "rbc_shape.ofx")
    open(p, "w", encoding="utf-8").write("OFXHEADER:100\n<OFX>\n <BANKMSGSRSV1>\n  <STMTTRNRS>\n   <STMTRS>\n    <CURDEF>CAD\n    <BANKACCTFROM>\n"
                       "     <ACCTID>012345024471\n     <ACCTTYPE>CHECKING\n    </BANKACCTFROM>\n    <BANKTRANLIST>\n"
                       "     <STMTTRN>\n      <TRNTYPE>DEBIT\n      <DTPOSTED>20261002120000[-5:EST]\n      <TRNAMT>-20.00\n"
                       "      <FITID>A1\n      <NAME>TO FIND &amp; SAVE                  \n     </STMTTRN>\n"
                       "     <STMTTRN>\n      <TRNTYPE>DEBIT\n      <DTPOSTED>20261003120000[-5:EST]\n      <TRNAMT>-4.50\n"
                       "      <FITID>A2\n      <NAME>C-IDP PURCHASE-1111             \n      <MEMO>CAFE \n     </STMTTRN>\n"
                       "    </BANKTRANLIST>\n    <LEDGERBAL>\n     <BALAMT>975.50\n     <DTASOF>20261103\n    </LEDGERBAL>\n"
                       "   </STMTRS>\n  </STMTTRNRS>\n </BANKMSGSRSV1>\n</OFX>\n")
    got = ofx_.parse(p)
    if [r["description"] for r in got["rows"]] != ["TO FIND & SAVE", "C-IDP PURCHASE-1111 CAFE"] or got["opening"] != 1000.0:
        return [f"  ✗ ofx download: an RBC-shaped file read as {[r['description'] for r in got['rows']]}, opening {got['opening']}"]
    return ["  ✓ ofx download: a chequing month and a card, named by the account ids inside, came back exactly with no balance "
            "asked; a file with a row missing was refused; an RBC-shaped file (indented, &amp;, NAME and MEMO) read right"]


def month_parts_check(root, base):
    """The sentence setup ends with: its parts have to add up to the month's total in spending.csv."""
    r = subprocess.run([sys.executable, os.path.join(root, ".claude", "skills", "setup", "scripts", "month_sentence.py"), root],
                       capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    m = re.match(r"In (\w+) you spent \$([\d,]+): (.+)\.$", r.stdout.strip())
    if not m:
        return [] if r.stdout.startswith("No spending") else [f"  ✗ month sentence: {r.stdout.strip() or r.stderr.strip()[-120:]}"]
    parts = [float(x.replace(",", "")) for x in re.findall(r"\$([\d,]+)", m.group(3))]
    if abs(sum(parts) - float(m.group(2).replace(",", ""))) > len(parts):
        return [f"  ✗ month sentence: the parts do not add up: {r.stdout.strip()}"]
    return [f"  ✓ month sentence: {len(parts)} part(s) add up to the month"]


def card_only_setup_check(root, base):
    """Setup end to end for the smallest user there is: one credit card, two statements, every
    question the files cannot answer skipped (2026-10-28, the first person to set this up had
    exactly that). Draft, scaffold, rebuild, first import: every step has to succeed, the
    checkers have to be clean, the birth year has to stay null and the merchants have to wait
    as one list. Only where the demo can render a card statement (tools/fixtures.py)."""
    if not demo_like(root):
        return []
    ws = os.path.join(base, "cardonly")
    os.makedirs(ws); stage(root, ws)
    man = fixtures_for(ws) or []
    cards = sorted((m for m in man if m["parser"] in ("rbc_visa", "bmo_mastercard")), key=lambda m: m["file"])
    doc = cards[-1]["doc"] if cards else None
    two = [m for m in cards if m["doc"] == doc][-2:]
    if len(two) < 2:
        return []
    for f in os.listdir(os.path.join(ws, "inbox")):
        if not f.startswith("."):
            os.remove(os.path.join(ws, "inbox", f))
    for m in two:
        shutil.copy(m["file"], os.path.join(ws, "inbox"))
    sk = os.path.join(ws, ".claude", "skills")
    step = lambda script, *a: subprocess.run([sys.executable, os.path.join(sk, script), ".", *a],
                                              cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    say = []
    r = step("setup/scripts/propose.py", "--write")
    ans_p = layout.path(ws, "setup-answers.json")
    if r.returncode or not os.path.exists(ans_p):
        return [f"  ✗ card-only setup: the draft failed ({(r.stdout + r.stderr).strip().splitlines()[-1:]})"]
    a = json.load(open(ans_p, encoding="utf-8"))
    a["user"] = "Sam Lee"; a.pop("born", None); a["_open"] = []
    json.dump(a, open(ans_p, "w", encoding="utf-8"), indent=2)
    for script, args in (("setup/scripts/scaffold.py", ("--answers", ans_p, "--write")),
                         ("update-dashboard/scripts/rebuild.py", ("--write",)),
                         ("update-dashboard/scripts/update.py", ("--write",))):
        r = step(script, *args)
        if r.returncode:
            say.append(f"{os.path.basename(script)} exit {r.returncode}: " + " | ".join((r.stdout + r.stderr).strip().splitlines()[-2:]))
            break
    out = run("check_data.py", ["."], ws) + run("check_design.py", dash_args(ws), ws)
    say += [l.strip() for l in out.splitlines() if "✗" in l and "[" in l][:3]
    if json.load(open(layout.path(ws, "profile.json"), encoding="utf-8")).get("born") is not None:
        say.append("a skipped birth year was written as a number")
    waiting = [d for d in json.load(open(layout.path(ws, "decisions.json"), encoding="utf-8"))["decisions"] if d.get("kind") == "merchant"]
    # a chain the starter map knows is filed and not asked (2026-11-12), so nothing may be waiting
    # here; what does wait is asked by the merchant's name, and no purchase of a known chain is Other
    if not all(d.get("match") for d in waiting):
        say.append("a merchant of the first import is waiting without its name")
    import csv as _csv
    rows = list(_csv.DictReader(open(layout.path(ws, "spending.csv"), encoding="utf-8")))
    if not rows or all(r.get("category") == "Other" for r in rows):
        say.append("the first import filed every purchase as Other: the starter map was not used")
    if say:
        return ["  ✗ card-only setup: " + "; ".join(say)]
    return [f"  ✓ card-only setup, end to end: two statements, the questions skipped, draft → scaffold → import clean, {len(waiting)} merchants waiting as one list"]


def demo_like(root):
    p = layout.path(root, "profile.json")
    return os.path.exists(p) and bool(json.load(open(p, encoding="utf-8")).get("demo"))


def starter_check(root, base):
    """A first import put every purchase in Other (2026-10). The starter map of
    common chains (setup/data/starter_merchants.json) suggests a category for a merchant the
    workspace does not know yet: the suggestion is filed and the question is still asked; the
    workspace's own merchants.json wins over it; a merchant it does not know stays Other; and no
    pattern may suggest Subscription, which a first sighting can never be."""
    import types
    sys.path.insert(0, os.path.join(root, ".claude", "skills", "update-dashboard", "scripts"))
    import update
    from check_data import CATEGORIES
    pats = json.load(open(update.STARTER, encoding="utf-8"))["patterns"]
    bad = [p["match"] for p in pats if p["category"] not in CATEGORIES or p["category"] == "Subscription"]
    ws, plan = types.SimpleNamespace(row_cats={}), update.Plan()
    got = []
    for merchant, table in (("TIM HORTONS #1234 OTTAWA ON", {}), ("UBER* EATS", {}), ("LIGHTHOUSE PUBLICATION", {}),
                            ("TIM HORTONS #1234 OTTAWA ON", {"TIM HORTONS OTTAWA": {"category": "Grocery"}})):
        cat, how, key = update.categorise(ws, merchant, table)
        update.note_merchant(plan, key, cat, how, "2026-10-03", "Card 5518 statement")
        got.append((cat, how))
    asked = {d["what"].split(",")[0]: d["default"] for d in plan.decisions}
    want = [("Dining", "starter"), ("Dining", "starter"), ("Other", "new"), ("Grocery", "hit")]
    if got == want and asked == {"LIGHTHOUSE PUBLICATION": "Other"} and len(plan.judged) == 2 and not bad:
        return [f"  ✓ starter map: {len(pats)} chains, none suggesting Subscription; a known chain filed as suggested, said and not asked, the workspace's own entry first, only a stranger asked"]
    return [f"  ✗ starter map: got {got}, asked {asked}" + (f"; patterns outside the seven categories or Subscription: {bad}" if bad else "")]


def demo_clear_check(root, base):
    """Setup on a fresh clone leaves nothing of the demo user behind (2026-10: their statements
    stayed in archive/ and their USER.md stayed loaded). Run the scaffold on a demo copy, with a
    file of the new user's already in archive/ and one with no tag at all: every file carrying a
    demo tag goes, those two stay, and USER.md is the empty stub. A setup refused for bad answers
    first has to leave archive/ exactly as it was."""
    sc = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "setup", "scripts", "scaffold.py"))
    stub = os.path.join(os.path.dirname(os.path.dirname(sc)), "data", "user_stub.md")
    if not (os.path.exists(sc) and os.path.exists(stub)):
        return []
    ws = os.path.join(base, "democlear"); os.makedirs(ws); stage(root, ws)
    edit_json(ws, layout.rel("profile.json"), lambda d: d.__setitem__("demo", True), must_change=False)
    arc = os.path.join(ws, "archive")
    keep = ["20261026_TD_CHQ4021_Chequing Statement-4021 2026-10-26.pdf", "README.txt"]
    for f in keep:
        open(os.path.join(arc, f), "w", encoding="utf-8").close()
    tags = {t for d in json.load(open(layout.path(ws, "accounts.json"), encoding="utf-8"))["documents"]
            for t in d.get("tags", [])}
    demo = lambda: [f for f in os.listdir(arc) if re.match(r"\d{8}_", f) and any(f[9:].startswith(t + "_") for t in tags)]
    before = len(demo())
    ans = os.path.join(base, "democlear-answers.json")
    answers = {"user": "Alex Chen", "born": 1993, "currency": "CAD", "importDay": 26, "accounts": []}
    json.dump(answers, open(ans, "w", encoding="utf-8"))
    refused = subprocess.run([sys.executable, sc, ws, "--answers", ans, "--write"], capture_output=True, encoding="utf-8", errors="replace")
    after_refusal = len(demo())
    answers.update({
        "accounts": [{"inst": "TD", "name": "Everyday Chequing", "kind": "Chequing", "id": "…4021",
                      "balance": 4210.55, "asof": "2026-08-31", "ledger": "chequing.csv",
                      "feeds": "Income, Cash flow, Bank cash",
                      "doc": {"file": "Chequing Statement-4021 <date>.pdf", "closes": 31}}],
        "plan": {"takeHome": 4200, "invest": 900, "everyday": 1800},
        "rules": {"buckets": [{"key": "rest", "name": "Holdings", "catchAll": True}], "maxHoldings": 8},
        "foreign": None})
    json.dump(answers, open(ans, "w", encoding="utf-8"))
    r = subprocess.run([sys.executable, sc, ws, "--answers", ans, "--write"], capture_output=True, encoding="utf-8", errors="replace")
    left, kept = demo(), [f for f in keep if os.path.exists(os.path.join(arc, f))]
    op = os.path.join(ws, "USER.md")
    is_stub = os.path.exists(op) and open(op, encoding="utf-8").read() == open(stub, encoding="utf-8").read()
    if before and refused.returncode != 0 and after_refusal == before and r.returncode == 0 and not left and kept == keep and is_stub:
        return [f"  ✓ setup on the demo: {before} demo statement(s) cleared from archive/, the user's own and an untagged file kept, USER.md the empty stub; a refused setup cleared nothing"]
    tail = (r.stdout + r.stderr).strip().splitlines()[-1:]
    return [f"  ✗ setup on the demo: {before} demo file(s), {after_refusal} after a refused run (exit {refused.returncode}), "
            f"{len(left)} left after setup (exit {r.returncode}{': ' + tail[0] if r.returncode and tail else ''}), "
            f"kept {kept}, USER.md {'the stub' if is_stub else 'not the stub'}"]


def propose_check(ws, man):
    """The setup's first step drafts the register from the first files dropped (propose.py). Given
    the demo user's statements (the fixtures) and broker exports, the draft has to find every
    account the demo register reads a statement for, with the right kind and closing day, and
    every account the holdings export lists — and it has to leave the questions open, because a
    file cannot say who the user is."""
    prop = os.path.normpath(PROPOSE)
    if not os.path.exists(prop):
        return []
    inbox = os.path.join(ws, "_propose_inbox")
    os.makedirs(inbox, exist_ok=True)
    for m in man:
        shutil.copy(m["file"], inbox)
    led = os.path.join(ws, "findata", "ledgers")
    for src_, dst in (("holdings_latest.csv", "holdings-report-2026-09-06.csv"),
                      ("broker_activities.csv", "activities-export-2026-09-06.csv")):
        if os.path.exists(os.path.join(led, src_)):
            shutil.copy(os.path.join(led, src_), os.path.join(inbox, dst))
    r = subprocess.run([sys.executable, prop, ws, "--inbox", inbox, "--json"], capture_output=True, encoding="utf-8", errors="replace")
    try:
        draft = json.loads(r.stdout)
    except ValueError:
        return [f"  ✗ propose: no draft — {(r.stdout or r.stderr).strip().splitlines()[-1:]}"]
    reg = json.load(open(layout.path(ws, "accounts.json"), encoding="utf-8"))
    by_key = {a["key"]: a for a in reg["accounts"]}
    got = [(re.sub(r"\D", "", a["id"] or ""), a["kind"], (a.get("doc") or {}).get("closes"))
           for a in draft["accounts"] if (a.get("doc") or {}).get("parser")]
    miss = []
    rendered = {m["doc"] for m in man}          # only accounts a fixture was drawn for can be found
    for d in reg["documents"]:
        if not d.get("parser") or d["key"] not in rendered:
            continue
        acc = by_key[d["covers"][0]]
        digits = re.sub(r"\D", "", acc["id"] or "")
        day = int(re.sub(r"\D", "", d.get("closes") or "0") or 0)
        if not any(digits.endswith(g) and k == acc["kind"] and c and abs(c - day) <= 3 for g, k, c in got):
            miss.append(f"{d['key']} (…{digits}, {acc['kind']}, closes {day})")
    hp = os.path.join(led, "holdings_latest.csv")
    want_h = len({row["Account Number"] for row in csv.DictReader(open(hp, encoding="utf-8-sig"))
                  if row.get("Account Number")}) if os.path.exists(hp) else 0
    got_h = sum(1 for a in draft["accounts"] if a["id"] and not a["id"].startswith("…") and a.get("balance") is not None
                and a["kind"] in ("TFSA", "RRSP", "FHSA", "Non-registered", "Crypto", "Investment"))
    ids = {q["id"] for q in draft.get("_open", [])}
    # every account the demo moves money between has a statement here, so none is asked by number
    seen = next((q.get("seen") for q in draft.get("_open", []) if q["id"] == "missing"), None)
    if seen:
        miss.append(f"asked about account(s) {', '.join(seen)} that every statement already covers")
    out = []
    ok = not miss and got_h == want_h and {"user", "born"} <= ids
    detail = (f"{len(got)} statement account(s), {got_h} of {want_h} broker account(s), {len(ids)} question(s) left open"
              + (f"; missed {', '.join(miss)}" if miss else "")
              + ("" if {"user", "born"} <= ids else "; the user's name or birth year was not asked"))
    out.append(f"  {'✓' if ok else '✗'} setup draft: {detail}")
    return out


def parser_checks(root, base):
    """Every fixture must parse and reconcile with the row count the ledger has; every real
    statement in archive/ that names a parser must parse and reconcile."""
    lines = []
    ws = os.path.join(base, "parsers")
    os.makedirs(ws); stage(root, ws)
    man = fixtures_for(ws)
    if man:
        good = 0
        for m in man:
            ok, n, detail = parse_one(ws, m["file"], m["parser"])
            if ok and n == m["rows"]:
                good += 1
            else:
                lines.append(f"  ✗ fixture {os.path.basename(m['file'])} ({m['parser']}): {detail} — expected {m['rows']} rows")
        lines.append(f"\n  {'✓' if good == len(man) else '✗'} parsers: {good} of {len(man)} synthetic statements read and reconciled")
        lines += every_parser_check(ws, man)
        lines += credit_balance_check(ws)
        lines += wrap_check(ws)
        lines += propose_check(ws, man)
    arc = os.path.join(root, "archive")
    reg = layout.path(root, "accounts.json")
    if os.path.isdir(arc) and os.path.exists(reg):
        docs = json.load(open(reg, encoding="utf-8")).get("documents", [])
        tag_parser = {t: d["parser"] for d in docs if d.get("parser") for t in d.get("tags", [])}
        real, good = 0, 0
        for f in sorted(os.listdir(arc)):
            m = re.match(r"\d{8}_(.+)$", f)
            # The demo's archive is names only (T2 reads the names); a zero-byte file is a
            # placeholder, not a statement.
            if not m or not f.lower().endswith(".pdf") or os.path.getsize(os.path.join(arc, f)) == 0:
                continue
            tag = next((t for t in sorted(tag_parser, key=len, reverse=True) if m.group(1).startswith(t + "_")), None)
            if not tag:
                continue
            real += 1
            ok, n, detail = parse_one(root, os.path.join(arc, f), tag_parser[tag])
            if ok:
                good += 1
            else:
                lines.append(f"  ✗ archive/{f} ({tag_parser[tag]}): {detail}")
        if real:
            lines.append(f"  {'✓' if good == real else '✗'} parsers: {good} of {real} real statements in archive/ read and reconciled")
    return lines


def update_check(root, base):
    """The import as one local run (update.py, 2026-09-14). Strip the newest statement of every
    parser-read document out of a staged copy, drop the synthetic statement for it into inbox/
    under the bank's own filename, run update.py --write, and expect: the demo's own ledger rows
    and purchases back, banks.json and filings.json as they were, the checkers clean, the rebuild
    idempotent, and a second drop of the same statement to write nothing. This is the proof that
    the script does what the model used to do by hand — and that the model no longer has to
    read a statement a parser can."""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    if not os.path.exists(upd):
        return []
    ws = os.path.join(base, "update"); os.makedirs(ws); stage(root, ws)
    man = fixtures_for(ws)
    if not man:
        return []
    fd = lambda n: layout.path(ws, n)
    LONG = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
            "October", "November", "December")
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    by_key = {a["key"]: a for a in reg["accounts"]}
    docs = {d["key"]: d for d in reg["documents"]}
    newest = {}
    for m in man:
        newest[m["doc"]] = max(newest.get(m["doc"], m), m, key=lambda x: os.path.basename(x["file"]))
    banks = json.load(open(fd("banks.json"), encoding="utf-8"))
    filings = json.load(open(fd("filings.json"), encoding="utf-8"))
    want = {"ledger": {}, "spend": list(csv.DictReader(open(fd("spending.csv"), encoding="utf-8"))),
            "banks": json.loads(json.dumps(banks)), "filings": json.loads(json.dumps(filings["filed"]))}
    dropped = {}
    for key, m in newest.items():
        doc = docs[key]; acc = by_key[doc["covers"][0]]
        tag = re.search(r"(\d{8})\.pdf$", m["file"]).group(1)
        end = datetime.date(int(tag[:4]), int(tag[4:6]), int(tag[6:]))
        if acc.get("ledger"):
            rows = list(csv.DictReader(open(fd(acc["ledger"]), encoding="utf-8")))
            want["ledger"][acc["ledger"]] = rows
            keep = [r for r in rows if r["statement"] != f"{acc['stmtTag']}/{tag}"]
            with open(fd(acc["ledger"]), "w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(keep)
            for x in banks["assets"]:
                if x["account"] == acc["name"]:
                    x["balance"], x["asof"] = float(keep[-1]["balance"]), keep[-1]["date"]
            for a in reg["accounts"]:
                if a["key"] == acc["key"]:
                    a["balance"], a["asof"] = float(keep[-1]["balance"]), keep[-1]["date"]
        else:
            tagend = f"[{acc['spendTag']}/{tag}]"
            cur = list(csv.DictReader(open(fd("spending.csv"), encoding="utf-8")))
            keep = [r for r in cur if not r["note"].endswith(tagend)]
            with open(fd("spending.csv"), "w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=["date", "amount", "currency", "category", "note"]); w.writeheader(); w.writerows(keep)
            for x in banks["debts"]:
                if x["account"] == acc["name"]:
                    x["balance"], x["asof"] = 0.0, "2000-01-01"
            for a in reg["accounts"]:
                if a["key"] == acc["key"]:
                    a["balance"], a["asof"] = 0.0, "2000-01-01"
        filings["filed"][key] = [mo for mo in filings["filed"][key] if mo != end.strftime("%Y-%m")]
        name = doc["file"].replace("<Month D, YYYY>", f"{LONG[end.month - 1]} {end.day}, {end.year}").replace("<date>", end.isoformat())
        if m["parser"] == "rbc_visa":
            name = f"{tag}.pdf"      # the way an RBC download really arrives: the statement has to name itself
        # Two documents under one filename pattern (2026-10-28): the first arrives the way an
        # upload renames it, underscores for spaces and commas; the second under the OTHER one's
        # close day, so only the account it prints can say which it is.
        twins = sorted(k for k, d in docs.items() if d.get("parser") and d.get("file") == doc.get("file"))
        if len(twins) > 1 and key == twins[0]:
            name = name.replace(", ", " ").replace(" ", "_")
        elif len(twins) > 1 and key == twins[1]:
            other = int(re.search(r"\d+", docs[twins[0]].get("closes", "")).group(0))
            name = f"{LONG[end.month - 1]} {other}, {end.year}.pdf"
        shutil.copy(m["file"], os.path.join(ws, "inbox", name))
        dropped[key] = (name, f"{tag}_{doc['tags'][0]}_{name}")
    json.dump(banks, open(fd("banks.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    json.dump(filings, open(fd("filings.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    json.dump(reg, open(fd("accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)

    def go():
        r = subprocess.run([sys.executable, upd, ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        return r.returncode, r.stdout + r.stderr
    rc, out = go()
    bad = []
    if rc != 0:
        bad.append(f"update.py exited {rc}: " + " | ".join(out.strip().splitlines()[-3:]))
    # A twin under the other one's close day is named by the account it prints (identify.py, 1.5.0,
    # the only way a file is named): the ledgers below hold it — a misnamed file lands its rows
    # in the other account's ledger and fails the comparison.
    for ledger, rows in want["ledger"].items():
        now = list(csv.DictReader(open(fd(ledger), encoding="utf-8")))
        if len(now) != len(rows):
            bad.append(f"{ledger}: {len(now)} rows, the demo had {len(rows)}")
        for a, b in zip(rows, now):
            if any(a[c] != b[c] for c in ("date", "description", "amount", "balance", "statement", "type")):
                bad.append(f"{ledger} {a['date']} {a['description'][:30]!r}: got {b['amount']} / {b['balance']} / {b['type']!r}, demo {a['amount']} / {a['balance']} / {a['type']!r}")
    key = lambda r: (r["date"], r["amount"], r["note"].rsplit("[", 1)[-1])
    o = {key(r): r for r in want["spend"]}
    n = {key(r): r for r in csv.DictReader(open(fd("spending.csv"), encoding="utf-8"))}
    for k in sorted(set(o) - set(n)):
        bad.append(f"spending.csv lost {k[0]} {k[1]} {k[2]}")
    for k in sorted(set(n) - set(o)):
        bad.append(f"spending.csv gained {k[0]} {k[1]} {k[2]}")
    for k in sorted(set(o) & set(n)):
        if o[k]["category"] != n[k]["category"]:
            bad.append(f"spending.csv {k[0]} {o[k]['note'][:30]!r}: {n[k]['category']}, the demo had {o[k]['category']}")
    nb = json.load(open(fd("banks.json"), encoding="utf-8"))
    for side in ("assets", "debts"):
        for a, b in zip(want["banks"][side], nb[side]):
            if (a["balance"], a["asof"]) != (b["balance"], b["asof"]):
                bad.append(f"banks.json {a['account']}: {b['balance']} @ {b['asof']}, the demo had {a['balance']} @ {a['asof']}")
    nf = json.load(open(fd("filings.json"), encoding="utf-8"))["filed"]
    for k, v in want["filings"].items():
        if nf.get(k) != v:
            bad.append(f"filings.json {k}: {nf.get(k)}, the demo had {v}")
    left = [f for f in os.listdir(os.path.join(ws, "inbox")) if not f.startswith(".")]
    if left:
        bad.append(f"inbox/ still holds {left}")
    for script, args in (("check_data.py", ["."]), ("check_design.py", dash_args(ws))):
        o2 = run(script, args, ws)
        if "✗" in o2:
            bad.append(f"{script} after the run: " + "; ".join(l.strip() for l in o2.splitlines() if l.strip().startswith("✗"))[:300])
    r2 = subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), "."], cwd=ws, capture_output=True, encoding="utf-8", errors="replace")
    if "nothing to do" not in r2.stdout:
        bad.append("rebuild still had changes after the run")
    # the same statement again: nothing written twice, and the file archived as a redrop
    name, arc_name = next(iter(dropped.values()))
    shutil.copy(os.path.join(ws, "archive", arc_name), os.path.join(ws, "inbox", name))
    n_before = sum(len(csv_rows_of(fd(l))) for l in want["ledger"]) + len(csv_rows_of(fd("spending.csv")))
    rc3, out3 = go()
    n_after = sum(len(csv_rows_of(fd(l))) for l in want["ledger"]) + len(csv_rows_of(fd("spending.csv")))
    if rc3 != 0 or n_after != n_before or not any("(redrop)" in f for f in os.listdir(os.path.join(ws, "archive"))):
        bad.append(f"a second drop of {name}: exit {rc3}, rows {n_before} → {n_after}")
    # a statement no parser reads, transcribed by eye and handed back with --hand: the savings
    # statement again, with its parser taken out of the register, dropped under a name nothing
    # matches. The run has to stop on it, then file it from the transcription — and refuse a
    # transcription whose rows do not add up.
    sav = next((k for k, d in docs.items() if d.get("parser") == "bmo_banking" and d["file"].endswith("-2.pdf")), None)
    if sav and sav in newest:
        m = newest[sav]; acc = by_key[docs[sav]["covers"][0]]
        tag = re.search(r"(\d{8})\.pdf$", m["file"]).group(1)
        rows_all = list(csv.DictReader(open(fd(acc["ledger"]), encoding="utf-8")))
        keep = [r for r in rows_all if r["statement"] != f"{acc['stmtTag']}/{tag}"]
        with open(fd(acc["ledger"]), "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows_all[0].keys())); w.writeheader(); w.writerows(keep)
        reg2 = json.load(open(fd("accounts.json"), encoding="utf-8"))
        for d in reg2["documents"]:
            if d["key"] == sav:
                d["parser"] = None
        json.dump(reg2, open(fd("accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        shutil.copy(m["file"], os.path.join(ws, "inbox", "scan.pdf"))
        rc4, out4 = go()
        if rc4 != 1 or "scan.pdf" not in out4:
            bad.append(f"a statement with no parser under an unmatched name: expected a stop, got exit {rc4}")
        sys.path.insert(0, os.path.dirname(os.path.dirname(upd)))
        from parsers import parse as parse_file  # the transcription, as the model would make it
        res = parse_file(m["file"], "bmo_banking")
        hand = [{"file": "scan.pdf", "doc": sav, "account": res["account"], "period": res["period"],
                 "opening": res["opening"], "closing": res["closing"], "rows": res["rows"], "totals": res["totals"]}]
        hp = os.path.join(base, "hand.json")
        wrong = json.loads(json.dumps(hand)); wrong[0]["rows"][0]["amount"] = round(wrong[0]["rows"][0]["amount"] + 10, 2)
        json.dump(wrong, open(hp, "w", encoding="utf-8"))
        r5 = subprocess.run([sys.executable, upd, ".", "--write", "--hand", hp], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        # 1.4.0 (R5): a transcription that does not add up holds its own file in inbox/, nothing
        # else; the run finishes. Its rows must not be in the ledger.
        held_rows = list(csv.DictReader(open(fd(acc["ledger"]), encoding="utf-8")))
        if (r5.returncode != 0 or "does not add up" not in r5.stdout or len(held_rows) != len(keep)
                or not os.path.exists(os.path.join(ws, "inbox", "scan.pdf"))):
            bad.append(f"a transcription off by $10 was not held in inbox/ (exit {r5.returncode}, "
                       f"{len(held_rows)} of {len(keep)} rows)")
        json.dump(hand, open(hp, "w", encoding="utf-8"))
        r6 = subprocess.run([sys.executable, upd, ".", "--write", "--hand", hp], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        now = list(csv.DictReader(open(fd(acc["ledger"]), encoding="utf-8")))
        core = ("date", "description", "amount", "balance", "statement", "type")
        if r6.returncode != 0 or len(now) != len(rows_all) or any(a[c] != b[c] for a, b in zip(rows_all, now) for c in core):
            bad.append(f"the transcribed savings statement did not come back as the demo had it (exit {r6.returncode}, {len(now)} of {len(rows_all)} rows)")
    n_led = sum(len(v) for v in want["ledger"].values())
    if bad:
        return ["  ✗ update.py: " + b for b in bad[:8]]
    return [f"  ✓ update.py: {len(newest)} statements round-tripped — {n_led} ledger rows and every purchase back where the "
            f"demo had them, banks and filings as they were, a date-only PDF named by its contents, a renamed one recognised and a card under the chequing's date named by the account it prints, checkers clean, rebuild idempotent, a second drop wrote nothing, a transcribed statement filed and a wrong one held in inbox/"]


def strip_statement(ws, m):
    """Take one statement's rows out of its ledger and out of spending.csv — a card's rows are
    only there; a bank account's bills (the rent, the hydro) are in both — and the copies of its
    balance, drop the PDF into inbox/ under the bank's own filename, the way update_check does.
    Until 2026-12-10 a bank statement's bills stayed in spending.csv and the import added them
    again: the walk-through saw September's rent twice."""
    fd = lambda n: layout.path(ws, n)
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    docs = {d["key"]: d for d in reg["documents"]}; by_key = {a["key"]: a for a in reg["accounts"]}
    LONG = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
            "October", "November", "December")
    doc = docs[m["doc"]]; acc = by_key[doc["covers"][0]]
    tag = re.search(r"(\d{8})\.pdf$", m["file"]).group(1)
    end = datetime.date(int(tag[:4]), int(tag[4:6]), int(tag[6:]))
    if acc.get("spendTag"):
        sp = [r for r in csv.DictReader(open(fd("spending.csv"), encoding="utf-8"))
              if not r["note"].endswith(f"[{acc['spendTag']}/{tag}]")]
        with open(fd("spending.csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["date", "amount", "currency", "category", "note"]); w.writeheader(); w.writerows(sp)
    if not acc.get("ledger"):
        # a card: its balance is a debt known again on import
        for p, side in (("banks.json", "debts"), ("accounts.json", "accounts")):
            j = json.load(open(fd(p), encoding="utf-8"))
            for x in j[side]:
                if x.get("account", x.get("name")) == acc["name"] and (side == "debts" or x["key"] == acc["key"]):
                    x["balance"], x["asof"] = 0.0, "2000-01-01"
            json.dump(j, open(fd(p), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        keep = None
    else:
        rows = list(csv.DictReader(open(fd(acc["ledger"]), encoding="utf-8")))
        keep = [r for r in rows if r["statement"] != f"{acc['stmtTag']}/{tag}"]
        with open(fd(acc["ledger"]), "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(keep)
    for p, side in (() if keep is None else (("banks.json", "assets"), ("accounts.json", "accounts"))):
        j = json.load(open(fd(p), encoding="utf-8"))
        for x in j[side]:
            if x.get("account", x.get("name")) == acc["name"] and (side == "assets" or x["key"] == acc["key"]):
                x["balance"], x["asof"] = float(keep[-1]["balance"]), keep[-1]["date"]
        json.dump(j, open(fd(p), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    fl = json.load(open(fd("filings.json"), encoding="utf-8"))
    fl["filed"][m["doc"]] = [mo for mo in fl["filed"][m["doc"]] if mo != end.strftime("%Y-%m")]
    json.dump(fl, open(fd("filings.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    name = doc["file"].replace("<Month D, YYYY>", f"{LONG[end.month - 1]} {end.day}, {end.year}").replace("<date>", end.isoformat())
    shutil.copy(m["file"], os.path.join(ws, "inbox", name))
    return acc["ledger"]


def update_batch_check(root, base):
    """Three ways a real month went wrong (2026-10-25), each planted in a staged copy:
    two months of one account dropped together (the second was checked against the ledger on
    disk and refused as "a statement in between is missing"); a broker export carrying an account
    the register never heard of (counted on the Investing pages without anyone deciding); and an
    activities export whose columns changed (the run stopped halfway, after the ledgers were
    written)."""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    if not os.path.exists(upd):
        return []
    ws = os.path.join(base, "batch"); os.makedirs(ws); stage(root, ws)
    man = fixtures_for(ws)
    if not man:
        return []
    fd = lambda n: layout.path(ws, n)
    LONG = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
            "October", "November", "December")
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    by_key = {a["key"]: a for a in reg["accounts"]}
    docs = {d["key"]: d for d in reg["documents"]}
    bad, did = [], []

    def go(*extra):
        r = subprocess.run([sys.executable, upd, ".", "--write", *extra], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        return r.returncode, r.stdout + r.stderr

    strip = lambda m: strip_statement(ws, m)

    # 1. two months of one account in one batch: the older one has to be filed first, and the
    # newer one checked against the ledger as the older one leaves it
    two = None
    for k, d in docs.items():
        mine = sorted((m for m in man if m["doc"] == k), key=lambda m: os.path.basename(m["file"]))
        if d.get("parser") and by_key[d["covers"][0]].get("ledger") and len(mine) >= 2:
            two = mine[-2:]
            break
    if two:
        ledger = by_key[docs[two[0]["doc"]]["covers"][0]]["ledger"]
        want = list(csv.DictReader(open(fd(ledger), encoding="utf-8")))
        strip(two[1]); strip(two[0])
        subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)
        rc, out = go()
        now = list(csv.DictReader(open(fd(ledger), encoding="utf-8")))
        core = ("date", "description", "amount", "balance", "statement")
        if rc != 0 or len(now) != len(want) or any(a[c] != b[c] for a, b in zip(want, now) for c in core):
            bad.append(f"two months of {two[0]['doc']} in one batch: exit {rc}, {len(now)} of {len(want)} rows — "
                       + " | ".join(l.strip() for l in out.splitlines() if "✗" in l)[:200])
        else:
            did.append("two months of one account filed in one batch")

        # 1b. the same two months under the names an earlier archive gave them (2026-12-04): each
        # starts with the day it was filed away, and here the newer one's is the earlier day. The
        # batch goes by the period each statement prints, not by the name.
        tag = docs[two[0]["doc"]]["tags"][0]
        inbox = os.path.join(ws, "inbox")
        for m, filed in ((two[1], "20000101"), (two[0], "20000102")):
            before = set(os.listdir(inbox))
            strip(m)
            new = (set(os.listdir(inbox)) - before).pop()
            os.rename(os.path.join(inbox, new), os.path.join(inbox, f"{filed}_{tag}_{new}"))
        subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)
        rc, out = go()
        now = list(csv.DictReader(open(fd(ledger), encoding="utf-8")))
        if rc != 0 or len(now) != len(want) or any(a[c] != b[c] for a, b in zip(want, now) for c in core):
            bad.append(f"two months of {two[0]['doc']} under archive names, the newer filed away first: exit {rc}, "
                       f"{len(now)} of {len(want)} rows — " + " | ".join(l.strip() for l in out.splitlines() if "✗" in l)[:200])
        else:
            did.append("two months under archive names filed by the period they print")

        # 3b. an activities export with a column the ledger never had is kept, the column added
        # and left blank in the rows already in the books, and the statement dropped beside it is
        # written too (2026-12-14: Wealthsimple added account_name, and the import used to stop)
        act = fd("broker_activities.csv")
        if os.path.exists(act) and docs.get("Activities"):
            hdr = next(csv.reader(open(act, encoding="utf-8")))
            n_led = len(list(csv.DictReader(open(fd(ledger), encoding="utf-8"))))
            n_act = len(list(csv.DictReader(open(act, encoding="utf-8"))))
            strip(two[1])
            row = dict(next(csv.DictReader(open(act, encoding="utf-8"))), effective_date="2099-01-02", net_cash_amount="4.56")
            with open(os.path.join(ws, "inbox", "activities-export-2099-01-02.csv"), "w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=hdr + ["brand new column"]); w.writeheader()
                w.writerow(dict(row, **{"brand new column": "x"}))
            rc, out = go()
            after = len(list(csv.DictReader(open(fd(ledger), encoding="utf-8"))))
            now = list(csv.DictReader(open(act, encoding="utf-8")))
            if rc not in (0, 2) or after != n_led or len(now) != n_act + 1 or list(now[0].keys()) != hdr + ["brand new column"] \
                    or now[0]["brand new column"] != "" or now[-1]["brand new column"] != "x":
                bad.append(f"an activities export with a new column: exit {rc}, {ledger} {after} of {n_led} rows, "
                           f"activities {len(now)} of {n_act + 1} (expected the column kept and both files written)")
            else:
                did.append("an export with a new column kept it, and the statement beside it was written")

    # 3a. the broker drops a column: rows are lined up by name, the missing one left blank
    act = fd("broker_activities.csv")
    if os.path.exists(act) and docs.get("Activities"):
        rows = list(csv.DictReader(open(act, encoding="utf-8")))
        hdr = list(rows[0].keys()); gone = hdr[-7]          # any column but the first
        # dated after the row 3b leaves in the books, so it is the last row once merged
        new = dict(rows[-1], effective_date="2099-01-03", net_cash_amount="1.23")
        with open(os.path.join(ws, "inbox", "activities-export-2099-01-03.csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=[c for c in hdr if c != gone]); w.writeheader()
            w.writerow({c: v for c, v in new.items() if c != gone})
        rc, out = go()
        now = list(csv.DictReader(open(act, encoding="utf-8")))
        last = now[-1] if now else {}
        if rc not in (0, 2) or list(now[0].keys()) != hdr or len(now) != len(rows) + 1 \
                or last.get("net_cash_amount") != "1.23" or last.get(gone) != "":
            bad.append(f"an activities export missing {gone!r}: exit {rc}, {len(now)} rows (expected {len(rows) + 1}, lined up by name)")
        else:
            did.append(f"an export missing a column merged by name")

    # 2. a broker account listed as not the user's: the run files the export and no position of it
    # reaches the page. One the register does not know is added as a long-term investment and said
    # (update.broker_accounts, 2026-12-14: it used to stop the run and be asked about).
    hold = fd("holdings_latest.csv")
    if os.path.exists(hold) and docs.get("Holdings"):
        rows = list(csv.DictReader(open(hold, encoding="utf-8")))
        alien = dict(rows[0], **{"Account Name": "someone else", "Account Number": "ZZ0000000CAD",
                                 "Symbol": "ZZZQ", "Name": "Not the user's fund"})
        new = dict(rows[0], **{"Account Name": "Opened since", "Account Number": "ZZ1111111CAD",
                               "Symbol": "ZZZR", "Name": "A new account's fund"})
        def export(name, extra):
            with open(os.path.join(ws, "inbox", name), "w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows + extra)
        reg2 = json.load(open(fd("accounts.json"), encoding="utf-8"))
        reg2["notOwned"] = [{"id": "ZZ0000000CAD", "whose": "someone else", "why": "selftest", "asof": "2099-01-01"}]
        json.dump(reg2, open(fd("accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        export("holdings-report-2099-01-01.csv", [alien])
        rc, out = go()
        page = open(os.path.join(ws, dash_args(ws)[0]), encoding="utf-8").read()   # relative to the copy, not to here
        filed = "ZZZQ" in open(hold, encoding="utf-8").read()
        listed = any(a.get("id") == "ZZ0000000CAD" for a in json.load(open(fd("accounts.json"), encoding="utf-8"))["accounts"])
        if rc not in (0, 2) or not filed or "ZZZQ" in page or listed:
            bad.append(f"an account listed as not the user's: exit {rc}, in the export {filed}, on the page {'ZZZQ' in page}, "
                       f"registered {listed}")
        else:
            did.append("an account not the user's filed and kept off the page")
        export("holdings-report-2099-01-02.csv", [new])
        rc, out = go()
        row = next((a for a in json.load(open(fd("accounts.json"), encoding="utf-8"))["accounts"] if a.get("id") == "ZZ1111111CAD"), None)
        if rc not in (0, 2) or not row or row.get("role") != "grow" or "added as a long-term investment" not in out:
            bad.append(f"a holdings export with an account the register does not know: exit {rc}, "
                       f"registered {(row or {}).get('role')!r}, said {'added as a long-term investment' in out}")
        else:
            did.append("an unknown broker account added as a long-term investment and said")

    if bad:
        return ["  ✗ update.py batch: " + b for b in bad]
    return [f"  ✓ update.py batch: " + "; ".join(did)] if did else []


# ---------------------------------------------------------------- missing statements (1.4.0)
LONG_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
               "October", "November", "December")


def _tag_date(tag):
    t = tag[-8:]
    return datetime.date(int(t[:4]), int(t[4:6]), int(t[6:]))


def _pull(ws, key, tags, fresh=False):
    """Take statements out of the books as if they had never arrived: the account's ledger rows
    (or, for a card, its spending rows), the spending a ledger statement wrote, its statements.csv
    row and its filings month. banks.json keeps what it says (an older statement never moves it),
    unless `fresh`: then the account is as a setup leaves it, its balance not yet known."""
    fd = lambda n: layout.path(ws, n)
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    acc = next(a for a in reg["accounts"] if a["key"] == key)
    doc = next(d for d in reg["documents"] if key in (d.get("covers") or []) and d.get("parser"))
    ends = {t[-8:] for t in tags}
    if acc.get("ledger"):
        rows = list(csv.DictReader(open(fd(acc["ledger"]), encoding="utf-8")))
        with open(fd(acc["ledger"]), "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader()
            w.writerows([r for r in rows if r["statement"] not in tags])
    sp = list(csv.DictReader(open(fd("spending.csv"), encoding="utf-8")))
    gone = re.compile(r"\[" + re.escape(acc.get("spendTag") or "~") + r"/(\d{8})\]\s*$")
    with open(fd("spending.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "amount", "currency", "category", "note"]); w.writeheader()
        w.writerows([r for r in sp if not ((m := gone.search(r["note"])) and m.group(1) in ends)])
    st = list(csv.DictReader(open(fd("statements.csv"), encoding="utf-8")))
    with open(fd("statements.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(st[0].keys())); w.writeheader()
        w.writerows([r for r in st if not (r["account"] == key and r["statement"][-8:] in ends)])
    fl = json.load(open(fd("filings.json"), encoding="utf-8"))
    months = {f"{e[:4]}-{e[4:6]}" for e in ends}
    fl["filed"][doc["key"]] = [m for m in fl["filed"].get(doc["key"], []) if m not in months]
    json.dump(fl, open(fd("filings.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    for p, side in ((("banks.json", "assets"), ("banks.json", "debts"), ("accounts.json", "accounts")) if fresh else ()):
        j = json.load(open(fd(p), encoding="utf-8"))
        for x in j.get(side, []):
            if x.get("account", x.get("name")) == acc["name"] and (p == "banks.json" or x["key"] == key):
                x["balance"], x["asof"] = 0.0, "2000-01-01"
        json.dump(j, open(fd(p), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    return acc, doc


def _drop(ws, src, end, prefix="", suffix=""):
    """A statement into inbox/ under the bank's own name: `<Month D, YYYY>.pdf`."""
    name = f"{prefix}{LONG_MONTHS[end.month - 1]} {end.day}, {end.year}{suffix}.pdf"
    shutil.copy(src, os.path.join(ws, "inbox", name))
    return name


def _bmo_pdf(ws, out, acc, start, end, opening, rows):
    """A BMO bank statement made by the fixture writer itself, with what this case needs in it."""
    import importlib.util
    sp = importlib.util.spec_from_file_location("fx_ms", os.path.join(ws, "tools", "fixtures.py"))
    fx = importlib.util.module_from_spec(sp); sp.loader.exec_module(fx)
    holder = json.load(open(layout.path(ws, "profile.json"), encoding="utf-8")).get("user", "User")
    digits = re.sub(r"\D", "", acc.get("id") or "") or "0000"
    fx.write_pdf(out, fx.bmo_banking(acc["name"], digits, start, end, opening, rows, holder))
    return out


def missing_statements_check(root, base):
    """A missing month is a state, not an error (1.4.0; requirements section 五, every case an
    automatic test). On 2026-12-04 a user's first import stopped on "a statement in between is
    missing" with nothing missing; and the design behind it stopped every account on one gap, had
    no way past a month that can never be had, and never noticed a card's missing month. Each case
    is a staged copy of the demo with statements taken out of the books and dropped back as the
    fixture writer renders them:

      1  seven months under one archive day, out of order        all filed, no gap
      2  Jan, Feb, Apr                                            a gap, its difference, its months skipped
      3  then Mar                                                 the gap closes, the months come back
      4  Jul–Sep filed, then Jan–Jun                              all filed, the ledger in date order
      5  Feb's opening wrong, its dates meeting Jan               Feb alone held; the rest written
      6  savings with no statement for a quiet month              continuous, no gap
      7  a card with a month missing                              a gap; the months skipped
      8  case 2's gap answered "can't get it"                     not listed to fetch; months still skipped
      9  one statement dropped twice                              written once
      10 case 5 in Chinese                                        the reason in Chinese
      11 savings that keep only a balance, a quiet month          its period kept; nothing missing
      12 the same with balances that do not meet                  filed; the month missing on the page and in
                                                                  step 1; no month left out of comparisons
      13 case 12's rows gone, as schema 29 left them              read again from archive/ by the migration"""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    scripts = os.path.dirname(upd)
    if not os.path.exists(os.path.join(scripts, "statements.py")):
        return []
    sys.path.insert(0, scripts)
    import statements as st_mod
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts"))
    import strings as str_mod
    bad, did = [], []

    def staged(name):
        ws = os.path.join(base, name); os.makedirs(ws); stage(root, ws)
        man = fixtures_for(ws)
        return ws, man

    def go(ws, *extra):
        r = subprocess.run([sys.executable, upd, ".", "--write", "--json", *extra], cwd=ws, capture_output=True, encoding="utf-8", errors="replace",
                           timeout=600, env=dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1"))
        try:
            return r.returncode, json.loads(r.stdout[r.stdout.index("{"):])
        except ValueError:
            return r.returncode, {"raw": (r.stdout + r.stderr)[-400:]}

    def rebuild(ws):
        subprocess.run([sys.executable, os.path.join(scripts, "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)

    def page(ws, name):
        """A constant as rebuild derives it, from the workspace as it stands."""
        r = subprocess.run([sys.executable, "-c", "import sys, json; sys.path.insert(0, sys.argv[1]); import rebuild; "
                            "print(json.dumps(rebuild.derive(rebuild.load(sys.argv[2]))[sys.argv[3]]))", scripts, ws, name],
                           capture_output=True, encoding="utf-8", errors="replace")
        return json.loads(r.stdout)

    def gaps_of(ws, key):
        return [g for g in st_mod.gaps(st_mod.load(ws)) if g["account"] == key]

    def ledger(ws, acc):
        return list(csv.DictReader(open(layout.path(ws, acc["ledger"]), encoding="utf-8")))

    core = ("date", "description", "amount", "balance", "statement")
    same_rows = lambda a, b: len(a) == len(b) and all(x[c] == y[c] for x, y in zip(a, b) for c in core)
    inbox = lambda ws: sorted(n for n in os.listdir(os.path.join(ws, "inbox")) if n.endswith(".pdf"))

    ws0, man0 = staged("ms_probe")
    if not man0:
        return []
    by_doc = {}
    for m in man0:
        by_doc.setdefault(m["doc"], []).append(m)
    for v in by_doc.values():
        v.sort(key=lambda m: os.path.basename(m["file"]))
    reg = json.load(open(layout.path(ws0, "accounts.json"), encoding="utf-8"))
    accs = {a["key"]: a for a in reg["accounts"]}
    docs = {d["key"]: d for d in reg["documents"]}
    chq_doc = next(k for k, d in docs.items() if d.get("parser") == "bmo_banking" and accs[d["covers"][0]].get("spendTag"))
    sav_doc = next(k for k, d in docs.items() if d.get("parser") == "bmo_banking" and k != chq_doc)
    card_doc = next(k for k, d in docs.items() if d.get("parser") == "bmo_mastercard")
    chq, sav, card = (accs[docs[k]["covers"][0]] for k in (chq_doc, sav_doc, card_doc))
    tags = lambda doc: [re.search(r"([A-Z0-9]+_\d{8})\.pdf$", m["file"]).group(1).replace("_", "/") for m in by_doc[doc]]
    full_chq = ledger(ws0, chq)

    # 1 + 4. Jan–Jul under one archive day, in the order the names sort (April first) — and, in
    # another copy, Jan–Jun dropped after Jul–Sep are filed: history before the first statement.
    ws, _ = staged("ms_order")
    t = tags(chq_doc)
    _pull(ws, chq["key"], t, fresh=True)
    for m in by_doc[chq_doc][:7]:
        _drop(ws, m["file"], _tag_date(m["file"][:-4]), prefix=f"20260812_{docs[chq_doc]['tags'][0]}_")
    rebuild(ws)
    rc, out = go(ws)
    want = [r for r in full_chq if r["statement"] in t[:7]]
    now = ledger(ws, chq)
    if rc != 0 or not same_rows(want, now) or gaps_of(ws, chq["key"]) or out.get("held"):
        bad.append(f"case 1: Jan–Jul under one archive day: exit {rc}, {len(now)} of {len(want)} rows, "
                   f"{len(gaps_of(ws, chq['key']))} gap(s), held {out.get('held')}")
    else:
        did.append("1 seven months under one archive day filed in order, no gap")
    ws, _ = staged("ms_history")
    _pull(ws, chq["key"], t[:6])
    for m in by_doc[chq_doc][:6]:
        _drop(ws, m["file"], _tag_date(m["file"][:-4]))
    rebuild(ws)
    rc, out = go(ws)
    now = ledger(ws, chq)
    if rc != 0 or not same_rows(full_chq, now) or gaps_of(ws, chq["key"]):
        bad.append(f"case 4: Jan–Jun after Jul–Sep: exit {rc}, {len(now)} of {len(full_chq)} rows, "
                   f"in order {same_rows(full_chq, now)}, gaps {gaps_of(ws, chq['key'])} — {out.get('held') or out.get('raw', '')}")
    else:
        did.append("4 Jan–Jun filed before Jul–Sep, the ledger in date order")

    # 2, 8, 3. Jan, Feb and Apr: a gap where Mar was, its months skipped and asked about; then
    # "can't get it"; then Mar after all.
    ws, _ = staged("ms_gap")
    _pull(ws, chq["key"], t[:4])
    for i in (0, 1, 3):
        m = by_doc[chq_doc][i]
        _drop(ws, m["file"], _tag_date(m["file"][:-4]))
    rebuild(ws)
    rc, out = go(ws)
    g = gaps_of(ws, chq["key"])
    feb = [r for r in full_chq if r["statement"] == t[1]]
    apr = [r for r in full_chq if r["statement"] == t[3]]
    diff = round(float(apr[0]["balance"]) - float(apr[0]["amount"]) - float(feb[-1]["balance"]), 2)
    skip = page(ws, "MONTH_SKIP")
    months = st_mod.months(g[0]) if len(g) == 1 else []
    asked = [d for d in json.load(open(layout.path(ws, "decisions.json"), encoding="utf-8"))["decisions"]
             if d.get("kind") == "statement" and d.get("status") == "open"]
    filed3 = len({r["statement"] for r in ledger(ws, chq) if r["statement"] in t[:4]})
    if rc != 0 or filed3 != 3 or len(g) != 1 or abs(g[0]["diff"] - diff) > 0.005 \
            or not months or any((skip.get(mo) or {}).get("t") != "usual.skip_gap" for mo in months) or len(asked) != 1:
        bad.append(f"case 2: Jan, Feb, Apr: exit {rc}, {filed3} of 3 filed, gaps {g}, want difference {diff:,.2f}, "
                   f"skipped {[skip.get(mo) for mo in months]}, {len(asked)} question(s)")
    else:
        did.append(f"2 a gap of {g[0]['diff']:+,.2f} recorded, {', '.join(months)} left out, one question")
    # 8. "can't get it": not listed to fetch, the months still out
    fetch = os.path.normpath(os.path.join(scripts, "..", "..", "fetch-statements", "scripts", "fetch.py"))
    import confirm
    q = next((confirm.key_of(d) for d in json.load(open(layout.path(ws, "decisions.json"), encoding="utf-8"))["decisions"]
              if d.get("kind") == "statement" and d.get("status") == "open"), "")
    cf = subprocess.run([sys.executable, os.path.join(scripts, "confirm.py"), ".", "--write", "--set", f"key:{q}=Unavailable"],
                        cwd=ws, capture_output=True, encoding="utf-8", errors="replace")
    listed = subprocess.run([sys.executable, fetch, "missing"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace").stdout
    skip = page(ws, "MONTH_SKIP")
    if cf.returncode != 0 or "missing in between" in listed or not months \
            or any((skip.get(mo) or {}).get("t") != "usual.skip_gap" for mo in months):
        bad.append(f"case 8: can't get it: confirm exit {cf.returncode} {cf.stdout.strip().splitlines()[-1:]}, "
                   f"still listed {'missing in between' in listed}, skipped {[skip.get(mo) for mo in months]}")
    else:
        did.append("8 can't get it: no longer listed to fetch, the months still out")
    m = by_doc[chq_doc][2]
    _drop(ws, m["file"], _tag_date(m["file"][:-4]))
    rc, out = go(ws)
    skip = page(ws, "MONTH_SKIP")
    want = [r for r in full_chq if r["statement"] in t[:4]]
    now = [r for r in ledger(ws, chq) if r["statement"] in t[:4]]
    if rc != 0 or gaps_of(ws, chq["key"]) or any((skip.get(mo) or {}).get("t") == "usual.skip_gap" for mo in months) \
            or not same_rows(want, now):
        bad.append(f"case 3: Mar after the gap: exit {rc}, gaps {gaps_of(ws, chq['key'])}, "
                   f"skipped {[skip.get(mo) for mo in months]}, rows in order {same_rows(want, now)}")
    else:
        did.append("3 the late statement closed the gap, its months came back")

    # 5, 6, 7, 9, 10 in one batch: chequing Jan, Mar and a Feb whose opening was changed (its
    # dates still meet Jan's); savings Jul and a Sep that opens on Jul's closing with no Aug
    # statement (a month with nothing in it); the card's May and Jul with Jun missing; and the
    # newest chequing statement, already in the books, dropped again.
    ws, man = staged("ms_batch")
    _pull(ws, chq["key"], t[:3])
    for i in (0, 2):
        m = by_doc[chq_doc][i]
        _drop(ws, m["file"], _tag_date(m["file"][:-4]))
    feb_end = _tag_date(t[1]); jan_end = _tag_date(t[0])
    off = 250.0
    rows = [{"date": r["date"], "description": r["description"], "amount": float(r["amount"]),
             "balance": round(float(r["balance"]) + off, 2)} for r in feb]
    held_name = _drop(ws, _bmo_pdf(ws, os.path.join(ws, "_feb.pdf"), chq, jan_end + datetime.timedelta(days=1), feb_end,
                                   round(float(feb[0]["balance"]) - float(feb[0]["amount"]) + off, 2), rows), feb_end)
    ts = tags(sav_doc)
    _pull(ws, sav["key"], ts[6:9])
    full_sav = list(csv.DictReader(open(layout.path(ws0, sav["ledger"]), encoding="utf-8")))
    jul = [r for r in full_sav if r["statement"] == ts[6]]
    sep = [r for r in full_sav if r["statement"] == ts[8]]
    _drop(ws, by_doc[sav_doc][6]["file"], _tag_date(ts[6]), suffix="-2")
    bal, srows = float(jul[-1]["balance"]), []
    for r in sep:
        bal = round(bal + float(r["amount"]), 2)
        srows.append({"date": r["date"], "description": r["description"], "amount": float(r["amount"]), "balance": bal})
    _drop(ws, _bmo_pdf(ws, os.path.join(ws, "_sep.pdf"), sav, _tag_date(ts[7]) + datetime.timedelta(days=1), _tag_date(ts[8]),
                       float(jul[-1]["balance"]), srows), _tag_date(ts[8]), suffix="-2")
    tc = tags(card_doc)
    _pull(ws, card["key"], tc[4:7])
    for i in (4, 6):
        m = by_doc[card_doc][i]
        _drop(ws, m["file"], _tag_date(m["file"][:-4]))
    m = by_doc[chq_doc][-1]
    dup = _drop(ws, m["file"], _tag_date(m["file"][:-4]))
    rows_before = len(ledger(ws, chq))
    rebuild(ws)
    rc, out = go(ws)
    held = [n for n, _ in out.get("held") or []]
    sav_now = ledger(ws, sav)
    got = {r["statement"] for r in ledger(ws, chq)}
    if rc not in (0, 2) or held != [held_name] or inbox(ws) != [held_name] or t[1] in got or not {t[0], t[2]} <= got:
        bad.append(f"case 5: a wrong opening: exit {rc}, held {held}, left in inbox {inbox(ws)}, "
                   f"Jan/Mar filed {t[0] in got}/{t[2] in got}, Feb filed {t[1] in got} — {out.get('raw', '')}")
    else:
        did.append("5 only the statement with the wrong opening held; the rest written")
    gs = gaps_of(ws, sav["key"])
    if gs or ts[6] not in {r["statement"] for r in sav_now} or ts[8] not in {r["statement"] for r in sav_now}:
        bad.append(f"case 6: a quiet month: gaps {gs}, savings statements {sorted({r['statement'] for r in sav_now})[-3:]}")
    else:
        did.append("6 a month with no statement and the same balance either side is continuous")
    gc = gaps_of(ws, card["key"])
    skip = page(ws, "MONTH_SKIP")
    cm = st_mod.months(gc[0]) if len(gc) == 1 else []
    if len(gc) != 1 or not cm or any((skip.get(mo) or {}).get("t") != "usual.skip_gap" for mo in cm) \
            or not any(card["key"] in ((skip.get(mo) or {}).get("accounts") or []) for mo in cm):   # by key: the page names it (names.py)
        bad.append(f"case 7: the card's missing month: gaps {gc}, skipped {[skip.get(mo) for mo in cm]}")
    else:
        did.append(f"7 the card's missing month a gap, {', '.join(cm)} left out")
    if len(ledger(ws, chq)) - rows_before != sum(1 for r in full_chq if r["statement"] in (t[0], t[2])) or dup in inbox(ws):
        bad.append(f"case 9: a statement dropped twice: {len(ledger(ws, chq)) - rows_before} rows added, still in inbox {dup in inbox(ws)}")
    else:
        did.append("9 a statement dropped twice written once")
    ht = (out.get("held_t") or [None])[0] or {}
    zh = str_mod.t("zh", ht.get("t", "?"), **{k: v for k, v in ht.items() if k != "t"}) if ht.get("t") in str_mod.S else ""
    english = re.findall(r"[A-Za-z]{3,}", re.sub(re.escape(ht.get("doc", "~")), "", zh))
    if not zh or not re.search(r"[一-鿿]", zh) or english:
        bad.append(f"case 10: the reason in Chinese: {zh or ht!r}")
    else:
        did.append("10 the reason said in Chinese")

    # 11, 12, 13. The savings account as most are set up: its statement gives a balance and no rows
    # are kept (schema 30). Jul, then a Sep with no Aug: opening on Jul's closing, the bank sent
    # none for Aug; opening on another figure, Aug never arrived.
    aug = _tag_date(ts[7]).strftime("%Y-%m")
    sep_pdf = lambda ws, opening: _bmo_pdf(ws, os.path.join(ws, "_sep.pdf"), sav, _tag_date(ts[7]) + datetime.timedelta(days=1), _tag_date(ts[8]),
                                           opening, [dict(r, balance=round(r["balance"] + opening - float(jul[-1]["balance"]), 2)) for r in srows])
    step1 = lambda ws: subprocess.run([sys.executable, fetch, "missing"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace").stdout
    for n, off in ((11, 0.0), (12, 40.0)):
        ws, _ = staged(f"ms_balance_only_{n}")
        _pull(ws, sav["key"], ts[6:9])
        p = layout.path(ws, "accounts.json")
        j = json.load(open(p, encoding="utf-8"))
        a = next(a for a in j["accounts"] if a["key"] == sav["key"])
        a.pop("ledger", None); a.pop("stmtTag", None)
        next(d for d in j["documents"] if d["key"] == sav_doc)["into"] = "banks.json"
        json.dump(j, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        _drop(ws, by_doc[sav_doc][6]["file"], _tag_date(ts[6]))
        _drop(ws, sep_pdf(ws, round(float(jul[-1]["balance"]) + off, 2)), _tag_date(ts[8]))
        rebuild(ws)
        rc, out = go(ws)
        mine = lambda: [r for r in st_mod.of_account(st_mod.load(ws), sav["key"]) if r["to"] >= _tag_date(ts[6]).isoformat()]
        rows, owes = mine(), page(ws, "STMT_OWED").get(sav_doc) or {}
        left_out = [mo for mo, v in page(ws, "MONTH_SKIP").items() if (v or {}).get("t") == "usual.skip_gap"]
        want = [aug] if off else []
        if rc not in (0, 2) or out.get("held") or len(rows) != 2 or rows[1]["opening"] != round(float(jul[-1]["balance"]) + off, 2) \
                or owes.get("missing") != want or ("missing in between" in step1(ws)) != bool(off) or left_out or out.get("gaps"):
            bad.append(f"case {n}: savings that keep only a balance: exit {rc}, held {out.get('held')}, rows {rows}, page {owes}, "
                       f"want {want}, left out {left_out}, said {out.get('gaps')} — {out.get('raw', '')}")
        else:
            did.append(f"{n} balance only, " + (f"{aug} missing on the page and in step 1, no month left out" if off else "a quiet month: nothing missing"))
    st_mod.save(ws, [r for r in st_mod.load(ws) if r not in rows])
    p = layout.path(ws, "profile.json")
    j = json.load(open(p, encoding="utf-8")); j["schema"] = 29
    json.dump(j, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    r = subprocess.run([sys.executable, os.path.join(ws, "tools", "migrate_29to30.py"), ws], cwd=ws, capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or mine() != rows:
        bad.append(f"case 13: read again from archive/: exit {r.returncode}, {mine()} — {(r.stdout + r.stderr)[-300:]}")
    else:
        did.append("13 the same rows read again from archive/ by the migration")
    if bad:
        return ["  ✗ missing statements: " + b for b in bad]
    return ["  ✓ missing statements: " + "; ".join(did)]


def statement_review_check(root, base):
    """What the review of #57 found, each as a case (the missing-statements cases above are the
    requirements'; these are the holes found in them):

      R1 a card month with only a payment, migrated            a row for it; no gap
      R1 a card month whose copy is gone, filings say filed    a period-only row; no gap
      R5 a January statement's December rows a year late      the migration puts them back
      R2 a late statement and a 90-day download in one batch  nothing twice; the gap closed
      R3 a download after migration                            recorded; no D32 warning
      R4 a statement after an unrecorded download, opening off held; with the right opening, filed"""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    scripts = os.path.dirname(upd)
    if not os.path.exists(os.path.join(scripts, "statements.py")) or not demo_like(root):
        return []
    sys.path.insert(0, scripts)
    import statements as st_mod
    bad, did = [], []
    env = dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1")

    def staged(name, prep=None):
        ws = os.path.join(base, name); os.makedirs(ws); stage(root, ws)
        if prep:
            prep(ws)                       # before the statements are rendered from the ledgers
        return ws, fixtures_for(ws)

    def go(ws, *extra):
        r = subprocess.run([sys.executable, upd, ".", "--write", "--json", *extra], cwd=ws, capture_output=True, encoding="utf-8", errors="replace",
                           timeout=600, env=env)
        try:
            return r.returncode, json.loads(r.stdout[r.stdout.index("{"):])
        except ValueError:
            return r.returncode, {"raw": (r.stdout + r.stderr)[-400:]}

    def d32(ws):
        r = subprocess.run([sys.executable, checker(ws, "check_data.py"), "."], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", env=env)
        return [l.strip() for l in (r.stdout + r.stderr).splitlines() if "D32" in l and ("✗" in l or "⚠" in l)]

    rows_of = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))

    def put(p, rows):
        with open(p, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

    ws0, man = staged("rv_probe")
    if not man:
        return []
    reg = json.load(open(layout.path(ws0, "accounts.json"), encoding="utf-8"))
    accs = {a["key"]: a for a in reg["accounts"]}
    docs = {d["key"]: d for d in reg["documents"]}
    chq_doc = next(k for k, d in docs.items() if d.get("parser") == "bmo_banking" and accs[d["covers"][0]].get("spendTag"))
    card_doc = next(k for k, d in docs.items() if d.get("parser") == "bmo_mastercard")
    chq, card = accs[docs[chq_doc]["covers"][0]], accs[docs[card_doc]["covers"][0]]
    full_chq = rows_of(layout.path(ws0, chq["ledger"]))
    full_sp = rows_of(layout.path(ws0, "spending.csv"))
    sig = lambda xs: [(x["date"], x["description"], x["amount"], x["balance"], x["statement"]) for x in xs]

    # R1 + R5: a schema-19 workspace with its statements in archive/, migrated. R5 needs a statement
    # that crosses a year's end, and the demo has none since its data begins on 2026-01-01
    # (2026-12-16): the first chequing statement is made to open a month earlier, its January rows
    # again in the December before, the balance carried back so the chain still closes.
    def year_end(ws):
        p = layout.path(ws, chq["ledger"]); led = rows_of(p)
        first = led[0]["statement"]
        if any(r["date"][5:7] == "12" for r in led if r["statement"] == first):
            return                         # it crosses one already
        jan_rows = [r for r in led if r["statement"] == first and r["date"][5:7] == "01"]
        if not jan_rows:
            return                         # nothing to make one from: R5 says "0 to mend"
        dec = lambda d: f"{int(d[:4]) - 1}-12{d[7:]}"
        bal = round(float(jan_rows[0]["balance"]) - sum(float(r["amount"]) for r in jan_rows)
                    - float(jan_rows[0]["amount"]), 2)
        early = []
        for r in jan_rows:
            bal = round(bal + float(r["amount"]), 2)
            early.append(dict(r, date=dec(r["date"]), balance=f"{bal:.2f}"))
        put(p, early + led)
        sp_p = layout.path(ws, "spending.csv"); sp = rows_of(sp_p)
        own = f"[{chq['spendTag']}/{first[-8:]}]"
        put(sp_p, [dict(r, date=dec(r["date"])) for r in sp if r["note"].rstrip().endswith(own) and r["date"][5:7] == "01"] + sp)

    wy, man_y = staged("rv_year_end", year_end)
    y_chq, y_sp = rows_of(layout.path(wy, chq["ledger"])), rows_of(layout.path(wy, "spending.csv"))
    ws, _ = staged("rv_migrate", year_end)
    for m in man_y:
        d = docs[m["doc"]]
        name = os.path.basename(m["file"])
        shutil.copy(m["file"], os.path.join(ws, "archive", f"{name[-12:-4]}_{d['tags'][0]}_{name}"))
    ctags = sorted({re.search(r"\[(" + re.escape(card["spendTag"]) + r"/\d{8})\]", r["note"]).group(1) for r in y_sp if "[" + card["spendTag"] + "/" in r["note"]})
    pay_only, gone = ctags[4], ctags[2]
    sp = [r for r in y_sp if not r["note"].rstrip().endswith(f"[{pay_only}]") and not r["note"].rstrip().endswith(f"[{gone}]")]
    for f in os.listdir(os.path.join(ws, "archive")):
        if f.endswith(f"{gone.replace('/', '_')}.pdf"):
            os.remove(os.path.join(ws, "archive", f))
    jan = y_chq[0]["statement"]
    late = lambda x: (str(int(x[:4]) + 1) + x[4:]) if x[5:7] == "12" else x
    led = [dict(r, date=late(r["date"])) if r["statement"] == jan else r for r in y_chq]
    sp = [dict(r, date=late(r["date"])) if r["note"].rstrip().endswith(f"[{chq['spendTag']}/{jan[-8:]}]") else r for r in sp]
    put(layout.path(ws, chq["ledger"]), led)
    put(layout.path(ws, "spending.csv"), sp)
    os.remove(layout.path(ws, "statements.csv"))
    pp = layout.path(ws, "profile.json"); prof = json.load(open(pp, encoding="utf-8")); prof["schema"] = 19
    json.dump(prof, open(pp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    r = subprocess.run([sys.executable, os.path.join(ws, "tools", "migrate_19to20.py"), "."], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", env=env)
    recs = st_mod.load(ws)
    have = {x["statement"] for x in recs if x["account"] == card["key"]}
    gc = [g for g in st_mod.gaps(recs) if g["account"] == card["key"]]
    if r.returncode != 0 or gc or pay_only not in have or gone not in have:
        bad.append(f"R1: card months with no purchase, migrated: exit {r.returncode}, gaps {gc}, "
                   f"payment-only month recorded {pay_only in have}, gone month recorded {gone in have} — {r.stdout[-200:]}")
    else:
        did.append("R1 a card month with only a payment, and one whose copy is gone, migrated with no gap")
    now = rows_of(layout.path(ws, chq["ledger"]))
    want_sp = sorted((x["date"], x["amount"], x["note"]) for x in y_sp
                     if not x["note"].rstrip().endswith(f"[{pay_only}]") and not x["note"].rstrip().endswith(f"[{gone}]"))
    got_sp = sorted((x["date"], x["amount"], x["note"]) for x in rows_of(layout.path(ws, "spending.csv")))
    moved = sum(1 for x in y_chq if x["statement"] == jan and x["date"][5:7] == "12")
    errs = d32(ws)
    if not moved or sig(now) != sig(y_chq) or got_sp != want_sp or errs:
        bad.append(f"R5: December rows a year late: {moved} to mend, ledger back {sig(now) == sig(y_chq)}, "
                   f"spending back {got_sp == want_sp}, D32 {errs[:2]}")
    else:
        did.append(f"R5 {moved} December rows filed a year late put back by the migration, spending too, D32 clean")

    # R2 + R3: chequing also fed by a download. March pulled (a gap); then March's PDF and a
    # download repeating the ledger's last six rows plus two new ones, in one batch.
    ws, _ = staged("rv_download")
    ap_ = layout.path(ws, "accounts.json"); reg2 = json.load(open(ap_, encoding="utf-8"))
    reg2["documents"].append({"key": "Chequing download", "ep": "BMO", "file": "accountactivity.csv", "closes": "any time",
                              "feeds": "Pay, transfers, cash flow", "covers": [chq["key"]], "tags": ["BMO_CHQDL"],
                              "into": chq["ledger"], "reconcile": "balance chain", "parser": "csv",
                              "csv": {"header": False, "date": 0, "dateFormat": "%m/%d/%Y", "description": 1, "out": 2, "in": 3, "balance": 4}})
    json.dump(reg2, open(ap_, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    tags_c = sorted({x["statement"] for x in full_chq})
    _pull(ws, chq["key"], [tags_c[2]])
    m = next(x for x in man if os.path.basename(x["file"]) == tags_c[2].replace("/", "_") + ".pdf")
    _drop(ws, m["file"], _tag_date(tags_c[2]))
    bal = float(full_chq[-1]["balance"])
    new = [("2026-09-08", "CAFE OTTAWA ON", -12.50), ("2026-09-10", "BOOKSHOP OTTAWA ON", -30.00)]
    extra = []
    for dt, desc, amt in new:
        bal = round(bal + amt, 2); extra.append({"date": dt, "description": desc, "amount": amt, "balance": bal})
    us = lambda d: f"{d[5:7]}/{d[8:10]}/{d[:4]}"
    dl = [[us(x["date"]), x["description"], f"{-float(x['amount']):.2f}" if float(x["amount"]) < 0 else "",
           f"{float(x['amount']):.2f}" if float(x["amount"]) > 0 else "", f"{float(x['balance']):.2f}"] for x in full_chq[-6:] + extra]
    with open(os.path.join(ws, "inbox", "accountactivity.csv"), "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(dl)
    rc, out = go(ws)
    now = rows_of(layout.path(ws, chq["ledger"]))
    keys = [(x["date"], x["description"], x["amount"]) for x in now]
    twice = len(keys) - len(set(keys))
    gaps = [g for g in st_mod.gaps(st_mod.load(ws)) if g["account"] == chq["key"]]
    if rc not in (0, 2) or twice or sig(now[:len(full_chq)]) != sig(full_chq) or len(now) != len(full_chq) + 2 or gaps:
        bad.append(f"R2: a late statement and a download in one batch: exit {rc}, {twice} row(s) twice, "
                   f"{len(now)} rows for {len(full_chq) + 2}, gaps {gaps} — {out.get('held') or out.get('raw', '')}")
    else:
        did.append("R2 a late statement and a download repeating the ledger's last rows, one batch: nothing twice, the gap closed")
    dl_rec = [x for x in st_mod.load(ws) if x["account"] == chq["key"] and x["statement"].endswith("20260910")]
    errs = d32(ws)
    if not dl_rec or errs:
        bad.append(f"R3: a download after migration: recorded {dl_rec}, D32 {errs[:2]}")
    else:
        did.append("R3 a download recorded in statements.csv, D32 clean")

    # R4: the newest statement's first half in the books as a download nobody recorded; then a
    # PDF for the rest whose opening is off — held; then with the right opening — filed.
    ws, _ = staged("rv_unrecorded")
    newest = tags_c[-1]
    rows_n = [x for x in full_chq if x["statement"] == newest]
    half = len(rows_n) // 2
    cut = rows_n[half - 1]["date"]
    dl_tag = f"{chq['stmtTag']}/{cut.replace('-', '')}"
    led = [x for x in full_chq if x["statement"] != newest] + [dict(x, statement=dl_tag) for x in rows_n[:half]]
    put(layout.path(ws, chq["ledger"]), led)
    put(layout.path(ws, "statements.csv"), [x for x in rows_of(layout.path(ws, "statements.csv"))
                                            if not (x["account"] == chq["key"] and x["statement"] == newest)])
    rest = [{"date": x["date"], "description": x["description"], "amount": float(x["amount"]), "balance": float(x["balance"])}
            for x in rows_n[half:]]
    start = datetime.date.fromisoformat(cut) + datetime.timedelta(days=1)
    opening = round(float(rows_n[half - 1]["balance"]), 2)
    off = [dict(x, balance=round(x["balance"] + 250, 2)) for x in rest]
    name = _drop(ws, _bmo_pdf(ws, os.path.join(ws, "_off.pdf"), chq, start, _tag_date(newest), opening + 250, off), _tag_date(newest))
    rc, out = go(ws)
    held = [n for n, _ in out.get("held") or []]
    if held != [name] or newest in {x["statement"] for x in rows_of(layout.path(ws, chq["ledger"]))}:
        bad.append(f"R4: a statement after an unrecorded download, its opening off by 250: held {held}, exit {rc} — {out.get('raw', '')}")
    else:
        os.remove(os.path.join(ws, "inbox", name))
        _drop(ws, _bmo_pdf(ws, os.path.join(ws, "_ok.pdf"), chq, start, _tag_date(newest), opening, rest), _tag_date(newest))
        rc, out = go(ws)
        recs = st_mod.load(ws)
        errs = d32(ws)
        filed = newest in {x["statement"] for x in rows_of(layout.path(ws, chq["ledger"]))}
        if out.get("held") or not filed or any(g["account"] == chq["key"] for g in st_mod.gaps(recs)) \
                or not any(x["statement"] == dl_tag for x in recs) or errs:
            bad.append(f"R4: with the right opening: held {out.get('held')}, filed {filed}, "
                       f"download recorded {any(x['statement'] == dl_tag for x in recs)}, D32 {errs[:2]}")
        else:
            did.append("R4 a statement after an unrecorded download held when its opening is off, filed when it meets")
    if bad:
        return ["  ✗ statement review: " + b for b in bad]
    return ["  ✓ statement review: " + "; ".join(did)]


def write_check(root, base):
    """A write is all or nothing (2026-10-25: a run died after the ledgers were written, and the
    books had to be taken apart by hand). Make the last step of a run fail — archive/ read-only,
    so the files cannot be moved once findata/ is written — and expect findata/ back byte for
    byte and the file still in inbox/. Then the questions before the write (2026-12-10): the
    look returns them and changes nothing; an answer the write refuses takes the whole write
    back with it; an answer it takes is written with the import, and no copy is left behind."""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    if not os.path.exists(upd):
        return []
    ws = os.path.join(base, "write"); os.makedirs(ws); stage(root, ws)
    hold = layout.path(ws, "holdings_latest.csv")
    if not os.path.exists(hold):
        return []

    def hashes():
        out = {}
        for d, _, fs in os.walk(os.path.join(ws, "findata")):
            for f in fs:
                p = os.path.join(d, f)
                out[os.path.relpath(p, ws)] = hashlib.sha256(open(p, "rb").read()).hexdigest()
        return out

    def go(*a):
        r = subprocess.run([sys.executable, upd, ".", *a], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        return r.returncode, r.stdout + r.stderr

    rows = list(csv.DictReader(open(hold, encoding="utf-8")))
    rows[0]["Market Value"] = f"{float(rows[0]['Market Value']) + 1000:.2f}"   # so the run has something to change
    name = "holdings-report-2099-01-01.csv"
    with open(os.path.join(ws, "inbox", name), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), quoting=csv.QUOTE_ALL); w.writeheader(); w.writerows(rows)
    before = hashes()
    bad = []
    # The last step is moving the statements into archive/; a FILE where the folder should be
    # makes it fail. A read-only folder did too, except for root, which writes anyway: in a cloud
    # session the run went through and this case failed (2026-10-28).
    arc = os.path.join(ws, "archive")
    os.makedirs(arc, exist_ok=True)
    os.rename(arc, arc + ".aside")
    open(arc, "w", encoding="utf-8").close()
    try:
        rc, out = go("--write")
    finally:
        os.remove(arc)
        os.rename(arc + ".aside", arc)
    torn = sorted(k for k in set(before) | set(hashes()) if before.get(k) != hashes().get(k))
    if rc != 1 or "nothing was written" not in out or torn or not os.path.exists(os.path.join(ws, "inbox", name)):
        bad.append(f"a run that failed at its last step: exit {rc}, findata/ changed in {torn[:3]}, "
                   f"file in inbox/ {os.path.exists(os.path.join(ws, 'inbox', name))}")
    # the questions, answered before the write: a statement taken out of the demo and read again
    # asks about its e-Transfers
    man = fixtures_for(ws) or []
    pdfs = [m for m in man if m.get("doc") and m["file"].endswith(".pdf")]
    if not pdfs:
        return ["  ✗ update.py all-or-nothing: " + b for b in bad] if bad else []
    os.remove(os.path.join(ws, "inbox", name))
    strip_statement(ws, max(pdfs, key=lambda m: os.path.basename(m["file"])))
    inbox = sorted(os.listdir(os.path.join(ws, "inbox")))
    before = hashes()
    rc, out = go("--json")
    try:
        qs = ((json.loads(out[out.index("{"):]) or {}).get("questions") or {}).get("items") or []
    except ValueError:
        qs = []
    if rc != 0 or not qs or hashes() != before or sorted(os.listdir(os.path.join(ws, "inbox"))) != inbox:
        bad.append(f"the look: exit {rc}, {len(qs)} question(s), findata/ changed {hashes() != before}")
    elif not all(q.get("key") for q in qs):
        bad.append("the look's questions carry no key to answer them by")
    else:
        rc, out = go("--write", "--set", f"key:{qs[0]['key']}=Not a category")
        torn = sorted(k for k in set(before) | set(hashes()) if before.get(k) != hashes().get(k))
        if rc == 0 or torn or sorted(os.listdir(os.path.join(ws, "inbox"))) != inbox:
            bad.append(f"an answer the write refused: exit {rc}, findata/ changed in {torn[:3]}, inbox/ as it was "
                       f"{sorted(os.listdir(os.path.join(ws, 'inbox'))) == inbox}")
        rc, out = go("--write", "--ok")
        dec = json.load(open(layout.path(ws, "decisions.json"), encoding="utf-8"))["decisions"]
        still = [d for d in dec if d.get("status") == "open"]
        if rc not in (0, 2) or still or os.path.exists(os.path.join(ws, ".undo")):
            bad.append(f"the write with its answers: exit {rc}, {len(still)} still open, "
                       f"copy left in .undo/ {os.path.exists(os.path.join(ws, '.undo'))}")
    if bad:
        return ["  ✗ update.py all-or-nothing: " + b for b in bad]
    return ["  ✓ update.py all-or-nothing: a run that failed at its last step left findata/ and inbox/ as they were; "
            f"the look returned {len(qs)} question(s) and changed nothing, an answer the write refused took it all back, "
            "and the answers were written with the import"]


def drift_check(root, base):
    """preflight says when a CSV export's columns differ from the last one filed — before the
    import, not halfway through it. File one activities export, drop the next with a column gone
    and one new, and expect both named; drop it with the same columns and expect silence."""
    pre = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "preflight.py"))
    ws = os.path.join(base, "drift"); os.makedirs(ws); stage(root, ws)
    act = layout.path(ws, "broker_activities.csv")
    reg = json.load(open(layout.path(ws, "accounts.json"), encoding="utf-8"))
    doc = next((d for d in reg.get("documents", []) if d.get("into") == "broker_activities.csv"), None)
    if not (os.path.exists(pre) and os.path.exists(act) and doc and doc.get("tags")):
        return []
    hdr = next(csv.reader(open(act, encoding="utf-8")))
    with open(os.path.join(ws, "archive", f"20990101_{doc['tags'][0]}_activities-export-2099-01-01.csv"), "w",
              encoding="utf-8", newline="") as fh:
        csv.writer(fh).writerows([hdr, ["2099-01-01"] + [""] * (len(hdr) - 1)])
    name = os.path.join(ws, "inbox", "activities-export-2099-02-01.csv")

    def drop(cols):
        with open(name, "w", encoding="utf-8", newline="") as fh:
            csv.writer(fh).writerows([cols, ["2099-02-01"] + [""] * (len(cols) - 1)])
        r = subprocess.run([sys.executable, pre, "."], cwd=ws, capture_output=True, encoding="utf-8", errors="replace")
        return [l.strip() for l in r.stdout.splitlines() if "columns are not the ones" in l]

    gone = hdr[-7]
    said = drop([c for c in hdr if c != gone] + ["brand new column"])
    quiet = drop(hdr)
    if len(said) == 1 and repr(gone) in said[0] and "'brand new column'" in said[0] and not quiet:
        return ["  ✓ preflight: an export whose columns changed was named before the import, one that did not was not"]
    return [f"  ✗ preflight: columns changed → {said or 'nothing said'}; columns the same → {quiet or 'nothing said'}"]


def own_name_check(root, base):
    """An e-Transfer between the user's own banks names them — by the legal name the bank
    holds, which need not be the name in profile.json (2026-10: the two differed, and $1,000 of
    the user's own money was counted as income). Render the
    statements, give the profile a different everyday name, import a statement that carries an
    own-name e-Transfer, and expect it typed Transfer with nothing asked about it."""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    ws = os.path.join(base, "ownname"); os.makedirs(ws); stage(root, ws)
    man = fixtures_for(ws)
    if not (man and os.path.exists(upd)):
        return []
    fd = lambda n: layout.path(ws, n)
    prof = json.load(open(fd("profile.json"), encoding="utf-8"))
    legal = re.sub(r"[^A-Z0-9]", "", prof["user"].upper())
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    docs = {d["key"]: d for d in reg["documents"]}; by_key = {a["key"]: a for a in reg["accounts"]}
    pick = None
    for m in sorted(man, key=lambda m: os.path.basename(m["file"]), reverse=True):
        acc = by_key[docs[m["doc"]]["covers"][0]]
        if not acc.get("ledger"):
            continue
        tag = re.search(r"(\d{8})\.pdf$", m["file"]).group(1)
        rows = [r for r in csv_rows_of(fd(acc["ledger"])) if r["statement"] == f"{acc['stmtTag']}/{tag}"
                and "TRANSFER" in r["description"].upper() and legal in re.sub(r"[^A-Z0-9]", "", r["description"].upper())]
        if rows:
            pick, ledger, want = m, acc["ledger"], [(r["date"], r["amount"]) for r in rows]
            break
    if not pick:
        return []
    strip_statement(ws, pick)
    prof["user"] = "Em " + prof["user"].split()[-1]          # the name she goes by, not the bank's
    json.dump(prof, open(fd("profile.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)
    n_dec = len(json.load(open(fd("decisions.json"), encoding="utf-8")).get("decisions", []))
    r = subprocess.run([sys.executable, upd, ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    got = {(x["date"], x["amount"]): x["type"] for x in csv_rows_of(fd(ledger))}
    asked = [x["what"] for x in json.load(open(fd("decisions.json"), encoding="utf-8"))["decisions"][n_dec:]
             if x.get("kind") == "transfer" and "no sender" in x["what"]]
    wrong = [(k, got.get(k)) for k in want if got.get(k) != "Transfer"]
    if r.returncode in (0, 2) and not wrong and not asked:
        return [f"  ✓ update.py: an e-Transfer naming the user by the bank's name, not the profile's, filed as their own money ({len(want)} row(s))"]
    return [f"  ✗ update.py: own-name e-Transfer under a different profile name: exit {r.returncode}, typed {wrong}, asked {asked[:2]}"]


def pay_etransfer_check(root, base):
    """Pay that arrives by e-Transfer from no named sender (2026-10-28: pay stopped in
    May, and a same-size e-Transfer every month since waited as Other income). Put one into each
    of the last three statements of a chequing ledger, import the newest, and expect the question
    to suggest Pay; confirm it as suggested and expect the ledger row retyped Payroll."""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    cf = os.path.join(os.path.dirname(upd), "confirm.py")
    ws = os.path.join(base, "payet"); os.makedirs(ws); stage(root, ws)
    if not (os.path.exists(os.path.join(ws, "tools", "fixtures.py")) and os.path.exists(upd)):
        return []
    fd = lambda n: layout.path(ws, n)
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    acc = next((a for a in reg["accounts"] if a.get("ledger") and "Income" in (a.get("feeds") or "")), None)
    if acc is None:
        return []
    AMT, DESC = 1234.56, "Interac e-Transfer Received"
    rows = csv_rows_of(fd(acc["ledger"]))
    for st in sorted({r["statement"] for r in rows})[-3:]:
        i = max(j for j, r in enumerate(rows) if r["statement"] == st)
        rows.insert(i, dict(rows[i], description=DESC, amount=f"{AMT:.2f}", type="Other", label="e-Transfer received"))
    for j in range(1, len(rows)):
        rows[j]["balance"] = f"{float(rows[j - 1]['balance']) + float(rows[j]['amount']):.2f}"
    with open(fd(acc["ledger"]), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    man = fixtures_for(ws) or []
    mine = [m for m in man if next((d for d in reg["documents"] if d["key"] == m["doc"]), {}).get("covers", [None])[0] == acc["key"]]
    if not mine:
        return []
    strip_statement(ws, max(mine, key=lambda m: os.path.basename(m["file"])))
    subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)
    r = subprocess.run([sys.executable, upd, ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    asked = [x for x in json.load(open(fd("decisions.json"), encoding="utf-8"))["decisions"]
             if x.get("status") == "open" and (x.get("credit") or {}).get("amount") == AMT]
    c = subprocess.run([sys.executable, cf, ".", "--write", "--ok"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    typed = [x["type"] for x in csv_rows_of(fd(acc["ledger"])) if x["description"] == DESC]
    # exit 2 from either is the money checks naming the rows planted above, which statements.csv
    # does not know (D32); confirm.py has said them since afterwrite.py (2026-12-12), as update.py did
    if r.returncode in (0, 2) and asked and asked[0].get("suggest") == "Payroll" and c.returncode in (0, 2) and typed and typed[-1] == "Payroll":
        return ["  ✓ update.py: a same-size e-Transfer from no named sender, three months running, suggested as Pay and retyped once confirmed"]
    return [f"  ✗ pay by e-Transfer: update exit {r.returncode}, asked {[(x.get('default'), x.get('suggest')) for x in asked]}, "
            f"confirm exit {c.returncode}, ledger types {typed}"]


def seen_account_check(root, base):
    """An account the statements move money to or from, that nobody registered (2026-10-28, user
    002: a card-only user's chequing account, three other numbers in a chequing ledger). Point one
    transfer in the newest chequing statement at an account the register does not have, import it,
    and expect the update to name that account; the demo's own transfers, all between registered
    accounts, must name none."""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    ws = os.path.join(base, "seenacct"); os.makedirs(ws); stage(root, ws)
    if not (os.path.exists(os.path.join(ws, "tools", "fixtures.py")) and os.path.exists(upd)):
        return []
    fd = lambda n: layout.path(ws, n)
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    acc = next((a for a in reg["accounts"] if a.get("ledger") and "Income" in (a.get("feeds") or "")), None)
    if acc is None:
        return []
    rows = csv_rows_of(fd(acc["ledger"]))
    newest = max(r["statement"] for r in rows)
    i = next((j for j, r in enumerate(rows) if r["statement"] == newest and r["type"] == "Transfer"
              and re.search(r"#\d{3,5}-\d{3,5}", r["description"])), None)
    if i is None:
        return []
    rows[i]["description"] = re.sub(r"#\d{3,5}-\d{3,5}", "#3321-7788", rows[i]["description"])
    with open(fd(acc["ledger"]), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    man = fixtures_for(ws) or []
    mine = [m for m in man if next((d for d in reg["documents"] if d["key"] == m["doc"]), {}).get("covers", [None])[0] == acc["key"]]
    if not mine:
        return []
    strip_statement(ws, max(mine, key=lambda m: os.path.basename(m["file"])))
    subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)
    r = subprocess.run([sys.executable, upd, ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    named = re.findall(r"account …(\d+)", r.stdout)
    if r.returncode in (0, 2) and named == ["7788"]:
        return ["  ✓ update.py: a transfer to an account nobody registered named it (…7788); the registered ones named nothing"]
    return [f"  ✗ unregistered account: update exit {r.returncode}, named {named or 'nothing'}"]


def yearly_check(root, base):
    """A bill paid once a year is spread over twelve months when months are compared (2026-10-29,
    FINANCE.md §3a). Say of one merchant that it is paid once a year, rebuild, and expect each of
    its rows marked `yr` on the page and no other row; then expect the same of a merchant whose
    two charges are a year apart, said of by nobody."""
    rb = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "rebuild.py"))
    sys.path.insert(0, os.path.dirname(rb))
    import categories
    ws = os.path.join(base, "yearly"); os.makedirs(ws); stage(root, ws)
    fd = lambda n: layout.path(ws, n)
    sp = csv_rows_of(fd("spending.csv"))
    mj = json.load(open(fd("merchants.json"), encoding="utf-8"))
    pick = next((e for e in mj["merchants"] if e.get("category") not in ("Housing", "Cash")
                 and any(categories.brand_of(r["note"]) == categories.brand_of(e["match"]) for r in sp)), None)
    if pick is None:
        return []
    pick["every"] = "year"
    json.dump(mj, open(fd("merchants.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    subprocess.run([sys.executable, rb, ".", "--write"], cwd=ws, capture_output=True)
    page = open(main_dash(ws) and os.path.join(ws, main_dash(ws)), encoding="utf-8").read()
    rows = rebuild.baked(page, "SPENDING")
    mine = [e for e in rows if categories.brand_of(e["note"]) == categories.brand_of(pick["match"]) and e["amount"] > 0]
    marked = [e for e in rows if e.get("yr")]
    found = categories.yearly([{"date": "2025-03-14", "amount": "480.00", "note": "ACME INSURANCE [X/1]", "category": "Bills"},
                               {"date": "2026-03-12", "amount": "492.00", "note": "ACME INSURANCE [X/2]", "category": "Bills"},
                               {"date": "2026-03-12", "amount": "4.50", "note": "CAFE [X/2]", "category": "Dining"},
                               {"date": "2026-04-12", "amount": "4.50", "note": "CAFE [X/3]", "category": "Dining"}])
    out = run("check_data.py", ["."], ws)
    if mine and len(marked) == len(mine) and found == {categories.brand_of("ACME INSURANCE")} and "✗" not in out:
        return [f"  ✓ once a year: a merchant said to be yearly has its {len(mine)} row(s) marked for spreading, and two charges a year apart are found by themselves"]
    return [f"  ✗ once a year: marked {len(marked)} of {len(mine)}, found {sorted(found)}" + ("; the checkers then failed" if "✗" in out else "")]


def reward_check(root, base):
    """A card's cash back is income, on its own line, never pay (2026-10-30: a
    redemption sat as a credit nobody claimed). Put a cash-back credit on the newest statement of
    a card, import it, and expect it in rewards.csv, not in spending.csv, and on the page as the
    month's Rewards."""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    ws = os.path.join(base, "reward"); os.makedirs(ws); stage(root, ws)
    if not (os.path.exists(os.path.join(ws, "tools", "fixtures.py")) and os.path.exists(upd)):
        return []
    fd = lambda n: layout.path(ws, n)
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    sp = csv_rows_of(fd("spending.csv"))
    card = next((a for a in reg["accounts"] if a.get("spendTag") and not a.get("ledger")
                 and any(r["note"].endswith("]") and f"[{a['spendTag']}/" in r["note"] for r in sp)), None)
    if card is None:
        return []
    tag = max(r["note"].rsplit("/", 1)[1].rstrip("]") for r in sp if f"[{card['spendTag']}/" in r["note"])
    last = max((r for r in sp if r["note"].endswith(f"[{card['spendTag']}/{tag}]")), key=lambda r: r["date"])
    AMT = 25.00
    sp.append({"date": last["date"], "amount": f"{-AMT:.2f}", "currency": "CAD", "category": "Other",
               "note": f"CASH BACK REDEMPTION [{card['spendTag']}/{tag}]"})
    with open(fd("spending.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "amount", "currency", "category", "note"]); w.writeheader(); w.writerows(sp)
    man = fixtures_for(ws) or []
    mine = [m for m in man if next((d for d in reg["documents"] if d["key"] == m["doc"]), {}).get("covers", [None])[0] == card["key"]
            and m["file"].endswith(f"{tag}.pdf")]
    if not mine:
        return []
    strip_statement(ws, mine[0])
    subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)
    r = subprocess.run([sys.executable, upd, ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    rw = [x for x in csv_rows_of(fd("rewards.csv")) if "CASH BACK" in x["note"].upper()]
    spent = [x for x in csv_rows_of(fd("spending.csv")) if "CASH BACK" in x["note"].upper()]
    page = open(os.path.join(ws, main_dash(ws)), encoding="utf-8").read()
    inv = rebuild.baked(page, "INVEST")
    shown = sum(m.get("rewards", 0) for m in inv.get("cashflow", []))
    if r.returncode in (0, 2) and len(rw) == 1 and float(rw[0]["amount"]) == AMT and not spent and abs(shown - AMT) < 0.01:
        return [f"  ✓ update.py: a card's cash back filed as a reward ({AMT:.2f} in rewards.csv, none in spending, the month's Rewards on the page)"]
    return [f"  ✗ cash back: update exit {r.returncode}, rewards.csv {[(x['date'], x['amount']) for x in rw]}, "
            f"spending {len(spent)} row(s), page Rewards {shown}"]


def broker_gift_check(root, base):
    """A deposit straight into the broker that the user says was family money (2026-10-30). Declare
    one of the demo's real deposits and expect it on the month's Gift line, with the checkers clean."""
    rb = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "rebuild.py"))
    ws = os.path.join(base, "brokergift"); os.makedirs(ws); stage(root, ws)
    fd = lambda n: layout.path(ws, n)
    dep = next((r for r in csv_rows_of(fd("broker_activities.csv")) if r["activity_type"] == "MoneyMovement"
                and r["currency"] == "CAD" and float(r["net_cash_amount"] or 0) > 0), None)
    if dep is None:
        return []
    def gift():
        subprocess.run([sys.executable, rb, ".", "--write"], cwd=ws, capture_output=True)
        page = open(os.path.join(ws, main_dash(ws)), encoding="utf-8").read()
        inv = rebuild.baked(page, "INVEST")
        return sum(m["gift"] for m in inv["cashflow"] if m["ym"] == dep["effective_date"][:7])
    before = gift()
    amt = float(dep["net_cash_amount"])
    edit_json(ws, layout.rel("plan.json"), lambda d: d.update(brokerGifts=[
        {"date": dep["effective_date"], "amount": amt, "currency": "CAD", "why": "family support"}]))
    after = gift()
    out = run("check_data.py", ["."], ws)
    if abs(after - before - amt) < 0.01 and "✗" not in out:
        return [f"  ✓ a broker deposit declared as a gift: {amt:,.2f} on the month's Gift line, checkers clean"]
    return [f"  ✗ broker gift: Gift went {before} → {after} for {amt}" + ("; the checkers failed" if "✗" in out else "")]


def loan_import_check(root, base):
    """A repayment from a borrower, under the name the bank prints, is money back — typed
    Repayment, attributed to that borrower's loan, and the loan's balance in the register moves
    by itself. Rename the demo's repayment row to carry the borrower's statement name, render the
    statements, take that one out, put the loan's copy back to what it was before, import it,
    and expect the row typed, the copy current, and the checkers clean."""
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    ws = os.path.join(base, "loan"); os.makedirs(ws); stage(root, ws)
    fd = lambda n: layout.path(ws, n)
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    loan = next((a for a in reg["accounts"] if a.get("role") == "owed" and a.get("names")), None)
    if not (loan and os.path.exists(upd)):
        return []
    # the repayment row, on whichever ledger carries it
    hit = None
    for a in reg["accounts"]:
        if not a.get("ledger"):
            continue
        rows = csv_rows_of(fd(a["ledger"]))
        for r in rows:
            if r["type"] == "Repayment" and float(r["amount"]) > 0 and loan["name"].upper() in (r["label"] or "").upper():
                hit = (a, rows, r)
        if hit:
            break
    if not hit:
        return []
    acc, rows, rep = hit
    rep["description"] = f"INTERAC e-Transfer received {loan['names'][0]}"     # the bank prints the name
    with open(fd(acc["ledger"]), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    # only the loan row knows the borrower: the counterparty ledger would match the amount, and
    # its counterparty the first name, so both are made someone else's
    for d in reg["documents"]:
        if d.get("counterparty"):
            d["counterparty"] = "Nobody"
            if os.path.exists(fd(d["into"])):
                head = open(fd(d["into"]), encoding="utf-8-sig").readline()
                open(fd(d["into"]), "w", encoding="utf-8").write(head)
    json.dump(reg, open(fd("accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    man = fixtures_for(ws)
    # that statement and every later one of the same account, so the ledger has no hole in it
    tag = rep["statement"].split("/")[-1]
    docs_ = [d["key"] for d in reg["documents"] if acc["key"] in d["covers"]]
    picks = sorted((m for m in (man or []) if m["doc"] in docs_
                    and re.search(r"(\d{8})\.pdf$", m["file"]).group(1) >= tag),
                   key=lambda m: os.path.basename(m["file"]), reverse=True)
    if not picks:
        return []
    want = float(loan["balance"])
    for m in picks:
        strip_statement(ws, m)
    reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
    for a in reg["accounts"]:
        if a["key"] == loan["key"]:
            a["balance"], a["asof"] = round(want + float(rep["amount"]), 2), loan["agreed"]["asof"]   # before the repayment
    json.dump(reg, open(fd("accounts.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)
    r = subprocess.run([sys.executable, upd, ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    got = next((x for x in csv_rows_of(fd(acc["ledger"])) if x["date"] == rep["date"] and x["amount"] == rep["amount"]), {})
    now = next(a for a in json.load(open(fd("accounts.json"), encoding="utf-8"))["accounts"] if a["key"] == loan["key"])
    d23 = [l.strip() for l in run("check_data.py", ["."], ws).splitlines() if "D23" in l and "✗" in l]
    if r.returncode in (0, 2) and got.get("type") == "Repayment" and abs(float(now["balance"]) - want) < 0.005 and not d23:
        return [f"  ✓ update.py: a repayment under the borrower's statement name filed against their loan, "
                f"{money_s(want + float(rep['amount']))} → {money_s(want)} owed"]
    return [f"  ✗ update.py: a borrower's repayment: exit {r.returncode}, typed {got.get('type')!r} "
            f"({got.get('label')!r}), loan balance {now.get('balance')} (expected {want}), {d23[:1]}"]


def money_s(v):
    return f"${v:,.2f}"


def two_doors_check(root, base):
    """Every script a month goes through has a run() beside its main() (verbs.py, 2026-11-05),
    so a second front door — a local server drawing a panel — can call the same code the CLI
    runs. The proof that the two cannot drift: on a staged copy, run() called from Python returns
    exactly the lines the CLI prints and the exit code it returns, for status, rebuild, the
    import's dry run, the confirm table and the setup draft."""
    import importlib.util
    ws = os.path.join(base, "doors"); os.makedirs(ws); stage(root, ws)
    sk = os.path.join(ws, ".claude", "skills")
    scripts = {"status": ("monthly-import", ["--root", "."]), "rebuild": ("update-dashboard", ["."]),
               "update": ("update-dashboard", ["."]), "confirm": ("update-dashboard", ["."]),
               "propose": ("setup", [".", "--inbox", os.path.join(ws, "_doors_inbox")])}
    if not all(os.path.exists(os.path.join(sk, d, "scripts", n + ".py")) for n, (d, _) in scripts.items()):
        return []
    man = fixtures_for(ws) or []
    inbox = os.path.join(ws, "_doors_inbox"); os.makedirs(inbox)
    for m in man:
        shutil.copy(m["file"], inbox)
    kw = {"propose": {"inbox": inbox}}
    bad = []
    for name, (skill, args) in scripts.items():
        path = os.path.join(sk, skill, "scripts", name + ".py")
        for d in ("update-dashboard", "monthly-import", "setup", "fetch-statements"):
            sys.path.insert(0, os.path.join(sk, d, "scripts"))
        spec = importlib.util.spec_from_file_location("doors_" + name, path)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        if not hasattr(mod, "run"):
            bad.append(f"{name}.py has no run()"); continue
        r = mod.run(ws, **kw.get(name, {}))
        p = subprocess.run([sys.executable, path] + args, cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
        lines = "\n".join(r.get("lines", [])) + "\n"
        # propose's __main__ adds a timing line after main() returns; it is the terminal's, not run()'s
        got = re.sub(r"  time: [0-9.]+s to read the files and draft\n$", "", p.stdout)
        if r.get("rc") != p.returncode or lines != got:
            bad.append(f"{name}: run() rc {r.get('rc')} / {len(r.get('lines', []))} lines, CLI exit {p.returncode} / "
                       f"{len(p.stdout.splitlines())} lines" + ("" if lines == p.stdout else " — the text differs"))
    if bad:
        return ["  ✗ two doors: " + b for b in bad]
    return [f"  ✓ two doors: run() returns what the CLI prints and exits with, for {', '.join(scripts)}"]


def local_app_check(root, base):
    """The second door (local-app/server.py, 2026-11-06): a month imported through
    POST /api/import on one staged copy and through update.py --write on another has to leave
    the same findata/ and the same archive — the proof that the app contains no financial logic
    of its own. Also: a request without the token is 404, not 401; an import started while the
    lock is held by a live process is 409. Since 1c (2026-11-06): one statement reaches the app
    copy as an upload (POST /api/inbox) instead of a copy into inbox/, a typed balance goes through
    POST /api/balance on one copy and balance.py on the other, and a screenshot that is not an
    image is answered with a reason, not a crash."""
    import io, uuid, urllib.request, urllib.error
    srv = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    if not (os.path.exists(srv) and os.path.exists(upd)):
        return []
    copies = {}
    for door in ("cli", "api"):
        ws = os.path.join(base, "door_" + door); os.makedirs(ws); stage(root, ws)
        man = fixtures_for(ws)
        if not man:
            return []
        newest = {}
        for m in man:
            newest[m["doc"]] = max(newest.get(m["doc"], m), m, key=lambda x: os.path.basename(x["file"]))
        for m in newest.values():
            strip_statement(ws, m)
        subprocess.run([sys.executable, os.path.join(os.path.dirname(upd), "rebuild.py"), ".", "--write"], cwd=ws, capture_output=True)
        copies[door] = ws
    bad = []
    # a balance no file carries: an account with no ledger (a card in the demo), typed the same on both sides
    reg = json.load(open(layout.path(copies["cli"], "accounts.json"), encoding="utf-8"))
    typed = next((a["key"] for a in reg["accounts"] if a.get("src") == "banks.json" and not a.get("ledger")), None)
    bal = os.path.join(os.path.dirname(upd), "balance.py")
    if typed and os.path.exists(bal):
        r = subprocess.run([sys.executable, bal, ".", typed, "1234.56", "--asof", "2026-01-15", "--write"], cwd=copies["cli"],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        if r.returncode not in (0, 2):
            bad.append(f"balance.py exited {r.returncode}: " + " | ".join(r.stdout.strip().splitlines()[-2:]))
    # one of the user's numbers, changed the same on both sides (FINANCE.md §8e)
    stg = os.path.join(os.path.dirname(upd), "setting.py")
    if os.path.exists(stg):
        r = subprocess.run([sys.executable, stg, ".", "growth", "6", "--write"], cwd=copies["cli"],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=120)
        if r.returncode not in (0, 2):
            bad.append(f"setting.py exited {r.returncode}: " + " | ".join(r.stdout.strip().splitlines()[-2:]))
    # the first door
    r = subprocess.run([sys.executable, upd, ".", "--write"], cwd=copies["cli"], capture_output=True, encoding="utf-8", errors="replace", timeout=300)
    if r.returncode != 0:
        bad.append(f"update.py --write exited {r.returncode}: " + " | ".join(r.stdout.strip().splitlines()[-2:]))
    # one statement leaves the app copy's inbox, to come back as an upload
    held = sorted(os.listdir(os.path.join(copies["api"], "inbox")))
    up_name = held[0] if held else None
    up_data = open(os.path.join(copies["api"], "inbox", up_name), "rb").read() if up_name else b""
    if up_name:
        os.remove(os.path.join(copies["api"], "inbox", up_name))

    def form(fields, files):
        b = uuid.uuid4().hex
        out = io.BytesIO()
        for k, v in fields.items():
            out.write(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
        for k, (name, data) in files.items():
            out.write(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{name}\"\r\n"
                      f"Content-Type: application/octet-stream\r\n\r\n".encode())
            out.write(data); out.write(b"\r\n")
        out.write(f"--{b}--\r\n".encode())
        return out.getvalue(), {"Content-Type": f"multipart/form-data; boundary={b}"}
    # the second door: the server as its own process, the way app.py starts it
    ws = copies["api"]
    proc = subprocess.Popen([sys.executable, srv, ".", "--port", "0"], cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+)(/t/[^/\s]+)/panel", line)
        if not m:
            return ["  ✗ local app: the server did not say where it is (" + line.strip()[:120] + ")"]
        origin, tok = m.group(1), m.group(2)

        def req(method, path, body=None, headers=None):
            data = body if isinstance(body, (bytes, bytearray)) else (json.dumps(body).encode() if body is not None else None)
            rq = urllib.request.Request(origin + path, data=data, method=method,
                                        headers=headers or {"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(rq, timeout=300) as resp:
                    raw = resp.read()
                    return resp.status, (json.loads(raw) if resp.headers.get_content_type() == "application/json" else raw)
            except urllib.error.HTTPError as e:
                raw = e.read()
                return e.code, (json.loads(raw) if e.headers.get_content_type() == "application/json" else raw)

        if req("GET", "/api/status")[0] != 404 or req("GET", "/t/wrong/api/status")[0] != 404:
            bad.append("a request without the token was not answered 404")
        if req("POST", tok + "/api/import", {"write": False}, {"Content-Type": "application/json", "Origin": "http://127.0.0.1:1"})[0] != 403:
            bad.append("a POST from another origin was not refused")
        lock = os.path.join(ws, ".firetoad.lock")
        json.dump({"pid": os.getpid(), "verb": "import", "since": "now"}, open(lock, "w", encoding="utf-8"))
        st, body = req("POST", tok + "/api/import", {"write": True})
        if st != 409:
            bad.append(f"an import while the lock is held got {st}, not 409")
        os.remove(lock)

        def wait_job():
            job = {}
            for _ in range(600):
                st, job = req("GET", tok + "/api/job")
                if job.get("data", {}).get("done"):
                    break
                time.sleep(0.5)
            return job.get("data") or {}
        if up_name:
            data, hdr = form({}, {"file": (up_name, up_data)})
            st, body = req("POST", tok + "/api/inbox", data, hdr)
            states = [x.get("state") for x in (body.get("data") or [])] if st == 200 else []
            if states != ["saved"] or not os.path.exists(os.path.join(ws, "inbox", up_name)):
                bad.append(f"the upload of {up_name} answered {st} {states}")
            data, hdr = form({}, {"file": ("../" + up_name, up_data)})
            st, body = req("POST", tok + "/api/inbox", data, hdr)
            if st != 200 or [x.get("state") for x in body.get("data") or []] != ["already there"] \
                    or os.path.exists(os.path.join(os.path.dirname(ws), up_name)):
                bad.append("an upload named with a path was not reduced to its basename")
        if typed and os.path.exists(bal):
            st, body = req("POST", tok + "/api/balance", {"key": typed, "amount": "1,234.56", "asof": "2026-01-15"})
            job = wait_job() if st == 202 else {}
            if st != 202 or not (job.get("result") or {}).get("written"):
                bad.append(f"POST /api/balance answered {st}: " + " | ".join(job.get("lines", [])[-2:])[:160])
            # the app reads no screenshot (2026-12-18): a picture is refused at the upload, and
            # nothing answers for the old reader
            data, hdr = form({}, {"file": ("shot.png", b"\x89PNG")})
            st, body = req("POST", tok + "/api/inbox", data, hdr)
            if st != 200 or [(x.get("state"), x.get("code")) for x in body.get("data") or []] != [("refused", "format")] \
                    or os.path.exists(os.path.join(ws, "inbox", "shot.png")):
                bad.append(f"a picture uploaded was not refused as a kind not read ({st})")
            data, hdr = form({"key": typed}, {"image": ("shot.png", b"\x89PNG")})
            st, body = req("POST", tok + "/api/ocr", data, hdr)
            if st == 200:
                bad.append("POST /api/ocr still answers")
        if os.path.exists(stg):
            st, body = req("POST", tok + "/api/setting", {"key": "growth", "value": 50})
            plan_now = json.load(open(layout.path(ws, "plan.json"), encoding="utf-8"))
            if st != 400 or plan_now.get("growth") == 50:
                bad.append(f"a return of 50% got {st} from POST /api/setting, not a refusal")
            st, body = req("POST", tok + "/api/setting", {"key": "growth", "value": 6})
            if st != 200 or not (body.get("data") or {}).get("written"):
                bad.append(f"POST /api/setting answered {st}: {str(body)[:120]}")
        st, body = req("POST", tok + "/api/import", {"write": True})
        if st != 202:
            bad.append(f"POST /api/import answered {st}: {str(body)[:120]}")
        else:
            job = wait_job()
            if not job.get("done") or job.get("error") or (job.get("result") or {}).get("rc") not in (None, 0) \
                    or not (job.get("result") or {}).get("written"):
                bad.append("the import through the app did not finish clean: " + " | ".join(job.get("lines", [])[-2:])[:200])
        if os.path.exists(lock):
            bad.append("the lock was left behind after the import")
        st, body = req("GET", tok + "/panel")
        # a demo folder (this staged copy) gets the setup wizard on /panel; a user's gets the panel
        # a demo folder (this staged copy) gets the setup wizard on /panel; a user's gets the five steps
        if st != 200 or not any(x in body for x in (b'id="step4"', b'data-page="setup"')):
            bad.append(f"GET /panel answered {st}")
    finally:
        proc.kill(); proc.wait()
    # the same month, both doors: findata/ and archive/ identical, but for the seconds an import
    # records and the prices a run may or may not have fetched
    a, b = findata_digest(copies["cli"]), findata_digest(copies["api"])
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    if diff:
        bad.append("the two doors left different files: " + ", ".join(diff[:6]) + (" …" if len(diff) > 6 else ""))
    if bad:
        return ["  ✗ local app: " + x for x in bad[:6]]
    return [f"  ✓ local app: the same month through update.py and through POST /api/import left identical findata/ and archive/ "
            f"({len(a)} files), with one statement uploaded, one balance typed and one setting changed through the app; no token → 404, "
            f"another origin → 403, the lock held → 409, a screenshot that is no image answered with a reason"]


def local_app_setup_check(root, base):
    """The setup through the app (setup/scripts/wizard.py, 2026-11-06): on a staged demo copy, two
    card statements uploaded, the screens drafted, the answers posted the way the wizard posts
    them (a name, the everyday figure confirmed, everything else skipped), the workspace built and
    the first month imported — and findata/ identical to the same answers applied through
    wizard.py on the command line. The wizard shows instead of the panel while the folder is not
    set up, and the panel once it is. The app's door starts where a new user starts, in a folder
    *Create my folder* made (2026-11-08: the tool and a blank profile.json, no demo data); the command
    line's starts from the demo, as a clone does — so the two starting points have to end the same,
    and the demo user may not survive into the made folder anywhere."""
    import contextlib, importlib.util, io, uuid, urllib.request, urllib.error
    if not demo_like(root):
        return []
    srv = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))
    wiz = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "setup", "scripts", "wizard.py"))
    if not (os.path.exists(srv) and os.path.exists(wiz)):
        return []
    copies, two = {}, None
    for door in ("cli", "api"):
        ws = os.path.join(base, "wiz_" + door); os.makedirs(ws); stage(root, ws)
        man = fixtures_for(ws) or []
        cards = sorted((m for m in man if m["parser"] in ("rbc_visa", "bmo_mastercard")), key=lambda m: m["file"])
        if not cards:
            return []
        doc = cards[-1]["doc"]; two = [m for m in cards if m["doc"] == doc][-2:]
        for f in os.listdir(os.path.join(ws, "inbox")):
            if not f.startswith("."):
                os.remove(os.path.join(ws, "inbox", f))
        copies[door] = (ws, two)
    bad = []
    _, two = copies["api"]
    ws = os.path.join(base, "wiz_made")
    spec = importlib.util.spec_from_file_location("app_mod", os.path.join(copies["api"][0], "app.py"))
    app_mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(app_mod)
    with contextlib.redirect_stdout(io.StringIO()):
        app_mod.make_workspace(ws)
    made = sorted(os.path.relpath(os.path.join(d, f), ws) for d, _, fs in os.walk(os.path.join(ws, "findata")) for f in fs)
    if made != [os.path.join("findata", "register", "profile.json")]:
        bad.append("Create my folder left more than a profile.json in findata/: " + ", ".join(made[:4]))
    demo_user = json.load(open(layout.path(copies["api"][0], "profile.json"), encoding="utf-8")).get("user") or ""
    proc = subprocess.Popen([sys.executable, srv, ".", "--port", "0"], cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    answers = None
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+)(/t/[^/\s]+)/panel", line)
        if not m:
            return ["  ✗ local app setup: the server did not say where it is (" + line.strip()[:120] + ")"]
        origin, tok = m.group(1), m.group(2)

        def req(method, path, body=None, headers=None):
            data = body if isinstance(body, (bytes, bytearray)) else (json.dumps(body).encode() if body is not None else None)
            rq = urllib.request.Request(origin + path, data=data, method=method, headers=headers or {"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(rq, timeout=300) as resp:
                    raw = resp.read()
                    return resp.status, (json.loads(raw) if resp.headers.get_content_type() == "application/json" else raw)
            except urllib.error.HTTPError as e:
                raw = e.read()
                return e.code, (json.loads(raw) if e.headers.get_content_type() == "application/json" else raw)

        def form(files):
            b = uuid.uuid4().hex; out = io.BytesIO()
            for k, (name, data) in files.items():
                out.write(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{name}\"\r\n"
                          f"Content-Type: application/octet-stream\r\n\r\n".encode()); out.write(data); out.write(b"\r\n")
            out.write(f"--{b}--\r\n".encode())
            return out.getvalue(), {"Content-Type": f"multipart/form-data; boundary={b}"}
        st, body = req("GET", tok + "/panel")
        if st != 200 or b'data-page="setup"' not in body or b'id="step3"' in body:
            bad.append(f"a made folder did not get the wizard page ({st})")
        st, body = req("GET", tok + "/")   # nothing built yet: the dashboard's address is the wizard
        if st != 200 or b'data-page="setup"' not in body:
            bad.append(f"the dashboard's address before the setup did not lead to the wizard ({st})")
        for mm in two:
            d, h = form({"file": (os.path.basename(mm["file"]), open(mm["file"], "rb").read())})
            st, body = req("POST", tok + "/api/inbox", d, h)
            if st != 200 or [x.get("state") for x in body.get("data") or []] != ["saved"]:
                bad.append(f"the upload of {os.path.basename(mm['file'])} answered {st}")
        st, body = req("GET", tok + "/api/setup")
        sc = (body.get("data") or {}).get("screens") if st == 200 else None
        if not sc or not sc["accounts"]["rows"]:
            bad.append(f"GET /api/setup drafted no accounts from two statements ({st})")
            sc = {"day": {"suggest": 1}, "money": {"everyday": {}}}
        answers = {"user": "Sam Lee", "born": "", "importDay": sc["day"]["suggest"], "accounts": [], "added": [],
                   "money": {"takeHome": "", "invest": "", "everyday": sc["money"]["everyday"].get("suggest") or "",
                             "planBase": "", "committed": [], "pensions": []}, "goal": ""}
        def wait_job():
            job = {}
            for _ in range(900):
                st2, jj = req("GET", tok + "/api/job")
                job = jj.get("data") or {}
                if job.get("done"):
                    break
                time.sleep(0.5)
            return job
        st, body = req("POST", tok + "/api/setup", {"answers": answers})
        job = wait_job() if st == 202 else {}
        res = job.get("result") or {}
        if st != 202 or not res.get("written") or not (res.get("import") or {}).get("written"):
            bad.append(f"POST /api/setup: {st}, " + " | ".join(job.get("lines", [])[-2:])[:200])
        st, body = req("GET", tok + "/panel")
        if st != 200 or b'id="step3"' not in body or b'data-page="setup"' in body:
            bad.append("after the build the panel did not take over from the wizard")
        pre_digest = findata_digest(ws)   # the two doors are compared as built, before any answer
        # step 4 as the user works it (2026-11-07): one card answered is written at once, the
        # Save confirms the rest, a filed merchant can be refiled — driven in a real browser when
        # the page checker's Playwright is here, otherwise through the same API the page calls
        st, qq = req("GET", tok + "/api/questions")
        items = (qq.get("data") or {}).get("items") or []
        first = next((i for i in items if i.get("kind") == "merchant" and i.get("key")), None)
        if first:
            cat = "Travel" if first.get("default") != "Travel" else "Dining"
            try:
                from playwright.sync_api import sync_playwright
            except ImportError:
                sync_playwright = None
            if sync_playwright:
                with sync_playwright() as pw:
                    br = pw.chromium.launch(); pg = br.new_page()
                    errs = []; pg.on("pageerror", lambda e_: errs.append(str(e_)))
                    pg.goto(origin + tok + "/panel"); pg.wait_for_selector("#step4")
                    # accept every suggestion, answer the first card if there is one, save
                    acc = pg.locator("#qsug .btn.primary")
                    if acc.count():
                        acc.first.click()
                    card = pg.locator("#qdeck .cq .pl.big")
                    if card.count():
                        card.first.click()
                    pg.wait_for_timeout(1500)
                    pg.locator("#save").click()
                    pg.wait_for_selector('.card.view.show[data-view="3"]', timeout=120000)
                    pg.wait_for_timeout(2500)
                    br.close()
                if errs:
                    bad.append("step 4 raised in the browser: " + errs[0][:120])
            else:
                st, body = req("POST", tok + "/api/answers", {"set": {first["key"]: cat}, "ok": False})
                job = wait_job() if st == 202 else {}
                if st != 202 or (job.get("result") or {}).get("closed") != 1:
                    bad.append(f"a single answer by key was not written ({st}, {(job.get('result') or {}).get('closed')})")
                st, body = req("POST", tok + "/api/answers", {"set": {}, "ok": True})
                job = wait_job() if st == 202 else {}
            st, qq2 = req("GET", tok + "/api/questions")
            left = [i for i in ((qq2.get("data") or {}).get("items") or []) if i.get("kind") == "merchant"]
            if left:
                bad.append(f"{len(left)} merchant question(s) still open after Save")
            # a purchase's merchant filed again, as the Spending page does it: a look, then the write
            rows = [r for r in csv_rows_of(layout.path(ws, "spending.csv")) if float(r["amount"]) > 0]
            if not rows:
                bad.append("no purchase after the answers, so no merchant was filed again")
            else:
                r0 = rows[0]; to = "Travel" if r0["category"] != "Travel" else "Dining"
                st, look = req("POST", tok + "/api/refile", {"note": r0["note"], "category": to})
                look = look.get("data") or {}
                st2, body = req("POST", tok + "/api/refile", {"note": r0["note"], "category": to, "write": True})
                res = body.get("data") or {}
                left = [r for r in csv_rows_of(layout.path(ws, "spending.csv")) if r["note"] == r0["note"] and r["category"] != to]
                if st != 200 or look.get("written") or not look.get("changed"):
                    bad.append(f"the look at filing {r0['note'][:30]} again answered {st}, changed {look.get('changed')}, written {look.get('written')}")
                elif st2 != 200 or not res.get("written") or res.get("changed") != look.get("changed") or left:
                    bad.append(f"filing {r0['note'][:30]} again moved {res.get('changed')} rows, the look said {look.get('changed')}"
                               + (f"; {len(left)} of its rows still elsewhere" if left else ""))
    finally:
        proc.kill(); proc.wait()
    prof = json.load(open(layout.path(ws, "profile.json"), encoding="utf-8"))
    if prof.get("user") != "Sam Lee" or prof.get("born") is not None or prof.get("demo"):
        bad.append(f"profile.json after the wizard: {prof.get('user')!r}, born {prof.get('born')!r}, demo {prof.get('demo')!r}")
    out = run("check_data.py", ["."], ws)
    bad += [l.strip()[:120] for l in out.splitlines() if l.strip().startswith("✗")][:2]
    if demo_user:
        # findata/ and the page; archive/ holds the uploaded originals, whoever's name is printed on them
        held = [os.path.relpath(os.path.join(d, f), ws) for top in ("findata", "dashboards")
                for d, _, fs in os.walk(os.path.join(ws, top)) for f in fs
                if demo_user.encode() in open(os.path.join(d, f), "rb").read()]
        if held:
            bad.append("the demo user reached the made folder: " + ", ".join(held[:3]))
    # the same answers through the verb on the command line
    ws2, two2 = copies["cli"]
    for mm in two2:
        shutil.copy(mm["file"], os.path.join(ws2, "inbox"))
    ap = os.path.join(base, "wiz_answers.json"); json.dump(answers or {}, open(ap, "w", encoding="utf-8"))
    r = subprocess.run([sys.executable, wiz, ".", "--apply", ap, "--write"], cwd=ws2, capture_output=True, encoding="utf-8", errors="replace", timeout=600)
    if r.returncode not in (0, 2):
        bad.append(f"wizard.py --apply exited {r.returncode}: " + " | ".join(r.stdout.strip().splitlines()[-2:])[:160])
    a, b = pre_digest, findata_digest(ws2)
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    if diff:
        bad.append("the wizard's two doors left different files: " + ", ".join(diff[:6]))
    if bad:
        return ["  ✗ local app setup: " + x for x in bad[:6]]
    return [f"  ✓ local app setup: a folder made by Create my folder (a profile.json and no data), its dashboard's address the wizard; two statements uploaded, the screens drafted, the answers posted, the workspace built and the first "
            f"month imported through the app; findata/ identical to wizard.py on the command line ({len(a)} files); the panel took over; "
            f"the questions answered in the browser, saved and closed, and a purchase's merchant filed again, a look first"]


NOFILES_ADDED = [{"inst": "BMO", "name": "Everyday chequing", "kind": "Chequing", "balance": "1,200.50"},
                 {"inst": "Typed bank", "name": "Visa", "kind": "Credit card", "balance": "340"},
                 {"inst": "Typed broker", "name": "TFSA", "kind": "TFSA", "balance": "8000"},
                 {"inst": "Home", "name": "House", "kind": "Property", "balance": "450000"}]


def nofiles_answers():
    return {"user": "Sam Lee", "born": "", "importDay": 1, "accounts": [], "added": [dict(x) for x in NOFILES_ADDED],
            "money": {"takeHome": "4000", "invest": "", "everyday": "1500", "planBase": "", "committed": [], "pensions": []},
            "goal": ""}


def nofiles_shape(ws):
    """What a setup with no file has to leave: the four typed accounts, each valued `stated`, the
    bank ones in banks.json, the TFSA and the house with no source file, and no import made."""
    bad = []
    reg = json.load(open(layout.path(ws, "accounts.json"), encoding="utf-8"))
    acc = {a["name"]: a for a in reg["accounts"]}
    if sorted(acc) != sorted(x["name"] for x in NOFILES_ADDED):
        return ["the register holds " + ", ".join(sorted(acc))]
    want = {"Everyday chequing": ("banks.json", 1200.5), "Visa": ("banks.json", -340.0),
            "TFSA": ("none", 8000.0), "House": ("none", 450000.0)}
    for n, (src, bal) in want.items():
        a = acc[n]
        if (a.get("src"), a.get("value"), a.get("balance")) != (src, "stated", bal):
            bad.append(f"{n}: src {a.get('src')}, value {a.get('value')}, balance {a.get('balance')}")
    # every register has the pay stub document (schema 26); any other is a file's
    made = [d for d in reg.get("documents", []) if d.get("parser") != "paystub"]
    if made:
        bad.append(f"{len(made)} document(s) in a register no file made")
    if json.load(open(layout.path(ws, "imports.json"), encoding="utf-8")).get("imports"):
        bad.append("an import was recorded with nothing to import")
    return bad


def attached_shape(ws, key, closing):
    """After the statement is attached to the typed chequing account: still four rows, the one it
    became valued `statement`, its document covering it, one banks.json line carrying the
    statement's closing balance, and the statement filed."""
    bad = []
    reg = json.load(open(layout.path(ws, "accounts.json"), encoding="utf-8"))
    rows = [a for a in reg["accounts"] if a.get("kind") == "Chequing"]
    if len(reg["accounts"]) != 4 or len(rows) != 1 or rows[0].get("key") != key:
        return [f"the register holds {len(reg['accounts'])} rows, {len(rows)} chequing, after the attach"]
    a = rows[0]
    if a.get("value") != "statement" or not a.get("ledger") or not a.get("stmtTag"):
        bad.append(f"the attached row: value {a.get('value')}, ledger {a.get('ledger')}, tag {a.get('stmtTag')}")
    covers = [d.get("covers") for d in reg.get("documents", []) if d.get("parser") != "paystub"]
    if covers != [[key]]:
        bad.append("the documents cover " + str(covers))
    banks = json.load(open(layout.path(ws, "banks.json"), encoding="utf-8"))
    line = [x for x in banks.get("assets", []) if x.get("account") == a.get("name")]
    if len(line) != 1 or abs((line[0].get("balance") or 0) - closing) > 0.005:
        bad.append(f"banks.json for the chequing account: {line}")
    if not os.listdir(os.path.join(ws, "archive")):
        bad.append("the statement was not filed in archive/")
    return bad


def local_app_nofiles_check(root, base):
    """Setup with no statement (2026-11-29): a folder Create my folder made, nothing in inbox/, a
    chequing account, a card, a TFSA and a house typed on the wizard's screens and posted to
    /api/setup — and the same answers through wizard.py --apply on a staged demo copy with an
    empty inbox. Both doors build the workspace with no import, every typed balance `stated`,
    findata/ identical, and check_data finds nothing wrong. Then a month later the chequing
    account's first statement arrives: GET /api/account offers the typed account for it, POST
    /api/account attaches it, and add_account.py --attach does the same on the other door — one
    row, valued `statement`, the statement's balance in place of the typed one (older or not),
    the difference said, findata/ and archive/ identical again and check_data clean."""
    import contextlib, importlib.util, io, urllib.request, urllib.error
    if not demo_like(root):
        return []
    srv = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))
    wiz = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "setup", "scripts", "wizard.py"))
    add = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "setup", "scripts", "add_account.py"))
    if not (os.path.exists(srv) and os.path.exists(wiz) and os.path.exists(add)):
        return []
    bad = []
    cli = os.path.join(base, "nof_cli"); os.makedirs(cli); stage(root, cli)
    # the chequing account's newest statement, rendered from the demo before the setup clears it
    man = fixtures_for(cli) or []
    chq = sorted((m for m in man if m["parser"] == "bmo_banking" and m["doc"].startswith("Chequing")), key=lambda m: m["file"])
    stmt = chq[-1] if chq else None
    ws = os.path.join(base, "nof_made")
    spec = importlib.util.spec_from_file_location("app_mod_nof", os.path.join(cli, "app.py"))
    app_mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(app_mod)
    with contextlib.redirect_stdout(io.StringIO()):
        app_mod.make_workspace(ws)
    proc = subprocess.Popen([sys.executable, srv, ".", "--port", "0"], cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    att = {}
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+)(/t/[^/\s]+)/panel", line)
        if not m:
            return ["  ✗ setup with no file: the server did not say where it is (" + line.strip()[:120] + ")"]
        origin, tok = m.group(1), m.group(2)

        def req(method, path, body=None):
            rq = urllib.request.Request(origin + path, data=json.dumps(body).encode() if body is not None else None,
                                        method=method, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(rq, timeout=300) as resp:
                    return resp.status, json.loads(resp.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())

        def job_of(st):
            job = {}
            if st == 202:
                for _ in range(600):
                    _, jj = req("GET", tok + "/api/job")
                    job = jj.get("data") or {}
                    if job.get("done"):
                        break
                    time.sleep(0.5)
            return job
        st, body = req("GET", tok + "/api/setup")
        d = body.get("data") or {}
        if st != 200 or not d.get("screens") or d.get("blocking"):
            bad.append(f"GET /api/setup with nothing in inbox/ drew no screens ({st}, blocking {d.get('blocking')})")
        st, body = req("POST", tok + "/api/setup", {"answers": nofiles_answers()})
        job = job_of(st)
        res = job.get("result") or {}
        if st != 202 or job.get("error") or not res.get("written") or res.get("imported") is not None:
            bad.append(f"POST /api/setup with no file: {st}, " + " | ".join(job.get("lines", [])[-2:])[:200])
        bad += nofiles_shape(ws)
        out = run("check_data.py", ["."], ws)
        bad += [l.strip()[:120] for l in out.splitlines() if l.strip().startswith("✗")][:2]
        ap = os.path.join(base, "nof_answers.json"); json.dump(nofiles_answers(), open(ap, "w", encoding="utf-8"))
        r = subprocess.run([sys.executable, wiz, ".", "--apply", ap, "--write"], cwd=cli, capture_output=True, encoding="utf-8", errors="replace", timeout=600)
        if r.returncode != 0:
            bad.append(f"wizard.py --apply with no file exited {r.returncode}: " + " | ".join(r.stdout.strip().splitlines()[-2:])[:160])
        a, b = findata_digest(ws), findata_digest(cli)
        diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
        if diff:
            bad.append("the two doors left different files: " + ", ".join(diff[:6]))
        n_built = len(a)
        # -- the first statement of the typed chequing account: attached, never added beside it
        if stmt and not bad:
            name = os.path.basename(stmt["file"])
            for w in (ws, cli):
                shutil.copy(stmt["file"], os.path.join(w, "inbox", name))
            key = next(x["key"] for x in json.load(open(layout.path(ws, "accounts.json"), encoding="utf-8"))["accounts"]
                       if x["kind"] == "Chequing")
            st, body = req("GET", tok + "/api/account")
            found = (body.get("data") or {}).get("found") or []
            if st != 200 or len(found) != 1 or found[0].get("file") != name \
                    or [c["key"] for c in found[0].get("candidates") or []] != [key]:
                bad.append(f"GET /api/account did not offer the typed chequing account for {name} ({st}, "
                           f"{[(f_.get('file'), [c['key'] for c in f_.get('candidates') or []]) for f_ in found]})")
            st, body = req("POST", tok + "/api/account", {"file": name, "choice": "attach:" + key})
            job = job_of(st)
            att = job.get("result") or {}
            if st != 202 or job.get("error") or att.get("done") != "attached" or att.get("diff") is None \
                    or not any("difference" in l for l in job.get("lines", [])):
                bad.append(f"POST /api/account: {st}, " + " | ".join(job.get("lines", [])[-2:])[:200])
            r = subprocess.run([sys.executable, add, ".", "--attach", key, "--write"], cwd=cli, capture_output=True, encoding="utf-8", errors="replace", timeout=600)
            if r.returncode != 0:
                bad.append(f"add_account.py --attach exited {r.returncode}: " + " | ".join(r.stdout.strip().splitlines()[-2:])[:160])
            for w in (ws, cli):
                bad += attached_shape(w, key, stmt["closing"])
            out = run("check_data.py", ["."], ws)
            bad += [l.strip()[:120] for l in out.splitlines() if l.strip().startswith("✗")][:2]
            a, b = findata_digest(ws), findata_digest(cli)
            diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
            if diff:
                bad.append("after the attach the two doors left different files: " + ", ".join(diff[:6]))
        elif not stmt:
            bad.append("no chequing statement could be rendered to attach")
    finally:
        proc.kill(); proc.wait()
    if bad:
        return ["  ✗ setup with no file: " + x for x in bad[:6]]
    return [f"  ✓ setup with no file: a chequing account, a card, a TFSA and a house typed on the wizard's screens, nothing in inbox/; "
            f"built through POST /api/setup and through wizard.py --apply with no import, every balance stated, "
            f"findata/ identical ({n_built} files), check_data clean; then the chequing account's first statement offered for "
            f"the typed account and attached through POST /api/account and add_account.py --attach — one row, valued statement, "
            f"the statement's {stmt['closing']:,.2f} in place of the typed balance (difference {att.get('diff'):+,.2f} said), "
            f"findata/ and archive/ identical, check_data clean"]


def page_redraw_check(root, base):
    """After a change made on the page, the page takes what the files now say from the app and
    draws itself again where it is (appRefresh, 2026-12-16), instead of being loaded again. Its
    risk is a value worked out from the data once, outside fromData: it would keep the number from
    before the change. So, in a real browser on a staged copy served by its own app: a closed month
    is left out through the page's own door (appPost, appRefresh); the page must not load again,
    must show something new, and every page's words must be the ones the page loaded again shows.
    Then planning spend is changed the same way with its recompute taken away — the comparison
    must catch that, or it catches nothing."""
    if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))):
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["  · page drawn again — not run: playwright is not installed"]
    ws = os.path.join(base, "page_redraw"); os.makedirs(ws); stage(root, ws)
    srv = os.path.join(ws, ".claude", "skills", "local-app", "scripts", "server.py")
    proc = subprocess.Popen([sys.executable, srv, ".", "--port", "0"], cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                            env=dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1"))
    bad, said = [], {}
    # every page's words, each page shown in turn; the header's net worth line too
    READ = ("() => { const out = {}; for (const p of PAGES) { setPage(p.k); out[p.k] = document.querySelector('.main').innerText; }"
            " out._header = document.getElementById('hdrMeta').innerText; out._nav = document.querySelector('.side').innerText; return out; }")
    def differs(a, b):
        for k in a:
            if a[k] != b.get(k):
                la, lb = a[k].split("\n"), (b.get(k) or "").split("\n")
                i = next((i for i, (x, y) in enumerate(zip(la, lb)) if x != y), min(len(la), len(lb)))
                return f"{k}: \"{(la[i] if i < len(la) else '')[:70]}\" drawn again, \"{(lb[i] if i < len(lb) else '')[:70]}\" loaded again"
        return None
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+/t/[^/\s]+)/", line)
        if not m:
            return ["  ✗ page drawn again: the server did not say where it is (" + line.strip()[:120] + ")"]
        url = m.group(1)
        import threading
        threading.Thread(target=proc.stdout.read, daemon=True).start()
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1280, "height": 900})
            errs, loads = [], [0]
            pg.on("pageerror", lambda e_: errs.append(str(e_)))
            pg.on("load", lambda _p: loads.__setitem__(0, loads[0] + 1))
            def change(path, body, take_away=None):
                n0 = loads[0]
                with pg.expect_response(lambda r: "/api/data" in r.url, timeout=60000):
                    pg.evaluate("([p, b, gone]) => { if (gone) { const i = AGAIN.findIndex(f => String(f).includes(gone)); if (i >= 0) AGAIN.splice(i, 1); }"
                                " return appPost(p, b).then(appRefresh); }", [path, body, take_away])
                pg.wait_for_timeout(800)
                return loads[0] != n0
            pg.goto(url + "/?lang=en"); pg.wait_for_load_state("load"); pg.wait_for_timeout(500)
            month = pg.evaluate("() => ((USUAL.base || {}).rows || [])[0] ? USUAL.base.rows[0].m : null")
            if not month:
                return ["  ✗ page drawn again: the copy has no month counted in the usual month, so nothing was left out"]
            before = pg.evaluate(READ)
            if change("api/month/skip", {"month": month, "undo": False}):
                bad.append("the page was loaded again after the change, not drawn again")
            drawn = pg.evaluate(READ)
            if drawn == before:
                bad.append(f"leaving {month} out changed nothing on any page, so the drawing again was not tested")
            pg.reload(); pg.wait_for_load_state("load"); pg.wait_for_timeout(500)
            loaded = pg.evaluate(READ)
            d = differs(drawn, loaded)
            if d:
                bad.append("drawn again is not loaded again — " + d)
            said["pages"] = len(loaded) - 2
            # planning spend changed on the page: drawn again as loaded again too
            base_now = pg.evaluate("() => PLAN_BASE") or 3000
            if change("api/setting", {"key": "planBase", "value": round(base_now + 250)}):
                bad.append("the page was loaded again after a setting was changed")
            drawn = pg.evaluate(READ)
            pg.reload(); pg.wait_for_load_state("load"); pg.wait_for_timeout(500)
            d = differs(drawn, pg.evaluate(READ))
            if d:
                bad.append("after a setting, drawn again is not loaded again — " + d)
            # a merchant filed into another category from one of its purchases, as Spending does it
            note = pg.evaluate("() => (SPENDING.find(e => e.amount > 0 && e.category !== 'Shopping') || {}).note")
            if not note:
                bad.append("the copy has no purchase to file again")
            else:
                if change("api/refile", {"note": note, "category": "Shopping", "write": True}):
                    bad.append("the page was loaded again after a merchant was filed again")
                drawn = pg.evaluate(READ)
                pg.reload(); pg.wait_for_load_state("load"); pg.wait_for_timeout(500)
                d = differs(drawn, pg.evaluate(READ))
                if d:
                    bad.append("after a merchant was filed again, drawn again is not loaded again — " + d)
            # a question answered beside what it is about (asks.py): gone from the page, and from the header
            ask = pg.evaluate("() => { const q = ['cat', 'income', 'fire'].flatMap(asksOf)[0]; return q ? {keys: q.k, answer: q.choices[0], n: DECISIONS.length} : null; }")
            if not ask:
                bad.append("the copy has no question to answer on the dashboard")
            else:
                if change("api/confirm", {"keys": ask["keys"], "answer": ask["answer"]}):
                    bad.append("the page was loaded again after a question was answered")
                if pg.evaluate("() => DECISIONS.length") != ask["n"] - 1:
                    bad.append("the question answered on the dashboard is still on the page")
                drawn = pg.evaluate(READ)
                pg.reload(); pg.wait_for_load_state("load"); pg.wait_for_timeout(500)
                d = differs(drawn, pg.evaluate(READ))
                if d:
                    bad.append("after a question was answered, drawn again is not loaded again — " + d)
            # a card closed and opened again on Accounts: which months are complete moves with it
            # (covEnd, from STMT_END — the value 1.11.3 left out of fromData, found by hand)
            card = pg.evaluate("() => ((ACCT.accounts || []).find(a => !a.closed && a.side === 'liability' && /card/i.test(a.kind || '')) || {}).key")
            if not card:
                bad.append("the copy has no card to close")
            else:
                for what, body in (("closed", {"key": card, "write": True}), ("opened again", {"key": card, "reopen": True, "write": True})):
                    if change("api/account/close", body):
                        bad.append(f"the page was loaded again after a card was {what}")
                    drawn = pg.evaluate(READ)
                    pg.reload(); pg.wait_for_load_state("load"); pg.wait_for_timeout(500)
                    d = differs(drawn, pg.evaluate(READ))
                    if d:
                        bad.append(f"after a card was {what}, drawn again is not loaded again — " + d)
            # and changed back with its recompute taken away: shown on most pages, it must be caught
            change("api/setting", {"key": "planBase", "value": round(base_now)}, "PLAN_BASE =")
            stale = pg.evaluate(READ)
            pg.reload(); pg.wait_for_load_state("load"); pg.wait_for_timeout(500)
            if not differs(stale, pg.evaluate(READ)):
                bad.append("a value left out of fromData was drawn again unnoticed: the comparison catches nothing")
            if errs:
                bad.append("the page threw: " + errs[0][:160])
            br.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    if bad:
        return ["  ✗ page drawn again: " + "; ".join(bad)]
    return [f"  ✓ page drawn again: {month} left out, planning spend changed, a merchant filed again, a card closed and opened again, on the page through the app — each time the page "
            f"drawn again where it was, not loaded again, and all {said['pages']} pages, the header and the sidebar word for word "
            f"what the page loaded again shows; planning spend changed back with its recompute taken away, and the difference was caught"]


def panel_stays_check(root, base):
    """In the panel the step changes only when the user presses something (DESIGN.md 6a,
    2026-12-06). Until then the page loaded again on the first thing left to do: files dropped on
    step 1 threw it to step 2, files read in the background threw the user from step 3 back to
    step 2, and an import's result was on screen 1.8 s. Driven in a real browser on a staged copy
    whose newest statements are held out of inbox/ and dropped on the page, with the copy's reader
    slowed (the demo's statements are read in milliseconds; a bank's PDF is not), so the page is
    watched while files are still being read. And while an import runs no press changes the step."""
    if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))):
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["  · panel stays put — not run: playwright is not installed"]
    ws = os.path.join(base, "panel_stays"); os.makedirs(ws); stage(root, ws)
    man = fixtures_for(ws)
    if not man:
        return []
    newest = {}
    for m in man:
        newest[m["doc"]] = max(newest.get(m["doc"], m), m, key=lambda x: os.path.basename(x["file"]))
    for m in newest.values():
        strip_statement(ws, m)
    # the demo's folder is shown the setup, not the panel: this copy is a user's
    pp = layout.path(ws, "profile.json"); prof = json.load(open(pp, encoding="utf-8")); prof["demo"] = False
    json.dump(prof, open(pp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    subprocess.run([sys.executable, os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "rebuild.py")), ".", "--write"],
                   cwd=ws, capture_output=True)
    inbox = os.path.join(ws, "inbox"); hold = os.path.join(base, "panel_stays_hold"); os.makedirs(hold)
    files = []
    for n in sorted(os.listdir(inbox)):
        if not n.startswith("."):
            shutil.move(os.path.join(inbox, n), os.path.join(hold, n)); files.append(os.path.join(hold, n))
    mine = {os.path.basename(f) for f in files}
    files += sorted(m["file"] for m in man if os.path.basename(m["file"]) not in mine)[-8:]
    idp = os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "identify.py")
    src = open(idp, encoding="utf-8").read(); mark = "    elif kept is None and read:\n"
    if src.count(mark) != 1:
        return ["  ✗ panel stays put: the line of identify.py this check slows is gone, so nothing was watched"]
    open(idp, "w", encoding="utf-8").write(src.replace(mark, mark + "        import time as _t; _t.sleep(0.4)\n"))
    # the copy's own server, so that it is the copy's slowed reader it imports
    srv = os.path.join(ws, ".claude", "skills", "local-app", "scripts", "server.py")
    proc = subprocess.Popen([sys.executable, srv, ".", "--port", "0"], cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                            env=dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1"))
    bad = []
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+/t/[^/\s]+)/panel", line)
        if not m:
            return ["  ✗ panel stays put: the server did not say where it is (" + line.strip()[:120] + ")"]
        url = m.group(1)
        import threading
        threading.Thread(target=proc.stdout.read, daemon=True).start()
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 900, "height": 1000})
            errs, loads, looks = [], [0], []
            pg.on("pageerror", lambda e_: errs.append(str(e_)))
            pg.on("load", lambda _p: loads.__setitem__(0, loads[0] + 1))
            pg.on("request", lambda r: looks.append(time.time()) if r.method == "POST" and r.url.endswith("/api/import") else None)
            shown = lambda: pg.evaluate("() => { const c = document.querySelector('.card.view.show'); return c ? +c.getAttribute('data-view') : 0; }")
            waiting = lambda: pg.evaluate("() => document.querySelectorAll('[data-check-file=\"wait\"]').length")
            pending = lambda: pg.evaluate("() => fetch(document.body.getAttribute('data-base') + '/api/identified').then(r => r.json()).then(j => j.data.pending)")
            pg.goto(url + "/panel?lang=en"); pg.wait_for_selector(".card.view.show")
            if shown() != 1:
                pg.locator('#bars a[data-go="1"]').click()
            # 1. files dropped on step 1: the page loads again to list them, and is still on step 1
            n0 = loads[0]; pg.set_input_files("#pick", files)
            pg.wait_for_function("() => document.querySelector('[data-check-file=\"wait\"]')", timeout=20000)
            pg.wait_for_timeout(400)
            if loads[0] == n0:
                bad.append("the page did not load again after files were dropped")
            if shown() != 1:
                bad.append(f"files dropped on step 1 left the page on step {shown()}")
            if not waiting():
                bad.append("no file was still being read when the check looked, so the reading was not watched")
            if not bad:
                # 2. on step 2 while files are read: the look before the import has not started
                pg.locator('.card.view.show [data-go="2"]').click(); pg.wait_for_timeout(600)
                if shown() != 2 or (waiting() and looks):
                    bad.append("the look before the import started while files were still being read" if looks else f"the button to step 2 led to step {shown()}")
                # 3. the reading ends while the user is on step 2: the page loads again there, looks,
                #    and offers Import (Done is no step of the bar since 2026-12-19, so no step is
                #    left where the reading could end unseen)
                try:
                    pg.wait_for_selector("#go", state="visible", timeout=180000)
                except Exception:
                    bad.append("Import was not offered on step 2 once the files were read")
            if not bad:
                if shown() != 2 or waiting():
                    bad.append(f"after the reading, step 2 by the bar shows step {shown()} with {waiting()} file(s) still marked as being read")
                # 5. the import: while it runs no press changes the step (Import and the bar pressed in
                #    one breath, so the run cannot have ended in between); then its result stays on
                #    step 2, with the month said done above it and the dashboard under it (2026-12-19:
                #    no Continue to a Done step)
                # the heading says the stage, and counts the files that are filed (2026-12-07)
                heading = lambda: pg.evaluate("() => document.getElementById('v2h').textContent")
                arch = os.path.join(ws, "archive"); filed0 = len(os.listdir(arch)) if os.path.isdir(arch) else 0
                m_h = re.match(r"Import (\d+) (files?)$", heading())
                n_in, files_word = (int(m_h.group(1)), m_h.group(2)) if m_h else (0, "files")
                if not m_h or (n_in == 1) != (files_word == "file"):
                    bad.append(f"before the import the heading of step 2 says {heading()!r}")
                during, h_run = pg.evaluate("() => { document.getElementById('go').click(); document.querySelector('#bars a[data-go=\"1\"]').click();"
                                     " return [+document.querySelector('.card.view.show').getAttribute('data-view'), document.getElementById('v2h').textContent]; }")
                if during != 2:
                    bad.append(f"the bar pressed while the import ran led to step {during}")
                if h_run != f"Importing {n_in} {files_word}\u2026":
                    bad.append(f"while the import ran the heading of step 2 said {h_run!r}")
                try:
                    pg.wait_for_selector("#todash", state="visible", timeout=300000)
                    pg.wait_for_selector("#endhd [data-check-done]", timeout=20000)
                except Exception:
                    bad.append("the import did not end with its result, the month said done, and the way to the dashboard under it")
            if not bad:
                filed = len(os.listdir(arch)) - filed0
                if heading() != f"{n_in} {files_word} imported" or filed != n_in:
                    bad.append(f"after the import the heading of step 2 says {heading()!r}; it said {n_in} before, and {filed} file(s) reached archive/")
            if not bad:
                n5 = loads[0]; pg.wait_for_timeout(3000)
                if shown() != 2 or loads[0] != n5 or not pg.locator("[data-check-result] > *").count():
                    bad.append(f"three seconds after the import the page is on step {shown()}"
                               + (", loaded again" if loads[0] != n5 else "") + ("" if pg.locator("[data-check-result] > *").count() else ", the result gone"))
                left = len(os.listdir(inbox))
                if pg.evaluate("() => [...document.querySelectorAll('#bars a')].map(a => a.className).join(',')") != "done,done":
                    bad.append("after the import the bar does not show both steps done")
                # 6. the page loaded again, whatever for (Back from the dashboard, a balance saved): Done,
                #    the end of the import, not step 2 again with nothing to import
                want = 3          # Done: the questions were answered before the import (2026-12-10)
                pg.reload(); pg.wait_for_selector(".card.view.show")
                if shown() != want:
                    bad.append(f"the page loaded again after the import on step {shown()}, not Done")
                pg.reload(); pg.wait_for_selector(".card.view.show")
                if shown() != want:
                    bad.append(f"the page loaded again on step {shown()}, not the step it was on ({want})")
                # 7. the panel opened by its plain address: the first thing left to do, as before
                pg.goto(url + "/panel?lang=en"); pg.wait_for_selector(".card.view.show")
                if shown() != int(pg.evaluate("() => document.body.getAttribute('data-view')")):
                    bad.append("the panel opened by its plain address is not on the step the server chose")
            if errs:
                bad.append("the page raised " + errs[0][:120])
            br.close()
    except Exception as e_:                # a press the page did not offer: the walk failed, it was not skipped
        bad.append("the walk stopped at " + str(e_).strip().split("\n")[0][:140])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
    if bad:
        return ["  ✗ panel stays put: " + "; ".join(bad)]
    return [f"  ✓ panel stays put: {len(files)} files dropped on step 1 left the page there; the look before the import waited for them to be read; "
            "the heading of step 2 said Import, Importing, imported in turn; the bar pressed while the import ran led nowhere, and its result stayed on step 2 with the month said done and the way to the dashboard; "
            "the page loaded again came back on its step, and opened by its plain address on the first thing left to do"]


def need_rows(pg, view):
    """The names step `view`'s list says are still to fetch, read by the marks the panel writes
    for this (panel.by_bank: data-check-list="need", data-check-need, data-check-name), never by a class.
    None when the card has no list at all, so a mark renamed is said as such instead of being
    taken for nothing missing (2026-12-15: tr.todo became li.todo, the check found no rows, and
    reported the panel wrong)."""
    return pg.evaluate("""v => { const c = document.querySelector(`.card.view[data-view="${v}"]`);
        const lists = c ? [...c.querySelectorAll('[data-check-list="need"]')] : [];
        // every list has rows that say what they are, and every row still to fetch has its name:
        // any one mark renamed is "not found", never a shorter list
        if (!lists.length || lists.some(l => !l.querySelector('[data-check-need]'))) return null;
        const todo = lists.flatMap(l => [...l.querySelectorAll('[data-check-need="todo"]')]);
        if (todo.some(r => !r.querySelector('[data-check-name]'))) return null;
        return todo.map(r => r.querySelector('[data-check-name]').textContent.trim()); }""", view)


def panel_words_check(root, base):
    """What the monthly panel says is what its screen shows (2026-12-11, the usability review):
    "2 answered" under one card that stood for two e-Transfers; the note about skipped cards with
    none skipped; Done saying "December's import is done" over three accounts' missing statements;
    step 1's button saying Import and opening the step that looks first; a bar with no words.
    Walked in a real browser on a staged copy with the newest statements in inbox/: every card is
    answered Not sure where it offers that and skipped where not, and the words are read back."""
    if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))):
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["  · panel words — not run: playwright is not installed"]
    ws = os.path.join(base, "panel_words"); os.makedirs(ws); stage(root, ws)
    man = fixtures_for(ws)
    if not man:
        return []
    newest = {}
    for m in man:
        newest[m["doc"]] = max(newest.get(m["doc"], m), m, key=lambda x: os.path.basename(x["file"]))
    for m in newest.values():
        strip_statement(ws, m)
    pp = layout.path(ws, "profile.json"); prof = json.load(open(pp, encoding="utf-8")); prof["demo"] = False
    json.dump(prof, open(pp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    subprocess.run([sys.executable, os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "rebuild.py")), ".", "--write"],
                   cwd=ws, capture_output=True)
    srv = os.path.join(ws, ".claude", "skills", "local-app", "scripts", "server.py")
    proc = subprocess.Popen([sys.executable, srv, ".", "--port", "0"], cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                            env=dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1"))
    bad, said = [], ""
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+/t/[^/\s]+)/panel", line)
        if not m:
            return ["  ✗ panel words: the server did not say where it is (" + line.strip()[:120] + ")"]
        url = m.group(1)
        import threading
        threading.Thread(target=proc.stdout.read, daemon=True).start()
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 900, "height": 1000})
            errs = []; pg.on("pageerror", lambda e_: errs.append(str(e_)))
            text = lambda sel: pg.evaluate("s => { const e = document.querySelector(s); return e ? e.textContent.trim() : null; }", sel)
            pg.goto(url + "/panel?lang=en#v1"); pg.wait_for_selector(".card.view.show")
            # 1. the line over the card says which step of how many; each segment of the bar is
            # named, and that name is the step's (2026-12-30: the line said it a third time)
            if text("#stepof") != "Step 1 of 2":
                bad.append(f"step 1's line says {text('#stepof')!r}")
            names = pg.evaluate("() => [...document.querySelectorAll('#bars a')].map(a => a.getAttribute('aria-label'))")
            if names != ["Get the files", "Check and import"]:
                bad.append(f"the bar's segments are named {names}")
            # 2. step 1's button names the step it opens, as the bar does (2026-12-15)
            go1 = text('.card.view.show [data-go="2"]') or ""
            if go1 != "Next: Check and import \u2192":
                bad.append(f"step 1's button says {go1!r}")
            pg.locator('.card.view.show [data-go="2"]').click()
            pg.wait_for_selector("#qdeck .cq", timeout=180000)
            # The walk starts once the look has ended: Import is shown only then (panel.html,
            # looked), after the look's cards are drawn. Until 2026-12-16 step 2 drew the open
            # questions first and loaded itself again under them when the look ended, which took
            # every card the walk held with it ("Cannot find context with specified id").
            pg.wait_for_selector("#go", state="visible", timeout=180000)
            pg.wait_for_selector("#qdeck .cq", timeout=20000)
            # 3. every card: Not sure where offered, else skipped; then the count and the note
            answered = skipped = 0
            for _ in range(200):
                if pg.locator("#qdeck .foot").count():          # the deck's end: the count under it
                    break
                pg.wait_for_selector("#qdeck .cq .nav.skip, #qdeck .cq .pl.big.sel, #qdeck .foot", timeout=20000)
                if pg.locator("#qdeck .foot").count():
                    break
                ns, sk = pg.locator("#qdeck .cq .unsure"), pg.locator("#qdeck .cq .skip")
                # the card pressed leaves before the next is drawn (130 ms, longer on a busy
                # machine): wait until it is gone, not a set time (2026-12-15: a set 200 ms pressed
                # the same card twice, "2 card(s) answered, and the deck says '1 answered'"). A
                # press that did not land is pressed again; one on a card already leaving does
                # nothing (panel.html, answer), so the card is counted once either way.
                # The press is the button inside the card pressed, never "the first .skip" again:
                # a retry after the card had left found the next card's, or none at all once the
                # deck had ended, and waited 30 s (2026-12-15, a full selftest under load).
                was = pg.locator("#qdeck .cq").first.element_handle()
                if ns.count():
                    sel = ".unsure"; answered += 1
                elif sk.count():
                    sel = ".skip"; skipped += 1
                else:                          # "that's enough for now": the cards after it are not drawn
                    sel = ".pl.big.sel"
                for again in (True, True, True, False):
                    if not pg.evaluate("c => c.isConnected", was):
                        break                                  # it left
                    btn = was.query_selector(sel)
                    if btn:
                        try:
                            btn.click(timeout=5000)
                        except Exception:
                            pass                               # it left as it was pressed
                    try:
                        pg.wait_for_function("c => !c.isConnected", arg=was, timeout=5000, polling=100)
                        break
                    except Exception:
                        if not again:
                            raise
            foot, keep = text("#qdeck .foot"), text("#qkeep") or ""
            if foot != f"{answered} answered":
                bad.append(f"{answered} card(s) answered, and the deck says {foot!r}")
            if bool(keep) != bool(skipped) or (skipped and f"skipped {skipped}." not in keep):
                bad.append(f"{skipped} card(s) skipped, and the note says {keep!r}")
            # 4. the import; then Done and step 1 say the same about what is still missing
            pg.locator("#go").click()
            pg.wait_for_selector("#todash", state="visible", timeout=300000)
            pg.wait_for_selector("#endhd [data-check-done]", timeout=20000)
            here = text("#endhd [data-check-done]") or ""
            # the page loaded again after the import is Done, whose heading step 2 said in place
            pg.reload(); pg.wait_for_load_state("load"); pg.wait_for_selector(".card.view.show")
            todo, done, head = need_rows(pg, 1), need_rows(pg, 3), text('#step5 [data-check-done]') or ""
            if here != head:
                bad.append(f"step 2 said {here!r} at the end of the import, and Done says {head!r}")
            done_is = pg.evaluate("() => (document.querySelector('[data-check-done]') || {}).dataset?.checkDone || ''")
            if todo is None or (done is None and done_is == "short") or not done_is:
                bad.append("the check cannot find " + ("step 1's list" if todo is None else "Done's heading" if not done_is else "Done's list")
                           + ": the panel no longer writes the data-check-* marks this check reads (panel.by_bank, done_head)")
                todo = done = None
            elif todo != (done or []):
                bad.append(f"step 1 lists {todo} as still missing, Done lists {done}")
            if todo and ("is done" in head or str(len(todo)) not in head):
                bad.append(f"{len(todo)} thing(s) still missing, and Done says {head!r}")
            if todo == [] and "is done" not in head:
                bad.append(f"nothing missing, and Done says {head!r}")
            if not answered:
                bad.append("no card offered Not sure, so the count of answers was not read")
            said = (f"{answered} answered and {skipped} skipped were counted as such; "
                    f"Done named the {len(todo or [])} thing(s) step 1 lists as missing")
            if errs:
                bad.append("the page raised " + errs[0][:120])
            br.close()
    except Exception as e_:
        # the whole of Playwright's message: its first line says what timed out, the next ones
        # what it was waiting for (2026-12-15: "Locator.click: Timeout" alone named no button)
        bad.append("the walk stopped at " + " ".join(str(e_).split())[:300])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
    if bad:
        return ["  ✗ panel words: " + "; ".join(bad)]
    return ["  ✓ panel words: the step line and the bar name the step; step 1's button says Check; " + said]


# A Wealthsimple cash download for two accounts typed at setup (made-up numbers): it carries no
# running balance, so the look stops and asks one for each; with them it reads a merchant never
# seen, PAPER SHOP, and has something to ask.
WS_CASH = """transaction_date,transaction_time,account_number,account_name,account_type,transaction_type,transaction_sub_type,status,payee,payee_email,amount,currency,notes,tags
2026-09-18,12:56:57,WK5ABC842USD,US dollars,USD chequing,Deposit,Eft,Completed,,,500.00,USD,,
2026-10-01,00:00:00,WK5ABC842USD,US dollars,USD chequing,Interest,,Completed,,,1.25,USD,,
2026-09-21,04:00:00,11117777,Chequing,Chequing,Internal Transfer,Source,Failed,,,-1000.00,CAD,,
2026-09-21,04:00:00,11117777,Chequing,Chequing,Deposit,Eft Recurring,Completed,,,1000.00,CAD,,
2026-10-05,04:00:00,11117777,Chequing,Chequing,Internal Transfer,Source,Completed,,,-1000.00,CAD,,
2026-10-09,02:27:46,11117777,Chequing,Chequing,Spend,Prepaid,Completed,Corner Bakery,,-9.75,CAD,,
2026-11-17,05:04:49,11117777,Chequing,Chequing,Prepaid Card,Purchase,Completed,PAPER SHOP,,-12.00,CAD,,
"""


def typed_cash(ws):
    """Make a staged copy a user's own (not the demo), with two Wealthsimple cash accounts typed at
    setup and the download of both (WS_CASH) waiting in inbox/. Returns the download's name."""
    pp = layout.path(ws, "profile.json"); prof = json.load(open(pp, encoding="utf-8")); prof["demo"] = False
    json.dump(prof, open(pp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    row = lambda key, name, cur, id_: {"key": key, "inst": "Wealthsimple", "name": name, "kind": "Chequing", "id": id_, "cur": cur,
                                       "side": "asset", "src": "banks.json", "value": "statement", "balance": None, "asof": None,
                                       "role": "buffer", "reach": "today"}
    rp, bp = layout.path(ws, "accounts.json"), layout.path(ws, "banks.json")
    reg = json.load(open(rp, encoding="utf-8"))
    reg["accounts"] += [row("chq", "Cash", "CAD", "WK1ABCD23CAD"), row("usd", "US dollars", "USD", "WK5ABC842USD")]
    json.dump(reg, open(rp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    banks = json.load(open(bp, encoding="utf-8"))
    banks["assets"] += [{"inst": "Wealthsimple", "account": n, "balance": None, "currency": c, "asof": "2026-11-30"}
                        for n, c in (("Cash", "CAD"), ("US dollars", "USD"))]
    json.dump(banks, open(bp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    name = "cash-activities-2026-12-14.csv"
    os.makedirs(os.path.join(ws, "inbox"), exist_ok=True)
    with open(os.path.join(ws, "inbox", name), "w", encoding="utf-8") as fh:
        fh.write(WS_CASH)
    return name


def balance_cards_check(root, base):
    """After the balance a look stops for is typed, the page holds every question the look run
    again asks (2026-12-15, testing 1.11.1: the look with the balance found a merchant to ask
    about, the page drew no card for it, and Import confirmed it with its default, for good).
    Walked in a real browser: a cash download for two accounts typed at setup, the look stops for
    both balances, both are typed and pressed; once the page has settled, the number of questions
    it holds (what Import sends as `shown`) is the number the look asks."""
    if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))):
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["  · balance then cards — not run: playwright is not installed"]
    ws = os.path.join(base, "balance_cards"); os.makedirs(ws); stage(root, ws)
    name = typed_cash(ws)
    env = dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1")
    add = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "setup", "scripts", "add_account.py"))
    # attached; the import that follows stops for the balances (exit 1), which is the point
    r = subprocess.run([sys.executable, add, ".", "--file", name, "--attach", "chq", "--write", "--json"], cwd=ws,
                       capture_output=True, encoding="utf-8", errors="replace", timeout=600, env=env)
    try:
        done = json.loads(r.stdout).get("done")
    except ValueError:
        done = None
    if done != "attached":
        return [f"  ✗ balance then cards: add_account.py --attach did not attach the download (exit {r.returncode}): "
                + " | ".join((r.stdout + r.stderr).strip().splitlines()[-2:])[:160]]
    subprocess.run([sys.executable, os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "rebuild.py")), ".", "--write"],
                   cwd=ws, capture_output=True, env=env)
    srv = os.path.join(ws, ".claude", "skills", "local-app", "scripts", "server.py")
    proc = subprocess.Popen([sys.executable, srv, ".", "--port", "0"], cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", errors="replace", env=env)
    bad, said = [], ""
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+/t/[^/\s]+)/panel", line)
        if not m:
            return ["  ✗ balance then cards: the server did not say where it is (" + line.strip()[:120] + ")"]
        url = m.group(1)
        import threading
        threading.Thread(target=proc.stdout.read, daemon=True).start()
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1120, "height": 1000})
            errs = []; pg.on("pageerror", lambda e_: errs.append(str(e_)))
            pg.goto(url + "/panel?lang=en#v2"); pg.wait_for_selector(".card.view.show")
            if pg.evaluate("() => +document.querySelector('.card.view.show').dataset.view") != 2:
                pg.locator('#bars a[data-go="2"]').click()
            pg.wait_for_selector(".bal-ask input[data-key]", timeout=180000)
            keys = pg.evaluate("() => [...document.querySelectorAll('.bal-ask input[data-key]')].map(x => x.getAttribute('data-key')).sort()")
            if keys != ["chq", "usd"]:
                bad.append(f"the look stopped for the balances of {keys}, not of the two accounts in the download")
            else:
                pg.fill('.bal-ask input[data-key="usd"]', "501.25"); pg.fill('.bal-ask input[data-key="chq"]', "1000.00")
                pg.locator(".bal-ask button").last.click()
                # the look runs again; the page has settled when Import is shown (looked() ran on it),
                # whether or not it loaded itself again on the way
                pg.wait_for_selector("#go", state="visible", timeout=180000)
                pg.wait_for_load_state("load")
                held = pg.evaluate("() => +((document.querySelector('[data-check-asks]') || {dataset: {}}).dataset.checkAsks)")
                job = pg.evaluate("() => fetch(document.body.getAttribute('data-base') + '/api/job').then(r => r.json())")
                res = (job.get("data") or {}).get("result") or {}
                asks = len((res.get("questions") or {}).get("items") or [])
                if held != held:                   # NaN: no mark at all
                    bad.append("the check cannot find how many questions the page holds: the panel no longer writes "
                               "the data-check-asks mark this check reads")
                elif not asks:
                    bad.append("the look with the balances asked nothing, so there was nothing to hold the page to "
                               "(the download no longer brings a merchant to ask about)")
                elif held != asks:
                    bad.append(f"the look with the balances asks {asks} question(s) and the page holds {held}: "
                               "Import would confirm the rest with their defaults, unseen")
                said = f"the look stopped for 2 balances; with them it asks {asks} question(s), and the page holds {held}"
            if errs:
                bad.append("the page raised " + errs[0][:120])
            br.close()
    except Exception as e_:
        bad.append("the walk stopped at " + " ".join(str(e_).split())[:300])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
    if bad:
        return ["  ✗ balance then cards: " + "; ".join(bad)]
    return ["  ✓ balance then cards: " + said]


# An OFX download of one account (made-up numbers): `acct` its number, `left` the balance after it.
OFX_ONE = ("OFXHEADER:100\nDATA:OFXSGML\n\n<OFX><BANKMSGSRSV1><STMTTRNRS><STMTRS><CURDEF>CAD<BANKACCTFROM><BANKID>001"
           "<ACCTID>{acct}<ACCTTYPE>CHECKING</BANKACCTFROM><BANKTRANLIST><DTSTART>20260906<DTEND>20261005"
           "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260910<TRNAMT>-50.00<FITID>A1<NAME>CORNER BAKERY</STMTTRN></BANKTRANLIST>"
           "<LEDGERBAL><BALAMT>{left}<DTASOF>20261005</LEDGERBAL></STMTRS></STMTTRNRS></BANKMSGSRSV1></OFX>\n")


def file_taken_check(root, base):
    """After step 1 is told whose a file is — attached to an account typed at setup, added as a
    new account, or its account switched to this kind of file — step 2 checks the files however it
    is reached: by the file's own button, by "Next: Check and import", by the bar (2026-12-26,
    testing 1.11.5: by the last two it showed the page as it was before, an old card, the attach's
    own lines in English, and no balance to type and no Import until it was loaded again). Nine
    walks in a real browser, each on its own copy: the check starts once, and ends with the two
    balances to type (the attached download carries none) or with Import. With another file still
    asking whose it is, the file's button stays on step 1, where that question is."""
    if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))):
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["  · file taken, then checked — not run: playwright is not installed"]
    master = os.path.join(base, "file_taken"); os.makedirs(master); stage(root, master)
    cash = typed_cash(master)
    with open(layout.path(master, "chequing.csv"), encoding="utf-8") as fh:
        last = float(list(csv.reader(fh))[-1][3])
    texts = {cash: WS_CASH, "other-bank.ofx": OFX_ONE.format(acct="000555556666", left="1200.00"),
             "download.ofx": OFX_ONE.format(acct="000123454471", left=f"{last - 50:.2f}")}
    env = dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1")
    subprocess.run([sys.executable, os.path.join(master, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py"), ".", "--write"],
                   cwd=master, capture_output=True, env=env)
    ways = {"its own button": "[data-file] .note ~ button", "Next": '.card.view[data-view="1"] .act [data-go="2"]', "the bar": '#bars a[data-go="2"]'}
    walks = [(op, [f], way) for op, f in (("attach", cash), ("new", "other-bank.ofx"), ("switch", "download.ofx")) for way in ways]
    walks += [("attach", [cash, "other-bank.ofx"], way) for way in ("its own button", "Next")]
    bad, n_ok = [], 0
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for i, (op, names, way) in enumerate(walks):
            said = f"{op}, then {way}" + (", another file still asking" if len(names) > 1 else "")
            ws = os.path.join(base, f"file_taken_{i}"); shutil.copytree(master, ws)
            for f in os.listdir(os.path.join(ws, "inbox")):
                if not f.startswith("."):
                    os.remove(os.path.join(ws, "inbox", f))
            for f in names:
                with open(os.path.join(ws, "inbox", f), "w", encoding="utf-8") as fh:
                    fh.write(texts[f])
            proc = subprocess.Popen([sys.executable, os.path.join(ws, ".claude", "skills", "local-app", "scripts", "server.py"), ".", "--port", "0"],
                                    cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", env=env)
            pg = None
            try:
                line = ""
                for _ in range(200):
                    line = proc.stdout.readline()
                    if "http://127.0.0.1:" in line or not line:
                        break
                m = re.search(r"(http://127\.0\.0\.1:\d+/t/[^/\s]+)/panel", line)
                if not m:
                    return ["  ✗ file taken, then checked: the server did not say where it is (" + line.strip()[:120] + ")"]
                import threading
                threading.Thread(target=proc.stdout.read, daemon=True).start()
                pg = br.new_page(viewport={"width": 900, "height": 1000})
                errs, looks = [], []
                pg.on("pageerror", lambda e_: errs.append(str(e_)))
                pg.on("request", lambda r: looks.append(r.url) if r.method == "POST" and r.url.endswith("/api/import") else None)
                pg.goto(m.group(1) + "/panel?lang=en#v1")
                row = f'[data-file="{names[0]}"]'
                pg.wait_for_selector(".ask" + row + ", .fmt" + row, timeout=60000)      # read in the background, then asked
                if op == "switch":
                    pg.locator(".fmt" + row + " [data-switch]").click()
                else:
                    pg.select_option(".ask" + row + " select", "attach:chq" if op == "attach" else "new")
                    pg.locator(".ask" + row + " button").click()
                pg.wait_for_selector("[data-file] .note ~ button", timeout=180000)      # taken: the way on is after its line
                pg.locator(ways[way]).click()
                if len(names) > 1 and way == "its own button":
                    pg.wait_for_function("() => !document.querySelector('[data-file] .note ~ button')", timeout=30000)
                    pg.wait_for_selector(".card.view.show")
                    at = pg.evaluate("() => +document.querySelector('.card.view.show').dataset.view")
                    if at != 1 or not pg.locator(f'.ask[data-file="{names[1]}"]').count() or pg.locator(".ask" + row).count():
                        bad.append(f"{said}: the page is on step {at}, not on step 1 with only the other file asking")
                    else:
                        n_ok += 1
                    continue
                want = ".bal-ask input[data-key]" if op == "attach" else "#go"
                try:
                    pg.wait_for_selector(want, state="visible", timeout=30000)
                except Exception:
                    bad.append(f"{said}: step 2 never came to " + ("the balances to type" if op == "attach" else "Import")
                               + f" ({len(looks)} check(s) started)")
                    continue
                pg.wait_for_timeout(500)
                if op == "attach":
                    # the balances typed, the check runs again and Import is offered
                    n_look = len(looks)
                    for k, v in (("usd", "501.25"), ("chq", "1000.00")):
                        pg.fill(f'.bal-ask input[data-key="{k}"]', v)
                    pg.locator(".bal-ask button").last.click()
                    pg.wait_for_selector("#go", state="visible", timeout=60000)
                    looks = looks[:n_look]
                if len(looks) != 1:
                    bad.append(f"{said}: the check started {len(looks)} times")
                elif "attached: chq" in pg.evaluate("() => document.getElementById('step3').textContent"):
                    bad.append(f"{said}: the attach's own lines are on step 2")
                elif errs:
                    bad.append(f"{said}: the page raised " + errs[0][:120])
                else:
                    n_ok += 1
            except Exception as e_:
                bad.append(f"{said}: the walk stopped at " + " ".join(str(e_).split())[:200])
            finally:
                if pg:
                    pg.close()
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except Exception:
                    proc.kill()
                shutil.rmtree(ws, ignore_errors=True)
        br.close()
    if bad:
        return ["  ✗ file taken, then checked: " + x for x in bad]
    return [f"  ✓ file taken, then checked: {n_ok} walks — a file attached, added as a new account or its account switched to its kind, then "
            "step 2 by the file's button, by Next, by the bar: the check started once and came to the balances or to Import; "
            "with another file still asking, the button stayed on step 1"]


def file_refused_check(root, base):
    """A file not taken on the monthly import's step 1 (2026-12-26). In a real browser on a staged
    copy: a picture added with a download is still said, with its reason, once the page has loaded
    again for the download read, and until another step is opened; and a file let go on the
    dashboard does not take the window away from the app."""
    if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))):
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["  · file refused — not run: playwright is not installed"]
    ws = os.path.join(base, "file_refused"); os.makedirs(ws); stage(root, ws)
    cash = typed_cash(ws)
    os.remove(os.path.join(ws, "inbox", cash))
    man = fixtures_for(ws)
    if not man:
        return []
    shutil.copy(man[0]["file"], os.path.join(ws, "inbox"))
    env = dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1")
    subprocess.run([sys.executable, os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py"), ".", "--write"],
                   cwd=ws, capture_output=True, env=env)
    proc = subprocess.Popen([sys.executable, os.path.join(ws, ".claude", "skills", "local-app", "scripts", "server.py"), ".", "--port", "0"],
                            cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", env=env)
    bad = []
    picture = {"name": "photo.png", "mimeType": "image/png", "buffer": b"x"}
    download = {"name": cash, "mimeType": "text/csv", "buffer": WS_CASH.encode("utf-8")}
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+/t/[^/\s]+)/panel", line)
        if not m:
            return ["  ✗ file refused: the server did not say where it is (" + line.strip()[:120] + ")"]
        url = m.group(1)
        import threading
        threading.Thread(target=proc.stdout.read, daemon=True).start()
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1200, "height": 900})
            errs = []; pg.on("pageerror", lambda e_: errs.append(str(e_)))
            pg.goto(url + "/panel?lang=en#v1"); pg.wait_for_selector(".card.view.show")
            pg.set_input_files("#pick", [picture, download])
            pg.wait_for_selector(f'.ask[data-file="{cash}"]', timeout=60000)       # read, and the page loaded again for it
            pg.wait_for_timeout(300)
            said = pg.inner_text("#dropped")
            if "photo.png" not in said or "PNG" not in said:
                bad.append("the picture not taken is not said, with its reason, once the page has loaded again")
            pg.locator('#bars a[data-go="2"]').click(); pg.locator('#bars a[data-go="1"]').click(); pg.reload(); pg.wait_for_selector(".card.view.show")
            if pg.inner_text("#dropped").strip():
                bad.append("the picture not taken is still said after another step was opened")
            pg.goto(url + "/?lang=en"); pg.wait_for_selector("#setNav", state="attached", timeout=30000)
            stopped = pg.evaluate("""() => { const dt = new DataTransfer(); dt.items.add(new File(['x'], 'other.png'));
                return ['dragover', 'drop'].map(t => !document.body.dispatchEvent(new DragEvent(t, {bubbles: true, cancelable: true, dataTransfer: dt}))); }""")
            if stopped != [True, True]:
                bad.append("a file let go on the dashboard is not stopped")
            if errs:
                bad.append("the page raised " + errs[0][:120])
            br.close()
    except Exception as e_:
        bad.append("the walk stopped at " + " ".join(str(e_).split())[:300])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
    if bad:
        return ["  ✗ file refused: " + "; ".join(bad)]
    return ["  ✓ file refused: a picture added with a download kept its reason on step 1 while the page loaded again, until another step was "
            "opened; a file let go on the dashboard does nothing"]


def typed_account_check(root, base):
    """An account typed by hand on the Accounts page, and taken out again (2026-12-26). In a real
    browser on a staged copy: the form stops on what is missing and on an amount that is none, and
    says why; the account it adds opens beside the list and is in net worth; a name already used
    is refused with its words; Remove says what net worth does and puts it back where it was; and
    an account a file reads has no Remove. Then a broker's file that lists an account typed by hand,
    alone in the folder (2026-12-30): step 2 says why it waits and leads to step 1, keeps the
    questions an earlier import left with their Save, and offers no Import until it is answered."""
    if not os.path.exists(os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "local-app", "scripts", "server.py"))):
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["  · typed account — not run: playwright is not installed"]
    ws = os.path.join(base, "typed_account"); os.makedirs(ws); stage(root, ws)
    os.remove(os.path.join(ws, "inbox", typed_cash(ws)))      # a folder set up, not the demo
    env = dict(os.environ, FIRETOAD_OFFLINE="1", FIRETOAD_AI_NO_KEYCHAIN="1")
    subprocess.run([sys.executable, os.path.join(ws, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py"), ".", "--write"],
                   cwd=ws, capture_output=True, env=env)
    proc = subprocess.Popen([sys.executable, os.path.join(ws, ".claude", "skills", "local-app", "scripts", "server.py"), ".", "--port", "0"],
                            cwd=ws, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", env=env)
    bad = []
    try:
        line = ""
        for _ in range(200):
            line = proc.stdout.readline()
            if "http://127.0.0.1:" in line or not line:
                break
        m = re.search(r"(http://127\.0\.0\.1:\d+/t/[^/\s]+)/panel", line)
        if not m:
            return ["  ✗ typed account: the server did not say where it is (" + line.strip()[:120] + ")"]
        url = m.group(1)
        import threading
        threading.Thread(target=proc.stdout.read, daemon=True).start()
        with sync_playwright() as pw:
            br = pw.chromium.launch(); pg = br.new_page(viewport={"width": 1200, "height": 900})
            errs = []; pg.on("pageerror", lambda e_: errs.append(str(e_)))
            net = lambda: re.sub(r"[^0-9.-]", "", pg.inner_text("#hdrMeta .v").replace("\u2212", "-"))
            side = lambda: pg.inner_text("#acctSide")
            fill = lambda k, v: pg.fill(f'#acctSide [data-add="{k}"]', v)
            pg.goto(url + "/?lang=en#p=acct"); pg.wait_for_selector("#acctTable tr.pick", timeout=30000)
            was, rows = net(), pg.locator("#acctTable tr.pick").count()
            pg.locator("#acctTable tr.pick").first.click()
            if pg.locator("#acctSide [data-remove]").count():
                bad.append("an account a file reads can be removed")
            pg.click("#acctAdd"); pg.wait_for_selector("#acctSide [data-ado]")
            pg.click("#acctSide [data-ado]")
            if not pg.locator('#acctSide .set-in.bad[data-add="inst"]').count() or "bank and name" not in side():
                bad.append("an empty form does not say what is missing")
            pg.select_option('#acctSide [data-add="kind"]', "Credit card")
            if pg.locator('#acctSide [data-add="role"]').count():
                bad.append("a debt is asked what its money is for")
            pg.select_option('#acctSide [data-add="kind"]', "TFSA")
            if pg.input_value('#acctSide [data-add="role"]') != "grow":
                bad.append("a TFSA does not start as a long-term investment")
            pg.select_option('#acctSide [data-add="kind"]', "Savings")
            fill("inst", "Tangerine"); fill("name", "Rainy day <1>"); fill("balance", "lots")
            pg.click("#acctSide [data-ado]"); pg.wait_for_selector('#acctSide .set-in.bad[data-add="balance"]', timeout=20000)
            if pg.input_value('#acctSide [data-add="name"]') != "Rainy day <1>":
                bad.append("what was typed is gone after a refusal")
            fill("balance", "1,500"); pg.press('#acctSide [data-add="balance"]', "Enter")
            pg.wait_for_selector("#acctSide [data-remove]", timeout=30000)
            if "Rainy day <1>" not in side() or pg.locator("#acctTable tr.pick").count() != rows + 1 or float(net()) != float(was) + 1500:
                bad.append(f"the account added is not open beside the list, on it and in net worth ({was} then {net()})")
            pg.click("#acctAdd"); pg.wait_for_selector("#acctSide [data-ado]")
            fill("inst", "Tangerine"); fill("name", "rainy day <1>"); pg.click("#acctSide [data-ado]")
            pg.wait_for_selector('#acctSide .set-in.bad[data-add="name"]', timeout=20000)
            if "already an account named Rainy day <1>" not in side():
                bad.append("a name already used is not said as the account has it")
            pg.click("#acctSide [data-acancel]")
            pg.locator("#acctTable tr.pick", has_text="Rainy day").click(); pg.click("#acctSide [data-remove]")
            pg.wait_for_selector("#acctSide [data-ndo]:not([disabled])", timeout=20000)
            if "$1,500" not in side():
                bad.append("Remove does not say what net worth does")
            pg.click("#acctSide [data-ndo]")
            pg.wait_for_function("n => document.querySelectorAll('#acctTable tr.pick').length === n", arg=rows, timeout=30000)
            if net() != was:
                bad.append(f"net worth is {net()} once it is removed, {was} before it was added")
            pg.click("#acctAdd"); pg.wait_for_selector("#acctSide [data-ado]"); pg.click("#acctSide .fine a")
            pg.wait_for_url("**/panel**", timeout=20000); pg.wait_for_selector('.card.view.show[data-view="1"]', timeout=20000)
            for n in os.listdir(os.path.join(ws, "inbox")):
                os.remove(os.path.join(ws, "inbox", n))
            subprocess.run([sys.executable, os.path.join(ws, ".claude", "skills", "setup", "scripts", "typed_account.py"), ".", "--inst", "Questrade",
                            "--name", "My FHSA", "--kind", "FHSA", "--balance", "25000", "--write"], cwd=ws, capture_output=True, env=env)
            rows_ = list(csv.DictReader(open(layout.path(ws, "holdings_latest.csv"), encoding="utf-8")))
            rows_.append(dict(rows_[0], **{"Account Name": "FHSA", "Account Type": "FHSA", "Account Number": "HQ7WAITCAD", "Market Value": "26000"}))
            with open(os.path.join(ws, "inbox", "holdings-report-2026-10-06.csv"), "w", encoding="utf-8", newline="") as fh:
                w_ = csv.DictWriter(fh, fieldnames=list(rows_[0])); w_.writeheader(); w_.writerows(rows_)
                fh.write('\n"As of 2026-10-06 16:00 GMT-04:00"\n')
            step2 = '.card.view.show[data-view="2"] '
            for asks in (True, False):
                if not asks:                     # nothing left to categorize either
                    qp = layout.path(ws, "decisions.json")
                    dec_ = json.load(open(qp, encoding="utf-8"))
                    dec_["decisions"] = [d for d in dec_["decisions"] if d.get("status") != "open"]
                    json.dump(dec_, open(qp, "w", encoding="utf-8"))
                pg.goto(url + "/panel?lang=en#v2"); pg.reload()
                pg.wait_for_selector(step2 + '[data-held] [data-go="1"]', timeout=30000)
                # why, and the way back as its button (2026-12-30: the sentence said "step 1" too)
                said_ = pg.inner_text(step2 + "[data-held]")
                if "lists FHSA. Whether FHSA is an account typed by hand" not in said_ or "Back to step 1" not in said_:
                    bad.append("a file that waits, alone in the folder, does not say why on step 2")
                if pg.is_visible("#go"):
                    bad.append("Import is offered with nothing it can import")
                left = int(pg.get_attribute("body", "data-check-asks") or 0)
                if asks != bool(left) or asks != bool(pg.locator("#save").count()) or asks == ("Nothing to import" in pg.inner_text("#v2h")):
                    bad.append(f"beside a file that waits, {left} questions are asked under {pg.inner_text('#v2h')!r}")
            pg.click(step2 + '[data-held] [data-go="1"]'); pg.wait_for_selector(".same [data-choice]:visible", timeout=20000)
            pg.locator(".same [data-choice]").first.click(); pg.wait_for_selector(".same .lnk", timeout=20000)
            if "The institution changes from Questrade to Wealthsimple." not in pg.inner_text("#infolder"):
                bad.append("the typed account's broker changes and the page does not say it")
            pg.click('button[data-go="2"]:visible'); pg.wait_for_selector("#go:visible", timeout=30000)
            if errs:
                bad.append("the page raised " + errs[0][:120])
            br.close()
    except Exception as e_:
        bad.append("the walk stopped at " + " ".join(str(e_).split())[:300])
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
    if bad:
        return ["  ✗ typed account: " + "; ".join(bad)]
    return ["  ✓ typed account: the form says what is missing and keeps what was typed, the account added opens beside the list and is in net worth, "
            "a name already used is refused, Remove puts net worth back, the link opens the monthly import on step 1, and a broker's file that waits "
            "for an account to be confirmed says so on step 2, the questions left still there, until it is answered"]


def ai_sidecar_check(root, base):
    """AI assist (ai.py; 1.1.0). On a fresh workspace built from two card statements (every
    merchant new), a mock OpenAI-shaped server on loopback answers every merchant "Travel" — and,
    like the models that think before they answer, spends 300 tokens thinking and 30 on each answer,
    so a request with less room than that comes back empty (with the 40 tokens ai.py used to give). With no
    service set the import must not call it at all; with it set, the import asks once for all its
    new merchants, they carry the suggestion and are STILL filed Other until the user says, the
    mock saw only merchant strings and category names, the exchange is in .firetoad/log/ai.jsonl,
    and turning it off deletes the key. Every run here keeps away from the Keychain, which is the
    whole computer's (FIRETOAD_AI_NO_KEYCHAIN)."""
    import http.server, threading
    upd = os.path.normpath(os.path.join(os.path.dirname(HERE), "..", "update-dashboard", "scripts", "update.py"))
    aip = os.path.join(os.path.dirname(upd), "ai.py")
    if not (os.path.exists(upd) and os.path.exists(aip)):
        return []
    seen = []

    class Mock(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
            seen.append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
            room = body.get("max_completion_tokens") or body.get("max_tokens") or 0
            user = ((body.get("messages") or [{}])[-1].get("content") or "")
            nums = re.findall(r"(?m)^(\d+)\. ", user)
            ans = json.dumps({k: "Travel" for k in nums}) if nums else "Travel"
            out = json.dumps({"choices": [{"message": {"reasoning_content": "thinking " * 60,
                                                       # 300 tokens of thought, then 30 for each answer
                                                       "content": ans if room >= 300 + 30 * max(1, len(nums)) else ""}}]}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Mock)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{httpd.server_address[1]}/v1"
    bad = []
    try:
        for mode in ("off", "on"):
            # a fresh workspace, the card-only setup's way: every merchant is new there, so the
            # question is asked and — on — the model is consulted (a user's months already
            # know their merchants, which is exactly why a model is for the first sightings)
            ws = os.path.join(base, "ai_" + mode); os.makedirs(ws); stage(root, ws)
            man = fixtures_for(ws) or []
            cards = sorted((m for m in man if m["parser"] in ("rbc_visa", "bmo_mastercard")), key=lambda m: m["file"])
            if not cards:
                return []
            doc = cards[-1]["doc"]; two = [m for m in cards if m["doc"] == doc][-2:]
            for f in os.listdir(os.path.join(ws, "inbox")):
                if not f.startswith("."):
                    os.remove(os.path.join(ws, "inbox", f))
            for m in two:
                shutil.copy(m["file"], os.path.join(ws, "inbox"))
            sk = os.path.join(ws, ".claude", "skills")
            step = lambda script, *a: subprocess.run([sys.executable, os.path.join(sk, script), ".", *a],
                                                      cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300)
            step("setup/scripts/propose.py", "--write")
            ans_p = layout.path(ws, "setup-answers.json")
            a = json.load(open(ans_p, encoding="utf-8")); a["user"] = "Sam Lee"; a.pop("born", None); a["_open"] = []
            json.dump(a, open(ans_p, "w", encoding="utf-8"), indent=2)
            step("setup/scripts/scaffold.py", "--answers", ans_p, "--write")
            step("update-dashboard/scripts/rebuild.py", "--write")
            # the demo's merchants are the common chains the starter map knows; emptied in this
            # copy, every one of them is a merchant nobody has decided — the model's case
            json.dump({"patterns": []}, open(os.path.join(sk, "setup", "data", "starter_merchants.json"), "w", encoding="utf-8"))
            env = dict(os.environ, JADE_AI_KEY="selftest-key", FIRETOAD_AI_NO_KEYCHAIN="1")
            # the staged copy's own scripts, so the emptied starter map is the one update.py reads
            upd_ws = os.path.join(sk, "update-dashboard", "scripts", "update.py")
            if mode == "on":
                subprocess.run([sys.executable, os.path.join(sk, "update-dashboard", "scripts", "ai.py"), ".", "set", "openai",
                                "--base-url", url, "--model", "mock", "--key", "selftest-key"], cwd=ws, capture_output=True,
                               env=dict(os.environ, FIRETOAD_AI_NO_KEYCHAIN="1"))
            before = len(seen)
            r = subprocess.run([sys.executable, upd_ws, ".", "--write"], cwd=ws, capture_output=True, encoding="utf-8", errors="replace", timeout=300, env=env)
            if r.returncode != 0:
                bad.append(f"{mode}: update.py exited {r.returncode}: " + " | ".join(r.stdout.strip().splitlines()[-2:]))
            dec = [d for d in json.load(open(layout.path(ws, "decisions.json"), encoding="utf-8"))["decisions"]
                   if d.get("kind") == "merchant" and d.get("status") == "open" and "starter map" not in (d.get("what") or "")]
            calls = seen[before:]
            if mode == "off":
                if calls:
                    bad.append(f"off: the mock was called {len(calls)} time(s) with no provider set")
                if any(d.get("suggestBy") == "model" for d in dec):
                    bad.append("off: a question carries a model's suggestion")
                continue
            with_model = [d for d in dec if d.get("suggestBy") == "model"]
            if not dec:
                bad.append("on: no merchant was asked, so nothing exercised the model")
            elif not with_model:
                bad.append(f"on: {len(dec)} merchant(s) asked, none with the model's suggestion ({len(calls)} call(s))")
            if any(d.get("default") != "Other" for d in with_model):
                bad.append("on: a model's suggestion was filed as the category instead of Other")
            if any(d.get("suggest") != "Travel" for d in with_model):
                bad.append("on: the suggestion is not what the model said")
            sp = [r_ for r_ in csv.DictReader(open(layout.path(ws, "spending.csv"), encoding="utf-8"))
                  if any(merchant_key_of(r_["note"]) == d.get("match") for d in with_model)]
            if any(r_["category"] != "Other" for r_ in sp):
                bad.append("on: spending.csv took the model's word before the user confirmed")
            for c in calls:
                text = json.dumps(c["body"])
                if "$" in text or re.search(r"\b20\d\d-\d\d-\d\d\b", text) or re.search(r"\d+\.\d\d\b", text):
                    bad.append("on: a request carried an amount or a date"); break
                if c["auth"] != "Bearer selftest-key":
                    bad.append("on: the key did not travel as the bearer token"); break
            lp = os.path.join(ws, ".firetoad", "log", "ai.jsonl")
            if not os.path.exists(lp) or len(open(lp, encoding="utf-8").read().splitlines()) < len(calls):
                bad.append("on: .firetoad/log/ai.jsonl does not hold every exchange")
            if "AI assist suggests Travel" not in r.stdout:
                bad.append("on: the run's summary does not say AI assist suggested")
            if len(calls) != 1:
                bad.append(f"on: {len(calls)} request(s) for one import's merchants; a cloud service is asked once")
            elif len((calls[0]["body"].get("messages") or [{}])[-1].get("content", "").splitlines()) != len(dec):
                bad.append("on: the one request does not carry every merchant asked about")
            # off is off, and the key goes with it
            subprocess.run([sys.executable, os.path.join(sk, "update-dashboard", "scripts", "ai.py"), ".", "off"], cwd=ws,
                           capture_output=True, env=dict(os.environ, FIRETOAD_AI_NO_KEYCHAIN="1"))
            if any(f.endswith(".key") for f in os.listdir(os.path.join(ws, ".firetoad"))):
                bad.append("off: the key is still stored after AI assist was turned off")
            n_calls, n_model = len(calls), len(with_model)
    finally:
        httpd.shutdown()
    if bad:
        return ["  ✗ model side-car: " + x for x in bad[:6]]
    return [f"  ✓ model side-car: off → not one call; on → {n_model} merchant(s) carry AI assist's suggestion from {n_calls} request "
            f"to a model that thinks first, filed Other until confirmed, nothing but merchant strings and category names sent, "
            f"every exchange logged, off deletes the key"]


def merchant_key_of(note):
    sys.path.insert(0, HERE)
    from check_data import merchant_key
    return merchant_key(note)


def findata_digest(ws):
    """findata/ and archive/ as hashes, but for the seconds an import records, the prices and the
    historical returns a run may or may not have fetched (prices.py; a made folder has none until
    its first import, a clone carries the repository's), and an empty placeholder — what two
    doors have to agree on."""
    out = {}
    for top in ("findata", "archive"):
        for dp, _, fs in os.walk(os.path.join(ws, top)):
            for f in fs:
                if f in ("prices.json", "returns.json", ".gitkeep"):
                    continue
                data = open(os.path.join(dp, f), "rb").read()
                if f == "imports.json":
                    j = json.loads(data.decode("utf-8"))
                    for rec in (j.get("imports") if isinstance(j, dict) else j) or []:
                        rec.pop("seconds", None)
                    data = json.dumps(j, sort_keys=True).encode()
                out[os.path.relpath(os.path.join(dp, f), ws)] = hashlib.sha256(data).hexdigest()
    return out


def csv_rows_of(p):
    return list(csv.DictReader(open(p, encoding="utf-8"))) if os.path.exists(p) else []



def main(argv):
    root = os.path.abspath(argv[1]) if len(argv) > 1 else os.getcwd()
    base = tempfile.mkdtemp(prefix="ly_selftest_")
    fails, seen = [], set()
    # A file a check's import sends to the Trash (trash.run; update.bin_unreadable since 1.11.0)
    # goes to a folder of this run instead: every copy, app and script below is started from here
    # and inherits it, and the Trash is the whole computer's, not a check's (2026-12-15).
    bin_ = os.path.join(base, "trash"); os.makedirs(bin_)
    os.environ["FIRETOAD_TEST_TRASH"] = bin_
    try:
        # 0. the linters must be clean on an UNMODIFIED copy, or every result below is noise.
        clean = os.path.join(base, "clean")
        os.makedirs(clean); stage(root, clean)
        for s, a in (("check_design.py", dash_args(clean) + ["-v"]), ("check_data.py", [".", "-v"]),
                     ("check_render.py", dash_args(clean) + ["-v"])):
            out = run(s, a, clean)
            seen |= rules_seen(out)
            # Judge by the ✗ marks the checkers actually print. This used to grep for
            # "N error", a phrasing they stopped using when the output was regrouped on
            # 2026-09-08 -- so the guard silently passed everything, including a baseline with
            # three real S4 errors in it. A dead guard on a self-test is the same disease the
            # self-test exists to catch.
            if "✗" in out:
                fails.append(f"baseline: {s} already reports errors on an untouched copy\n{out}")
        print(f"=== selftest — {len(CASES)} planted faults ===")
        # A fault that cannot be planted here is one this workspace has nothing for -- a user
        # with no fund has no fund to overclaim. It used to crash the whole run with an
        # IndexError and no verdict on anything (2026-10-28); now it is reported as
        # not exercised. In the demo, which carries one of everything, it is still a failure:
        # that is where every case has to run.
        demo = bool(json.load(open(layout.path(root, "profile.json"), encoding="utf-8")).get("demo")) \
            if os.path.exists(layout.path(root, "profile.json")) else False
        skipped = []
        def cannot(what, e):
            why = f"{type(e).__name__}: {e}" if str(e) else type(e).__name__
            if demo:
                return f"  ✗ {what} — could not be planted in the demo ({why})"
            skipped.append(what)
            return f"  · {what} — not exercised: this workspace has nothing to plant it in ({why})"

        for i, (rule, what, mut, which) in enumerate(CASES):
            d = os.path.join(base, f"c{i}")
            os.makedirs(d); stage(root, d)
            try:
                if which == "parse":
                    out = parse_fault(d, mut(d), rule)
                    if out is None:
                        print(f"  · [{rule}] {what} — no tools/fixtures.py here, not exercised")
                        continue
                elif which == "guard":
                    out = mut(d)
                else:
                    mut(d)
            except (AssertionError, IndexError, KeyError, StopIteration, TypeError, ValueError, OSError) as e:
                line = cannot(f"[{rule}] {what}", e)
                print(line)
                if line.lstrip().startswith("✗"):
                    fails.append(line.strip())
                continue
            if which not in ("parse", "guard"):
                script = {"dash": "check_design.py", "release": "check_design.py", "find": "check_data.py",
                          "render": "check_render.py"}[which]
                out = run(script, dash_args(d) + ["--release"] if which == "release"
                          else dash_args(d) if which in ("dash", "render") else ["."], d)
                # The page checker is optional. Not run is said as not run: never a pass, never a failure.
                if which == "render" and "check_render needs Playwright" in out:
                    print(f"  · [{rule}] {what} — not run: playwright is not installed")
                    continue
            ok = fired(out, rule)
            print(f"  {'✓' if ok else '✗'} [{rule}] {what}")
            if not ok:
                fails.append(f"[{rule}] {what} — planted the fault, {rule} stayed quiet")

        # the parsers, on statements: the demo user's, rendered back into PDFs (tools/fixtures.py),
        # and in a user's workspace every real statement in archive/ that names a parser.
        runs = []
        for chk in (parser_checks, update_check, update_batch_check, missing_statements_check, statement_review_check, write_check, drift_check,
                    own_name_check, loan_import_check, pay_etransfer_check, seen_account_check, yearly_check, reward_check, broker_gift_check, first_import_quiet_check, unset_check, ready_check, types_check, spending_check, confirm_check, refile_check, card_only_setup_check, chequing_setup_check, no_pay_check, named_by_contents_check, csv_download_check, csv_layouts_check, ofx_download_check, month_parts_check, starter_check,
                    demo_clear_check, two_doors_check, local_app_check, local_app_setup_check, local_app_nofiles_check, panel_stays_check, panel_words_check, page_redraw_check, balance_cards_check, file_taken_check, file_refused_check, typed_account_check, ai_sidecar_check):
            try:
                runs += chk(root, base)
            except Exception as e:                 # a check with nothing to run on, as above
                runs.append(cannot(chk.__name__.replace("_", " "), e))
        for line in runs:
            print(line)
            if line.lstrip().startswith("✗"):
                fails.append(line.strip())

        if skipped:
            print(f"\n  not exercised in this workspace ({len(skipped)}): nothing of that kind to plant a fault in")
        # the checker's own blind spots: rules that exist but nothing here exercises
        untested = sorted(seen - {c[0] for c in CASES})
        if untested:
            print("\n  untested rules (they exist, nothing here breaks them): "
                  + ", ".join(untested))

        # and the bug that started this: hook.py has to find the workspace by landmark
        sys.path.insert(0, HERE)
        import importlib.util
        sp = importlib.util.spec_from_file_location("h", os.path.join(HERE, "hook.py"))
        h = importlib.util.module_from_spec(sp); sp.loader.exec_module(h)
        ok = os.path.isdir(os.path.join(h.ROOT, "findata"))
        print(f"\n  {'✓' if ok else '✗'} hook.py resolves ROOT to a real workspace ({h.ROOT})")
        if not ok:
            fails.append("hook.py ROOT does not contain findata/ — it would lint the wrong folder")
        binned = sorted(os.listdir(bin_))
        print(f"  · {len(binned)} file(s) a check sent to the Trash went to this run's own folder instead"
              + (f": {', '.join(binned)}" if binned else ""))
    finally:
        shutil.rmtree(base, ignore_errors=True)

    print()
    if fails:
        print(f"  {len(fails)} FAILURE(S):")
        for f in fails:
            head, *rest = f.splitlines()
            print("   ✗ " + head)
            # a checker's own findings under it (a baseline's), so a run on another computer says
            # what failed, not only that something did (2026-12-16: Windows said nothing more)
            for l in [l for l in rest if "✗" in l][:8]:
                print("       " + l.strip()[:300])
        return 1
    print("  every planted fault was caught.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
