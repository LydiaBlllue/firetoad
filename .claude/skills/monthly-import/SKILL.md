---
name: monthly-import
description: The monthly import as taps instead of typing — draw a panel of everything the user has to bring this month (bank statements, broker exports, phone screenshots, balances no file carries, open questions), each with the one button that moves it forward, then run fetch-statements and update-dashboard behind those buttons and draw the panel again after every step. Use when the user says "start the monthly import", 开始月度导入, 月度导入, "what do I still need to bring", or on the import day (profile.json `importDay`).
---

# Monthly import

The user should be able to do a whole month by tapping. This skill is the order and the panel;
the work is done by the two skills underneath it — `fetch-statements` (downloads) and
`update-dashboard` (the import). Read neither from memory; invoke them when a button says so.

Everything on the panel comes from one command:

```bash
python3 .claude/skills/monthly-import/scripts/status.py --json
```

Rows exist because the register has a document or an account for them; their state comes from
`filings.json`, each account's `asof`, and what is waiting in inbox/. **Never add, drop or rename
a row by hand** — if the panel is wrong, the register is, and that is what to fix.

## The order

1. **Run `status.py --json` and draw the panel** (below). Say nothing else but one line: how many
   things are left for the user, and the one to do first.
2. **Wait for a tap.** Each button sends a prompt; do what the table says, then run `status.py`
   again and **draw the panel again** — the user should always be looking at the current state,
   never at a list in the scrollback.
3. When nothing on the panel is `todo` (or the user taps *Import what's here*), invoke
   `update-dashboard` for **the look only**: `update.py . --json` without `--write`. Nothing is
   written; the summary carries `questions`, each with its `key`. Draw the **questions card** from
   them. The questions come before the write (2026-12-10), as on the app's panel.
4. *Save answers* writes the import and the answers in one run:
   `update.py . --write --set key:<key>=<answer> … --ok`. `--ok` confirms what was not answered as
   it is filed. An answer refused takes the whole write back: say which, and draw the card again.
5. After the write, draw the **result card**: the import record's `changed` and `noticed`, read
   from the newest entry in `imports.json`. That is the report.

Anything `unnamed` (a file nothing can name by its contents) is drawn first, in red, and
**stops the run**: ask which account it is and keep the answer with
`identify.py . --choose "<file>" doc:<KEY>`, or, when the user says it should not be there,
take it out with `trash.py . "<file>"` (update-dashboard scripts; it goes to the computer's
Trash). `pending` files are not read yet — run `status.py` again in a moment. Never infer an
account from a filename.

## What each button does

| Button | What it sends | What you do |
|---|---|---|
| a bank row: *Signed in* | that bank, signed in | invoke `fetch-statements` for that bank (it lists, asks once, downloads, collects) |
| a bank row: *Open sign-in* | open that bank | open the bank's sign-in page in Chrome (the bank notes in `fetch-statements`) and stop |
| an export row: *Signed in* | that broker, signed in | `fetch-statements` for that broker if it has notes for it; otherwise say which export to make, in one line, and wait for *Exported* |
| an export row: *Exported* | exported | `fetch.py collect`, then redraw |
| screenshots: *They're in inbox* / an image sent in chat | screenshots are in | look at every image: name the app and page each one shows, match it to a `capture` row, read the balance and its date, say them, and write each with `balance.py`. Never save an image to inbox/: a picture there is no document's and stops the import (2026-12-18); one the user put there comes out once its balance is written. A row no image matches stays `todo`; an image no row matches is asked about |
| screenshots: *Skip this month* | skip | leave them; the page already says how old they are |
| a balance row: *Read it from the site* | read the balance | read the number and its date off the signed-in page in Chrome; if nobody is signed in, open the sign-in page and wait for *Signed in* rather than asking the user to type it |
| a person row: *Nothing changed* | nothing to do | drop the row for this run |
| *Import what's here* / *Start import* | import | invoke `update-dashboard` for the look (no `--write`) and draw the questions card |
| questions card: *Save answers* | every answer at once | `update.py . --write --set key:<key>=<answer> … --ok` (one `--set` per answer), then draw the result card |

Write the button labels **and the prompts they send** in the user's language (Settings ›
Language, printed at the start of the session); the
prompt is what appears in the chat as theirs, so it should read like something they would say.

## Drawing it

Use the inline widget tool (`show_widget`); a button calls `sendPrompt(...)`. One card, one row
per row of `status.py`, grouped in the order of the JSON. Each row: an icon, the institution,
one line of what is missing (*2 statements: Sept, Oct* — never a filename), a state pill, and at
most two buttons. States: `todo` (warning tint) · `inbox` (waiting in inbox, success tint) ·
`ok` (success tint, no button) · `optional` (neutral). Rows that are `ok` collapse into a single
line at the bottom ("BMO, RBC, Wealthsimple up to date") so the card shows only what is left.

- **Screenshots** are one row per account, and the line is the account's `capture` — the app,
  the page, the number to see. The user should be able to take the screenshot from the panel
  alone. An account with no `capture` falls back to "the page with the balance"; when that
  happens, ask once what page they use and write it to the register as `capture` with today's
  date, so next month's panel says it.
- **Questions card**: one row per question the look returned — the question, its `suggest` (or, with none,
  its current default) as the selected pill, and the `choices` as pills to tap (merchants: the categories; money in from no named
  sender: Pay, Family or gift, Other income, Own money, Paid back — shown for the stored Payroll / Gift /
  Other / Transfer / Repayment, `confirm.py` `INCOMING`; the FIRE goal: Yes, No; other e-Transfers: the ledger types, most used
  first — show the first five and a *More* pill). Tapping only selects, in the widget's own
  state. One button at the bottom, *Save answers*, sends every selection in one prompt, each
  marked with its question's `key`; the answers go to the write as `--set key:<key>=<answer>`. An
  unanswered row keeps its default.
- **Result card**: net worth before and after, the other `changed` lines, then `noticed` with
  its severity. Nothing else.

Keep it the size of a phone screen. The panel is the instructions; the chat around it is one
line.
