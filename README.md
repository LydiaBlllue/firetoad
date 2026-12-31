<p align="right"><b>English</b> · <a href="README.zh.md">中文</a></p>

<p align="center">
  <img src="docs/hero.png" alt="" width="180">
</p>

# FIRE Toad

**How many years until work is optional? FIRE Toad works it out from your bank statements, free, on your Mac.**

**[Try the live demo →](https://firetoad.app/dashboard.html)** A made-up person's money. Nothing to install.

Once a month you drop your bank statements into a folder. FIRE Toad checks that each one adds
up, files every purchase and rebuilds one page: what you spent, what you own, how far you are
from FIRE. Canadian dollars, TFSA / RRSP / FHSA, CPP and OAS. No bank login, no server, no
account: everything stays on your computer.

![The Home page](docs/screens/home.png)

## Get started

**The Mac app**: [download it](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad.dmg)
([Intel Mac](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad-Intel.dmg)),
open it and follow the screens. Help: [Installing the app](docs/install.md).

**Claude Code**: for statements the app cannot read, accounts abroad, or questions in words, see
[Using FIRE Toad with Claude](docs/with-claude.md).

Each month after that, import the new statements in the app, or say **"update dashboards"**.
Both ways run the same code and the same checks. Which banks and brokers are read, and how to
download each: [Supported banks and brokers](docs/banks.md).

## Why you can trust it

- **Your data stays in your folder**: plain CSV and JSON and one HTML page. Back it up; there is
  no other copy.
- **Every statement has to add up before it is let in.** A number that does not reconcile is not
  shown; the page says what is missing instead of guessing.
- **FIRE Toad never sends your financial data to anyone.** The only exception is if you turn on
  AI assist and choose an online AI. Then your shop names are sent to it. If the AI runs on your
  own computer, nothing is sent. [Privacy & Terms](PRIVACY.md)
- **Open source** (MIT), made by one person and used on their own statements every month.
  Report a problem as in [CONTRIBUTING.md](CONTRIBUTING.md), a privacy problem as in
  [SECURITY.md](SECURITY.md).

## More

- **[How it works](docs/how-it-works.md)**: every page, the monthly run, the folder, and the
  checkers that keep the numbers honest.
- **[Release roadmap](RELEASE-ROADMAP.md)** and **[Changelog](CHANGELOG.md)**.
