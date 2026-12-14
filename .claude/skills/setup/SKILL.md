---
name: setup
description: Turn a fresh clone into this person's own workspace. Reads the first statements the user dropped into inbox/ (if any — with none, the user types the accounts and today's balances), drafts their accounts, monthly files and plan from them, asks only what the files cannot say, then generates the whole of findata/ and rebuilds the dashboard. Use when someone says "set this up", "make it mine", "I just cloned this", or when findata/ still holds the demo data.
---

# setup — make this workspace yours

The demo data belongs to a person who does not exist. This replaces it with the new user's, in
one sitting of about twenty minutes, and proves the result with the same four checkers everything
else here is held to.

**What this does NOT do: invent transactions.** It writes the *structure* — the accounts, the
files that arrive each month, the plan, the rule — and leaves every ledger empty. History arrives
on the first "update dashboards", parsed from real statements. A workspace with no history yet is
a correct state, and every page is built to say so rather than to look broken.

---

## Five steps, said up front

Before the first question, tell the user how long this takes and what the steps are, and then
start every message of the setup with where it is — *Step 2 of 5 · a draft from your files* (in
their language). The first person to set this up could not tell how far along it was and thought
it had stalled (2026-10-28).

| step | what happens | the user does |
|---|---|---|
| 1 · the tools | `ready.py` checks Python and the PDF reader | installs what it names, if anything |
| 2 · a draft from your files | `propose.py` reads `inbox/` | looks at the tables |
| 3 · the questions | `_open`, a few at a time | answers, or skips |
| 4 · your workspace and the first import | scaffold, rebuild, `update.py` | confirms new merchants |
| 5 · the checks, and your page | the four checkers | opens the page |

About twenty minutes with last month's files at hand.

## Step 1 · The tools

```bash
python3 .claude/skills/setup/scripts/ready.py .
```

It says what is installed and the one command for anything missing, and what is in `inbox/`. A
✗ stops setup until it is fixed: without the PDF reader no statement can be read — so a missing
PDF reader stops it only when a PDF is waiting in `inbox/` (the app's wizard says the same,
`wizard.blocking`); a setup with no statement needs none. If `python3`
itself is not found, say so plainly — on a Mac, `xcode-select --install` installs it; elsewhere,
python.org — and wait. Installing is the user's to approve.

## The order: files first, then the questions — and the files are optional

**Ask for last month's files before asking anything else**, and say they are optional. The statements, the broker's holdings
and activities exports, a screenshot of anything held abroad — dropped into `inbox/` with the
banks' own filenames. The files already answer most of the interview: a statement says which
bank, which account, what kind, what it closed at and on which day; a holdings export lists every
account at the broker. The same files are then the first import, so nothing is dropped twice.

Someone who has no files at hand is set up all the same (2026-11-29, the maintainer's decision: setup must not
need a statement): skip to **The interview**, take each account with today's balance, and build.
There is no first import. Every account is `stated` — the user's word — until its first real
statement arrives; the monthly import asks for each typed balance every month (a home's once a
year), and that statement is **attached** to the typed account, never added beside it: `add_account.py`
lists the typed accounts it could be, the user chooses, and `--attach KEY` makes the row the
statement's. Its balance replaces the typed one, and the difference is said.

## Step 2 · Draft from the files

```bash
python3 .claude/skills/setup/scripts/propose.py .            # show the draft
python3 .claude/skills/setup/scripts/propose.py . --write    # save it as findata/register/setup-answers.json
```

It offers every PDF to every parser and keeps the one that reads it (never trusting the filename),
recognises the broker exports by their columns, and drafts the answers file with:

- **the accounts** — bank, product name, kind, number, closing balance and date, and a default
  for what each is for (FHSA and anything named "savings" at the broker: set aside);
- **the monthly files** — the filename pattern (the dropped name with its date taken out), the
  closing day, the parser, where it lands;
