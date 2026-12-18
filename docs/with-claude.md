# Using FIRE Toad with Claude

FIRE Toad keeps your data in one folder on your computer. There are two ways in:

- **The FIRE Toad app** needs no Claude. You import, answer questions and read the page in the
  app's window.
- **Claude Code**: Claude, by Anthropic, works in the same folder, and you say what you want
  instead of clicking.

Both run the same programs and the same checks, and write to the same folder. Say you import last
month in the app, then ask Claude "what did I spend most on last month?": it reads what the app has
just written. Only one of them writes at a time: while one is importing, the other refuses to
write until it has finished.

This page is for someone who installed the app and has Claude. If you downloaded this folder from
GitHub, see the second paragraph of section 3. 中文：[用 Claude 打开你的 FIRE蛙](zh/with-claude.md).

## 1. When to use Claude

You never need it. In these cases Claude can do more:

- **A statement the app cannot read.** Each kind of statement from each bank needs a small program
  of its own that reads it (a parser). Where there is none yet, Claude reads the statement itself.
  Which ones have a parser: [Supported banks and brokers](banks.md).
- **Accounts abroad.**
- **A question in plain words**, or fetching statements from your bank's website for you.

## 2. What you need

- A paid Claude plan that includes Claude Code.
- The Claude desktop app (its **Code** tab), or the `claude` command in a terminal.
- Python 3 on your computer. The app's own copy is only for the app; Claude uses the computer's.
  If a Mac has none, run `xcode-select --install` in Terminal.
- pypdf, to read PDF statements: `pip3 install --user pypdf cryptography`. Without it, Claude says
  so and reads each statement itself.

Claude asks you before it installs anything.

## 3. Open the folder

**If you use the app:** the app made the folder the first time it opened, in Documents, as
*FIRE Toad* (*FIRE Toad 2* if that name was taken). In the Claude desktop app, open the Code tab
and choose that folder. If you set up in the app, there is nothing to set up again: say what you
want done.

**If you downloaded the folder from GitHub:** choose it in the Code tab. It holds a made-up
person's demo data. Put last month's statements in `inbox/` and say **"set this up"**; with no
statements, you can type your accounts and today's balances instead. Once it is set up, your data
replaces the demo's. Without the app you can still use the same panel: say "open the app" and it
opens in your browser.

## 4. What to say

| You say | It does |
|---|---|
| **update dashboards** | Reads the new files in `inbox/`, checks and files each one, rebuilds the page and moves the originals to `archive/`; then tells you what changed and what needs your word |
| **start the monthly import** | Lists the files still missing this month and the questions waiting for you, and takes you through them one at a time. This panel shows only in the Code tab of the Claude desktop app |
| **download my statements** | Opens your bank's website in your own Chrome, where you sign in yourself; lists the statements still missing, downloads them once you agree and puts them in `inbox/`. Needs the Claude in Chrome extension. It never types a password or a code |
| **set this up** | Makes a new folder yours: reads the first statements you put in, drafts your accounts and monthly plan, and asks only what the files cannot say |

Chinese works the same, such as 更新看板. You can also just ask: "which account is still missing
last month's statement?" or "about how much do I spend on takeout a month?"

Claude speaks to you in the app's language: the one chosen in the dashboard's Settings › Language,
or your computer's language if you never chose one. Without the app, say "open the app" and change
it there.

## 5. `USER.md`: your notes for Claude

The folder has a `USER.md`, and Claude reads it at the start of every conversation. Claude does not
remember the last conversation: anything agreed that is not in this file is gone next time.

In a new folder it is nearly empty, two lines: your banks and your broker. You can write:

- Your banks' quirks, such as "the savings statement's filename ends in -2".
- Rules you decide out loud, such as "money sent to my parents is always a gift". When you decide
  one, you can ask Claude to write it in.

Keep only what is true today. When a rule is replaced, move the old one, with its date, into the
`decisions/` folder, and leave a one-line pointer to it in `USER.md`.

## 6. What Claude sees

With the app, your statements do not leave your computer. With Claude, what Claude reads goes to
Anthropic: what you say, the files it opens to answer you, and any statement it reads for you. A
statement read by the programs on your computer is never opened by Claude. What is sent and what
is not: [Privacy & Terms](../PRIVACY.md).

## 7. Known limits

- **Windows is not supported yet.** The commands Claude runs here, and the check that runs by
  itself after every file Claude changes, call `python3`, a name Windows usually does not have.
- **A bank with no parser:** Claude reads each statement itself, which is slower and means it sees
  what the statement says.
