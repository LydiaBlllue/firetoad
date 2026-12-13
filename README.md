<p align="right"><b>English</b> · <a href="README.zh.md">中文</a></p>

<p align="center">
  <img src="docs/hero.png" alt="" width="180">
</p>

# FIRE Toad

**Your money on one page, for working toward financial independence in Canada.**

**[Open the live demo →](https://firetoad.app/dashboard.html)** A made-up person's money. Nothing to install.

Once a month you drop your bank statements into a folder. FIRE Toad checks that each one adds
up, files every purchase and rebuilds one page: what you spent, what you own, how far you are
from FIRE. Canadian dollars, TFSA / RRSP / FHSA, CPP and OAS. No bank login, no server, no
account: everything stays on your computer.

![The Home page](docs/screens/home.png)

## Get started

**The Mac app**: [download it](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad.dmg)
([Intel Mac](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad-Intel.dmg)),
open it and follow the screens. Help: [Installing the app](docs/install.md).

**The Windows app**: [download it](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad-Setup.exe),
open it and follow the screens. The installer is not signed yet, so Windows warns once;
[Installing on Windows](docs/install-windows.md) shows how to click through.

**Claude Code**: for statements the app cannot read, accounts abroad, or questions in words.
Download this folder, choose it in the Code tab of the Claude desktop app, drop last month's
statements into `inbox/` and say **"set this up"**.

Each month after that, import the new statements in the app, or say **"update dashboards"**.
Both ways run the same code and the same checks. Which banks and brokers are read, and how to
download each: [Supported banks and brokers](docs/banks.md).

## Why you can trust it

- **Your data stays in your folder**: plain CSV and JSON and one HTML page. Back it up; there is
  no other copy.
- **Every statement has to add up before it is let in.** A number that does not reconcile is not
  shown; the page says what is missing instead of guessing.
- **Three features can reach the internet**, and each has its own switch in Settings: automatic
  updates, the anonymous usage count, and AI assist. Apart from them, FIRE Toad fetches public
  market data (exchange rates and fund prices), which carries nothing about you. What each sends
  is in [Privacy & Terms](PRIVACY.md).
- **Open source** (MIT), made by one person and used on their own statements every month.
  Report a problem as in [CONTRIBUTING.md](CONTRIBUTING.md), a privacy problem as in
  [SECURITY.md](SECURITY.md).

## More

- **[How it works](docs/how-it-works.md)**: every page, the monthly run, the folder, and the
  checkers that keep the numbers honest.
<!-- LINT:FAULTS n=90 -->
  A selftest plants 90 faults to prove the checkers still catch them.
- **[Release roadmap](RELEASE-ROADMAP.md)** and **[Changelog](CHANGELOG.md)**.

<!-- LINT:NAV main=13/4 minwidth=800 -->
The page is 13 pages in 4 sidebar groups —
Home · Get started · Set a goal · Stay on track · After FIRE · Glossary · Settings
— desktop only, at least 800px wide.

MIT licence: see [`LICENSE`](LICENSE).
