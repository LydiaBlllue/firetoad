#!/usr/bin/env python3
"""Open the dashboards in a real browser and check what only a browser can see.

check_design.py reads the file as text, so it can prove a chart has no fixed height in the
CSS. It cannot prove the chart then actually grows on a 32" screen, that every page still
draws instead of throwing, or that nothing scrolls sideways at 800px. Those four things were
checked by hand every time -- about 28 tool calls a run, and the findings were re-derived from
scratch each month because nothing wrote down how the navigation works.

Usage:  python3 check_render.py dashboards/a.html [dashboards/b.html ...] [-v]
Exit:   0 clean or notes only, 1 if any ERROR, 2 if the browser is missing

Needs Playwright + Chromium (installed 2026-09-08):
    pip3 install --user playwright && python3 -m playwright install chromium
"""
import os, sys

WIDTHS = [800, 1120, 1440, 1760]
SHORT  = [700, 800]           # R6: a 13-inch laptop's browser window is about this tall   # DESIGN.md §4: min-width 800 (collapsed below 1120), max-width 1760
TALL   = 900                  # viewport height

# The page is looked at in the app only (2026-12-18): opened from disk it is one line, to open it
# there. So every probe opens it the way the app serves it — an http address that carries
# /t/<token>/ — and the browser answers that address itself (page.route), with the page's own
# bytes and, for the app's api/, an empty answer: what is checked here is how the page draws,
# not what the app says. The live demo's address, on the web with no token, is the other way a
# page is drawn; R13 opens the file from disk as well, and expects the one line.
ORIGIN = "http://firetoad.check"
IN_APP = ORIGIN + "/t/check/"           # where the app serves the dashboard (server.py, path "/")
ON_WEB = ORIGIN + "/dashboard.html"


def open_page(pg, html, at=IN_APP, query=""):
    """Load `html` in pg at the address `at`, answered by the browser itself."""
    def answer(route):
        u = route.request.url.split("#")[0].split("?")[0]
        if u == at:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        elif u.endswith("/api/data"):
            # no new data to draw again with: the page falls back to loading itself (appRefresh)
            route.fulfill(status=503, content_type="application/json", body='{"ok": false}')
        elif "/api/" in u:
            route.fulfill(status=200, content_type="application/json", body='{"ok": true, "data": {}}')
        else:
            route.fulfill(status=404, body="")
    pg.route(ORIGIN + "/**", answer)
    pg.goto(at + query)


def page_html(path):
    return open(path, encoding="utf-8").read()


CATS = [("build",   "is the artefact current with findata/"),
        ("conform", "does it still follow DESIGN.md")]
CAT_ORDER = [c[0] for c in CATS]

# Collected inside the page. Kept here rather than rediscovered every month: the sidebar is a
# list of [data-k] elements that are CLICKED -- the location hash is a compound state string
# (#p=home&ym=...&alw=...), so assigning to it does not navigate and neither does firing
# hashchange. Some [data-k] elements are spending-category chips, not pages; a data-k with no
# matching section[data-pg] is one of those and is skipped, not reported as a broken link.
PROBE = r"""
async () => {
  const errs = [];
  window.addEventListener('error', e => errs.push(String(e.message)));
  const navs = [...document.querySelectorAll('[data-k]')]
      .filter(el => document.querySelector('section[data-pg="' + el.dataset.k + '"]'));
  const pages = [];
  for (const el of navs) {
    el.click();
    await new Promise(r => setTimeout(r, 90));
    const s = document.querySelector('section[data-pg="' + el.dataset.k + '"]');
    const r = s.getBoundingClientRect();
    pages.push({
      k: el.dataset.k,
      shown: getComputedStyle(s).display !== 'none',
      h: Math.round(r.height),
      text: s.innerText.trim().length,
      // Text that only a broken template produces. 2026-09-08 a renamed field left
      // "undefined transfer" on the Insights page and all three text checkers passed.
      // ⚠ PROBE must stay a RAW string: written as a normal one, the \b below became a Python
      // backspace (\x08) and this regex could never match anything, so R5 reported "clean" from
      // the day it was written until 2026-09-09. A check that cannot fail is not a check.
      junk: (s.innerText.match(/\b(undefined|NaN|null|\[object Object\])\b/g) || []).slice(0, 3),
      // The PAINTED width, not the element's box. With a fixed height plus
      // preserveAspectRatio the <svg> element still stretches full width while the drawing
      // inside it is scaled to the height and centred -- so a bounding rect shows no problem
      // and the chart is capped anyway. getScreenCTM().a is the viewBox-unit -> CSS-pixel
      // scale actually in force, so viewBox width x that is what the reader sees.
      // A chart the page has put away (a card hidden until its numbers exist) is not drawn:
      // getScreenCTM still answers for it, with the unscaled viewBox width (2026-10-29).
      charts: [...s.querySelectorAll('svg, canvas')].filter(c => c.getClientRects().length).map(c => {
        if (c.tagName.toLowerCase() === 'svg' && c.viewBox && c.viewBox.baseVal &&
            c.viewBox.baseVal.width && c.getScreenCTM()) {
          return Math.round(c.viewBox.baseVal.width * c.getScreenCTM().a);
        }
        return Math.round(c.getBoundingClientRect().width);
      }).filter(w => w > 200),
      // A chart drawn narrower than its own box: a height pinned below the viewBox's scales the
      // drawing down and leaves white space beside it (2026-10-30, charts drawn at their size).
      unfilled: [...s.querySelectorAll('svg')].filter(c => c.getClientRects().length && c.viewBox &&
        c.viewBox.baseVal && c.viewBox.baseVal.width && c.getScreenCTM() &&
        c.getBoundingClientRect().width > 200).filter(c =>
        c.viewBox.baseVal.width * c.getScreenCTM().a < c.getBoundingClientRect().width - 2).length,
      // The window does not scroll (2026-12-11): the content column does, so what is too wide
      // shows as the column's sideways scroll, not the document's. Both are measured.
      hscroll: Math.max(document.documentElement.scrollWidth - document.documentElement.clientWidth,
                        (m => m ? m.scrollWidth - m.clientWidth : 0)(document.querySelector('.main'))),
      // The column's scrollbar is drawn on its right edge, and a Mac's floats over what is there:
      // the header's right-aligned figures need room clear of it (2026-12-12, cut off in the app).
      gutter: (m => { const h = m && m.querySelector('.pghead');
                      return h ? Math.round(m.getBoundingClientRect().right - h.getBoundingClientRect().right) : 99; })(
              document.querySelector('.main'))
    });
  }
  const sections = [...document.querySelectorAll('section[data-pg]')].map(s => s.dataset.pg);
  return { pages, sections, errs };
}
"""


