# Installing the app on Windows

For 64-bit Windows 10 and Windows 11. No administrator password is needed: the app installs for
you alone, not for every user of the computer. (中文：[Windows 安装说明](zh/install-windows.md))

## 1. Download and install

[Download the installer](https://github.com/lydiablllue/firetoad/releases/latest/download/FIRE-Toad-Setup.exe) — `FIRE-Toad-Setup.exe`, always the newest version (older
ones are on the [releases page](https://github.com/lydiablllue/firetoad/releases)) — and double-click it.

**The installer is not signed yet, so Windows warns you twice. Click through like this:**

- **The browser says the file *isn't commonly downloaded*** (Edge does): in the downloads list,
  click **…** beside it → **Keep** → **Show more** → **Keep anyway**.
- **A blue window says *Windows protected your PC*:** click **More info**, then **Run anyway**.

Then click **Next** through the installer. On the last page, *Launch FIRE Toad* is ticked: click
**Finish** and the app opens.

## 2. Next time

Open FIRE Toad from the Start menu. It has one window: opening it again brings that window
forward, and closing the window quits the app.

To install a newer version, download the new installer and run it. It replaces the old version
and leaves your folder alone. Windows may warn once more; click through as above.

To uninstall: Settings → Apps → Installed apps → FIRE Toad → Uninstall. Only the app is
removed: the FIRE Toad folder in Documents, and everything in it, stays.

## 3. What happens next

The first time it opens, the app asks for your folder. Click **Create my folder** and it makes
one in Documents called *FIRE Toad*; if you already have one, click **Open my folder**. Then the
setup screens follow, as on a Mac — **[how long the first time takes](../README.md#get-started)**.

## Why the warnings

Signing stamps an installer with a maker anyone can look up. Windows warns about any installer
without that stamp, and signing needs a paid certificate FIRE Toad does not have yet. The warning
does not mean something is wrong with the app, only that Windows cannot tell who made it.

You can check that yourself: the whole app is this repository. GitHub's own computers build the
installer from the public code with `build/build.py`, and the full record of every build is
public on the repository's Actions page.
