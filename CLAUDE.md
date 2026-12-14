# FIRE Toad — how this workspace works

A personal-finance workspace run by Claude Code. You maintain one thing here: the **dashboard**
(`dashboards/finance_dashboard.html` — an older workspace may still call it
`ly_finance_dashboard.html`). It is **built**, never edited: the page code lives in
`templates/dashboards/`, every number in it comes from `findata/`, and `rebuild.py` is the only
thing that writes to `dashboards/`. (Until 2026-09-10 the investing pages were a second file,
`investment_dashboard.html`; they are the Investing group of the one page now.)

**Read `FINANCE.md` before touching a number, `DESIGN.md` before touching the page, and
`USER.md` before assuming anything about whose workspace this is.** The first two are the
specification; the third is the user's — their accounts, their banks, their decisions and the
mistakes that taught them. Anything agreed out loud has to land in one of the three or it does not
survive the next session.

Three kinds of writing, three lifetimes: **the spec** (these documents — what is true today, no
history), **dated records** (the tool's are `CHANGELOG.md`; a user's are the files in their
`decisions/` folder, which the sync never touches — read when the question is *why*), and
**data** (`findata/`). `USER.md` stays short by keeping only the first kind: a replaced decision
moves, dated, into `decisions/` with a one-line pointer left behind.

⚠ **This file states no current figures.** Every live number is in the `LINT:FIGURES` table in
`FINANCE.md`, and check_data's D15 verifies that table against the dashboard. Writing a figure in
a second place is how one of them goes stale.

## The data