# R8: the FIRE figures are worked out twice -- at build time (fire.py, the FIRE constant) and in
# the page (fireNow(), which it needs to redraw while a number is being changed). A freshly
# loaded page has changed nothing, so the two must be the same numbers.
FIRE_PROBE = ("() => typeof fireNow === 'function' && typeof FIRE === 'object' ? {page: fireNow(), built: FIRE, "
              "drawPage: typeof drawNow === 'function' && typeof DRAWDOWN === 'object' && DRAWDOWN.at ? drawNow(DRAWDOWN.at) : null, "
              "drawBuilt: typeof DRAWDOWN === 'object' && DRAWDOWN.now ? DRAWDOWN.now : null} : null")




def fire_differs(page, built):
    """The keys on which the page's own FIRE figures are not the built ones."""
    def same(a, b):
        if isinstance(a, list) and isinstance(b, list):
            return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
        if isinstance(a, dict) and isinstance(b, dict):
            return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
            return abs(a - b) <= 1e-6 * max(1, abs(a), abs(b))
        return a == b
    return sorted(k for k in set(page) | set(built) if not same(page.get(k), built.get(k)))


def probe(path):
    """Load the page once per width and return {width: result}. Import is inside the function
    so the missing-browser message is a sentence, not a traceback from the top of the file."""
    from playwright.sync_api import sync_playwright
    out, console, html = {}, [], page_html(path)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w in WIDTHS:
            pg = b.new_page(viewport={"width": w, "height": TALL})
            pg.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: console.append(str(e)))
            open_page(pg, html)
            pg.wait_for_timeout(400)
            out[w] = pg.evaluate(PROBE)
            if w == WIDTHS[0]:
                out[w]["fire"] = pg.evaluate(FIRE_PROBE)
            pg.close()
        b.close()
    return out, console


# R6: with the page at its top in a short window, every sidebar entry can be scrolled to and is inside the
# window. The sidebar is sticky, so when it was taller than the window its foot could not be
# reached at all (2026-11-05, Statements and Glossary on a 13-inch screen). And the sidebar's foot —
# the way to the monthly import and Settings — is in the window with nothing scrolled, and the
# window itself does not scroll (2026-12-11: in a 820px window both were below its bottom edge).
REACH = r"""
() => {
  // The page stays at its top: reaching an entry by scrolling the whole page to its foot is not
  // reaching it. Only the sidebar's own scroll may move.
  const out = [];
  document.querySelectorAll('#sideNav button, #sideNav summary').forEach(b => {
    if (!b.getClientRects().length) return;
    const fold = b.closest('details');                 // inside a closed fold: not shown, not asked
    if (fold && !fold.open && b.tagName !== 'SUMMARY') return;
    b.scrollIntoView({block: 'nearest'});
    window.scrollTo(0, 0);
    const r = b.getBoundingClientRect();
    if (r.top < -1 || r.bottom > innerHeight + 1) out.push(b.innerText.split('\\n')[0].trim());
  });
  document.querySelectorAll('#toPanel, #sideSet').forEach(b => {
    if (!b.getClientRects().length) return;
    const r = b.getBoundingClientRect();
    if (r.top < -1 || r.bottom > innerHeight + 1) out.push('foot:' + b.innerText.trim());
  });
  const se = document.scrollingElement;
  if (se.scrollHeight > se.clientHeight + 1) out.push('window:' + (se.scrollHeight - se.clientHeight));
  return out;
}
"""

