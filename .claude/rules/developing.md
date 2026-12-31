---
paths:
  - "**/*.py"
  - "app.py"
  - "templates/**"
  - "tests/**"
  - "tools/**"
  - "build/**"
  - "docs/**"
  - ".github/**"
  - "DESIGN.md"
  - "README.md"
  - "README.zh.md"
  - "CHANGELOG.md"
  - "RELEASE-ROADMAP.md"
  - "CONTRIBUTING.md"
---

# Developing FIRE Toad — for changing the tool itself

`CLAUDE.md` is what every session in a folder loads: what someone looking after one person's money
needs. This file is the rest — how the tool is built, released and checked — and Claude Code loads
it only when a session reads or edits one of the paths above (2026-12-14: a
user's Claude carries only what looking after the money needs). It is not synced into a user's workspace
(`tools/sync.py` copies `.claude/skills`, not `.claude/rules`); in a clone it comes with the
repository and still loads only when the code is touched.

Read `CLAUDE.md` first: the data, the layers, the import and the chat's scripts are there, and are
not repeated here.

## The import, as tested

- `update.py . --write` is one local run. The selftest strips the newest statement of every
  document out of a copy of the demo, runs the script on the synthetic statement, and expects the
  demo's own rows back.
- Parsers read the statements. The proof: `tools/fixtures.py` renders the demo user's ledgers back
  into statements in the exact text shape the real ones have, and the selftest holds every parser
  to them (plus one tampered total that has to be refused); in a user's workspace the selftest
  also runs the parsers over every real statement in `archive/`.

## The register's axes

When something new has to be stored, ask first which layer it belongs to (`CLAUDE.md`). Something
that fits no single layer is usually two things stuck together — `feeds` was: a net-worth part, a
location, a strategy word and a label in one tag.

**Both halves are live: balance items since findata schema 4, flows since schema 5 (both
2026-09-10; `tools/migrate_3to4.py` and `tools/migrate_4to5.py` move a workspace).**

Net worth used to be five words in `feeds` added up in `rebuild.py`, so every new kind of thing
— a home, a mortgage, a pension — needed a new word and a new line of code, and a user with a
mortgage got a net worth with the loan in it and the house nowhere. Each account row is now a
**balance item with five orthogonal axes**, and each derived total reads exactly one of them:

- `side` — asset / liability → net worth = Σ assets − Σ liabilities; a liability may also say `due` (now / later, from its kind: a card is now), kept for when debts are modelled
- `role` — grow / set-aside / buffer / owed / none → Portfolio is `grow`; net worth by purpose is one
  slice per role; `owed` is money lent (FINANCE.md §8a)
- `reach` — today / costs / spoken / lent / locked / abroad → the reach table
- `value` — export / statement / stated (with `asof`) → what D14 can re-derive, and what it can
  only date
- `against` — a liability names the asset it sits on → the reach table shows equity, not gross

The defaults come from the kind (`scaffold.py` `default_axes`, which the migration and the demo
share), so a fresh row and a migrated one agree; the user overrides any axis in the register.
D19 rejects an illegal pair (a liability with a role, an asset with an `against`, a `value` that
contradicts the source file) and fails a `rules.json` that still carries the old `exclude`
list — the Investing pages read the set-aside role from the register (schema 7). D20
insists a `stated` balance carries an `asof` and warns past a year. Money lent is a row with
`role: owed`, `reach: lent` and an `agreed` amount and date; `loans.py` in the update-dashboard
scripts derives what is still owed from it and the ledgers, and D23 holds the row's `balance` to
that and fails a borrower who has paid back more than was owed. Selftest plants all three.

Each line of the monthly plan is a **flow** with `kind` (income / committed / saving /
everyday), `amount` and, where it applies, `until`, `afterFire` (keep / drop), `pays` (the
liability it repays) and `starts: "fire"` (rent a user will pay but does not yet) — FINANCE.md
§8b. The sums every consumer reads come from one module, `flows.py` in the update-dashboard
scripts: the page derives take-home, invest and the everyday amount from `FUNDS.plan.flows` at load,
`rebuild.py` reads the pay-yourself-first amount and `COMMITTED_KEEP` (the fixed part of the
planning figure) from it, and D13 and `dashboards/figures.md` read the same sums. D21 matches every committed flow
paid today against the ledgers, the way `WSDEP` matches the investing transfers, and warns when
no payment of that size moved in the two whole months before the newest ledger date. Selftest
plants a committed flow the ledger never shows.

## The second door: the local app

**`python3 app.py` is FIRE Toad without Claude** (2026-11-06). It
starts a standard-library HTTP server on `127.0.0.1` with a per-launch token in the path, opens
the system browser (the packaged Mac app, its own window instead — below), and serves two things: the built dashboard, as the static file it is, and
the **panel** (`templates/panel/panel.html`, filled by `local-app/scripts/panel.py`) — one
step at a time under a three-part bar, *get the files, check, done* — the questions an
import raises are answered on the second, before it writes (2026-12-10) — each a heading
that says the one thing to do and its content as a table (DESIGN.md 6a); every sentence from `local-app/scripts/strings.py` in
every language in `update-dashboard/scripts/languages.py` (`?lang=`, remembered in `.firetoad/settings.json`, else the system's; DESIGN.md §5b″),
and each missing file's *how do I get it* read from `parsers/support.py` (2026-11-07, after the
first version's four internal names left the user not knowing what to do). Every question the
import raises carries `facts` (kind, amount, date, sender, merchant) beside its English `what`:
the panel says the question in the user's language from the facts (`panel.say`), the chat
reads `what`; the categories keep English keys and get a screen name per language
(`categories.label`); step 2 draws the look's returned summary as a card, the lines folded. The server
(`local-app/scripts/server.py`) holds **no financial logic**: each route is one call into a
script's `run()` — `status`, `update`, `confirm` — and the import still rebuilds
through `rebuild.py`; the browser reloads the file. Every verb that writes ends the same way,
**`afterwrite.py`** in the update-dashboard scripts (2026-12-12): rebuild, re-point preflight's
fingerprint, check the money — called in this process, never as a second Python (iOS has none to
start), each step asked whether it finished, and a rebuild that did not is said, never "rebuilt".
What the core needs from the system — the Trash, the Keychain, the preferred languages — it asks
**`host.py`** (2026-12-12), never the system: the defaults are this
Python's (PyObjC, `security`, `defaults`), and a host app — the native one, where a
sandbox and iOS refuse those — hands in its own with `host.provide` before the first call. One lock file (`.firetoad.lock`, `jlock.py` in the
update-dashboard scripts) makes it one writer at a time **through either door** — the app takes
it around every verb, and `update`, `confirm` and `balance` refuse to write while another live
process holds it — and its log is `.firetoad/log/` (both ignored by git). The dashboard's header
counts the answers waiting and links to `/panel` when the app serves the page. **The dashboard is
the app's screen too** (2026-12-16, the maintainer: FIRE Toad is no longer only a dashboard): any
page may carry a control that changes data, and every one goes through the same door — `appPost`
sends one request to a route here, which calls the script, and `appRefresh` then shows what the
files say: it takes `GET /api/data` — `rebuild.derive`, what the file was written from, but the
words — and the page draws itself again where it is (`refreshData`, `redrawAll`), loaded again
only when the app cannot answer. Every constant is declared `let` (`rebuild.DECL`; every reader of
a built page goes through `rebuild.span` or `rebuild.baked`), and every value the page works out
from them is written once inside `fromData`, which works it out again with new data — a function
run at once, `(() => {…})()`, is a value too (1.11.3 left `covEnd` out; `tests/test_page_data.py`
now fails such a value); the
selftest's *page drawn again* check holds every page drawn again to the page loaded again. The page asks `servedByApp` once whether the app serves it; check_design S15 fails a
second request, reload or test written beside them. The selftest's *local app*
check imports the same month through `update.py --write` and through `POST /api/import` and
expects identical `findata/` and `archive/`, with one statement uploaded and one balance typed
through the app. Both doors are the same code, so a change to the import is made once, in the
script, and the panel follows. One verb came with the panel and serves this chat too:
**`balance.py`** writes a balance no file carries — a banks.json or foreign.json row with no
ledger, by register key, the register's copy following (D14, D20), refused for an account with
a ledger (D7) or a loan (D23). A balance on a phone screenshot is read by Claude, by eye, and written
with it; nothing in the tool reads a picture (2026-12-18, the maintainer).
**`add_account.py`** (setup scripts, 2026-11-29) attaches the first statement of an account typed
at setup to that account, on the user's word, or adds it as a new one (`GET`/`POST /api/account`);
the panel asks it beside the file, in the same question it asks of any file nothing names —
which registered account it is (`POST /api/identify`, 1.5.0); which document a file is stays the
file's to say first. An account a broker's file lists that may be one typed by hand is asked
about beside the file too (`broker_new`, `same_choice`; `POST /api/identify` with `account`,
2026-12-27): the answer is kept with the files that list it (identify.py), so it goes when they
go, and the import alone writes it (`take_over`). A file that lists such an account is held whole:
a holdings report read without one of its accounts would leave a total wrong.
**`trash.py`** (update-dashboard scripts, 2026-12-08) takes one file out of `inbox/`, into the
computer's Trash — never deleted for good, and nothing in `findata/` or `archive/` is its to
move. It is *Remove* beside every file the panel and the setup list (`POST /api/trash`): a file
added by mistake, a duplicate an import held back, a closed account's statement. The app's import
calls it too, once it has written, for every file that can never be imported as it is
(`identify.never`, `update.bin_unreadable`, 2026-12-15), and Done names them; the chat's import
stops on such a file and asks instead. A check never reaches the real Trash: the selftest sets
`FIRETOAD_TEST_TRASH` to a folder of its run, every copy it starts inherits it, and `trash.py`
moves the file there instead (the unit tests replace `host.trash`, `tests/_paths.py`). It replaced a
mark, "not to be imported", that left the file in the folder and had every reader of the folder
leave it out (the maintainer: delete the file, and keep only that); a mark an earlier version
kept is dropped when the answers are read, so such a file is listed again. With it the import's
and the setup's sentences stopped naming a folder: the user adds files to the app and removes
them from it.
**`setting.py`** (1.0.5) changes one of the numbers that are the user's to choose — `settings.py` is the one table of them (FINANCE.md §8e): the import day, planning spend, take-home, what goes to the broker, the everyday amount. The dashboard's Settings page posts to it through the app (`POST /api/setting`, answered when the value is written and the page rebuilt); a chat calls the same script; the live demo shows a change and keeps nothing. D31 holds every stored value to its row's range.
**`skip_month.py`** (2026-12-11) leaves one closed month out of every comparison between months, or counts it again: one entry in plan.json `skipMonths`, the reason the page's own words (FINANCE.md §3a). Yearly spending's chart posts to it through the app (`POST /api/month/skip`); a chat calls the same script. A month the tool leaves out by itself — a first statement covering part of it, a gap between statements — is rebuild's, and refused.
**`set_role.py`** (2026-12-11) changes what an account's money is for — cash on hand, portfolio, set aside, non-financial — after the setup: `role` on its row, the `reach` that follows (`scaffold.reach_for`, the interview's own rule). Portfolio compares no figure with an update that measured other accounts (`tracked.py`). The Accounts page offers it beside *Close* (`POST /api/account/role`: a look first, what the portfolio, the money set aside and FIRE progress would do, then the write); a chat calls the same script. A debt, a loan and a closed account are refused (FINANCE.md §7).
**`typed_account.py`** (2026-12-26) adds an account no file shows after the setup, and removes one typed by mistake. The row is `scaffold.typed_row` through `scaffold.build`, the setup's own, so a test holds the two equal field by field; the kinds and the purpose each starts with come from there too (`GET /api/account/kinds`), never from the page. The Accounts page posts to it (`POST /api/account/add`; `POST /api/account/remove`, a look first); a chat calls the same script. `App._write_now` in `server.py` is the one shape of all these writes: a look takes no lock, a write is one at a time (FINANCE.md §8a, DESIGN.md §4). What net worth does is `INVEST.netExact` before and after (`close_account.net_worth`, for closing, removing and *Not my account* alike): to the cent, so that the page rounds it as it rounds the balance beside it.
**`close_account.py`** (2026-12-06) says an account is no longer used, or is used again: it writes one thing, `closed` (the day), on the account's row, and from that day the account is in no total and nothing is asked of it — `live.py` is the one place every reader asks (FINANCE.md §8a), and it answers for a document's `until` too. The dashboard's Accounts page opens an account beside the list and posts to it through the app (`POST /api/account/close`: a look first, what net worth would do, then the write); a chat calls the same script. D33 holds a register edited by hand to the same. The look is `rebuild.derive` on the same files with the one row changed, which is why what a closed account held is taken out in `derive` and not as the files are read; a rebuild or a check that does not finish after the write is said (`rebuilt` false, exit 2), never "the page is rebuilt". `closed` is one reason the data is schema 24: no file changes shape for it, and a tool at 23 would count a closed account again. The other is a name: `OWNER.md` became `USER.md` and the stored `owner` became `user` (profile.json, the typed rate's source, `.firetoad/identified.json`); `tools/migrate_23to24.py` does both, and the tool reads only the new names.
**Packaged** (`build/build.py` → `dist/FIRE Toad.app`, PyInstaller, one folder, the tool
and never anyone's data), the same `app.py` is the entry: the first launch asks for the
folder or makes one — a made one holds the tool and a profile.json marked `blank`, no demo data (remembered in the system's application-support folder, outside the
workspace), and every launch compares the folder's tool copy with the app's (`sync.pending`, the sync's own
rules) — the packaged app brings the copy up to its own version by itself, without a word, since
that never touches data; no writes, and a line on the panel, when the folder's data is a newer shape. **The app
runs only its own tool** (2026-12-12): its scripts, `templates/` and `tools/` are read from where the
running code is (`layout.tool_dir()`), the workspace only for its data, all in this process and never
as a second Python — a conversion (`convert.py`, `tools/migrate.py`) included. The folder's copy is the
chat's: the app writes it and never reads or runs it, so a copy edited or left behind cannot change
what the app does. In a clone, and in a workspace the chat runs in, the tool and the workspace are the
same folder. Released
builds are signed with a Developer ID and notarised (`build/build.py --sign … --notarize …`). **The setup as screens**: while a folder is not set up (the demo's, or blank), `/panel` is the
wizard — the one setup, in six screens and a seventh step, categorizing (the setup skill asks the same screens in chat, 2026-12-14), in the panel's language, drafted by `setup/scripts/wizard.py` from
`propose.py`'s draft and written back into `setup-answers.json`, then scaffold, rebuild, first
import. No file is needed (2026-11-29): with nothing in `inbox/` the user types the accounts and
today's balances, each one `stated` until a statement is attached to it in the monthly panel
(`add_account.py`), and there is no first import. The selftest's *local app setup* check builds
the same workspace through the app and through `wizard.py --apply` and expects identical
`findata/`; its *setup with no file* check does the same with nothing in `inbox/`. **AI assist** (AI 辅助, 1.1.0): `ai.py` in the
update-dashboard scripts, off unless the user turns it on in the dashboard's Settings (or
`ai.py . set` in the chat): Claude, ChatGPT or DeepSeek by name with the user's own API key —
the address and the model are the tool's — or Ollama when it runs on this computer (its
`-cloud` models never listed); any other OpenAI-compatible service from the chat only. Asked at
one place — a merchant every map misses — only when an import writes: every such merchant in
one request to a cloud service (`update.ask_ai`), one at a time to Ollama, at most 50 an
import, a cached answer never sent again, a failure never retried; with the merchant strings
and the fifteen category names and nothing else. Room for an answer is 2,000 tokens and 60 more a merchant (models
that think first came back empty with 40); the gpt-5 family gets `max_completion_tokens` and no
temperature. Its answer is validated against the fifteen, written as the question's `suggest`
with `suggestBy: model`, never as the category (Other stays until the user confirms); it never
joins an "accept all". The key in the Keychain (never touched when `FIRETOAD_AI_NO_KEYCHAIN` or
a key in the environment is set — the Keychain is the whole computer's), the choice in
`.firetoad/settings.json`, every request in `.firetoad/log/ai.jsonl`, which Settings shows with
how many suggestions were kept (from `decisions.json`); turning it off deletes the key. The
selftest's *model side-car* check runs an import against a loopback mock that thinks before it
answers: off means no call, on means one request, suggestions and still Other, only merchant
strings and category names on the wire, and off deletes the key. **Automatic updates and the anonymous usage count** (自动安装新版本 / 匿名使用统计, 1.3.0): `updates.py` in the
local-app scripts, two switches, both on unless the user turns them off, shown and changed only in
Settings › Software Update and Settings › About FIRE Toad (or `updates.py <workspace> auto|count on|off`).
**Check for Updates** (检查更新, 2026-12-06), in Settings › Software Update and the app menu, asks
GitHub for the newest release now, whatever the switches say, and counts nothing (`updates.py
check_now`); **Update Now** downloads and checks it the same way, then the app quits and opens
again as the new version (`server.py install_now`, `app.py relaunch_later`). At most once a day at
start: with updates on, it asks GitHub for the newest release's version, and the packaged app
downloads a newer one, keeps it only if its signature, Team ID, notarisation and version check out
(`selfupdate.py`) and swaps it in at the next launch; with counting on, it sends counts to the
site's own GoatCounter: `app-open-<version>` each day, and the first time only `app-week` (ISO week),
`app-month` and `app-first` — the event name and the version, no id of the copy — and, once a launch for each error code the bug flag shows, `bug-<code>-<version>` (`updates.count_bug`, 2026-12-10). A folder whose data
is an older shape is backed up and converted at launch (`convert.py`), and put back if any step
fails; a failure is a bug. **Every bug is one red flag at the top right of every page**
(`panel.bug_flag`, 2026-12-10, DESIGN.md): its *Send to us* opens the user's mail app with the
report (`applog.report`, `applog.mailto`) addressed to the maintainer, and nothing is sent
without the user pressing Send. The choices and what was already counted in `.firetoad/settings.json` under `updates`, every
request in `.firetoad/log/updates.jsonl` (Settings shows no list of them; Software Update says what the last check found and when); a failure waits for
the next day and never stops the app. **What is sent, to whom and on what terms is written only in
`PRIVACY.md` / `PRIVACY.zh.md`** (隐私与条款 / Privacy & Terms, on the site at /privacy/): Settings, the
FAQ and both READMEs say it in a line and link there, and check_design S12 fails a Settings string
that names a service, the internet address or the counting schedule. A change to what is sent
changes PRIVACY.md in the same commit.

## The page's constants

Until 2026-09-10 the investing pages were a second file, `investment_dashboard.html`; they are
the Investing group of the one page now (check_data D17 still reads an old copy if one is on disk).

<!-- LINT:CONSTS n=60 -->
`rebuild.py` builds the dashboard from `templates/dashboards/` and `findata/`, deriving
**60 constants**: ACCT, ANCHOR_Y, BOOKV, BORN, BROKER, CARD_INTEREST, CATS, CHEQUING, COAST_R, COMMITTED_KEEP, DATA, DEBT_ACCTS, DEBT_NOTE, DECISIONS, DOC_ENDED, DOC_LATEST, DRAWDOWN, FGN, FIRE, FIRE_GOAL, FOREIGN, FUNDS, GAPS, HIST, HOME, HOME_CARE, IMPORTS, IMPORT_DAY, INVEST, LANGS, LEDGER_THRU, LIFE_TO, LOANS, LTC_TIERS, MONTH_SKIP, NWPARTS, NW_DEBT, NW_HISTORY, PENSIONS, PERF, PLAN_BASE_DEFAULT, PORT_HISTORY, PROFILE, RATES, REACH, RET_HIST, RULES, SAVINGS, SETTINGS, SPENDING, STMT_END, STMT_OWED, STR, SUBMITTED, SUB_KEYS, TASKS, TODAY, USUAL, WSDEP, WSINC. It compares without writing by default; `--write`
applies, and it is idempotent. `--template DIR` writes the page with every constant emptied,
which is what the template *is*: page code and nobody's numbers.

**No account number, institution name or person's name appears in the page code.** The broker
is `BROKER` (the institution of the accounts that feed Portfolio), the counterparty is the
register's (the document that carries `counterparty`), the band and the cap are `rules.json`'s, the descriptions under the net-worth
parts are `plan.json`'s. Adding an account is one edit to the register.

The page converts money only through its `toHome()`, over the `HOME` and `RATES` constants
rebuild.py writes from `rates.json`; no page code names a currency as home (S13).

## Numbers in documents go in markers

Contracts that let the prose be reworded or translated without silencing a checker:

- `DESIGN.md`: `<!-- LINT:PAGES pages=N sections=M -->`
- `docs/how-it-works.md` and `docs/zh/how-it-works.md` (each checked; until 2026-12-30 the
  READMEs, and a user's README that still carries them is checked the same, and kept current by
  `tools/sync.py`): `<!-- LINT:NAV main=P/S minwidth=W -->`, the sidebar list read from the `·`
  lines that follow it; `<!-- LINT:FAULTS n=N -->` for the selftest (S6 reads the real number
  out of `selftest.py`)
- this file (above): `<!-- LINT:CONSTS n=N -->` (S7 reads the real number and the names out of
  `rebuild.py`)
- `FINANCE.md` carries no marker and no figure: today's figures are `dashboards/figures.md`,
  built with the page (T1), and D15 fails a figure's label followed by an amount or a share in
  FINANCE.md, taking the labels from `rebuild.py` `FIGURE_ROWS` (2026-12-15; until then a keyed
  table inside FINANCE.md, with a sync seam of its own).

## The checkers, in full

Three levels (2026-11-05, the maintainer: most checks are run when asked, not after every edit).
The first two are in `CLAUDE.md`, because they are the user's. The third:

| level | when | what |
|---|---|---|
| **③ check before a release** — 发版前检查 | when the maintainer says so, and before a release PR | `checks.py . --level release`: the unit tests in `tests/` (one per rule in a pure module — `flows.py`, `loans.py`, `categories.py`, `layout.py`, `clock.py`, `settings.py`, `usual.py`, `fire.py`, `drawdown.py`, `debts.py`, `recall.py`, `statements.py`, `names.py`, `deposits.py`, `broker.py` and the IBKR reader; standard-library `unittest`, see `tests/README.md`), level ② and the selftest; and check_design's S14 becomes an error: the pictures of the app in `docs/screens/` (the website's) must have been taken from the page as it is — `tools/demo.py` writes `docs/screens-made-from.json` when it has retaken them all, and a page, panel or string changed since fails the release until `python3 tools/demo.py . --shots-only` is run |

