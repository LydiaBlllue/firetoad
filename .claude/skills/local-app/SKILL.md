---
name: local-app
description: Open FIRE Toad in the browser without Claude — start the local app (python3 app.py), which serves the built dashboard and the monthly panel (Bring · Import · Questions · Result) on 127.0.0.1 and runs the same scripts the import skills run. Use when the user says "open the app", "start the local app", 打开本地应用, 不用 Claude 打开面板, or asks how someone without a Claude plan runs their workspace.
---

# The local app — the second door

Claude Code is one way into a workspace; `app.py` is the other (decided
2026-11-05). Both call the same scripts — `status.py`, `update.py`, `confirm.py`, `rebuild.py`
— so a month done by tapping in the browser leaves exactly what a month done in this chat
leaves; the selftest holds the two doors to the same `findata/`.

```bash
python3 app.py
```

That is the whole instruction — or, packaged, a double-click: `python3 build/build.py` makes
`dist/FIRE Toad.app` (a folder with Python and the tool inside, no data; the build script (build/build.py, in the repository only) says
what goes in and what never does). The packaged app asks for the workspace folder on its first
launch — *Open my folder* or *Create my folder* (made in Documents as FIRE Toad) — and remembers it in the system's application-support
folder, never in the workspace; `--choose` asks again. On every launch it compares the folder's
copy of the tool with its own (`app.py` `tool_state`, sync.py's rules): a folder that differs
is brought up to the app's version by the packaged app itself, silently (it never touches data; run
as `python3 app.py` it is an *Update* button on the panel), a folder whose data is a newer shape than the
app builds is shown and **not written to** until the app is updated. Inside the app there is no
`python3`: the app's own binary runs the core's scripts when the core calls them. It picks a free port on `127.0.0.1`, prints an address with a
fresh token in it, opens the panel in the system browser, and exits by itself five minutes after
the last tab is closed. `--no-browser` prints the address only; `--port N` fixes the port.

**Since 2026-11-12 the panel shows one step at a time, four views** (get the files, import,
categorize, done — `panel.py`'s docstring and DESIGN.md 6a; the description below is the
five-step page it replaced, and its states are still the ones `current_step` knows).
**The panel was five numbered steps in the user's language** (2026-11-07, after the user could
not tell what the first version wanted): 1 get this month's files (one row per thing, a plain
state — still missing · in inbox · up to date — and *How do I get it?* folded under each missing
one: the bank's own download path from `parsers/support.py`, the app page for a screenshot, a
field for a number) · 2 put them here · 3 import (look first, then import) · 4 answer a few
questions · 5 done. A strip at the top lights the current step and one line says what to do
next. Every sentence is in `scripts/strings.py`, one column per language in
`update-dashboard/scripts/languages.py`; the page speaks `?lang=` (remembered in
.firetoad/settings.json), else the system's first full language, else English
(`languages.choose`). The language is chosen under Settings › Language on the dashboard; the panel
has no menu of its own except as the setup's last step. The setup wizard reads its words from the same table
(`W` in `scripts/strings.py`) and has the language menu on every screen, since it comes before the dashboard; the draft's own sentences are not shown
— the wizard says each question in its own words with the draft's figure in it.

Step 4 writes each answer as it is given (`POST /api/answers` with `ok: false`, the item named
by its `id:` in decisions.json), so a closed tab loses nothing; Save confirms the rest. A
merchant filed earlier is filed again from one of its purchases on the dashboard's Monthly
spending (`POST /api/refile`, a look and then the write); `confirm.py --refile
"MERCHANT=Category" --write` does the same from this chat.

