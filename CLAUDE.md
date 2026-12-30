# FIRE Toad — how this workspace works

A personal-finance workspace run by Claude Code. You keep one thing current here, for the person
whose folder this is: the **dashboard** (`dashboards/finance_dashboard.html` — an older workspace
may still call it `ly_finance_dashboard.html`). It is **built**, never edited: the page code lives
in `templates/dashboards/`, every number in it comes from `findata/`, and `rebuild.py` is the only
thing that writes to `dashboards/`.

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

⚠ **This file states no current figures.** Today's figures are in `dashboards/figures.md`, a short
file `rebuild.py` writes with the page (T1 holds it to `findata/`). To answer a question about
one, read that file, not `FINANCE.md`, which says how each is worked out and states none of them
(D15). Writing a figure in a second place is how one of them goes stale.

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
  balance — the monthly import panel shows that line beside the account's typed balance, so the
  user knows where to read it.
- An account is shown by one name everywhere — its `name`, as typed and never translated, and
  the last four digits of its `id` ("Primary Chequing ·4471", `names.py` in the update-dashboard
  scripts). Spending rows, "complete to" and the statement gaps name an account by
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
  document (`pay.stub_doc`): it covers no account and is never due, so a stub is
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
| `statements.csv` | one row per statement filed — account, statement tag, the period it prints, its opening and closing balance (a card's as printed, owed positive) — an account that keeps only its balance included — and per bank download, for the rows it adds. The gaps between statements are worked out from it (`statements.py` in the update-dashboard scripts, FINANCE.md §4a), never stored |
| `card_interest.csv` | what each card statement charged in interest, from the total it prints — one row per statement, 0.00 included |
| each account's ledger CSV | date, description, amount, balance, statement, **`type`**, `label` — the balance chain must close (D1), and `type` is the classification the page shows |
| `holdings_latest.csv`, `broker_activities.csv` | the brokers' positions and activity, one shape for every broker (`broker.py` in the update-dashboard scripts): Wealthsimple's two exports as they come, Interactive Brokers' activity statement read into the same columns (`parsers/ibkr.py`). Which broker a row is from is the register's to say, by its account |
| `banks.json` | one balance and one as-of date per bank account |
| `profile.json` | the user's name (shown under the FIRE Toad wordmark and in the tab), the year of birth, the import day, the home currency (`home`) |
| `funds.json` | the monthly plan as **flows** — `income`, `committed` (rent, a mortgage, a loan), `saving` (to the broker), `everyday`, each with an amount and, where it applies, `until`, `afterFire`, `pays`, `starts`, `to` — the income flow may carry `pay`, one entry a payer (how often, the deposit, and a pay stub's gross and deductions with the stub it was read from, or `typed`: `pay.py`, D34); and `funds`, the user's own funds, each a label on money in one account |
| `plan.json` | planning spend, months excluded from comparisons, deposits into the broker that were gifts (`brokerGifts`), the retirement assumptions, the user's one-line descriptions of the net-worth parts; and, since 1.0.5, the user's settings that live nowhere else: `changed` (the day each setting was last changed); an `emergency` `{low, high}` left from before 2026-11-24 is kept and read by nothing |
| `rules.json` | the investing buckets and their target bands, the user's theses (`notes`) and `checkpoints`, `assetClass` — what each ETF holds (stocks / bonds / cash / gold / crypto), the one thing the broker's export cannot say — and `principles`, the user's high-level rules, each naming a check the Investing overview runs today (with `placement`, which account each holding belongs in) |
| `merchants.json` | merchant → category |
| `senders.json` | who sends money by e-Transfer → what it is (Payroll / Gift / Other / Transfer / Repayment), answered once; the import types the next one by it and does not ask |
| `rates.json` | one exchange rate a day for every currency the workspace holds or needs, in the home currency, each with its source — the Bank of Canada's (`boc`), fetched by `rates.py` at each import and once a day when the app opens; one the user typed (`user`); the broker's from setup (`broker`), standing in until the bank's arrive. `money.py` in the update-dashboard scripts is the one lookup: a day takes the newest rate on or before it, and a currency with no rate is None, never 1 (D9). |
| `prices.json` | the benchmark's daily prices (dividends included), fetched by `prices.py` at each import for the fund `rules.json` `benchmark` names — with `rates.json` and `returns.json`, the files in `findata/` that come from outside the user's statements; absent until the first fetch |
| `returns.json` | a year a row since 1928: US stocks, T-bills, 10-year Treasuries and gold (Damodaran, NYU Stern) and US inflation (BLS CPI-U), fetched by the same `prices.py`; the Drawdown page replays the plan through it |
| `foreign.json` | foreign-currency accounts; an empty list is the supported way to say there are none |
| `imports.json`, `decisions.json` | one record per update — the files, what changed, what was noticed, what was decided without asking, what the user was asked; and the queue of items still waiting for the user to confirm, each with the default applied meanwhile |
| `investment_history.json`, `networth_history.json` | one snapshot per import, with the accounts it measured and each one's value (`tracked.py`, FINANCE.md §7a) / one net-worth point per month |
| `tasks.json`, `filings.json` | open tasks; which month each document was filed (checked against `archive/` by T2) |

⚠ `findata/` must not be renamed `data`: iCloud for Windows excludes any folder called `data`
from syncing.

## How information is stored and reached

Everything in this folder sits in one of five layers. The layer decides who may write it, which
checker guards it, and whether the page may read it:

| layer | answers | only writer | how it changes |
|---|---|---|---|
| **evidence** — `inbox/` → `archive/` | where is the original | the import (rename and move) | append only |
| **facts** — `findata/ledgers/`: the ledgers, `spending.csv`, `rewards.csv`, `statements.csv`, the broker exports, `banks.json`, `foreign.json`, `rates.json` | what actually happened to the money | the import's parse step | a ledger is append only — a statement uploaded late goes in where its dates put it — and every row carries its statement tag; a snapshot (`holdings_latest.csv`, `banks.json`, `foreign.json`) is replaced and dated by `asof` — the holdings one account at a time, for the accounts the file speaks for, so one broker's file never wipes another's, its previous state living in `archive/` and in `history/`; `rates.json` is only added to, by the import and by the app once a day |
| **history** — `findata/history/`: `imports.json`, `decisions.json`, `filings.json`, the two `*_history.json` | what the world looked like at each update | the import's last step | one record per update, never rewritten — except a `decisions.json` item, which is closed in place (`answer`, `resolved`) when the user answers |
| **declarations** — `findata/register/`: `accounts.json`, `funds.json`, `plan.json`, `rules.json`, `merchants.json`, `senders.json`, `profile.json`, `tasks.json` | how the user chooses to see the money | the user, through `setup` or out loud | edited, with a dated reason beside the value |
| **derived** — `dashboards/`: the page and `figures.md` | what the page shows | `rebuild.py` | overwritten whole, idempotent |

The rules that follow, each with the checker that holds it:

- **One fact lives in one layer.** A copy is allowed only if a checker re-derives it from its
  source every time: the balances in `accounts.json` (D14), the built page and
  `dashboards/figures.md` (T1).
- **No back-edges.** Derived output is never an input: nothing reads `dashboards/` to learn a
  number. The page is the app's screen, and it may change data — but only by asking the app: one
  request to the script that owns the change (the table under *What the chat can change*), which
  writes `findata/` and rebuilds. The page never writes a file itself (S15), and opened from disk
  it is not drawn (DESIGN.md §4). Where the reader is — the open page, the month, a folded
  sidebar — is kept in the page's address and, in the app, in `.firetoad/` (DESIGN.md §4); it is
  no data.
- **Access is by key, never by position.** `accounts.json` `key` is the join; the statement tag
  at the end of a ledger row points at the archive file; `filings.json` and `archive/` name each
  other (T2). Files may move, keys may not.
- **The page opens with its data built in.** Constants are baked in at build time, so the file is
  self-contained — it draws on the website and in a check with nothing running, and opened from
  disk it shows only the line to open it in the app (DESIGN.md §4) — and every change to the data
  is a rebuild. Served by the app, the page takes the same values again
  after a change it made (`GET /api/data`, `rebuild.derive`) and is drawn again where it is.
- **Time is handled per layer**: facts by statement tag, history by update date, declarations by
  `asof` and the reason next to the value; derived has no time but "now".

When something new has to be stored, first ask which layer it belongs to. The answer settles who
writes it, which check guards it and whether the page may read it.

Each account row is placed by five axes — `side`, `role`, `reach`, `value` and, on a liability,
`against` — and each line of the monthly plan is a flow with a `kind`. What each axis and each
kind means, and which total reads it, is FINANCE.md §8a and §8b.

## The monthly import

**Saying "update dashboards" (更新看板, or the older 更新仪表盘) means invoking the `update-dashboard` skill**
(`.claude/skills/update-dashboard/SKILL.md`). The order, the parsing trap in each source and the
report template are all in that file. **Do not work from memory.**

- **The import is one local run: `scripts/update.py . --write`** (2026-09-14). It does every step
  below for every file a parser can read, and prints a summary — never the rows. What reaches you
  is what a program cannot decide: a file it could not name or could not read, a row it could not
  type, a merchant seen for the first time, an e-Transfer with no name on the other side. Those
  are your job; the statements themselves are not, and you do not open one a parser has read.
- **Step 0 is always `preflight.py`** (the run does it first). It names every file in `inbox/`,
  finds byte-identical duplicates, and says how old everything already on hand is. **A file is
  named by what it says, never by its name** (`identify.py` in the update-dashboard scripts,
  1.5.0): the account a statement prints, a broker export's columns, a bank download's `csv`
  map, an OFX file's account ids. The name only breaks a tie the contents leave (one CSV layout
  for two accounts) or names a document nothing can read (a counterparty's ledger). Every door
  uses it — the import, preflight, the panel, `fetch.py`, the setup's reading — and each answer
  is kept in `.firetoad/identified.json` under the file's hash, so a file is read once and the
  panel never reads a PDF itself. It also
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
  reading by eye. The setup reads the same way:
  `setup/scripts/propose.py` drafts the register from the first files dropped, and asks only
  what they cannot say.
- The import day is `profile.json` `importDay`; it appears once per dashboard as `IMPORT_DAY`,
  and every label derives from it.

## What the chat can change, and how

The local app (`python3 app.py`, or the packaged FIRE Toad app) is the second door into this same
folder, and **both doors run the same scripts**: what the dashboard's Settings or the monthly panel
does, a chat does by calling the same script, never by editing a file in its place. One lock file
(`.firetoad.lock`) keeps it to one writer at a time through either door: `update`, `confirm` and
`balance` refuse to write while the app is in the middle of one. While a folder is not set up, the app shows the
setup as screens (`setup/scripts/wizard.py`), the same answers the `setup` skill collects.

| the user wants to | the script | what it will not do |
|---|---|---|
| add an account no file shows, or take out one typed by mistake | `typed_account.py` (setup scripts) — a look first, then `--write` | add a home or a car, or remove an account a file has read (close it instead) |
| set a balance no file carries | `balance.py` (update-dashboard scripts), by register key | an account with a ledger (D7) or a loan (D23) |
| read a balance off a phone screenshot | read by eye, guided by the account's `capture` line, then `balance.py` as above (the app takes a typed balance) | write a number the user has not seen |
| attach the first statement of an account typed at setup | `add_account.py` (setup scripts) `--attach KEY --write` or `--new --write` (an account a broker's file lists is not asked about: the import adds it as a long-term investment and says so — unless it may be one typed by hand: its files wait until the user says, `--same ID=KEY` or `--same ID=new`) | choose for the user |
| take a known account's file of another kind (an OFX download for an account whose statements were PDFs) | `add_account.py --switch --file NAME --write`: that kind from now on; the import reads the file next, as any other | choose for the user |
| take a file out of `inbox/` | `trash.py . "<file>"` — to the computer's Trash | delete for good, or touch `findata/` or `archive/` |
| change the import day, planning spend, take-home, the broker amount or the everyday amount | `setting.py` (the table is `settings.py`, FINANCE.md §8e) | a value outside its row's range (D31) |
| leave a closed month out of comparisons, or count it again | `skip_month.py` (FINANCE.md §3a) | a month the tool leaves out by itself |
| change what an account's money is for | `set_role.py` — a look first, then the write | a debt, a loan or a closed account (FINANCE.md §7) |
| say an account is no longer used, or used again | `close_account.py` — a look first, then the write | — |
| file a merchant into another category | `confirm.py --refile "MERCHANT=Category"` — every purchase of it, in every month; `--write` writes | file one purchase apart from its merchant |
| say an account a broker's file lists is somebody else's money | `not_mine.py` — a look first, then the write | an account no broker's export carries (close it instead), money lent |
| turn AI assist on or off | `ai.py . set` | send anything but merchant strings and category names |

What the app sends over the internet, to whom and on what terms is written only in `PRIVACY.md` /
`PRIVACY.zh.md`.

## Nothing in a dashboard is typed by hand

`rebuild.py` builds the dashboard from `templates/dashboards/` and `findata/`. It compares
without writing by default; `--write` applies, and it is idempotent.

Two checkers hold that line. **T1**: every constant the page is built with is empty in the template, and
`dashboards/` is exactly what the template and `findata/` build — a page edited in place fails.
**T2**: `filings.json` and `archive/` agree about what has ever been filed. So the things an
import has to *write* are all in `findata/`: the `type` column of each ledger, `filings.json`,
the two history files, `imports.json` and `decisions.json`, and the user's reasons in `plan.json`,
`tasks.json` and `accounts.json`.

## The checkers

Two levels are yours; a third, before a release, is the tool's:

| level | when | what |
|---|---|---|
| **① the money** — by itself | after any edit to `findata/` (the `PostToolUse` hook) and at the end of an import | `check_data.py . --money`: the `reconcile` and `rules` findings only. Under a second, **silent when clean** |
| **② check the page** — 检查页面 | when the user says so, and **before saying a change to the page, a template, DESIGN.md, README or the data's shape is done** | `checks.py . --level page`: check_data in full, check_design, check_render (widths, a short window, every kind of user). About 20 seconds |

⚠ Level ② is manual for the user, **not optional for you**: a change to the page is not done
until it has run, and the reply says what it found.

```bash
python3 .claude/skills/workspace-checks/scripts/checks.py . --level page
```

- `check_data.py` — whether the numbers are real. Its output is grouped by what actually failed:
  `reconcile` (balance chains, cross-file totals), `rules` (a repayment is never income, a
  category is one of the fifteen), `build` (is the page
  current with the data, and is it what the template builds), `hygiene` (missing tags, duplicate
  rows, a stale rate, filings without a file). **The category is attached to each finding, not to
  the rule** — "the register contradicts itself" and "the page is stale" are not the same
  severity. `-v` shows what passed.

**Pass the dashboard by name, never `dashboards/*.html`** — a user's workspace may keep other
HTML files there (mock-ups, decision records) that were never meant to follow the spec.

## What has already gone wrong

**A merchant name is not a sentence.** A charge from `LIGHTHOUSE PUBLICATION` was filed as a
Subscription because of the word "PUBLICATION" in it. It was a shop, and the charge was a
notebook. Merchant strings are abbreviated and truncated; they cannot be read for meaning. So:
look the merchant up in `merchants.json` first and reuse a hit — only a miss is a judgement, and
every miss goes in the report for the user to confirm. A question about a miss shows what the rows
say — the days, a rhythm, the day's other charges (`recall.py`) — and orders its buttons by the
user's own habit, never by the name; *Not sure* is an answer, and closes it. And **a subscription is a charge that
repeats**: since 2026-10-29 it is measured from the rows, not filed as a category, so a brand
seen once can never be one, whatever the name suggests and whatever it cost.

## Changing the tool itself

Changing the tool itself — code, the page, the checkers? `.claude/rules/developing.md` comes first.
It loads by itself when you read or edit the tool's code; this file is all a session needs to
look after one person's money. The tool is changed in its repository, not in a workspace's copy,
which the next sync replaces.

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
