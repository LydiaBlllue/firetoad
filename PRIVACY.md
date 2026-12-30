# Privacy & Terms

*Last changed: 16 December 2026.* [中文](PRIVACY.zh.md)

FIRE Toad is a free, open-source app that keeps your finances in a folder on your Mac. This page
is everything it promises about your data and the terms you use it under. It is the only place
these are written in full: the app and the website say each in one sentence and link here.

## In short

FIRE Toad never sends your financial data to anyone. The only exception is if you turn on AI
assist and choose an online AI. Then your shop names are sent to it. If the AI runs on your own
computer, nothing is sent.

- Your statements, balances and files stay on your Mac. There is no account, no sign-in and no
  FIRE Toad server.
- Three features can reach the internet, and each has its own switch in Settings: automatic
  updates, the anonymous usage count, and AI assist. Apart from them, FIRE Toad fetches public
  market data (exchange rates and fund prices), which carries nothing about you.
- We never see your financial data, and we do not sell anything.
- If you use FIRE Toad with Claude Code instead of the app, what Claude reads goes to Anthropic
  under your own agreement with them: see *If you use FIRE Toad with Claude Code* below.

## What stays on your Mac

Everything you bring and everything FIRE Toad makes from it: statements, transactions, balances,
plans, settings and the dashboard. It is a folder of plain CSV and JSON files and one web page,
in a place you choose. The app's own page is served on your computer only, and no other computer
can open it.

Outside that folder the app keeps three things on your Mac: which folder you chose, a new version
waiting to be installed, and a log of the app's own steps, for when something goes wrong.

## What can leave your Mac, and when

If you turned down or turned off Check for new versions in version 1.2.1, both automatic updates
and the anonymous usage count stay off after you upgrade, until you choose in **Settings → About
FIRE Toad**.

### Automatic updates: on unless you turn it off

Once a day, when you first open the app or come back to its window, it asks GitHub, where FIRE
Toad is published, whether there is a newer version. If there is, the app downloads it from GitHub
and installs it the next time you open FIRE Toad. It installs a new version only after checking
that we signed it and Apple notarised it. If the new version stores data in a new format, the app
first backs up your data, then converts it on your Mac.

What GitHub receives is the request and the app's version number. Like every request on the
internet, it also carries your computer's internet address.

Turn it off in **Settings → Software Update → Install new versions automatically**. While it is
off, the app does not contact GitHub by itself, and you can download new versions from
firetoad.app yourself.

**Check for Updates**, in Settings → Software Update, asks GitHub for the newest version when you
press it, whether this switch is on or off. GitHub receives the same as above; nothing is counted.
If a newer version is out, **Update Now** downloads it from GitHub, checks it the same way, and
opens FIRE Toad again as the new version.

### Anonymous usage count: on unless you turn it off

To know how many people use FIRE Toad, the app sends an anonymous count to GoatCounter, the
privacy-friendly counter our website also uses. It sends one count a day, plus one more the first
time you open the app or come back to its window in a week and in a month, and one the first time
ever. That way we can tell daily, weekly and monthly use apart.

When something goes wrong and FIRE Toad shows its red flag, it sends one more count: the error's
code and the version, such as `FT-IMPORT-KeyError` and 1.9.0, once per error each time the app is
opened. The code says only at which step and what kind of error it was. The full error report
reaches us only if you send it by email yourself.

A count carries the app's version number, that it runs on a Mac and, for an error, its code,
nothing else: no amount,
merchant, account, file or name, and nothing that tells your copy from anyone else's. GoatCounter sees your internet address
with the request and says it does not store it.

Turn it off in **Settings → About FIRE Toad → Anonymous usage count**.

### AI assist: off unless you turn it on

AI assist suggests a category for a shop FIRE Toad does not recognise. You still choose each one.

- **Online AI** (Claude from Anthropic, ChatGPT from OpenAI, or DeepSeek). During an import, the
  shop names it does not recognise go to the service you chose, with the names of FIRE Toad's 15
  categories. At most 50 go in one import. A shop answered once is never sent again. It never
  sends an amount, a date or an account. The request uses your own API key and is paid from your
  credit with that company. How the company keeps what it receives is set by its own terms, which
  FIRE Toad cannot control. DeepSeek's servers are in China.
- **Ollama.** The AI runs on your own Mac and nothing is sent.

Your API key is kept in your Mac's Keychain, and turning AI assist off deletes it. Turn it on or
off in **Settings → AI assist**.

### Market data: exchange rates and fund prices

To value money held in another currency, and to draw the Performance and Drawdown pages, FIRE
Toad fetches public market data:

- **Exchange rates**, from the Bank of Canada: during an import, and once a day when the app
  opens, for each currency you hold other than your home currency. The request names the
  currency and a range of dates.
- **The benchmark fund's prices**, from Yahoo Finance, during an import, when you have chosen a
  fund to compare against. The request names the fund and a range of dates.
- **Yearly returns since 1928 and US inflation**, from NYU Stern and the US Bureau of Labor
  Statistics, during an import, at most once a year.

None of these requests carries an amount, a balance, an account or a name. Like every request on
the internet, each carries your computer's internet address, and the Bank of Canada can see which
currencies are asked for. If a request fails, nothing changes: FIRE Toad goes on with the rates
and prices it already has, and says how old they are.

### Contact us

If you write to hello@firetoad.app, we receive your email and whatever you put in it, and use it
only to answer you. The app's Contact us button opens your own email app with the version number
in the subject. You see the whole email before you send it.

## What never leaves your Mac

Amounts, balances, transactions, account numbers, statements and every other file in your folder.
None of the features above carries them. Claude Code is different: see below.

## What you can check

**Settings → AI assist** lists every request AI assist has made, with the day and whether it
went through. **Settings → Software Update** shows what the last check for a new version found, and when.
Every request for automatic updates and the usage count is also written to a log in your folder
(.firetoad/log/updates.jsonl). FIRE Toad's code is open on GitHub, so anyone can check what it
sends.

## If you use FIRE Toad with Claude Code

FIRE Toad can also be run by Claude Code instead of the app. Then what Claude reads goes to
Anthropic, under your own agreement with Anthropic, which FIRE Toad cannot control:

- What you say in Claude Code, your answers included.
- The import's summary: shops it has not seen before, files it could not read, the questions it
  asks you. A statement FIRE Toad's own programs read is not opened by Claude, so it does not go
  to Anthropic.
- A statement those programs cannot read: Claude reads it itself, and all of it goes to Anthropic.
- The files Claude opens to answer a question, with the amounts, balances and transactions in
  them.
- Your bank's web pages, when you ask Claude to download your statements in Chrome. You type the
  sign-in and any code yourself; Claude never does.

## The website

firetoad.app counts visits with GoatCounter. It uses no cookies and nothing that tells one visitor
from another, and it counts a click on Download or on the demo the same way. The demo shows a
made-up person's data and runs in your browser.

## Your data, your backups

Your data is yours. FIRE Toad keeps it out of git commits, but backing up the folder is up to
you: there is no other copy. Deleting the folder deletes your data.

## Not financial advice

FIRE Toad shows your own numbers and the arithmetic of the plans you set. It is not financial,
tax, investment or legal advice, and it does not know your whole situation. Check important
decisions with a qualified professional.

## No warranty

FIRE Toad is free and open source under the [MIT License](LICENSE). It is provided "as is",
without warranty of any kind. The authors are not liable for any loss that comes from using it.

## Changes and questions

When this page changes, the date at the top changes and the release notes say what changed.
Questions go to hello@firetoad.app. Report a security or privacy problem privately, as
[SECURITY.md](SECURITY.md) describes.
