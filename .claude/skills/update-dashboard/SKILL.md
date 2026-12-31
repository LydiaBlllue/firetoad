---
name: update-dashboard
description: Run the monthly data import for this workspace — one local command (update.py) reads inbox/, parses the bank and broker statements, updates findata/, rebuilds the dashboard, archives the originals and appends the update record; you read its summary and settle only what a program cannot. Use whenever the user says "update dashboards" (or 更新看板, or the older 更新仪表盘), drops new statements in inbox/, or asks what changed this month; also on their import day (profile.json `importDay`). Carries the order the steps have to happen in and the trap each source has.
---

# Update the dashboard

This skill is the ORDER. `FINANCE.md` holds the definitions — what counts as income, what is in
the Portfolio, which months are comparable — and they stay there because they are needed whenever
the dashboard is touched, not only at import time. Read both.

Every warning below is here because it already went wrong once. None of them are hypothetical.

---

## The run: one command, then the leftovers

```bash
python3 .claude/skills/update-dashboard/scripts/update.py .            # what would happen
python3 .claude/skills/update-dashboard/scripts/update.py . --write    # do it
```

Since 2026-09-14 the steps below are what `update.py` does, in that order, for every file a
parser can read: it names the files (Step 0), parses and reconciles each statement (1), files the
purchases by merchant (2), writes the ledgers, `spending.csv`, `banks.json` and the register's
copies (3), rebuilds the page (4), runs the checkers (5), archives the originals (6) and appends
the update record and the queue of decisions (7). It prints a summary and nothing else — not the
rows. **Read the summary, not the statements.** What it hands back is the whole of your job:

- **A file it stopped on.** A name it could not match to the register: ask the user, never
  guess. (A PDF whose name says nothing — an RBC download arrives as `20260819.pdf` — is first
  offered to every parser, and the one that reads it and reconciles names it by the account the
  statement itself prints; only a file no parser can place stops the run.)
- **A file it held** (`held in inbox/`, 1.4.0): a statement that does not meet the one beside it
  (the balances differ and the dates touch or overlap), one that differs from what is recorded
  for its period or from another file of the same period in the batch, a transcription that does
  not add up, an identical pair named as two documents. Only that file stays in `inbox/`; everything else was
  written. Say which and why; once it is fixed, drop it again and it goes into its place.
- **A gap** (`gap:` lines, 1.4.0): two statements of one account whose balances differ with more
  than 7 days between them. Both are filed, the months between are left out of comparisons, and
  the user is asked whether the missing statement can be downloaded (`confirm.py --set
  id:N=Download` or `=Unavailable`), at every import until it arrives or is *Unavailable*. Do not bridge a gap by hand: a statement uploaded later,
  in any order, closes it (FINANCE.md §4a).