- **the plan** — take-home from the pay deposits, each payer measured on its own: its usual
  deposit and how often it arrives (`pay.py`; a bonus is left out and said, and "not sure how
  often" is said when the days cannot tell — ask then), the investing amount from what reached the
  broker last month, an everyday amount from one month of card spending;
- **`_proposed`** — where every drafted value came from;
- **`_open`** — the questions the files cannot answer.

Show the user the draft **as the tables it prints**, then work through `_open` in order, a few
at a time. Each answer goes into the file and its question comes off the list. **The scaffold
refuses to run while `_open` has anything in it** — a draft is not an answer.

What the files typically cannot say, and so `_open` asks: the name to show (the statements carry
the legal name, which may not be the one the user uses), the birth year, whether the table is
right, accounts that sent no file this month, balances the broker's exports do not carry, how
often pay arrives, whether last month's transfers are the standing rule, the everyday amount, fixed
payments and rent after FIRE, the planning spend, the investing buckets, a counterparty
who repays a loan, and anything held abroad.

**A bank's OFX or QFX download** (2026-11-04) is the way in for a bank with no PDF parser:
one standard for every bank, the bank's own balance in it, so it reconciles without asking. The
draft reads every account in the file, its type, currency and balance, and keeps the bank's id for
each as `ofxId`; its `_open` question asks which bank it is and which of the user's accounts each
id is. One file is one document, covering all its accounts. Prefer it to a CSV wherever the bank
offers it (the *Money* or *Quicken* choice).

**A bank's own download (CSV).** A bank with no PDF parser here is read from its transaction
download: TD, Scotiabank, CIBC, Tangerine and Simplii have starting maps; any other bank, EQ among them, is mapped from its first lines (2026-11-03). The draft recognises a
known layout and writes a `csv` map on the document (which column is the date, the description,
the money out and in, the balance); its `_open` question asks the kind of account and the
balance the app shows. A layout it does not recognise is listed as not recognised: show the
user its first two lines with the numbers changed, draft the map, and try it before it goes in
the register —

```bash
python3 .claude/skills/update-dashboard/scripts/parse.py inbox/<file>.csv --parser csv --csv '{"header": true, "date": "Date", "description": "Description", "amount": "Amount"}'
```

— until it reads every row. Never guess a column from its position alone: the first rows have to
read as the user sees them in the banking app.

## Before you write anything

Check whether this workspace is already somebody's:

```bash
python3 .claude/skills/setup/scripts/scaffold.py . --answers /dev/null 2>&1 | head -3
```

The scaffold refuses to run when any ledger already has rows in it. **If it refuses, stop and
ask.** Someone who says "set this up" while holding six months of imported statements means
something else — probably one account added. That is something they say, not a file they edit:
with the new account's statements in `inbox/`,

```bash
python3 .claude/skills/setup/scripts/add_account.py .            # the drafted row
python3 .claude/skills/setup/scripts/add_account.py . --write    # into the register
python3 .claude/skills/update-dashboard/scripts/update.py . --write
```

When the statement may be an account typed at setup, the draft names it (`could be the typed …`)
and `--write` alone refuses: ask the user, then `--attach KEY --write` (the typed row becomes the
statement's, and the import runs and says the difference) or `--new --write`.

The row is drafted by the same code the scaffold uses; show it, fix a name, a kind or what it
feeds with `--name`, `--kind`, `--feeds`, then write it. The import after it is the account's
first, and creates its balance, so net worth moves with it.

---

## Step 3 · The interview

**With a draft from Step 2, this section is the reference for answering `_open`, not a second
round of questions.** Without files, ask in the order below, **a few questions at a time, not all
at once**. Repeat back what you
heard before writing anything. Everything here ends up in `setup-answers.json`; nothing is typed
into HTML.

**How to ask** (2026-11: the question form broke down halfway and the session moved to
chat). A question with two to four answers to pick from — which account a file is, is this
account set aside — goes in the question form, several at once. A question whose answer is a
number or a name — take-home pay, the everyday amount, the year of birth — is asked in chat, a few
at a time, because a form cannot take a typed amount. A question with one possible answer is not a
question: say what was assumed instead. If the user interrupts the form, ask what is left in chat
and do not open the form again in that session.

**A question they skip stays unanswered.** Leave the key out of `setup-answers.json` — never
fill in $0, a typical figure or a birth year to get past it. The scaffold writes it as `null`
and the page says *Not set* wherever it would be shown, so the user sees what is missing
instead of a number that looks like theirs. A value the files suggest (the everyday amount from what
the cards spend) is a draft to confirm, and stays only if they confirm it or say go ahead with
the drafts. When you hand over, name what is still Not set and that saying the number sets it.

### 1 · Who this belongs to

- Their name. It is shown under the FIRE Toad wordmark in the sidebar and in the browser tab;
  FIRE Toad is the product and is not a setting.
- Roughly what year they were born. It is used for the retirement-age arithmetic, nothing else.

### 2 · The accounts

For each one: **institution · what they call it · what kind · last few digits · currency ·
today's balance · what it feeds.** An investment account a holdings export covers takes its
balance from that export alone — so **the Investing pages wait for that import**, and you should
say so when handing over. One no export covers is typed: `src` none, its balance the user's
word, counted in net worth and asked for each month. A balance not known yet is left blank — null,
never 0 — and the monthly import asks for it.

Kinds the tool understands: `Chequing`, `Savings`, `Credit card`, `Investment` (or the
specific `TFSA` / `RRSP` / `FHSA` / `Non-registered` / `Crypto`), `Loan`, `Line of credit`,
`Mortgage`, `Property`.

**Ask what each one is for, not which tag it gets.** Every row carries five axes (FINANCE.md
§8a), and each total on the page reads exactly one of them; the scaffold fills them in from the
kind, so you only have to ask where the default would be wrong:

- `role` — what the money is for: `grow` (invested), `set-aside` (a purpose already — a first
  home, an emergency fund), `buffer` (day-to-day cash), `none` (owned, but neither growing nor
  spent — a home, a car). Default: investment kinds → grow, FHSA → set-aside, cash kinds →
  buffer, Property → none.
- `reach` — how easily it can be touched: `today`, `costs` (RRSP: taxed on the way out),
  `spoken` (set aside), `locked` (property), `abroad` (a foreign account).
- `value` — where the balance comes from, and the scaffold sets it: `export` (a broker file),
  `statement` (a bank statement), `stated` (the user's word — a home, a car, or any account no
  file covers yet). **A stated item needs a date**: ask "what is it worth today, and when did you last look?"
- `against` — a mortgage or a car loan sits on an asset: ask which one. The reach table then
  shows the equity, not the gross.
- `side` is asset or liability, from the kind. A liability has no role and no reach.

`feeds` keeps only the flow words: `Income` (the ledger payroll lands in), `Spending` (a card
whose charges go to spending.csv), `Cash flow`, `Repayments` (a counterparty's ledger).

Ask for **every** account, including the ones they think are boring. "Where is the money" is one
of the two questions this tool exists to answer, and an account nobody listed is invisible.
When the statements move money to or from an account none of them is for, the `missing`
question names it by number (`seen` lists them): a card-only user's chequing account, a USD
account a transfer went to. Each one they say is theirs is an account row like any other, with
the balance they read off the app as its stated balance; one that is not theirs is left out.

### 3 · What arrives each month

For each account that produces a statement: **what the file is called** (a pattern, e.g.
`Visa Statement-7712 <date>.pdf` — the bank's default name, which is how it is recognised) and
**which day it closes**. An account with no monthly statement simply has no document. One export
can cover several accounts (a broker's holdings file usually does): put the document on one of
them and list the others in `alsoCovers`, by name.

Then: **which day of the month they will sit down and import** (the default is the 1st; any day works, and the one that suits them is the right one).

### 4 · The monthly plan

The plan is **flows** (FINANCE.md §8b): each one is a row in `funds.json`, and every number
the page shows is a sum of them.

- Take-home pay per month — the whole paycheque, **before** rent or a mortgage comes out.
- **What is paid every month before anything is chosen**: rent, a mortgage, a car loan, a
  student loan. For each: the name, the amount, **when it ends** if it does (a loan), whether it
  **continues after FIRE** (rent does; a mortgage payment does not; property tax does), and for
  a loan **which liability it repays** (an account from step 2). These go into the interview
  answers as `plan.committed`. A user who pays no rent today but will after FIRE gives the
  figure as `imputedRent`; it becomes a flow that starts at FIRE, which Settings changes later
  (`laterCosts`). D21 looks for each committed
  payment in the ledgers afterwards, so a number nobody actually pays is caught. **One figure
  for several bills** ("about $500 for utilities and subscriptions") is written with
  `estimate: true`: no single payment can match it, so D21 notes it instead of warning every run.
- How much they invest per month — the transfer to the broker.
- Their everyday amount — the guilt-free line. **No category caps**; that is the point of it.
- **Whether retiring early is something they are working toward** — asked once, in plain words.
  Yes or no goes in as `plan.fire` `{"goal": true|false, "asked": "<today>"}`; skipped is left
  out. The FIRE pages show only for yes (for a user already investing, unanswered reads as yes).
- **CPP and OAS, if they know them** — what the government will pay after they retire, not money
  held today. Ask the age each starts first (CPP 60–70, OAS 65–70; they may differ), then what it
  pays a month from then, in today's dollars: CPP from their My Service Canada account's estimate,
  OAS as the full amount × their years in Canada after 18 ÷ 40 (at most 40). They go in as
  `retirement.pensions`: `[{"name":"CPP","monthly":850,"from":65,"asof":"<today>"}]`, with no
  source label (the page names it by the pension). Skipped is left out; the Drawdown page then
  says they are not counted and links to Settings, where the four numbers can be added later.
  Never estimate them.

### 5 · The one investing question

**Ask exactly one thing, and only if they invest:**

> How do you group your holdings, and which group has a target range?

A holding group (a bucket in `rules.json`) is a name plus the tickers in it. Any group may carry a `target` like `[70, 80]`, and
**that is the only thing this tool computes about your strategy**: where each banded group sits
today and how far it has drifted. Everything else an investor believes — which account a holding
belongs in, why they hold a position, when to add — stays prose on the Rules page, judged by
them, because it is a judgement and not an arithmetic fact.

Offer a default if they hesitate, and say plainly that it is a starting point and not advice:

```json
"buckets": [
  {"key":"eq",   "name":"Stocks",         "symbols":["VEQT"],      "target":[70,80]},
  {"key":"fi",   "name":"Bonds and cash", "symbols":["ZAG","CASH"],"target":[20,30]},
  {"key":"rest", "name":"Everything else","catchAll":true}
]
```

Also ask, once: **is any account set aside** — earmarked for a purpose, so it should sit outside
the portfolio entirely? There is no limit on how many holdings: do not ask for one.

**Do not ask about their strategy beyond this.** Do not ask about tiers, tax placement, or
triggers. Those exist on the page for whoever wants to write them, and pushing a stranger's
framework onto a new user is exactly what this file is supposed to prevent.

### 6 · Foreign assets

Do they hold anything in another currency? If not, say so and move on — the module renders itself
away. If they do: the currency, its symbol, the display name they want, and today's rate.

---

## Step 4 · Writing it, and the first import

Put the answers in `findata/register/setup-answers.json` (the shape is at the bottom of this file; Step 1 writes it for you), show
them the summary, and only then:

```bash
python3 .claude/skills/setup/scripts/scaffold.py . --answers findata/register/setup-answers.json --write
python3 .claude/skills/update-dashboard/scripts/rebuild.py . --write
```

Two steps: the scaffold writes `findata/`, the rebuild builds the dashboard from
`templates/dashboards/` and that data — and keeps FINANCE.md's figures table in step. On a fresh
clone the scaffold also clears out the demo user: their ledgers, the statements in `archive/` that
carry one of the demo register's tags (anything else there stays), and their `USER.md`, which
becomes an empty one to fill. The template holds nobody's numbers (lint T1 says so), so the new
user's first view is their own empty workspace.

From this write on the data is theirs, so the scaffold also keeps it off the internet when the
workspace is a git clone: it adds `findata/`, `dashboards/` and `decisions/` to `.gitignore`, and
puts `scripts/guard.py` in the clone's pre-commit hook, which refuses a commit that carries any of
them (or `USER.md`, `inbox/`, `archive/`) while the repository has a remote. Say so in one line.
The demo's own data, with `demo: true`, still commits.

Then, if the draft was made from files, run the first import straight away — the register now
names every file in `inbox/`, so nothing is dropped twice:

```bash
python3 .claude/skills/update-dashboard/scripts/update.py . --write
```

Settle what it hands back the way the `update-dashboard` skill says: the merchants seen for the
first time first (the starter map has a suggestion for the common ones), then anything else.

## Step 5 · Proving it

**This is not optional, and a ✗ here is a bug in the setup, not in the checkers:**

```bash
python3 .claude/skills/workspace-checks/scripts/check_data.py .
python3 .claude/skills/workspace-checks/scripts/check_design.py \
  dashboards/finance_dashboard.html
python3 .claude/skills/workspace-checks/scripts/check_render.py \
  dashboards/finance_dashboard.html
```

`check_render.py` needs playwright and a browser, a large download nothing else uses. Without
them it says so: tell the user that one check was not run, and do not offer the download unless
they ask. Setup is not incomplete for it.

`⚠ page does not fill a screen` is expected while the workspace is empty — there genuinely is
little to show yet. Anything else, fix before handing it over.

## Then tell them what to do next

Three things, in this order:

1. **Next month, say "update dashboards".** The first import is done. (Set up without files?
   The page runs on the balances they typed; each month the import asks for them again, and an
   account's first statement, whenever it comes, is attached to the typed account on their word —
   never added beside it.) Name anything still *Not set*, and that saying the number sets it.
2. **Open the dashboard.** `dashboards/finance_dashboard.html`, in a browser, at least 800px
   wide. Say what their last full month looks like, in the one sentence
   `python3 .claude/skills/setup/scripts/month_sentence.py .` prints, and teach no definition.
3. **Fill in `USER.md`.** The scaffold left an empty one. The three governing documents are the tool's and say nothing about
   anyone; everything that is theirs — which bank does what, the traps their statements have,
   the decisions they make out loud — goes in `USER.md`, which `CLAUDE.md` loads (and, once a
   decision is replaced, its dated record goes in `decisions/`). Write the
   first few lines with them now: their banks and their broker. Their language is not one of
   them: it is the app's (Settings › Language), and the chat goes by it.

---

## The answers file

```json
{
  "user": "Alex Chen",
  "born": 1993,
  "currency": "CAD",
  "importDay": 1,
  "accounts": [
    {"inst":"TD","name":"Everyday Chequing","kind":"Chequing","id":"…4021",
     "balance":4210.55,"asof":"2026-08-31","ledger":"chequing.csv",
     "feeds":"Income, Cash flow, Bank cash",
     "doc":{"file":"Chequing Statement-4021 <date>.pdf","closes":31}},
    {"inst":"Questrade","name":"TFSA","kind":"Investment","id":"…5533",
     "balance":38400,"asof":"2026-09-06","feeds":"Portfolio",
     "doc":{"file":"holdings-<date>.csv"}}
  ],
  "plan": {"takeHome":4200,"invest":900,"everyday":1800,"fire":{"goal":true,"asked":"2026-09-06"}},
  "rules": {
    "buckets": [{"key":"rest","name":"Holdings","catchAll":true}]
  },
  "foreign": null
}
```

`key`, `stmtTag`, `spendTag` and the document keys are derived — do not write them by hand. An
account with no number gets `"id": "—"`, which is why `key` and not `id` is the join everywhere.