What the panel can do today (1b + 1c): show what is left to bring (the rows `status.py`
draws); take files dropped onto it into `inbox/` under their own names, each named by its contents
(`identify.py`) in the background — the panel shows *reading…* until it is, and never reads a
PDF itself; a file nothing names gets a question beside it — which account it is, or not to be
imported — and the answer is kept by the file's hash (`POST /api/identify`); run the import as a dry run, answer its questions with pills on the same step, and
then run it for real — the files and the answers in one write — with its lines streaming in;
answer the questions an earlier import left and save them all at once; type a balance no file carries (`balance.py` behind it — banks.json and foreign.json
rows with no ledger; the register's copy follows); read such a balance off a phone screenshot
(`ocr.py`: Apple Vision on this computer, the amounts ranked by the account's `capture` line,
offered as pills, never written until tapped; the image is kept under .firetoad/shots/); open the
inbox folder; attach a file nobody can name to an account typed at setup, the user choosing
which or a new account (`add_account.py`, 2026-11-29: `GET /api/account` lists the typed
accounts it could be, `POST /api/account` does what was chosen and imports it, saying the
statement's balance, the typed one and the difference); and show the last import's result. **A fresh folder gets the
setup as screens** (2026-11-06): while `findata/` is not set up (the demo's in a clone, or the blank one *Create my folder* writes:
no data, profile.json marked `blank`), `/panel` draws the
wizard instead — Your details · Files and accounts · Monthly income · Monthly spending · Goal · Build — from
`setup/scripts/wizard.py`, which drafts the screens with `propose.py` from the files dropped
and, on *Build it*, writes `setup-answers.json` in the skill's own shape, runs the scaffold, the
rebuild and the first import. A question skipped stays unanswered (the skill's rule). What the
screens do not cover and the app has no place for afterwards (anything abroad, a counterparty,
the buckets) is said nowhere on them: it is the chat's. A CSV or OFX nobody could name is listed
on the last screen, because the monthly import is where it is given its account. **AI assist** (AI 辅助, 1.1.0): off by default, turned on in the
dashboard's Settings → AI assist — Claude, ChatGPT or DeepSeek with the user's own API key, or
Ollama when it runs on this computer; the user never types an address or a model name. Off means
not one call. On, `ai.py` in the update-dashboard scripts is asked at exactly one place: a
merchant that merchants.json, the earlier rows, the brand and the starter map all miss — once an
import, all of them in one request (at most 50), with the merchant strings and the fifteen
category names, nothing else. The answer has to be one of the fifteen or it is dropped; it
becomes the question's *suggestion* (its button first, marked, with a line under the buttons) and
never the filing — Other stays until the user confirms. When it is off and merchants are
waiting, the panel asks once (*Turn on AI assist* / *Not now*). The key lives in the macOS
Keychain (service "Jade Toad", the product's first name, kept so a key already saved is still
found), never in the workspace, and is deleted when it is turned off; the choice in
.firetoad/settings.json; every request in .firetoad/log/ai.jsonl, which Settings lists; a merchant
answered once is not sent again (.firetoad/ai_cache.json). The same from this chat:
`python3 .claude/skills/update-dashboard/scripts/ai.py . status | set claude|chatgpt|deepseek|ollama … | off | test "<merchant>"`.
What it cannot yet: download a statement (the user does that, or this chat does with
`fetch-statements`). OCR needs `ocrmac`
(`pip3 install --user ocrmac`; on the system Python 3.9, `pyobjc-core<11` first); without it the
panel says so and the amount is typed.

## Rules the server keeps

- **No financial logic in it.** Every route is one call into a script's `run()`
  (`.claude/skills/local-app/scripts/server.py` lists them in its docstring). A new thing the
  panel should do is first a thing the script can do.
- **One writer.** A lock file (.firetoad.lock) in the workspace while a verb runs; a second import or save gets
  409 and the panel says what is running. A run from this chat while the app imports would race
  it — look for the lock file first.
- **Loopback only, token in the path, no CORS.** A wrong token is 404.
- **It never edits the page.** The import rebuilds through `rebuild.py` as it always did; the
  browser reloads the static file.
- Logs: the app.log file under .firetoad/log/ in the workspace, nothing in the repository (both are gitignored).
- **The build carries no workspace.** The build script refuses a checkout whose `findata/` is
  not the demo's, and bundles only what `tools/sync.py` copies. Without `--sign`
  it is ad-hoc signed (this Mac runs it; another asks for System Settings → Privacy & Security → Open Anyway once); a public
  download needs `--sign` with a Developer ID and `--notarize` (the build's own help lists the
  four steps to get them); `--sign -` tests the hardened, signed path on this Mac.