- **An OFX or QFX download** is named by the account ids inside it (the register's `ofxId`), never
  by its name: every bank's arrives as `statement.ofx`. It carries the bank's balance, so it is
  held to it on its own: a ledger's rows have to join its last balance, a card or balance-only
  account has to land on the bank's figure. A file whose ids the register does not know yet stops
  the run: setup (or `ofxId` on the account) adds them. Ask the user to download a **date range**,
  not "since last download": the bank moves that mark with every download, a CSV included.
- **A bank's own download (CSV) with no running balance** (held, with `--balance` in its line): ask the
  user for the balance their banking app shows for that account today, then run again with
  `--balance "<account key>=<amount>"` (a card's balance as the app shows it, a positive number).
  The last balance known plus every new row has to land on it, or nothing is written. A download
  that repeats rows already in the books is fine: those rows are left out by themselves.
- **A file to read by hand** (`by hand:` lines): a statement that does not reconcile, a layout no
  parser knows (2026-09-15: no new parsers for now — a bank without one is read this way), a
  screenshot of an account held abroad. A statement you read is only **transcribed**, never
  written by you: put its rows and the totals it prints into a JSON list and run the command
  again with `--hand rows.json`. One entry per file —
  `{"file": "<inbox name>", "doc": "<documents[].key>", "account": "<digits the statement
  prints>", "period": {"from", "to"}, "opening", "closing", "rows": [{"date", "description",
  "amount", "balance"}], "totals": {"deducted"/"added" or "purchases"/"credits"}}` — amounts
  signed the ledger's way (money out negative), balances as printed. The script holds the
  transcription to the same reconciliation as a parser: the chain from opening to closing, the
  debits and credits against the printed totals; what does not add up is refused and named,
  and nothing is written. Then it files the rows the way it files everything else. A
  screenshot has no rows: read the balance off it yourself, guided by the register's `capture`
  line (which app, which page, which figure), say it to the user, and write it with
  `scripts/balance.py . <account key> <amount> --asof <date> --write`, never by editing
  `foreign.json` or `banks.json` by hand (2026-11-06; the local app's panel takes the balance typed, and reads no screenshot).
  A picture in `inbox/` is no document's (2026-12-18): the import stops on it as a file nothing
  names, so take it out of `inbox/` once its balance is written.
- **A row it could not type** (`untyped:` lines): fill the ledger's `type` and `label` for that
  row; D22 points at it until you do.
- **A card credit it could not place** (`credit not filed:` lines). A refund that gives back an
  earlier purchase on the same card — or a fee or interest credit, which gives back a charge
  the card made — is filed by itself as a negative row in that purchase's category (FINANCE.md
  §3c) and named in `judged`. What is left points at nothing the books hold: cash back, a refund
  of a purchase made before the books begin. Ask the user; if it is a refund, add the negative
  row by hand the same way — D24 refuses one that gives back nothing.
- **What it asked** (`?` lines): a merchant seen for the first time, filed as Other meanwhile —
  or, for a common chain, as the starter map suggests (`setup/data/starter_merchants.json`; the
  workspace's own `merchants.json` always wins over it); an e-Transfer with no name on the other side. Each is already a row in `decisions.json`.
  **Put them to the user as one table, not one question each:**
  `python3 .claude/skills/update-dashboard/scripts/confirm.py .` prints them numbered, with what
  each was filed as. The user answers in one breath — "all fine", or "3 is Shopping, the rest
  are fine" — and `confirm.py . --write --ok --set 3=Shopping` applies it: `merchants.json`, every
  `spending.csv` row of that merchant, the item closed in `decisions.json`, the page rebuilt. A
  transfer is confirmed there only as it was assumed; changing one is the ledger's `type` column.
  Money out that was lent to someone is answered `--set 3="Lent|<who>"`: the row is typed `Lent`
  and the borrower's loan is found by that name, or made (`confirm.lend`).
- **The record.** It has appended one to `imports.json` — `files`, `changed`, `noticed`,
  `judged`, `asked`, `seconds` — and the report to the user is that record read out. Add to it what you
  decided by hand; never write the report in the chat first.

One step goes online: after the write, `prices.py` fetches the benchmark `rules.json` names
(its adjusted close) into `findata/ledgers/prices.json`, for the Performance page — only when the
prices stop short of the newest snapshot — and then `rates.py` brings `findata/ledgers/rates.json`
up to today: the Bank of Canada's daily rate for every currency the workspace holds, and the
benchmark's (the app does the same once a day when it opens). Nothing about the user is sent,
only a ticker, currency codes and dates. A failed fetch is said in the summary and the import goes
on; D27 then says how far the prices fall short. The same script keeps
`findata/ledgers/returns.json` — a year a row of returns since 1928 and US inflation, for the
Drawdown page's backtest — and fetches it only when a new year has closed; D28 checks it.

A `--write` run ends with the checkers and reseeds the preflight fingerprint. Exit 1 means it
stopped before writing, or failed while writing and put everything back; 2 means it wrote and a
checker found something — fix that before saying the update is done; 3 means pypdf is missing
and every file is read by hand this month.

**A write is all or nothing.** The run copies `findata/` to `.undo/` first; if it fails partway,
`findata/` and `inbox/` come back exactly as they were, and it says so. **Never take a torn run
apart by hand** (2026-10-25 had to). The copy is dropped once the run finishes: there is no undo
of a finished run.

**The questions come before the write** (2026-12-10). The run without `--write` (the look) also
returns `questions`: the import written into a temporary copy of `findata/` and `confirm.py`'s
table read from there, each row with a `key`. Settle them with the user first, then write the
answers in the same run — `update.py . --write --set key:<key>=<answer> --ok` (or a row number,
as confirm.py takes it); `--ok` confirms what was not answered as it is filed, never taking an AI
suggestion. An answer refused takes the whole write back. A file the user did not mean to import
is taken out before the write (`trash.py`), not undone after it.

---

## What the run does, step by step — and what to do when it hands a file back

## Step 0 — Preflight, and do not skip it

```bash
python3 .claude/skills/update-dashboard/scripts/preflight.py .
```

It names every file in `inbox/` by what the file says (`identify.py`: the account a statement
prints, a broker export's columns, a bank download's layout — the filename only breaks a tie),
says which `findata/` file each one feeds, finds byte-identical
pairs, and prints how old everything already on hand is. For a CSV export it also says when the
columns differ from the last one in `archive/` — a broker changes its export without notice; a
column gone is left blank, a new one stops the import until the ledger has a place for it. A
PDF needs no such line: its parser reconciles against the totals it prints, and a layout it
does not know fails that check.

**Anything it cannot name stops the run.** Ask the user, and keep the answer:
`identify.py . --choose "<file>" doc:<KEY>` (a file that should not be there at all: `trash.py . "<file>"`, which moves it to the computer's Trash) — the panel
asks the same question and keeps it the same way. A file nobody can name may be the first
statement of an account the user typed at setup (2026-11-29): `add_account.py .` lists the typed
accounts it could be, the user says which — or that it is a new account — and
`add_account.py . --attach KEY --write` (or `--new --write`) does it; never choose for them. An
attached statement's balance replaces the typed one, older or not, and the difference is said.
A broker's file may list an investment account the user typed by hand (2026-12-27): the run holds
every file that lists it and names the typed accounts it could be. Ask the user, then
`add_account.py . --same ID=KEY`, or `--same ID=new`, and run again.
Never infer an account from a filename: `identify.py` names a file by what it says.

It fingerprints **both `inbox/` and `findata/`** by content hash. Two different things move
under a long run, and they fail differently:

- **`inbox/`** — a file *arrives*. On 2026-09-06 nine statements finished syncing from iCloud
  after the inbox had been read, and were noticed only once the holdings work was done.
- **`findata/`** — a file you already *read* changes while you are still reasoning about it. On
  2026-09-08 `foreign.json` changed its total and named a bank that had been "unconfirmed",
  in the middle of two hours of work built on the old numbers. Nothing was
  overwritten and no write failed. What expired was the picture the conclusions came from — and
  that cannot be grepped for, because the file is right, the write is right, and only the copy
  in your head is out of date.

**So verify before every write, and reseed after every write of your own:**

```bash
python3 .claude/skills/update-dashboard/scripts/preflight.py . --verify   # before writing
python3 .claude/skills/update-dashboard/scripts/preflight.py . --reseed   # after you write
```

`--verify` costs one line (~30 tokens) when nothing moved. When `findata/` has moved it says so
and stops: re-read those files, and re-check any number already quoted from them. When the change
was yours, `--reseed` makes your own writes the new baseline.

---

## Step 1 — Parse, one source at a time

**Run the parser first; read by hand only what it refuses.** Every bank document in
`accounts.json` names its parser (`documents[].parser`: `rbc_banking`, `rbc_visa`,
`bmo_banking`, `bmo_mastercard` — the modules in this skill's `parsers/`). For each file
preflight named:

```bash
python3 .claude/skills/update-dashboard/scripts/parse.py "<file>" --doc "<documents[].key>" --json
```

Exit 0: the rows are in the JSON, already signed the ledger's way, dated with the right year,
with a running balance, **and they reconcile** the way the document's `reconcile` says — use
them as they are, and go on to Step 2. Exit 1: the file was read but does not reconcile, or is
a layout the parser does not know — the message says which; read that one file by hand, and
say so in the report (`judged`). Exit 3: pypdf is not installed; everything is read by hand
this month, and the report says so. **A parser that reconciles is trusted over a reading by
eye; a reading by eye is never written over a parser that reconciled.** The parser reads the
account from the statement's own text, not from the filename — which is how a `-2` file that
was really the other account gets caught.

Each source has a reconciliation that must pass before its data is allowed into `findata/`.
Which file it lands in and what has to balance are on its entry in `findata/register/accounts.json`
(`documents[].into` and `documents[].reconcile`) — read them there, per document, rather
than from a table here. The table that used to sit in this spot is why: it was written out
by hand, so it never grew a row for one USD savings account and would not have grown one for
the next card either. Lint **D14** fails when a document declares no `into`/`reconcile`, and
when an account nothing delivers is left unexplained.

**The two suffix rules point opposite ways, and getting them backwards is destructive:**

- **At one bank a `-2` is a different ACCOUNT**: its chequing and savings statements arrive as
  `<Month D, YYYY>.pdf` and `<Month D, YYYY>-2.pdf` in the same batch, and deleting the `-2`
  file deletes a ledger. `accounts.json` says which documents share a filename pattern.
- **At another bank a `-2` is a byte-identical DUPLICATE.** On the user's word, take it out
  with `trash.py . "<file>"` (to the computer's Trash, never for good). Preflight decides by
  hashing, never by trusting the name: an identical pair that classifies as two documents means
  one of them never arrived; a pair that classifies as one is a copy.

The user's own banks, and what each one does, are in `USER.md`.

**Three more that have already caused a wrong number:**

- Debit-card purchases on a chequing statement are spending. They stay in that account's ledger
  for the balance chain **and** get a second row in `spending.csv` carrying that account's
  `spendTag`. Writing only one of the two either breaks the chain or loses the expense.
- A named sender answered once is a rule in `senders.json` (2026-11-07): the import types the
  next e-Transfer from them by it and asks nothing; the question comes only for a sender nobody
  has answered for, or a statement that prints no name. Answering through `confirm.py` writes
  the rule; to change your mind, change the line.
- Before typing any e-Transfer credit as income, check the sender against the counterparty
  ledger (the register document that carries `counterparty` — someone repaying a loan). A repayment counted as income once
  inflated both income and the savings rate by thousands; lint **D10** now checks every match.

---

## Step 2 — Categorise

1. **Look up `merchants.json` first.** A hit is reused, not re-judged.
2. A miss is a **new merchant** — it must appear in the report for the user to confirm.
3. **Subscription is not a category** (2026-10-29). File a merchant by what it sells; whether
   its charge repeats is measured by the build (FINANCE.md §3a). A chequing row that is spending (rent, a bill, a payment, cash, a fee) is written to
   spending.csv by the import itself.
4. Merchant strings are truncated and abbreviated. They are not sentences and cannot be read as
   ones.

---

## Step 3 — Write `findata/`, including the copies

`--verify` first. Then ledgers and JSON, then the file that holds **copies** of numbers
owned elsewhere:

- `accounts.json` — every `balance` / `asof`. Lint **D14** re-derives all of them from
  `banks.json`, `holdings_latest.csv` and `foreign.json` and fails on drift.

A new account or a new statement means **one** edit: a row in `accounts`, and a row in
`documents` if it produces a file. Every constant the page reads about it is derived at rebuild
(T1).

Then `--reseed`, so the dashboard rebuild in Step 4 is checked against what you just wrote rather
than against what was there this morning.

---

## Step 4 — Rebuild the dashboard

`--verify` again first, then:

```bash
python3 .claude/skills/update-dashboard/scripts/rebuild.py .          # what would change
python3 .claude/skills/update-dashboard/scripts/rebuild.py . --write  # apply
```

It builds **the dashboard from `templates/dashboards/` + `findata/`**, every constant
included — there is nothing in a dashboard that is typed by hand any more, and lint **T1** fails
if a page is edited in place instead of rebuilt. Which constants it owns lives in the script, not
here, so it cannot go stale the way a written checklist does.

One thing about how it works, because it matters when reading its output: it rounds the
**components** once and builds every total from those, because rounding each part and rounding
the sum are not the same thing — the first version put the two net-worth cuts $1 apart, which
DESIGN.md §4 forbids. That invariant is asserted inside the script.

**What the import step therefore has to WRITE into `findata/`, because a program cannot see it:**

| file | what the import writes |
|---|---|
| each ledger's `type` / `label` columns | the classification of every row (Payroll / Transfer / Repayment / Bill / Government / Cash / Fee …) and a readable label when the bank's description is not one |
| `filings.json` | the month each archived document covers, keyed by `documents[].key` — written in Step 6, checked against `archive/` by lint **T2** |
| `networth_history.json` | one point when the holdings export reaches a new month |
| `investment_history.json` | one snapshot per import: the whole portfolio, and the accounts a holdings file measured (`tracked.py`) |
| `imports.json` | this update's record: the files, what changed, what was noticed, what was decided without asking, what the user was asked — the report in Step 7 is this record |
| `decisions.json` | every item the user still has to confirm (a new merchant, a defaulted e-Transfer, an unnamed file) with the default applied meanwhile, and the answers to earlier ones |
| `plan.json` `skipMonths` · `tasks.json` · `accounts.json` `gaps` / `missing` | reasons and decisions the user gives out loud |

Then `--reseed`.

## Step 5 — Check

The import already ended with the money checks (`check_data.py . --money`): its summary lists
anything they found. Nothing else runs by itself (2026-11-05). When this import changed the
data's shape — a new account, a new document, a new kind of row — run the page level too, and say
what it found:

```bash
python3 .claude/skills/workspace-checks/scripts/checks.py . --level page
```

That is check_data in full, check_design, and check_render, which drives headless Chromium
(Playwright): each page at 800 / 1120 / 1440 / 1760 px, the sidebar in a short window, and the
page drawn for every kind of user. About 20 seconds.

One thing worth knowing before trusting it: **it measures the chart's painted width, not its
element box.** With a fixed height and `preserveAspectRatio`, the `<svg>` still stretches to full
width while the drawing inside is scaled to the height and centred — the box grows from 794px to
1434px and the picture stays at 638px. The first version of this check compared bounding rects and
called that healthy. It now compares `viewBox width x getScreenCTM().a`.

Open a browser yourself only when you changed how something *looks* and want to see it — and
open it through the app (`python3 app.py`): a page opened from disk shows only the line to open
it there (DESIGN.md §4).

---

## Step 6 — Archive

`archive/YYYYMMDD_<source tag>_<original filename>`, and add ` (redrop)` when the same statement
is dropped again.

The tag for each document is in `findata/register/accounts.json` (`documents[].tags`) — not written out
here, because the copy that used to live in this file lost three foreign-account tags within a day of being
written. Lint **D14** checks the declared tags against what `archive/` actually contains.

Keep the original filename after the tag — it carries the statement date.

---

## Step 7 — Record, then report

The report is not written in the chat first. It is **one record appended to
`findata/history/imports.json`** — `update.py` appends it, with what it filed, changed, noticed, judged
and asked; you add what you settled by hand — and the message to the user is that record read
out. Six parts, in this order — the six keys of the record:

1. **`changed`** — net worth: label, from, to. Since 2026-12-10 nothing else: a month's
   spending before → after grew because a statement filled in more of the month, not because
   more was spent, and cash to invest and the number of holdings are the Investing pages' to say.
2. **`asked`** — new merchants and anything else that needs the user's word. With a fund in
   `funds.json` `funds`, ask once whether what is set aside in it changed; an answer restates
   `saved` (amount and `asof`), and no answer leaves it as it was. Each one is ALSO a
   row in `findata/history/decisions.json` (`status: open`, the `default` applied meanwhile, the `source`
   statement and line it came from); the page header counts them until the user answers.
3. **`noticed`** — what asks something of the user: pay-yourself-first kept or not; the
   purchases of the newest month every source has reported in full (`usual.cov_end`, the page's
   rule — never a month a card has only half reported) against the everyday; cash to invest
   only when it is outside its band; money moved to an account the register does not have; the
   register's own gaps. Each with `sev` ok / warn / bad. A statement to fetch is the
   import page's to say, not this list's. This is the story of the update; the Investing page computes
   today's status itself and never shows these sentences.
4. **`judged`** — every default applied and every ambiguity resolved without asking.
5. **`seconds`** — written by the run itself: how long reading, writing, prices and the history
   took, so one import can be compared with another. The summary also prints rebuild and the
   checks. Tokens are not the script's to count; the app's usage view has them.
6. **`files`** — what came in, named the way the user knows them ("MasterCard statement to
   Aug 20"), not by filename.

**Every sentence in the record reaches the page.** Write it the way DESIGN.md §5b says: about the
user's money, never about the tool — no "I", no rule numbers, no file names, no checker names;
a warning ends with what the user can do. When the user answers an item, write `answer` and
`resolved` on its row in `decisions.json` and apply the answer where it belongs
(`merchants.json`, the ledger's `type` column).

Then update the register's `documents[]` if what the user is expected to drop has changed;
the Accounts page reads what arrives each month from there.

---

## Where things live

`FINANCE.md` the money logic and its definitions · `DESIGN.md` how it looks · `CLAUDE.md` the
data, its layers and the chat's scripts · `findata/` the only source of truth · `.claude/skills/workspace-checks/` the
checkers.