# R7: the page is one page for every kind of user (1.0.1): what it shows depends on two signals,
# something invested and a FIRE goal, and on whether chequing — or any statement — has arrived. A workspace shows only
# its own state, so the others are made from it by emptying what the signal reads.
STATE = r"""
async () => {
  const errs = [];
  window.addEventListener('error', e => errs.push(String(e.message)));
  const main = [...document.querySelectorAll('#sideNav > .grp button')].map(b => b.dataset.k);
  const fold = [...document.querySelectorAll('#sideNav details.wait button')].map(b => b.dataset.k);
  const bad = [], said = [];
  // What a sentence gets wrong when it was written with one user's data in mind: a count of one
  // with a plural after it, a year printed twice, an earlier year called "this year".
  const ONE = /(?:^|[^\d.,$%\u2019'-])1 ([a-z]{2,}s)\b/g, NOT_PLURAL = new Set(['was', 'has', 'its', 'yes', 'less', 'plus', 'this', 'does', 'always', 'times', 'pass', 'across', 'unless', 'perhaps']);
  // What is on the screen, and what each number says when it is opened (its data-calc note).
  const read = s => s.innerText + '\n' + [...s.querySelectorAll('[data-calc]')].map(e => {
    try { const c = JSON.parse(e.dataset.calc); return (c.n + ' | ' + c.r.map(r => r.join(' ')).join(' | ')).replace(/<[^>]+>/g, ' '); }
    catch (x) { return ''; } }).join('\n') + '\n' + [...s.querySelectorAll('[data-tip]')].map(e => e.dataset.tip).join('\n')
    + '\n' + [...s.querySelectorAll('svg text, svg title')].map(e => e.textContent).join('\n');
  const words = (where, text, earlier) => {
    const seen = new Set(said.map(x => x.split(': ')[1]));
    const add = m => { if (!seen.has(m)) { seen.add(m); said.push(where + ': ' + m); } };
    for (const m of text.matchAll(ONE)) if (!NOT_PLURAL.has(m[1])) add('"1 ' + m[1] + '"');
    for (const m of text.matchAll(/[\u2019']\d\d,? \d{4}\b/g)) add('"' + m[0] + '" (a year twice)');
    if (earlier) for (const m of text.matchAll(/[^.\n]{0,40}\bthis year\b[^.\n]{0,20}/gi)) add('"' + m[0].trim() + '" (an earlier year)');
  };
  // every entry in the sidebar, the ones outside a group (Statements) too
  const every = [...new Set(main.concat(fold, [...document.querySelectorAll('#sideNav button[data-k]')].map(b => b.dataset.k)))];
  for (const k of every) {
    setPage(k);
    await new Promise(r => setTimeout(r, 40));
    const s = document.querySelector('section[data-pg="' + k + '"]');
    const junk = (s.innerText.match(/\b(undefined|NaN|\[object Object\])\b/g) || []);
    if (junk.length) bad.push(k + ' shows "' + junk[0] + '"');
    words(k, read(s), false);
  }
  // An earlier year: every page again, and nothing may still call it "this year".
  const now = TODAY.slice(0, 4), was = viewYear;
  for (const y of YEARS.filter(y => y < now).slice(-1)) {
    setYear(y);
    for (const k of every) {
      setPage(k);
      await new Promise(r => setTimeout(r, 40));
      words(k + ' in ' + y, read(document.querySelector('section[data-pg="' + k + '"]')), true);
    }
    setYear(was);
  }
  setPage('home');
  const cards = [...document.querySelectorAll('#homeStats .card')].map(c => (c.querySelector('.big') || {}).innerText || '');
  return {main, fold, cards, bad, said, errs};
}
"""


# R10: the page in every language but English (2026-11-25; French since 2026-12-06). Every page is drawn with
# ?lang=<each language> at the narrowest and widest widths: nothing the English page would not show
# (undefined, NaN), no key name on screen (a sentence the table lacks), and no sideways scroll,
# since Chinese is wider per character, French longer, and a long label can push a card out.
LANG_PROBE = r"""
async () => {
  const keys = new Set(Object.keys(STR));
  const rawOf = t => [...new Set((t.match(/\b[a-z]+(?:\.[a-z0-9_]+)+\b/g) || []).filter(x => keys.has(x)))];
  const ks = [...new Set([...document.querySelectorAll('#sideNav button[data-k], #sideSet')].map(b => b.dataset.k))];
  const pages = [];
  for (const k of ks) {
    setPage(k);
    await new Promise(r => setTimeout(r, 40));
    const s = document.querySelector('section[data-pg="' + k + '"]');
    if (!s) continue;
    const t = s.innerText;
    pages.push({k, junk: [...new Set(t.match(/\b(undefined|NaN|\[object Object\])\b/g) || [])],
                raw: rawOf(t), side: Math.max(document.documentElement.scrollWidth - innerWidth,
                    (m => m ? m.scrollWidth - m.clientWidth : 0)(document.querySelector('.main')))});
  }
  setPage('home');
  const chrome = (document.querySelector('.side') || {}).innerText + ' ' + (document.querySelector('.pghead') || {}).innerText;
  return {lang: document.documentElement.lang, pages, chromeRaw: rawOf(chrome)};
}
"""