`inbox/` is where statements are dropped. `findata/` is the only source of truth, and it is
three folders, one per layer of the information model below, split by **who writes the file**:
`register/` (the user's declarations), `ledgers/` (the facts the import writes) and
`history/` (what each update leaves behind). Every script resolves a bare filename through
`layout.py` in the update-dashboard scripts, so the register names files without folders.
Every place money sits and every file that arrives is registered in
**`findata/register/accounts.json`**, which everything else is derived from:

- `accounts[]` — one row per place money sits. **`key` is the primary key**, not the account
  number, because some accounts have no number to join on. **Five axes place it** — `side`,
  `role`, `reach`, `value` and, on a liability, `against` — and every total the page shows reads
  exactly one of them (below, and FINANCE.md §8a). `feeds` says only what a ledger is used for
  on the page ("Income" for the ledger payroll lands in, "Spending", "Cash flow", "Repayments"
  for a counterparty's ledger); `ledger` names its CSV; `label` is what the Investing pages call
  it; `capture`, on an account read off a phone screenshot, says which app and page carries its
  balance — the monthly import panel shows that line, so the user can take it without asking.
- An account is shown by one name everywhere — its `name`, as typed and never translated, and
  the last four digits of its `id` ("Primary Chequing ·4471", `names.py` in the update-dashboard
  scripts, schema 27). Spending rows, "complete to" and the statement gaps name an account by
  its `key`; the page names it.
- `documents[]` — one row per file dropped each month, with the bank's filename pattern (what the
  panel says the bank calls the file — nothing is named by it: `identify.py` names a file by what
  it says, below), the closing day, `from` and `until` (the first and the last month a statement is
expected — a card replaced by another product gets an `until`, and nothing after it is asked
for; an account that stopped altogether is `closed`, on its own row, and `live.py` answers for
both), `into` (which findata file it lands in), `reconcile` (what has to balance before it is
  allowed in), `covers` (which accounts) and `tags` (how it is named in `archive/`). A
  counterparty's ledger (someone repaying a loan) is a document like any other, with
  `counterparty` naming the person; D10 reads it there. Every register has one *Pay stub*
  document (`pay.stub_doc`, schema 26): it covers no account and is never due, so a stub is
  named whenever it arrives.
- **A file is not an account**: one holdings export covers several accounts, and an investment
  account has no monthly statement at all.
- ⚠ It is **a register, not a second set of books**. Its `balance` and `asof` are copies of
  `banks.json` / `holdings_latest.csv` / `foreign.json`, and **D14 re-derives every one from its
  source**. To change a balance, change the source file.

The rest of `findata/`, and what each carries:

| file | what it is |
|---|---|
| `spending.csv` | every purchase, tagged with the statement it came from |
| `rewards.csv` | a card's cash back, tagged the same way — income, never pay, never spending |
| `statements.csv` | one row per statement filed — account, statement tag, the period it prints, its opening and closing balance (a card's as printed, owed positive) — and per bank download into a ledger, for the rows it adds. The gaps between statements are worked out from it (`statements.py` in the update-dashboard scripts, FINANCE.md §4a), never stored |
| `card_interest.csv` | what each card statement charged in interest, from the total it prints — one row per statement, 0.00 included |
| each account's ledger CSV | date, description, amount, balance, statement, **`type`**, `label` — the balance chain must close (D1), and `type` is the classification the page shows |
| `holdings_latest.csv`, `ws_activities.csv` | the broker's exports |
| `banks.json` | one balance and one as-of date per bank account |
| `profile.json` | the user's name (shown under the FIRE Toad wordmark and in the tab), the year of birth, the import day, the home currency (`home`, schema 22) |
| `funds.json` | the monthly plan as **flows** — `income`, `committed` (rent, a mortgage, a loan), `saving` (to the broker), `everyday`, each with an amount and, where it applies, `until`, `afterFire`, `pays`, `starts`, `to` — the income flow may carry `pay`, one entry a payer (how often, the deposit, and a pay stub's gross and deductions with the stub it was read from, or `typed`: schema 25, `pay.py`, D34); and `funds`, the user's own funds, each a label on money in one account |
| `plan.json` | planning spend, months excluded from comparisons, deposits into the broker that were gifts (`brokerGifts`), the retirement assumptions, the user's one-line descriptions of the net-worth parts; and, since 1.0.5, the user's settings that live nowhere else: `changed` (the day each setting was last changed); an `emergency` `{low, high}` left from before 2026-11-24 is kept and read by nothing |
| `rules.json` | the investing buckets and their target bands, the user's theses (`notes`) and `checkpoints`, `assetClass` — what each ETF holds (stocks / bonds / cash / gold / crypto), the one thing the broker's export cannot say — and `principles`, the user's high-level rules, each naming a check the Investing overview runs today (with `placement`, which account each holding belongs in) |
| `merchants.json` | merchant → category |
| `senders.json` | who sends money by e-Transfer → what it is (Payroll / Gift / Other / Transfer / Repayment), answered once; the import types the next one by it and does not ask — the rule a user used to keep in prose, as data both doors read (2026-11-07) |
| `rates.json` | one exchange rate a day for every currency the workspace holds or needs, in the home currency, each with its source — the Bank of Canada's (`boc`), fetched by `rates.py` at each import and once a day when the app opens; one the user typed (`user`); the broker's from setup (`broker`), standing in until the bank's arrive. `money.py` in the update-dashboard scripts is the one lookup: a day takes the newest rate on or before it, and a currency with no rate is None, never 1 (D9). Schema 22 folded fx.json, foreign.json's `cadPerUnit` and prices.json's `usdcad` into it. The page converts only through its `toHome()`, over the `HOME` and `RATES` constants rebuild.py writes from this table; no page code names a currency as home (S13) |
| `prices.json` | the benchmark's daily prices (dividends included), fetched by `prices.py` at each import for the fund `rules.json` `benchmark` names — with `rates.json` and `returns.json`, the files in `findata/` that come from outside the user's statements; absent until the first fetch |
| `returns.json` | a year a row since 1928: US stocks, T-bills, 10-year Treasuries and gold (Damodaran, NYU Stern) and US inflation (BLS CPI-U), fetched by the same `prices.py`; the Drawdown page replays the plan through it |
| `foreign.json` | foreign-currency accounts; an empty list is the supported way to say there are none |
| `imports.json`, `decisions.json` | one record per update — the files, what changed, what was noticed, what was decided without asking, what the user was asked; and the queue of items still waiting for the user to confirm, each with the default applied meanwhile |
| `investment_history.json`, `networth_history.json` | one snapshot per import / one net-worth point per month |
| `tasks.json`, `filings.json` | open tasks; which month each document was filed (checked against `archive/` by T2) |

⚠ `findata/` must not be renamed `data`: iCloud for Windows excludes any folder called `data`
from syncing.

## How information is stored and reached

Everything in this folder sits in one of five layers. The layer decides who may write it, which
checker guards it, and whether the page may read it:

| layer | answers | only writer | how it changes |
|---|---|---|---|
| **evidence** — `inbox/` → `archive/` | where is the original | the import (rename and move) | append only |
| **facts** — `findata/ledgers/`: the ledgers, `spending.csv`, `rewards.csv`, `statements.csv`, the broker exports, `banks.json`, `foreign.json`, `rates.json` | what actually happened to the money | the import's parse step | a ledger is append only — a statement uploaded late goes in where its dates put it — and every row carries its statement tag; a snapshot (`holdings_latest.csv`, `banks.json`, `foreign.json`) is replaced whole and dated by `asof`, its previous state living in `archive/` and in `history/`; `rates.json` is only added to, by the import and by the app once a day |
| **history** — `findata/history/`: `imports.json`, `decisions.json`, `filings.json`, the two `*_history.json` | what the world looked like at each update | the import's last step | one record per update, never rewritten — except a `decisions.json` item, which is closed in place (`answer`, `resolved`) when the user answers |
| **declarations** — `findata/register/`: `accounts.json`, `funds.json`, `plan.json`, `rules.json`, `merchants.json`, `senders.json`, `profile.json`, `tasks.json` | how the user chooses to see the money | the user, through `setup` or out loud | edited, with a dated reason beside the value |
| **derived** — `dashboards/`, the figures table in `FINANCE.md` | what the page shows | `rebuild.py` | overwritten whole, idempotent |

The rules that follow, each with the checker that holds it:

- **One fact lives in one layer.** A copy is allowed only if a checker re-derives it from its
  source every time: the balances in `accounts.json` (D14), the
  figures table (D15), the built page (T1).
- **No back-edges.** Derived output is never an input. What the page lets you change — planning
  spend, the toggles — lives in the browser's localStorage and never flows back into `findata/`.
- **Access is by key, never by position.** `accounts.json` `key` is the join; the statement tag
  at the end of a ledger row points at the archive file; `filings.json` and `archive/` name each
  other (T2). Files may move, keys may not.
- **The page reads nothing at runtime.** Constants are baked in at build time. That is why the
  file is self-contained, and why every change to the data needs a rebuild.
- **Time is handled per layer**: facts by statement tag, history by update date, declarations by
  `asof` and the reason next to the value; derived has no time but "now".

When something new has to be stored, first ask which layer it belongs to. The answer settles who
writes it, which check guards it and whether the page may read it. Something that fits no single
layer is usually two things stuck together — `feeds` was: a net-worth part, a location, a
strategy word and a label in one tag.

### The register's axes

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
planning figure) from it, and D13 / D15 read the same sums. D21 matches every committed flow
paid today against the ledgers, the way `WSDEP` matches the investing transfers, and warns when
no payment of that size moved in the two whole months before the newest ledger date. Selftest
plants a committed flow the ledger never shows.

## The monthly import

**Saying "update dashboards" (更新看板, or the older 更新仪表盘) means invoking the `update-dashboard` skill**
(`.claude/skills/update-dashboard/SKILL.md`). The order, the parsing trap in each source and the
report template are all in that file. **Do not work from memory.**

- **The import is one local run: `scripts/update.py . --write`** (2026-09-14). It does every step
  below for every file a parser can read, and prints a summary — never the rows. What reaches you
  is what a program cannot decide: a file it could not name or could not read, a row it could not
  type, a merchant seen for the first time, an e-Transfer with no name on the other side. Those
  are your job; the statements themselves are not, and you do not open one a parser has read.
  The selftest strips the newest statement of every document out of a copy of the demo, runs
  the script on the synthetic statement, and expects the demo's own rows back.
- **Step 0 is always `preflight.py`** (the run does it first). It names every file in `inbox/`,
  finds byte-identical duplicates, and says how old everything already on hand is. **A file is
  named by what it says, never by its name** (`identify.py` in the update-dashboard scripts,
  1.5.0): the account a statement prints, a broker export's columns, a bank download's `csv`
  map, an OFX file's account ids. The name only breaks a tie the contents leave (one CSV layout
  for two accounts) or names a document nothing can read (a counterparty's ledger). Every door
  uses it — the import, preflight, the panel, `fetch.py`, the setup's reading — and each answer
  is kept in `.firetoad/identified.json` under the file's hash, so a file is read once and the
  panel never reads a PDF itself (until 1.5.0 the panel went by the name alone, and listed a
  user's 68 renamed files as not recognised while the import could name 47 of them). It also
  fingerprints `inbox/` **and** `findata/` by content hash, because two different things move
  under a long run: a file *arrives* in inbox, or a file you already *read* changes behind you.
  The second cannot be grepped for — the file is right, the write is right, and the only thing
  out of date is the copy in your head. So: **`--verify` before every write, `--reseed` after
  every write of your own.**
- **Anything nothing can name stops the chat's run.** Ask the user which account it is and keep
  the answer with `identify.choose` (the panel asks the same question beside the file and keeps
  it the same way); never infer an account from a filename. A file that should not be there at
  all is taken out, on the user's word, with `trash.py . "<file>"`: it goes to the computer's
  Trash, never deleted for good, and it is the one way to take a file away (the panel's *Remove*
  beside every file is the same call).
- **Parsers read the statements; a person reads only what a parser refuses.** Every bank
  document in the register names one (`documents[].parser`), the modules live in
  `.claude/skills/update-dashboard/parsers/`, and `scripts/parse.py <file> --doc <key>` runs it:
  rows signed the ledger's way, dated with the right year, with a running balance, reconciled
  the way the document's `reconcile` says. The parser takes the account from the statement's
  own text, never from the filename. They need `pypdf` (`pip3 install --user pypdf cryptography`); without it
  the import reads by hand, as it always could. A parser that reconciles is trusted over a
  reading by eye. The proof: `tools/fixtures.py` renders the demo user's ledgers back into
  statements in the exact text shape the real ones have, and the selftest holds every parser to
  them (plus one tampered total that has to be refused); in a user's workspace the selftest
  also runs the parsers over every real statement in `archive/`. The setup reads the same way:
  `setup/scripts/propose.py` drafts the register from the first files dropped, and asks only
  what they cannot say.
- The import day is `profile.json` `importDay`; it appears once per dashboard as `IMPORT_DAY`,
  and every label derives from it.

## The second door: the local app

**`python3 app.py` is FIRE Toad without Claude** (2026-11-06). It
starts a standard-library HTTP server on `127.0.0.1` with a per-launch token in the path, opens
the system browser (the packaged Mac app, its own window instead — below), and serves two things: the built dashboard, as the static file it is, and
the **panel** (`templates/panel/panel.html`, filled by `local-app/scripts/panel.py`) — one
step at a time under a three-part bar, *get the files, check and import, done* — the questions an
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
What the core needs from the system — the Trash, the Keychain, the preferred languages, the text
in a picture — it asks **`host.py`** (2026-12-12), never the system: the defaults are this
Python's (PyObjC, `security`, `defaults`, ocrmac), and a host app — the native one, where a
sandbox and iOS refuse those — hands in its own with `host.provide` before the first call. One lock file (`.firetoad.lock`, `jlock.py` in the
update-dashboard scripts) makes it one writer at a time **through either door** — the app takes
it around every verb, and `update`, `confirm` and `balance` refuse to write while another live
process holds it — and its log is `.firetoad/log/` (both ignored by git). The dashboard's header
counts the answers waiting and links to `/panel` when the app serves the page. The selftest's *local app*
check imports the same month through `update.py --write` and through `POST /api/import` and
expects identical `findata/` and `archive/`, with one statement uploaded and one balance typed
through the app. Both doors are the same code, so a change to the import is made once, in the
script, and the panel follows. Two verbs came with the panel and serve this chat too:
**`balance.py`** writes a balance no file carries — a banks.json or foreign.json row with no
ledger, by register key, the register's copy following (D14, D20), refused for an account with
a ledger (D7) or a loan (D23) — and **`ocr.py`** reads a phone screenshot with Apple Vision on
this computer and ranks its amounts by the account's `capture` line; it offers, never writes.
**`add_account.py`** (setup scripts, 2026-11-29) attaches the first statement of an account typed
at setup to that account, on the user's word, or adds it as a new one (`GET`/`POST /api/account`);
the panel asks it beside the file, in the same question it asks of any file nothing names —
which registered account it is (`POST /api/identify`, 1.5.0); which document a file is stays the
file's to say first.
**`trash.py`** (update-dashboard scripts, 2026-12-08) takes one file out of `inbox/`, into the
computer's Trash — never deleted for good, and nothing in `findata/` or `archive/` is its to
move. It is *Remove* beside every file the panel and the setup list (`POST /api/trash`): a file
added by mistake, a duplicate an import held back, a closed account's statement. It replaced a
mark, "not to be imported", that left the file in the folder and had every reader of the folder
leave it out (the maintainer: delete the file, and keep only that); a mark an earlier version
kept is dropped when the answers are read, so such a file is listed again. With it the import's
and the setup's sentences stopped naming a folder: the user adds files to the app and removes
them from it.
**`setting.py`** (1.0.5) changes one of the numbers that are the user's to choose — `settings.py` is the one table of them (FINANCE.md §8e): the import day, planning spend, take-home, what goes to the broker, the everyday amount. The dashboard's Settings page posts to it through the app (`POST /api/setting`, answered when the value is written and the page rebuilt); a chat calls the same script; a page opened as a file only shows the values. D31 holds every stored value to its row's range.
**`skip_month.py`** (2026-12-11) leaves one closed month out of every comparison between months, or counts it again: one entry in plan.json `skipMonths`, the reason the page's own words (FINANCE.md §3a). The Year page's chart posts to it through the app (`POST /api/month/skip`); a chat calls the same script. A month the tool leaves out by itself — a first statement covering part of it, a gap between statements — is rebuild's, and refused.
**`set_role.py`** (2026-12-11) changes what an account's money is for — cash on hand, portfolio, set aside, non-financial — after the setup: `role` on its row, the `reach` that follows (`scaffold.reach_for`, the interview's own rule) and `roleChanged`, the day — Portfolio compares no figure with an update made before it. The Accounts page offers it beside *Close* (`POST /api/account/role`: a look first, what the portfolio, the money set aside and FIRE progress would do, then the write); a chat calls the same script. A debt, a loan and a closed account are refused (FINANCE.md §7).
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
wizard — the setup skill's interview in six screens and a seventh step, categorizing, in the panel's language, drafted by `setup/scripts/wizard.py` from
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
changes PRIVACY.md in the same commit. The second door is complete; what follows is a Windows
build and signing.

## Nothing in a dashboard is typed by hand

<!-- LINT:CONSTS n=59 -->
`rebuild.py` builds the dashboard from `templates/dashboards/` and `findata/`, deriving
**59 constants**: ACCT, ANCHOR_Y, BOOKV, BORN, BROKER, CARD_INTEREST, CATS, CHEQUING, COAST_R, COMMITTED_KEEP, DATA, DEBT_ACCTS, DEBT_NOTE, DECISIONS, DOC_ENDED, DOC_LATEST, DRAWDOWN, FGN, FIRE, FIRE_GOAL, FOREIGN, FUNDS, GAPS, HIST, HOME, HOME_CARE, IMPORTS, IMPORT_DAY, INVEST, LANGS, LEDGER_THRU, LIFE_TO, LOANS, LTC_TIERS, MONTH_SKIP, NWPARTS, NW_DEBT, NW_HISTORY, PENSIONS, PERF, PLAN_BASE_DEFAULT, PORT_HISTORY, PROFILE, RATES, REACH, RET_HIST, RULES, SAVINGS, SETTINGS, SPENDING, STMT_END, STR, SUBMITTED, SUB_KEYS, TASKS, TODAY, USUAL, WSDEP, WSINC. It compares without writing by default; `--write`
applies, and it is idempotent. `--template DIR` writes the page with every constant emptied,
which is what the template *is*: page code and nobody's numbers.

Two checkers hold that line. **T1**: every one of those constants is empty in the template, and
`dashboards/` is exactly what the template and `findata/` build — a page edited in place fails.
**T2**: `filings.json` and `archive/` agree about what has ever been filed. So the things an
import has to *write* are all in `findata/`: the `type` column of each ledger, `filings.json`,
the two history files, `imports.json` and `decisions.json`, and the user's reasons in `plan.json`,
`tasks.json` and `accounts.json`.

**No account number, institution name or person's name appears in the page code.** The broker
is `BROKER` (the institution of the accounts that feed Portfolio), the counterparty is the
register's (the document that carries `counterparty`), the band and the cap are `rules.json`'s, the descriptions under the net-worth
parts are `plan.json`'s. Adding an account is one edit to the register.

## Numbers in documents go in markers

Contracts that let the prose be reworded or translated without silencing a checker:

- `DESIGN.md`: `<!-- LINT:PAGES pages=N sections=M -->`
- `README.md` and `README.zh.md` (each checked): `<!-- LINT:NAV main=P/S minwidth=W -->`, the sidebar list read from the `·`
  lines that follow it; `<!-- LINT:FAULTS n=N -->` for the selftest (S6 reads the real number
  out of `selftest.py`)
- this file: `<!-- LINT:CONSTS n=N -->` (S7 reads the real number and the names out of
  `rebuild.py`)
- `FINANCE.md`: the figures table is keyed — column 1 is a stable id, column 2 the label in
  whatever language the file is written in, and `<!-- LINT:FIGURES:END -->` ends it. D15 looks
  values up by key and takes the words for its restatement scan from the label column.

## The checkers

Three levels (2026-11-05, the maintainer: most checks are run when asked, not after every edit):

| level | when | what |
|---|---|---|
| **① the money** — by itself | after any edit to `findata/` (the `PostToolUse` hook) and at the end of an import | `check_data.py . --money`: the `reconcile` and `rules` findings only. Under a second, **silent when clean** |
| **② check the page** — 检查页面 | when the user says so, and **before saying a change to the page, a template, DESIGN.md, README or the data's shape is done** | `checks.py . --level page`: check_data in full, check_design, check_render (widths, a short window, every kind of user). About 20 seconds |
| **③ check before a release** — 发版前检查 | when the maintainer says so, and before a release PR | `checks.py . --level release`: the unit tests in `tests/` (one per rule in a pure module — `flows.py`, `loans.py`, `categories.py`, `layout.py`, `clock.py`, `settings.py`, `usual.py`, `fire.py`, `drawdown.py`, `debts.py`, `recall.py`, `statements.py`, `names.py`; standard-library `unittest`, see `tests/README.md`), level ② and the selftest; and check_design's S14 becomes an error: the pictures of the app in `docs/screens/` (the website's) must have been taken from the page as it is — `tools/demo.py` writes `docs/screens-made-from.json` when it has retaken them all, and a page, panel or string changed since fails the release until `python3 tools/demo.py . --shots-only` is run |

⚠ Level ② is manual for the user, **not optional for you**: a change to the page is not done
until it has run, and the reply says what it found.

```bash
python3 .claude/skills/workspace-checks/scripts/checks.py . --level page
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
  content wider and its charts drawn again, the page loaded again still folded (R12). Needs
  `pip3 install --user playwright && python3 -m playwright install chromium`.
- `selftest.py` — the checker of the checkers. It plants specific faults in a copy of the
  workspace and asserts the matching rule fires for each; the count is in README's `LINT:FAULTS`.

**Pass the dashboard by name, never `dashboards/*.html`** — a user's workspace may keep other
HTML files there (mock-ups, decision records) that were never meant to follow the spec.

## Two things that have already gone wrong

**A merchant name is not a sentence.** A charge from `LIGHTHOUSE PUBLICATION` was filed as a
Subscription because of the word "PUBLICATION" in it. It was a shop, and the charge was a
notebook. Merchant strings are abbreviated and truncated; they cannot be read for meaning. So:
look the merchant up in `merchants.json` first and reuse a hit — only a miss is a judgement, and
every miss goes in the report for the user to confirm. A question about a miss shows what the rows
say — the days, a rhythm, the day's other charges (`recall.py`) — and orders its buttons by the
user's own habit, never by the name; *Not sure* is an answer, and closes it. And **a subscription is a charge that
repeats**: since 2026-10-29 it is measured from the rows, not filed as a category, so a brand
seen once can never be one, whatever the name suggests and whatever it cost.

**A checker that has stopped checking is worse than no checker.** One of these linters once
located the workspace by counting `..` from its own path. When the scripts moved one level
deeper, it linted a directory with no data in it, reported three ledgers "missing", **exited 0,
and went on saying it had passed.** That is why `selftest.py` exists, why it plants faults instead
of asserting a clean run, and why finding the workspace is done by looking for `findata/` and
`dashboards/` rather than by counting parents. When you change a checker, run the selftest.

## When a fix needs a new shape

The maintainer's rule (2026-12-06): **do not lean on the old structure.** When a problem shows that a
structure is wrong — two ways of doing one thing, a rule that keeps needing patches — change the
structure: merge the two, delete what it replaces without a compatibility shell, and, when the
data's shape changes, raise `SCHEMA` and write the migration. A fix that adds one more patch to
the old shape is the wrong fix. The plan still comes first, in plain words, for the maintainer to
approve. (The case that set it: naming a file by its name had grown a close-day rule, a "-2"
rule, a "(1)" rule and a contents fallback, and still named none of a user's 68 files;
`identify.py` replaced all of it.)

## Style

- Structured output, specific numbers, and say plainly when a rule is broken. No vague
  encouragement.
- Explain a technical term in one plain sentence the first time it appears.
- One disclaimer per reply, never repeated.
- Do not read anything outside this folder unprompted.
- The user's language is the app's — Settings › Language, printed at the start of each session
  (an older `Reply in:` line in `USER.md` gives way to it); their banks and decisions are in
  `USER.md`, loaded below.

@USER.md