```bash
python3 .claude/skills/workspace-checks/scripts/checks.py . --level release
```

- `check_data.py` — whether the numbers are real. Its output is grouped by what actually failed:
  `reconcile` (balance chains, cross-file totals), `rules` (a repayment is never income, a
  category is one of the fifteen), `build` (is the page
  current with the data, and is it what the template builds), `hygiene` (missing tags, duplicate
  rows, a stale rate, filings without a file). **The category is attached to each finding, not to
  the rule** — "the register contradicts itself" and "the page is stale" are not the same
  severity. `-v` shows what passed.
- `check_design.py` — DESIGN.md's mechanical rules, including S4, which checks that the page
  counts, lists, paths and images DESIGN.md and README.md state about themselves are still true.
- `check_render.py` — headless Chromium at 800 / 1120 / 1440 / 1760px: every page draws, nothing scrolls
  sideways, the header clear of the content column's scrollbar, and in a 2400px full-screen window
  the sidebar at the left edge and the scrollbar at the right one, a chart's **painted** width really grows with the window, and no `undefined` reaches
  the screen; in a 700 and 800px-tall window every sidebar entry can be reached (R6); and the
  page drawn for every kind of user — invested or not, a FIRE goal or not, cards only — with
  each page drawing, Home's cards all carrying a number, and nothing in the sidebar that user
  has no data for; and the words read back for users a sentence forgets — one account, an
  update made yesterday, an earlier year — with no "1 accounts", no year printed twice, and no
  earlier year called "this year" (R7). And the page's own FIRE sums — it keeps them to redraw while a number
  is being changed — and its drawdown at the ages it starts from are the ones `fire.py` and `drawdown.py` computed
  at build time (R8). And an account is called by its one name on every page, in English and
  Chinese — never its key, "<bank> <digits>" or its document's key (R11, `names.py`). And the
  sidebar folds to a strip and opens again: the strip narrow, its buttons in reach and each named, the
  content wider and its charts drawn again, the page loaded again still folded (R12). And the page is drawn only in the app and as the live
  demo: opened from disk it is one line, to open it in the app, with no sidebar and no number
  (R13). Every other probe opens the page at an app-shaped address that the browser answers
  itself, never from disk. Needs
  `pip3 install --user playwright && python3 -m playwright install chromium`.