# R11: an account is called one thing on every screen -- the user's name for it and the last four
# digits of its number, "Primary Chequing ·4471" (names.py, built in as ACCT.accounts[].shown).
# Until 2026-12-11 one chequing account was "Primary Chequing", "BMO 4471", "BMO chq" and
# "Chequing 4471" on four pages, each built in a different place. Every page is read, in English
# and Chinese, for the other forms: the account's key, "<bank> <digits>", "<name> <digits>", and
# the key of a one-account document in any language.
NAME_PROBE = r"""
async () => {
  const four = id => { const s = String(id || '').replace(/[\s.\u2026*xX#-]/g, ''); return /^\d+$/.test(s) ? s.slice(-4) : ''; };
  const forms = [];
  for (const a of (ACCT.accounts || [])) {
    const d = four(a.id), shown = a.shown || a.name;
    if (a.key && a.key.includes('-')) forms.push([a.key, shown]);
    if (d && a.inst) forms.push([a.inst + ' ' + d, shown]);
    if (d && a.name) forms.push([a.name + ' ' + d, shown]);
  }
  for (const doc of (ACCT.documents || [])) {
    if ((doc.covers || []).length !== 1 || !doc.shown) continue;
    const keys = [doc.key].concat(Object.values(doc.translations || {}).map(t => t && t.key));
    for (const k of keys) if (k && /\d/.test(k) && k !== doc.shown) forms.push([k, doc.shown]);
  }
  const ks = [...new Set([...document.querySelectorAll('#sideNav button[data-k], #sideSet')].map(b => b.dataset.k))];
  const found = [];
  for (const k of ks) {
    setPage(k);
    await new Promise(r => setTimeout(r, 40));
    const s = document.querySelector('section[data-pg="' + k + '"]');
    if (!s) continue;
    const t = s.innerText;
    for (const [f, shown] of forms) if (t.includes(f)) found.push({k, form: f, shown});
  }
  setPage('home');
  return {forms: forms.length, found};
}
"""


def probe_names(path):
    from playwright.sync_api import sync_playwright
    out, html = {}, page_html(path)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for lang in ("en", "zh"):
            pg = b.new_page(viewport={"width": WIDTHS[1], "height": TALL})
            open_page(pg, html, query="?lang=" + lang)
            pg.wait_for_timeout(400)
            out[lang] = pg.evaluate(NAME_PROBE)
            pg.close()
        b.close()
    return out


def probe_lang(path, lang):
    from playwright.sync_api import sync_playwright
    out, console, html = {}, [], page_html(path)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w in (WIDTHS[0], WIDTHS[-1]):
            pg = b.new_page(viewport={"width": w, "height": TALL})
            pg.on("console", lambda m: console.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: console.append(str(e)))
            open_page(pg, html, query="?lang=" + lang)
            pg.wait_for_timeout(400)
            out[w] = pg.evaluate(LANG_PROBE)
            pg.close()
        b.close()
    return out, console


def states(src):
    """Each kind of user this page can be made to show, as (name, html, what must wait)."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                    "update-dashboard", "scripts"))
    import json as _j
    from rebuild import span

    def get(s, name):
        a, b = span(s, name)
        return _j.loads(s[a:b])

    def put(s, name, val):
        a, b = span(s, name)
        return s[:a] + _j.dumps(val) + s[b:]

    inv = get(src, "INVEST")
    invested = bool(inv.get("portfolio") or inv.get("investable"))
    def without_investing(s):
        i = dict(get(s, "INVEST"), portfolio=0, investable=0)
        return put(s, "INVEST", i)
    def card_only(s):
        s = without_investing(s)
        s = put(s, "INVEST", dict(get(s, "INVEST"), cashflow=[]))
        return put(put(s, "ACCT_ROWS", []), "WSINC", [])
    # The FIRE page also opens without a goal when there is a number for it (1.0.5): years to
    # financial independence, which needs a target and something reaching the broker.
    sav = get(src, "SAVINGS")
    years = bool(sav.get("years") and sav["years"][1] is not None)
    fire_waits = set() if years else {"fire"}
    out = []
    if invested:
        out.append(("invested, a goal", put(src, "FIRE_GOAL", True), set()))
        out.append(("invested, no goal", put(src, "FIRE_GOAL", False), {"coast"} | fire_waits))
    base = without_investing(src)
    out.append(("a goal, nothing invested", put(base, "FIRE_GOAL", True), {"port", "perf", "coast"}))
    out.append(("no goal, nothing invested", put(base, "FIRE_GOAL", False), {"port", "perf", "coast"} | fire_waits))
    # cards only: no income, nothing reaching a broker — no years, so no FIRE page without a goal
    # Users a sentence forgets (1.1.0): one of a thing, and an update made yesterday. The page was
    # written looking at one user's data, where every count was more than one.
    acct = get(src, "ACCT")
    if len(acct.get("accounts") or []) > 1:
        out.append(("one account", put(src, "ACCT", dict(acct, accounts=acct["accounts"][:1])), None))
    # An earlier year with one month in it: the page read as that year must call it neither "this
    # year" nor "1 months". The demo's data begins on 2026-01-01 (2026-12-16), so there is no
    # earlier year in it to read: the first month's spending, chequing rows and cash flow are
    # copied into the December before (Income counts that year's months from the last two).
    spend = get(src, "SPENDING")
    if spend:
        m0 = min(e["date"][:7] for e in spend)
        dec = f"{int(m0[:4]) - 1}-12"
        before = lambda rows, k: [dict(e, **{k: dec + e[k][7:]}) for e in rows if e[k].startswith(m0)] + rows
        s = put(src, "SPENDING", before(spend, "date"))
        s = put(s, "ACCT_ROWS", before(get(s, "ACCT_ROWS") or [], "date"))
        inv_ = get(s, "INVEST")
        s = put(s, "INVEST", dict(inv_, cashflow=before(inv_.get("cashflow") or [], "ym")))
        out.append(("a month in the year before", s, None))
    imp = get(src, "IMPORTS")
    if imp:
        import datetime as _d
        nxt = (_d.date.fromisoformat(max(r["date"] for r in imp)) + _d.timedelta(days=1)).isoformat()
        out.append(("updated yesterday", put(src, "TODAY", nxt), None))
    out.append(("cards only", put(put(card_only(src), "SAVINGS", {}), "FIRE_GOAL", None), {"port", "perf", "fire", "coast", "income", "safe"}))
    # balances only (2026-11-29): set up from typed balances with no statement — no spending, no
    # ledgers, no positions. Accounts and Home's net worth are all there is; every other page waits.
    def balances_only(s):
        s = card_only(s)
        s = put(s, "INVEST", dict(get(s, "INVEST"), holdings=0))
        # no document owed and none filed: the Statements page and the header have nothing to count
        s = put(put(s, "ACCT", dict(get(s, "ACCT"), documents=[])), "SUBMITTED", {})
        s = put(put(s, "DOC_LATEST", {}), "STMT_OWED", {})
        return put(put(put(s, "SPENDING", []), "SAVINGS", {}), "FIRE_GOAL", None)
    out.append(("balances only", balances_only(src), {"port", "perf", "fire", "coast", "income", "safe",
                                                      "cat", "trends", "subs", "base", "budget"}))
    return out


# R12: the sidebar folds to a strip and opens again (2026-12-11, DESIGN.md §5a). Folded, it is
# a strip no wider than 72px whose buttons — open it, the monthly import, Settings — are inside
# the window and are what a click there lands on, and each of its buttons with no words showing
# has a name (a tooltip and what a screen reader says); the content column is wider, its charts are
# drawn again for that width, and nothing scrolls sideways. The page loaded again is still
# folded, and opened again the pages are back.
FOLD = r"""
async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms));
  const main = document.querySelector('.main'), side = document.querySelector('.side');
  const chart = () => Math.max(0, ...[...main.querySelectorAll('svg[viewBox]')]
    .filter(s => s.getClientRects().length).map(s => +s.getAttribute('viewBox').split(' ')[2] || 0));
  const w0 = main.clientWidth, c0 = chart();
  document.getElementById('sideTog').click(); await wait(450);
  const out = {side: side.getBoundingClientRect().width, grew: main.clientWidth - w0, chart0: c0, chart1: chart(),
               sideways: main.scrollWidth - main.clientWidth, missed: [], unnamed: []};
  ['sideTog', 'toPanel', 'sideSet'].forEach(id => {
    const b = document.getElementById(id);
    if (!b || b.hidden) return;
    const r = b.getBoundingClientRect(), hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    if (!r.width || r.top < 0 || r.bottom > innerHeight || r.right > innerWidth || !hit || !b.contains(hit)) out.missed.push(id);
  });
  side.querySelectorAll('button, a').forEach(b => {
    if (!b.getClientRects().length || (b.innerText || '').trim()) return;
    if (!(b.getAttribute('aria-label') || '').trim() || !(b.title || '').trim()) out.unnamed.push(b.id || b.className);
  });
  return out;
}
"""
# R2 in a full-screen window wider than any in WIDTHS: the sidebar starts at the window's left edge
# and the content column's scrollbar at its right one (2026-12-12: a body capped at 1760px was
# centred, and the sidebar floated with blank page to its left).
EDGES = r"""
() => ({side: Math.round(document.querySelector('.side').getBoundingClientRect().left),
        main: Math.round(innerWidth - document.querySelector('.main').getBoundingClientRect().right)})
