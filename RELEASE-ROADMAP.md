# Release roadmap

What is coming, said as what you will be able to do. These are aims, not promises; what has
already shipped is in [`CHANGELOG.md`](CHANGELOG.md).

## Next

- **What to do next, beside your own numbers.** The things worth understanding on the way —
  an emergency fund, fees, compounding, when to take a pension — set out in order, each in one
  sentence, with a formula or a chart, its source, and where you stand on it today.

## 1.6.0

- **Every currency valued at the Bank of Canada's daily rate**, kept by day in one table, with
  your home currency written down.
- **The app in more than two languages.** Every word comes from one table, so a language is added
  by filling in a column. French is the first, as a draft until it has been read through.

## 1.7.0

- **Income that needs no work, of every kind.** Rent from a property, royalties, a pension, an
  annuity: each counts toward the day work becomes optional, beside what your investments can
  pay. The goal becomes "income that needs no work covers your spending", not "the portfolio
  reaches a number"; a property is counted by its rent or by its value, never both.

## In any version, as they are ready

- **More banks and brokers**: TD, Scotiabank, CIBC, Tangerine, Simplii and EQ Bank confirmed on
  real files, and the first brokers beyond Wealthsimple. What is read today:
  [Supported banks and brokers](docs/banks.md).
- **A Windows build**, now that the Mac download is signed (1.0.4).

## 2.0.0

- **A faster page and a sturdier store for your data**, still only on your own computer.
- **Make it yours**: funds you name for what you are saving toward, and big purchases tracked on
  their own if you want them.

## Being considered

- **From the web or a phone.** The app above still needs a computer. A way to use it from the
  web or a phone is considered only if your statements can still stay in your own hands.
- **A connection to your bank or broker that you authorise yourself**, so the page moves between
  two imports.

## Version numbers

Three digits, `MAJOR.MINOR.PATCH`. What moves tells you what an update asks of you:

| to take the new version, your folder needs | the version moves | example |
|---|---|---|
| `python3 tools/sync.py <folder>` only — fixes, wording, the page, a check | **patch**: 1.0.2 → 1.0.3 | a statement layout read correctly |
| `python3 tools/migrate.py <folder>` too — your data changes shape | **minor**: 1.0.x → 1.1.0 | a new field in the account register |
| a new technology | **major**: 1.x → 2.0.0 | the move to a database |

The tag, the version at the foot of the sidebar and the CHANGELOG heading carry the same three
digits. A test version is `-beta.N`. What was built as 1.1, 1.2 and 1.3 was released as **1.0.0**
on 2026-11-03.

## Making a release

`tools/release.py` runs a release's machine steps in order, one line each, and stops at the first
failure with the end of its log (`dist/release-logs/`). It never writes the CHANGELOG and never
publishes.

1. On a branch from `origin/main`, write the CHANGELOG entry `## x.y.z — YYYY-MM-DD` (nothing
   left under *Unreleased*), then `python3 tools/release.py prepare x.y.z`: it sets
   `const VERSION`, rebuilds both dashboards, retakes the website's pictures when
   `tools/demo.py` has `--shots-only`, runs `checks.py . --level release` (about 5 minutes) and
   lists the files for the *Release x.y.z* PR. `--dry-run` runs only the checks it makes first.
2. Squash-merge that PR. In a clean checkout of the merged *Release x.y.z* commit,
   `python3 tools/release.py build`: it refuses a commit that is not on `origin/main` or not the
   release commit, takes the Developer ID identity from the keychain, builds, signs and notarises
   the Apple-silicon dmg and then the Intel one (one after the other: both builds share
   PyInstaller's cache and the mounted disk named *FIRE Toad*), checks each app, copies the dmgs
   to `FIRE-Toad.dmg` and `FIRE-Toad-Intel.dmg`, and prints their SHA-256.
3. Write the release notes, then `python3 tools/release.py publish --notes <file>`: it checks the
   files against the build and the notes for both SHA-256s, and prints the `gh release create`
   command, with the built commit's full SHA, for the person releasing to run.