- `selftest.py` — the checker of the checkers. It plants specific faults in a copy of the
  workspace and asserts the matching rule fires for each; the count is in `docs/how-it-works.md`'s `LINT:FAULTS`.


## What has already gone wrong, for the tool

**A checker that has stopped checking is worse than no checker.** One of these linters once
located the workspace by counting `..` from its own path. When the scripts moved one level
deeper, it linted a directory with no data in it, reported three ledgers "missing", **exited 0,
and went on saying it had passed.** That is why `selftest.py` exists, why it plants faults instead
of asserting a clean run, and why finding the workspace is done by looking for `findata/` and
`dashboards/` rather than by counting parents. When you change a checker, run the selftest.

**A check reads the page by marks made for it, not by how it looks.** The panel writes
`data-check-*` attributes on what the selftest reads (step 1's and Done's rows, the files being
read, the import's result, how many questions the page holds; `panel.by_bank`, `drop_zone`,
`done_head`), and the selftest reads
only those and says so when a list is not there at all (2026-12-15: step 1's rows became `li`
from `tr`, the check still read `tr.todo`, found none, and reported Done wrong).
`tests/test_check_markers.py` holds every mark the selftest asks for to one the panel writes.
A redesign keeps the marks; a new check that reads a list adds one.

**A path a person found broken is walked by the selftest from then on.** Every planted fault is
one somebody thought of; the balance bug of 1.11.1 was on a path none of them took (a look run
again with a balance typed), and it was found by hand, testing the release. *balance then cards*
walks it now. A
bug found by hand ends with the selftest walking its path, not only a unit test beside the fix.

## When a fix needs a new shape

The maintainer's rule (2026-12-06): **do not lean on the old structure.** When a problem shows that a
structure is wrong — two ways of doing one thing, a rule that keeps needing patches — change the
structure: merge the two, delete what it replaces without a compatibility shell, and, when the
data's shape changes, raise `SCHEMA` and write the migration. A fix that adds one more patch to
the old shape is the wrong fix. The plan still comes first, in plain words, for the maintainer to
approve. (The case that set it: naming a file by its name had grown a close-day rule, a "-2"
rule, a "(1)" rule and a contents fallback, and still named none of a user's 68 files;
`identify.py` replaced all of it.)