"""
WIDE = 2400
UNFOLD = r"""
async () => {
  const folded = document.querySelector('.side').getBoundingClientRect().width;
  document.getElementById('sideTog').click(); await new Promise(r => setTimeout(r, 450));
  return {folded, open: document.querySelector('.side').getBoundingClientRect().width,
          pages: document.querySelectorAll('#sideNav button').length && document.getElementById('sideNav').offsetHeight > 0};
}
"""


def probe_fold(path):
    """R12 in its own browser: fold the sidebar in the narrowest and a wide window, short."""
    from playwright.sync_api import sync_playwright
    out, html = {}, page_html(path)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": WIDE, "height": 900})
        open_page(pg, html); pg.wait_for_timeout(300)
        edges = pg.evaluate(EDGES)
        pg.close()
        for w in (WIDTHS[0], WIDTHS[-2]):
            pg = b.new_page(viewport={"width": w, "height": SHORT[0]})
            open_page(pg, html); pg.wait_for_timeout(300)
            r = pg.evaluate(FOLD)
            pg.reload(); pg.wait_for_timeout(300)                 # the state is in the address too
            r.update(pg.evaluate(UNFOLD))
            out[w] = r
            pg.close()
        b.close()
    return out, edges


# R13 (2026-12-18, the maintainer: the app is the one way to look at the page). Opened from disk,
# the page is the line to open it in the app and nothing else: no sidebar, no number. On the web
# with no token it is the live demo when it carries the demo's data, and the line otherwise.
GATE_PROBE = r"""
() => {
  const g = document.getElementById('gate'), sh = document.querySelector('.shell');
  const t = (document.body.innerText || '').trim();
  // what takes room on the screen, not the hidden attribute: a display rule outranks it
  return {gate: !!g && g.getClientRects().length > 0,
          shell: !!sh && getComputedStyle(sh).display !== 'none',
          text: t, digits: (t.match(/\d/g) || []).length,
          demo: typeof PROFILE === 'object' && !!PROFILE.demo};
}
"""


def probe_gate(path):
    """R13: the same page in the app, on the web with no token, and opened from disk."""
    from playwright.sync_api import sync_playwright
    out, html = {}, page_html(path)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for at in ("in the app", "on the web", "from disk"):
            pg = b.new_page(viewport={"width": WIDTHS[1], "height": TALL})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            if at == "from disk":
                pg.goto("file://" + os.path.abspath(path))
            else:
                open_page(pg, html, IN_APP if at == "in the app" else ON_WEB)
            pg.wait_for_timeout(300)
            out[at] = dict(pg.evaluate(GATE_PROBE), errs=errs)
            pg.close()
        b.close()
    return out


def probe_more(path):
    """R6 and R7, in their own browser: the sidebar in short windows, then each kind of user."""
    from playwright.sync_api import sync_playwright
    src = page_html(path)
    reach, made = {}, []
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for h in SHORT:
            pg = b.new_page(viewport={"width": 1120, "height": h})
            open_page(pg, src); pg.wait_for_timeout(300)
            reach[h] = pg.evaluate(REACH)
            pg.close()
        for name, html, waits in states(src):
            pg = b.new_page(viewport={"width": 1440, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            open_page(pg, html); pg.wait_for_timeout(300)
            r = pg.evaluate(STATE)
            r["errs"] += errs
            made.append((name, waits, r))
            pg.close()
        b.close()
    return reach, made


def check(path):
    F = []
    def err(r, m, c="build"):  F.append(("ERROR", r, m, c))
    def warn(r, m, c="conform"): F.append(("WARN", r, m, c))
    def note(r, m, c="conform"): F.append(("NOTE", r, m, c))

    res, console = probe(path)

    # -- R1 every nav entry draws its section, and nothing throws on the way ----
    for w, r in res.items():
        for p in r["pages"]:
            if not p["shown"]:
                err("R1", f"{w}px: clicking '{p['k']}' leaves its section hidden")
            elif p["h"] < 40:
                err("R1", f"{w}px: page '{p['k']}' renders {p['h']}px tall — it is throwing "
                          f"or its data is empty")
        for e in r["errs"]:
            err("R1", f"{w}px: uncaught error — {e[:120]}")
    # -- R5 a page must never show the words a broken template leaves behind ---
    seen = set()
    for r in res.values():
        for p in r["pages"]:
            for j in p["junk"]:
                if (p["k"], j) not in seen:
                    seen.add((p["k"], j))
                    err("R5", f"page '{p['k']}' shows the word \"{j}\" — a field or variable is missing")
    if not seen:
        note("R5", "no undefined / NaN / null in any rendered page", "build")
    for c in console:
        err("R1", f"console error — {c[:120]}")

    # -- R8 the page's own FIRE sums are the ones the build computed ------------
    fp = res[WIDTHS[0]].get("fire")
    if fp and fp.get("built"):
        off = fire_differs(fp["page"], fp["built"])
        if off:
            err("R8", "the page works out " + ", ".join(f"{k} = {fp['page'].get(k)}" for k in off[:3])
                + "; the build says " + ", ".join(f"{fp['built'].get(k)}" for k in off[:3])
                + " — fire.py and the page's fireNow() no longer agree", "build")
        else:
            note("R8", "the page's own FIRE figures are the ones the build computed", "build")
    if fp and fp.get("drawBuilt"):
        off = fire_differs(fp.get("drawPage") or {}, fp["drawBuilt"])
        if off:
            err("R8", "the page's drawdown gives " + ", ".join(f"{k} = {(fp.get('drawPage') or {}).get(k)}" for k in off[:3])
                + "; the build says " + ", ".join(f"{fp['drawBuilt'].get(k)}" for k in off[:3])
                + " — drawdown.py and the page's drawNow() no longer agree", "build")
        else:
            note("R8", "the page's own drawdown at the starting ages is the one the build computed", "build")

    # -- R11 an account is called one thing on every screen (names.py) ---------
    try:
        named = probe_names(path)
    except Exception as ex:                     # the probe itself failing is a finding, not a pass
        err("R11", f"could not read the pages for account names — {str(ex)[:120]}")
        named = {}
    bad = [(lang, f) for lang, r in named.items() for f in (r or {}).get("found") or []]
    for lang, f in bad[:8]:
        err("R11", f"page '{f['k']}' ({lang}) calls an account \"{f['form']}\"; every screen says "
                   f"\"{f['shown']}\" (names.py, ACCT.accounts[].shown)", "conform")
    if named and not bad:
        note("R11", f"every account is called by its one name on every page, in English and Chinese "
                    f"({max((r or {}).get('forms', 0) for r in named.values())} other forms looked for)")

    base = res[WIDTHS[0]]
    reached = {p["k"] for p in base["pages"]}
    for pg in base["sections"]:
        if pg not in reached:
            err("R1", f"section '{pg}' exists but no sidebar entry reaches it")
    note("R1", f"{len(reached)} pages reached and drawn, no uncaught errors")

    # -- R2 desktop-only means no sideways scrolling anywhere in the range ------
    for w, r in res.items():
        over = {p["k"]: p["hscroll"] for p in r["pages"] if p["hscroll"] > 0}
        for k, px in over.items():
            err("R2", f"{w}px: page '{k}' scrolls {px}px sideways", "conform")
    if not any(p["hscroll"] > 0 for r in res.values() for p in r["pages"]):
        note("R2", f"no horizontal scroll at {' / '.join(map(str, WIDTHS))}px")
    tight = sorted({(w, p["gutter"]) for w, r in res.items() for p in r["pages"] if p["gutter"] < 12})
    for w, g in tight[:4]:
        err("R2", f"{w}px: the header's right edge is {g}px from the content column's scrollbar, "
                  "which a Mac draws over it", "conform")

    # -- R3 charts must actually get bigger on a bigger screen -----------------
    # DESIGN.md §4: a fixed pixel height plus preserveAspectRatio means the chart is scaled to
    # its height and centred, so a wider window only adds white space. Found on the maintainer's 32"
    # screen 2026-09-06; the CSS check alone cannot see it because the cap can come from an
    # inline style, a parent, or the viewBox.
    narrow = {p["k"]: p["charts"] for p in res[WIDTHS[0]]["pages"]}
    wide   = {p["k"]: p["charts"] for p in res[WIDTHS[-1]]["pages"]}
    grew = capped = 0
    for k, ws in wide.items():
        ns = narrow.get(k, [])
        for i, w_px in enumerate(ws):
            if i >= len(ns):
                continue
            if w_px <= ns[i] + 2:
                capped += 1
                err("R3", f"page '{k}': a chart draws {ns[i]}px at {WIDTHS[0]} and {w_px}px at "
                          f"{WIDTHS[-1]} — it is height-capped, so the extra width is white space",
                    "conform")
            else:
                grew += 1
    for w, r in res.items():
        for p in r["pages"]:
            if p.get("unfilled"):
                capped += 1
                err("R3", f"{w}px: page '{p['k']}' draws {p['unfilled']} chart(s) narrower than "
                          f"their box — a pinned height shrinks the drawing", "conform")
    if grew and not capped:
        note("R3", f"{grew} charts grow with the window "
                   f"({WIDTHS[0]} → {WIDTHS[-1]}px)")

    reach, made = probe_more(path)
    # -- R6 every sidebar entry can be reached in a short window -----------------
    for h, missed in reach.items():
        for k in missed:
            if k.startswith("foot:"):
                err("R6", f"1120×{h}: '{k[5:]}' at the foot of the sidebar is outside the window "
                          f"with nothing scrolled", "conform")
            elif k.startswith("window:"):
                err("R6", f"1120×{h}: the window itself scrolls {k[7:]}px; only the sidebar and the "
                          f"content may", "conform")
            else:
                err("R6", f"1120×{h}: the sidebar entry '{k}' cannot be scrolled into the window", "conform")
    if not any(reach.values()):
        note("R6", f"every sidebar entry reachable at {' and '.join(map(str, SHORT))}px tall")
    # -- R12 the sidebar folds to a strip and opens again ------------------------------------
    (fold, edges), bad12 = probe_fold(path), 0
    if edges["side"] > 1:
        err("R2", f"{WIDE}px: the sidebar starts {edges['side']}px from the window's left edge", "conform")
    if edges["main"] > 1:
        err("R2", f"{WIDE}px: the content column ends {edges['main']}px before the window's right edge, "
                  "so its scrollbar is not at the edge", "conform")
    if edges["side"] <= 1 and edges["main"] <= 1 and not tight:
        note("R2", f"the sidebar and the scrollbar at the window's edges at {WIDE}px; the header clear of the scrollbar")
    for w, r in fold.items():
        at = f"{w}×{SHORT[0]}"
        if r["side"] > 72:
            err("R12", f"{at}: the sidebar folded is {r['side']:.0f}px wide, not a strip", "conform"); bad12 += 1
        if r["grew"] < 120:
            err("R12", f"{at}: folding the sidebar widened the content by {r['grew']}px", "conform"); bad12 += 1
        if r["chart0"] and r["chart1"] <= r["chart0"]:
            err("R12", f"{at}: the charts were not drawn again for the wider column ({r['chart0']} → {r['chart1']}px)", "conform"); bad12 += 1
        if r["sideways"] > 1:
            err("R12", f"{at}: folded, the content scrolls sideways by {r['sideways']}px", "conform"); bad12 += 1
        for m in r["missed"]:
            err("R12", f"{at}: the strip's button #{m} is outside the window or under something else", "conform"); bad12 += 1
        for m in r["unnamed"]:
            err("R12", f"{at}: the strip's button {m} shows no words and has no name (tooltip, screen reader)", "conform"); bad12 += 1
        if r["folded"] > 72:
            err("R12", f"{at}: the page loaded again opened the sidebar it had folded", "conform"); bad12 += 1
        if r["open"] < 150 or not r["pages"]:
            err("R12", f"{at}: opened again, the sidebar is {r['open']:.0f}px wide and its pages are not back", "conform"); bad12 += 1
    if not bad12:
        note("R12", f"the sidebar folds to a strip and opens again at {' and '.join(map(str, fold))}px wide")
    # -- R13 the page is drawn in the app and in the live demo, and nowhere else --------------
    gate, bad13 = probe_gate(path), 0
    for at, r in gate.items():
        want = "drawn" if at == "in the app" or (at == "on the web" and r["demo"]) else "the line"
        for e in r["errs"]:
            err("R13", f"{at}: uncaught error — {e[:110]}"); bad13 += 1
        if want == "drawn" and (r["gate"] or not r["shell"]):
            err("R13", f"{at}: the page shows the line to open it in the app instead of drawing", "conform"); bad13 += 1
        if want == "the line":
            if not r["gate"] or r["shell"] or not r["text"]:
                err("R13", f"{at}: the page is drawn — opened there it must show only the line to open it in the app",
                    "conform"); bad13 += 1
            elif r["digits"]:
                err("R13", f"{at}: the line to open it in the app shows {r['digits']} digit(s) — a number got through",
                    "conform"); bad13 += 1
    if not bad13:
        note("R13", "drawn in the app" + (" and as the live demo" if gate["on the web"]["demo"] else "")
             + "; opened from disk" + ("" if gate["on the web"]["demo"] else " or on the web")
             + ", one line and no number")
    # -- R7 every kind of user gets a page that draws, cards with numbers, and the right pages ---
    told = set()
    for name, waits, r in made:
        for e in r["errs"]:
            err("R7", f"{name}: uncaught error — {e[:110]}")
        for b_ in r["bad"]:
            err("R7", f"{name}: {b_}")
        for w_ in r.get("said", []):
            if w_ not in told:          # the same sentence is wrong for every user: say it once
                told.add(w_)
                err("R7", f"{name}: {w_}", "conform")
        if waits is None:       # made to test the words only: its pages and cards are not this user's
            continue
        shown = [k for k in r["main"] if k in waits]
        if shown:
            err("R7", f"{name}: {', '.join(shown)} shown in the sidebar, but this user has nothing for them yet", "conform")
        if not 1 <= len(r["cards"]) <= 4:
            err("R7", f"{name}: Home shows {len(r['cards'])} cards, not one to four", "conform")
        empty = [c for c in r["cards"] if c.strip() in ("", "\u2014", "—")]
        if empty:
            err("R7", f"{name}: Home shows {len(empty)} card(s) with no number", "conform")
    if made:
        note("R7", f"drawn for {len(made)} kinds of user: " + "; ".join(n for n, _, _ in made))

    # -- R10 the page in every other language draws as fully as the English one ---------------
    # Every language in languages.py, a draft too: a draft may show English where a row is not
    # translated yet, never a key name, an undefined or a page that scrolls sideways (French runs
    # longer than English).
    if "const STR = " in open(path, encoding="utf-8").read():
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                        "update-dashboard", "scripts"))
        import languages
        for lang in languages.CODES:
            if lang == languages.BASE:
                continue
            name, tag = languages.LANGS[lang]["name"], languages.LANGS[lang]["tag"]
            zres, zcons = probe_lang(path, lang)
            bad = 0
            for w, r in zres.items():
                if r["lang"] != tag:
                    err("R10", f"{w}px: ?lang={lang} did not switch the page to {name} (html lang={r['lang']})"); bad += 1
                for p in r["pages"]:
                    for j in p["junk"]:
                        err("R10", f"{w}px, {name}: page '{p['k']}' shows \"{j}\""); bad += 1
                    if p["raw"]:
                        err("R10", f"{w}px, {name}: page '{p['k']}' shows key names instead of sentences: {', '.join(p['raw'][:4])}"); bad += 1
                    if p["side"] > 1:
                        err("R10", f"{w}px, {name}: page '{p['k']}' scrolls {p['side']}px sideways", "conform"); bad += 1
                if r["chromeRaw"]:
                    err("R10", f"{w}px, {name}: the sidebar or header shows key names: {', '.join(r['chromeRaw'][:4])}"); bad += 1
            for c in zcons:
                err("R10", f"{name}: console error — {c[:120]}"); bad += 1
            if not bad:
                note("R10", f"every page drawn in {name} ({languages.LANGS[lang]['status']}) at {WIDTHS[0]} and "
                            f"{WIDTHS[-1]}px: no key names, no undefined, no sideways scroll")

    # R4 (a page should fill a screen) was retired 2026-10-29: Home is short on purpose, so the
    # rule warned on every run, and a warning nobody acts on teaches everyone to skip the output.
    return F


def render(title, F, verbose=False):
    print(f"\n=== {title} ===")
    bad = 0
    if not F:
        print("  ✓ nothing to check here")
        return 0
    for cat in CAT_ORDER:
        rows = [f for f in F if f[3] == cat]
        if not rows:
            continue
        errs  = [r for r in rows if r[0] == "ERROR"]
        warns = [r for r in rows if r[0] == "WARN"]
        bad += len(errs)
        mark = "✗" if errs else ("⚠" if warns else "✓")
        tally = (f"{len(errs)} problem" + ("s" if len(errs) != 1 else "")) if errs \
                else (f"{len(warns)} to look at" if warns else f"{len(rows)} checks")
        print(f"  {cat:<10} {mark} {tally}")
        for sev, rule, msg, _ in errs + warns:
            print(f"     {'✗' if sev == 'ERROR' else '⚠'} [{rule}] {msg}")
        if verbose:
            for _, rule, msg, _c in [r for r in rows if r[0] == "NOTE"]:
                print(f"     · [{rule}] {msg}")
    return bad


def main(argv):
    v = "-v" in argv or "--verbose" in argv
    argv = [a for a in argv if not a.startswith("-")]
    if not argv:
        print(__doc__); return 2
    try:
        import playwright  # noqa: F401
    except ImportError:
        print("check_render needs Playwright, which is not installed:\n"
              "  pip3 install --user playwright && python3 -m playwright install chromium")
        return 2
    worst = 0
    for path in argv:
        if not os.path.exists(path):
            print(f"missing: {path}"); worst = 2; continue
        if render(f"render — {os.path.basename(path)}", check(path), v):
            worst = max(worst, 1)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
