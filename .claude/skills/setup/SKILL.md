---
name: setup
description: Turn a fresh clone into this person's own workspace — the app's setup wizard, asked in chat. Reads the first statements the user dropped into inbox/ (if any — with none, the user types the accounts and today's balances), asks the same screens in the same order as the app (wizard.py), plus the few things only the chat can set (money abroad, holding groups, someone repaying a loan, a bank download no map reads), then builds findata/, the dashboard and the first import through the same code. Use when someone says "set this up", "make it mine", "I just cloned this", or when findata/ still holds the demo data.
---

# setup — make this workspace yours

The demo data belongs to a person who does not exist. This replaces it with the new user's, in
one sitting of about twenty minutes, and proves the result with the same checkers everything
else here is held to.

**There is one setup, and it is the app's** (2026-12-14). The app draws it as screens; this skill
asks the same screens in chat, in the same order, from the same command, and builds through the
same command — `setup/scripts/wizard.py`. So what the setup asks, and what an answer becomes,
is decided in one place: when the wizard changes, this chat follows without an edit here. Never
ask a question the wizard does not, except the four in *What only the chat sets*.

**What this does NOT do: invent transactions.** It writes the *structure* — the accounts, the
files that arrive each month, the plan, the rule — and leaves every ledger empty. History arrives
with the first import, parsed from real statements. A workspace with no history yet is a correct
state, and every page is built to say so rather than to look broken.

---

## The steps, said up front

Before the first question, tell the user how long this takes and what the steps are, and start
every message of the setup with where it is — *Step 3 of 7 · Monthly income* (in their
language). The first person to set this up could not tell how far along it was and thought it had
stalled (2026-10-28). The steps are the app's rail:

| step | the wizard's screen | what it asks |
|---|---|---|
| 1 | Your details | the name to show (required; the statements suggest one) and the year of birth (optional) |
| 2 | Files and accounts | the files, then each account they give: what it is for, its name, a balance the files do not carry, a bank's CSV currency, an OFX file's bank, *not mine* for an account on someone's export; and any account the files do not show, typed with today's balance |
| 3 | Monthly income | each payer: the deposit and how often it comes, and the pay stub if there is one |
| 4 | Monthly spending | the everyday amount and what goes to the broker each month |
| 5 | Goal | whether to see when the investments could pay for the spending (Yes / No / Not now); with yes, the planning spend, costs that start once work stops, and the government pensions |
| 6 | Build | the answers read back, then the build |
| 7 | Categorize | what the first import could not decide |

About twenty minutes with last month's files at hand.

## Step 0 · What the wizard sees

```bash
python3 .claude/skills/setup/scripts/wizard.py . --json
```

It returns everything the screens are drawn from:

- `ready` and `blocking` — what stops the setup before the first screen. A missing PDF reader
  stops it only when a PDF is waiting in `inbox/`; a setup with no statement needs none. Say the
  one command `ready` names and wait; installing is the user's to approve. If `python3` itself is
  not found, say so plainly — on a Mac, `xcode-select --install`; elsewhere, python.org.
- `demo` — false means this folder is already somebody's: see *An account added later*, and stop.
- `files` — what is in `inbox/`; `draft` — propose.py's draft from them; `screens` — each
  screen's suggestions and its question, `ask`, in the words the files allow.

**Ask for last month's files before anything else**, and say they are optional: the statements,
the broker's holdings and activities exports, pay stubs, a screenshot of anything held abroad,
dropped into `inbox/` with the banks' own filenames. The files answer most of the questions, and
the same files are then the first import, so nothing is dropped twice. Someone with no files is
set up all the same (2026-11-29, the maintainer: setup must not need a statement): the accounts
are typed with today's balances, each one `stated` until its first statement arrives and is
attached to it (`add_account.py --attach`). Run `wizard.py . --json` again after files arrive.

## Steps 1–5 · The screens, in chat

Go through `screens` in the order of the table, one screen at a time. Put each screen's `ask` to
the user in their language, with its `suggest` as the answer offered; show the draft's accounts
as a table. Repeat back what you heard before moving on.

**How to ask** (2026-11: the question form broke down halfway and the session moved to chat). A
question with two to four answers to pick from — what an account is for, the goal — goes in the
question form, several at once. A number or a name — a deposit, the everyday amount, the year of
birth — is asked in chat, because a form cannot take a typed amount. A question with one possible
answer is not a question: say what was assumed instead. If the user interrupts the form, ask
what is left in chat and do not open the form again in that session.

**A question they skip stays unanswered.** Leave the key out of the answers — never fill in $0, a
typical figure or a birth year to get past it. The page then says *Not set* where it would be
shown. A value the files suggest is a draft to confirm, and stays only if they confirm it or say
go ahead with the drafts. The one exception is the wizard's own: the goal skipped is *Not now*,
written down (`merge` does it). When you hand over, name what is still *Not set*.

Collect the answers in the wizard's shape (`wizard.merge` reads it; the app sends the same):

```json
{
  "user": "Alex Chen",
  "born": 1993,
  "accounts": [{"i": 0, "role": "buffer"}, {"i": 2, "role": "not-mine"}, {"i": 3, "balance": "1200", "asof": "2026-12-14"}],
  "added": [{"inst": "EQ Bank", "name": "Savings", "kind": "Savings", "balance": "5400", "role": "set-aside"}],
  "ofx": {"Download.ofx": "Tangerine"},
  "money": {"pay": [{"per": 2100, "every": "2weeks"}], "everyday": 1800, "invest": 900,
            "planBase": 3200, "imputedRent": 1500,
            "pensions": [{"name": "CPP", "monthly": 850, "from": 65}]},
  "goal": "yes"
}
```

`accounts[].i` is the row's index in `screens.accounts.rows`; the roles are `screens.accounts.roles`
(and `not-mine` for a row with `canDisown`); `pay` follows the draft's payers, in order, with
`every` one of `screens.money.takeHome.often`. With no payer, `money.takeHome` is the month's income.

## What only the chat sets

The app has no place for these (2026-12-08, the maintainer asked whether they can be set later;
the app cannot), so the chat asks them after the screens, only where they apply. The draft's
`_open` has a question for each one the files suggest. They go into the same answers, and
`wizard.merge` carries them into the answers file as given.

- **Money abroad.** If they hold anything in another currency: the currency, its symbol, the
  name to show and today's rate, and each account's bank, name and value —
  `"foreign": {"currency": "CNY", "symbol": "¥", "label": "China", "cadPerUnit": 0.19, "accounts": [{"inst": "ICBC", "name": "Savings", "type": "cash", "value": 52000}]}`
  (`type` is `cash`, `bond_fund` or `equity_fund`; the total is worked out, never typed).
  If not, say so and move on — the page draws itself without it.
- **Holding groups — the one investing question**, only if they invest: *How do you group your
  holdings, and which group has a target range?* A group is a name and its tickers; a `target`
  like `[70, 80]` is the only thing this tool computes about a strategy. Offer a starting point
  if they hesitate, and say it is not advice —
  `"rules": {"buckets": [{"key": "eq", "name": "Stocks", "symbols": ["VEQT"], "target": [70, 80]}, {"key": "rest", "name": "Everything else", "catchAll": true}]}`.
  Ask nothing else about strategy: no tiers, no tax placement, no triggers.
- **Someone repaying a loan**, when e-Transfers come in from one person (`_open` `counterparty`):
  who, and the ledger their payments go to — `"counterparty": {"name": "Sam", "ledger": "sam.csv"}`.
- **A bank download no map reads.** TD, Scotiabank, CIBC, Tangerine and Simplii have maps; a
  layout the draft does not recognise is listed as not recognised. Show the user its first two
  lines with the numbers changed, draft the map, and try it until it reads every row —

  ```bash
  python3 .claude/skills/update-dashboard/scripts/parse.py inbox/<file>.csv --parser csv --csv '{"header": true, "date": "Date", "description": "Description", "amount": "Amount"}'
  ```

  — then add the account with its document: an `added` row carrying
  `"doc": {"file": "<the bank's filename with the date as <date>>", "parser": "csv", "csv": {…}}`
  and its `"cur"`. Never guess a column from its position alone. An OFX or QFX download, where
  the bank offers one, needs none of this: prefer it.

An `added` row may also carry `cur`, `src` (`"foreign.json"` for an account abroad), `ledger`,
`feeds`, `against` (the asset a debt sits on) and `id`; an `accounts` row may carry `against`.

## Step 6 · Build

Read the answers back as the wizard's Build screen does — name, accounts, income, spending, the
goal — then look before writing:

```bash
python3 .claude/skills/setup/scripts/wizard.py . --apply .firetoad/setup-chat.json          # the look
python3 .claude/skills/setup/scripts/wizard.py . --apply .firetoad/setup-chat.json --write  # the build
```

The answers go in a file of their own in `.firetoad/`, as in the commands above (make the folder
if it is not there; never in `inbox/`, which is imported); the build writes
`findata/register/setup-answers.json` itself. The build is the scaffold, the rebuild and, with
files, the first import, in one run; a refusal is said in words (`refused`), and nothing is
written. On a fresh clone the scaffold also clears out the demo user — their ledgers, the
statements in `archive/` with a demo tag, and their `USER.md`, which becomes an empty one.

From this write on the data is theirs, so in a git clone the scaffold keeps it off the internet:
`findata/`, `dashboards/` and `decisions/` go into `.gitignore`, and `scripts/guard.py` into the
pre-commit hook, which refuses a commit carrying any of them (or `USER.md`, `inbox/`, `archive/`)
while the repository has a remote. Say so in one line. Say the import day in another: the build
works it out, the day after the last statement closes, and prints it; Settings changes it.

## Step 7 · Categorize

What the first import could not decide — the merchants seen for the first time first (the
starter map has a suggestion for the common ones), then anything else — is settled the way the
`update-dashboard` skill says.

## Proving it

**This is not optional, and a ✗ here is a bug in the setup, not in the checkers:**

```bash
python3 .claude/skills/workspace-checks/scripts/check_data.py .
python3 .claude/skills/workspace-checks/scripts/check_design.py dashboards/finance_dashboard.html
python3 .claude/skills/workspace-checks/scripts/check_render.py dashboards/finance_dashboard.html
```

`check_render.py` needs playwright and a browser, a large download nothing else uses. Without
them it says so: tell the user that one check was not run, and do not offer the download unless
they ask. `⚠ page does not fill a screen` is expected while the workspace is empty. Anything else,
fix before handing it over.

## Then tell them what to do next

1. **Next month, say "update dashboards"** (or import in the app). Set up without files? The page
   runs on the balances they typed; each month the import asks for them again, and an account's
   first statement is attached to the typed account on their word, never added beside it. Name
   anything still *Not set*, and that saying the number sets it.
2. **Open the dashboard in the app** (`python3 app.py`, or the FIRE Toad app), at least 800px
   wide: opened from disk, the page shows only the line to open it there.
   Say what their last full month looks like, in the one sentence
   `python3 .claude/skills/setup/scripts/month_sentence.py .` prints, and teach no definition.
3. **Fill in `USER.md`.** The scaffold left an empty one. Everything that is theirs — which bank
   does what, the traps their statements have, the decisions they make out loud — goes there,
   and `CLAUDE.md` loads it. Write the first few lines with them now: their banks and their
   broker. Their language is not one of them: it is the app's (Settings › Language), and the chat
   goes by it.

## An account added later

When `demo` is false, the workspace is already somebody's and the wizard does not run over it.
Someone who says "set this up" while holding months of imported statements means something
else — probably one account added. With the new account's statements in `inbox/`:

```bash
python3 .claude/skills/setup/scripts/add_account.py .            # the drafted row
python3 .claude/skills/setup/scripts/add_account.py . --write    # into the register
python3 .claude/skills/update-dashboard/scripts/update.py . --write
```

When the statement may be an account typed at setup, the draft names it (`could be the typed …`)
and `--write` alone refuses: ask the user, then `--attach KEY --write` (the typed row becomes the
statement's, and the import says the difference) or `--new --write`. Fix a name, a kind or what
it feeds with `--name`, `--kind`, `--feeds` before writing. The import after it is the account's
first, and creates its balance, so net worth moves with it.
