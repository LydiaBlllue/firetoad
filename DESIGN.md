# DESIGN.md — the dashboard design rules

> This file owns **how the page looks and talks**. It states the rules that hold today; where an
> old habit conflicts with it, this file wins. A rule changes only once the user has confirmed
> it, and the story of how each one came about — the dates, the measurements, what was there
> before — is in [`CHANGELOG.md`](CHANGELOG.md).

## 1. Brand and language

- Title: **FIRE Toad · `<user>`**, the user's name from `findata/register/profile.json`, never typed
  into the markup. In the sidebar it is the product name, **FIRE Toad**, with the user's name in
  small type beneath it.
- **The product's name on a screen is one string, `shell.brand`**: FIRE蛙 in Chinese, FIRE Toad in
  English and French (2026-12-11, the maintainer: FIRE蛙 inside the app). The dashboard, the
  monthly import, the setup and the app's menu all read it (the panel as `brand`), so the window,
  the tab and the header never name the product two ways; `tests/test_brand.py` fails a screen
  that types it. The app's file, its folder and its logs keep FIRE Toad, the one name the system
  shows (`app.py` `APP_NAME`); the Chinese site introduces both, FIRE蛙 FIRE Toad.
- Interface language: **any language in `languages.py`, as the user switches** (English,
  Chinese and French today) — labels, buttons, hints, empty states, every page. Every
  sentence comes from the string table, never from the page code (§5b″).
- Fifteen fixed spending categories in two groups, keyed in English (FINANCE.md §3a,
  `categories.py`): Housing, Bills · Groceries, Dining, Transport, Shopping, Software & tools, Entertainment,
  Health, Travel, Family & gifts, Cash, Fees & interest, Other · Education. The English key
  *is* the definition and is what `findata/` stores; each language shows its own name for it
  (`categories.label`), never a mix of the two. Subscription is a mark on a repeating charge,
  not a category.
- **A field in `findata/` that gets rendered is written in English**; its other languages, when
  it has them, go in the record's `translations` object (§5b″). Reasoning in another language
  goes in a field prefixed with that language's code (`zh_why`), which the page never reads.

## 2. Visual style

- **White cards on a pale ground**: page `#f9f9f7`, cards `#fcfcfb` with a 12px radius and a
  hairline border.
- **Small grey uppercase labels**: every card title is 10.5px, letter-spaced, uppercase, grey.
- **Big numbers**: a statistic is bold, tabular numerals, 23px or more.
- Typeface: the system sans (system-ui / Segoe UI). No serifs, nothing decorative.
- **Light theme only**: the page stays on a white ground whatever the system is set to.
- Month and year switching use **pill selectors**, the selected one black on white.
- **Compact**: card padding 12/15px, grid gap 10px, list rows 3–5.5px apart. Density first, but
  the line height stays readable.
- **Shared with the website**: the ink `#1c1b1a`, the hairline border, the solid ink pill for the
  main action and the 12px card are the same in `docs/site/make.py` and `path.py`, and in
  `templates/panel/`. A change to one of them is made in all of them in the same PR.

## 3. Colour

- **Every category has its own colour; Other is grey** (2026-10-29, the maintainer's choice). In stack
  order, bottom up: Groceries `#2a78d6` blue / Dining `#eb6834` orange / Housing `#1baf7a` aqua /
  Shopping `#eda100` yellow / Transport `#e87ba4` magenta / Software & tools `#008300` green /
  Bills `#6250d6` violet / Travel `#e34948` red — the eight dataviz-validated slots in their
  validated order, so no two that touch are hard to tell apart — then Entertainment `#8a5a2b`
  brown / Health `#5bc4d6` cyan / Family & gifts `#c2185b` rose / Cash `#7a8b2e` olive /
  Fees & interest `#1f3f74` navy / Education `#b07ad6` lilac / Other `#a8a69e` grey. Past eight no
  palette keeps every pair apart for a colour-blind reader, so a category's name is always beside
  its colour: in the list, the legend and the tooltip. A legend lists only the categories its
  period has.
- **Colour follows the category, permanently. It is never reassigned by rank or by size.**
- **Income is one blue family** (Payroll `#1c5cab` / Gift `#9ec5f4` / Rewards
  `#4a6fa5`), so income
  and spending read as two domains.
- **The plan's parts do not use the category palette**: Invest blue `#2a78d6` / Everyday orange
  `--c-dining` / Unallocated
  `--pill`; committed payments in `--muted`. Home's net-worth rows use the same semantic set.
- Anything semantic — up or down, good or bad — carries **colour *and* a symbol or arrow**.
  Colour alone is never the signal.

## 4. Page structure

- **One self-contained HTML file**, no external dependencies. Every number is built into it and it
  reads nothing at runtime: the live demo on the website has no server behind it, and T1 can prove
  the page is exactly what the template and `findata/` build.
- **The app is the one way to look at it** (2026-12-18, the maintainer: a copy opened anywhere else
  is a worse experience). The page draws in the app (its address carries `/t/<token>/`) and as the
  live demo (on the web, with the demo's data). Anywhere else — a file opened from disk, a copy
  synced to another device — it shows the product's name and one line, *Open this page in the FIRE
  Toad app.*, and nothing else: no sidebar, no number (R13). That is how it looks, not privacy: the
  numbers are still in the file.
- **A launch opens where the last one left off** (2026-12-18). The page's state — the page, the
  month, a shut group, the sidebar folded, the open account, the Drawdown ages — is written to the
  address (`#p=…&ym=…`) and read from it first, so a reload keeps it. Under it, in the app, what
  the app kept: the page hands every change to it (`POST api/view`), it keeps it under `view` in
  `.firetoad/settings.json` and puts it into the dashboard as it sends it. The browser's own
  storage would not do: it is kept per address, and the app takes a new port at every launch.
  On the live demo, the browser's storage. Never in `findata/`.
- **Desktop, down to 800px**: `body` is `min-width:800px` and the whole window at every width — the
  sidebar starts at its left edge and the content column's scrollbar sits at its right one
  (2026-12-12: a capped body was centred in a full-screen window, and the sidebar floated with
  blank page to its left). What is capped is the column's contents: `.main-col` is
  `max-width:1640px`, centred beside the sidebar, the width a 1760px window gives it with the
  sidebar folded. Why a cap at all: on a 32" screen a row drawn the full width puts an account's
  name and its balance 2,000px apart, and a chart scaled to that width no longer fits the window.
  The cap is the content's, never the sidebar's: navigation belongs at the window's edge. The
  column takes the page's right margin as its padding, so its scrollbar is in the margin and
  never over the header's right-aligned figures (R2). Below 1120px one
  `@media` block collapses what would run past the page (2026-11-03, the maintainer): cards that sit
  side by side stack, a table drops its `.opt` columns (secondary detail the row's hover or another
  page still carries — Accounts' *For*, Portfolio's holdings table's *Accounts* and *Qty*), and a long value in a
  `.meta` row wraps. A new wide table marks its secondary columns `.opt`. **What widens is the charts and the wide tables, not everything**:
  - Stat cards and long text are capped (§5d); charts and wide tables are not.
  - ⚠ **A chart is `width:100%; height:auto`, never a fixed pixel height.** With a `viewBox`,
    `preserveAspectRatio="xMidYMid meet"` and a fixed height, the drawing scales to its height
    and a wider window only adds white space beside it. `check_render.py` measures the painted
    width, not the box.
  - **A chart is drawn at the size it is shown** (`fit(id, h)`): the `viewBox` is the card's
    real width and a height that follows the window's (`h` × window height ÷ 1000, between
    0.72 and 1.1), redrawn when the window changes. A `viewBox` of fixed width scaled up with
    the window — a wide screen got a tall chart and text larger than the page's, and a laptop
    screen got the chart below the fold.
- **One left sidebar** (`aside.side`, 210px, the height of the window) beside `main.main`, rendered from the `NAV`
  constant. Home sits above the sections under no heading. **The four sections are the four
  stages**, in order: *Get started* (where the money is and where it went), *Set a goal* (how
  much is needed), *Stay on track* (the monthly plan and the investments), *After FIRE* (living
  on it). A new page goes in the stage whose question it answers.
  - **A new page is one entry in `NAV` plus one `<section data-pg="key" hidden>`**, nothing
    else; `setPage()` is driven entirely by `NAV`.
  - **Every group is open.** No section folds away. The one
    fold is **Waiting for data**, above the Glossary: a page whose data has not arrived yet
    (`WAITS` — Income without a chequing ledger, Investing and FIRE with nothing invested) is
    listed there with what it waits for, closed by default, and returns to its section by itself
    the day the data arrives. A workspace with only a credit card is then a complete product.
  - **A thin chevron beside a stage's name folds the stage** — never the one the current page is
    in. What is folded is remembered with the page's state.
  - **A page is named for what it is about, and the pages of one group are named alike**
    (2026-12-11, the maintainer): *This month* and *Year* sat beside *Income*, two stretches of
    time beside a subject, and neither said it was spending. They are *Monthly spending* and
    *Yearly spending* — true of whichever month or year the page has picked, which "this month"
    was not — and Income comes before them: where the money comes from, then where it goes.
  - **The sidebar lists pages, never a page's sections** (2026-12-10, the maintainer: under
    Accounts it read as a drop-down nobody asked for). From 1.0.5 a long page listed its cards
    under its name; a page too long to read is made shorter instead. Its first screen answers the
    page's question. **Nothing is folded
    away** (1.0.6, the maintainer, after a round of folds that made pages shorter and served nobody):
    what does not serve the page's question moves to the page that asks it, or goes; a long
    table starts with its newest rows and offers the rest.
  - **The Glossary sits at the foot**, under no heading: a reference for reading the page
    (which statements are in is Accounts', since 2026-12-11). **Settings is the
    last row of the sidebar**, on its own with a gear, below the way to the monthly import and
    above the version (1.1.0, the maintainer: "like the Claude app"): what is the user's to choose is
    not a page to read. None of them belongs to a stage.
  - **The sidebar is three parts**: the wordmark at the top, the pages (`#sideNav`), which
    scroll on their own when the window is too short for them, and the foot (`.side-foot`,
    above a 1px rule) — the way to the monthly import, Settings and the version — which never
    moves. Both ways out of the page are in the window at any height (2026-12-11: in a 820px
    window they were below its bottom edge; R6 holds it at 700 and 800px).
  - **The sidebar is a panel, and folds to a strip** (2026-12-11, the maintainer's choices of
    three drawn candidates, twice: a strip, then a panel — the first strip was a few icons
    loose on the page). Open or folded it is one panel: the cards' white, a hairline on its
    right, from the window's left edge and its full height, at every window width. The button that folds
    it sits beside the wordmark, faint until the pointer is over the panel (2026-12-12: hidden
    until then, it was not found).
    Folded, the panel is 64px: the toad (Home), the button that opens it, and at its foot the
    monthly import and Settings as 19px icons, each named by a tooltip. The pages come back only
    with the sidebar: an icon for each of 14 pages would be 14 pictures to learn. While it
    opens, what it holds is laid out at its full width and uncovered, never wrapped. The content column takes the width, and the charts
    are drawn again for it once the sidebar has moved (180ms; none under reduced motion).
    Folded is page state like a shut group (`side=1` in the page's state, §4), so the
    page loaded again is still folded; nothing folds by itself at any window width. R12 holds
    it at 800 and 1440px wide: a strip no wider than 72px.
  - **Dots**: `pageFlags()` hangs a 6px dot on a sidebar entry when something on its page waits
    for the user, and only then (2026-12-30, the maintainer): it goes once that is done. Amber
    `#c98500` = a question waits for an answer (*What still waits*, under Spending), and hovering
    says how many; red `#d03b3b` = the monthly plan asks for more than the income. *Monthly import*
    has its own, while the import is due. What is only worth a look has no dot and is said on
    its page: a card's interest, spending away from the planning figure, a gap in an account. A
    missing statement has none either, or every month's would ask before the import day. A new
    dot has to name what the user does to put it out.
    A stage folded shut, and the fold of pages waiting for their data, carry the dot of what is inside.
    On that page the month and the year of each question's newest entry carry the same dot, so
    the sidebar's dot never leads to a month with nothing to answer, and one merchant paid every
    month dots one month.
  - The month pills appear only on `PILL_PAGES`, the year pills only on `YEAR_PAGES`.
  - The foot of the sidebar carries the tool version (`VERSION`) in muted 10.5px. MAJOR.MINOR.PATCH,
    by the rule in RELEASE-ROADMAP.md, Version numbers: a patch needs only a sync, a minor also a migration, a
    major a change of technology.
- **One page, one question, one kind of time**: a page follows the month cursor, the year cursor
  or no time at all, never half of each; a thing is judged in one place, and Home only
  summarises.

- **Components** (1.0.1): every stat card is drawn by `StatCard(label, value, line, options)` and
  every plain table by `DataTable(columns, rows, options)`, where one column spec sets a column's
  heading and cells together (text left, numbers right). **Lint rule S10** fails a stat card or a
  hand-aligned table heading written outside them; the one grouped table not yet moved (Accounts)
  says so on its line. In 2.0 the two become the component library's Card and Table.

<!-- LINT:PAGES pages=13 sections=4 -->
- **The pages**: 13 pages under 4 sidebar sections, **one per stage of the way to FIRE** (2026-11-13: grouped by how far along the user is, not by topic; until then the sections were Money in & out, Plan, Investing and Monthly import). **Lint rule S4 checks this table against
  `NAV`**, so changing the navigation means changing this table too — and the page count, the
  sidebar list and the minimum width stated in `README.md`, and every path the README hands the
  reader:
  | Section | Pages |
  |---|---|
  | — | Home (four cards, net worth in one card, net worth over time). It belongs to no stage |
  | Get started | Accounts · Income · Monthly spending · Yearly spending · Subscriptions |
  | Set a goal | FIRE |
  | Stay on track | Budget · Portfolio · Performance |
  | After FIRE | Drawdown & care |
  | — | The Glossary: reference, for every stage, at the foot of the sidebar, under the pages still waiting for their data; then Settings, alone, with a gear, where the language is chosen (Settings › Language) |

  **What a page waits for** (`WAITS`): Income a chequing statement; Portfolio,
  Performance a broker's holdings; FIRE a FIRE
  goal or a number for it (years to financial independence: a target and money reaching the
  broker, 1.0.5); Drawdown & care a FIRE goal and something invested. A page that waits is folded under
  *Waiting for data*, saying what it waits for, and comes back by itself.

### Home

- **Follows no time**: in neither `PILL_PAGES` nor `YEAR_PAGES`. Home answers *where do I stand
  now*; everything by month lives in Spending and Income.
- **No list of things to do on Home** (taken off 2026-10-28 with Rules): what waits for the user
  is asked in the conversation with Claude at each import, and a page that needs attention
  carries its dot in the sidebar.
- **Each net-worth row opens in place** to the accounts behind it, largest first, each with its
  institution, amount, share of the row, the date of its balance and any currency not the
  home one; the amounts sum to the row. So does *Less what you owe*.
- **Net worth over time** under the net-worth card: one point per month, what really was, nothing
  projected, from two months on. It is not the FIRE chart, which follows the portfolio to a target.
  A month with no update has no point, and is never drawn as if it had one: the line across it is
  dashed and the caption names it ("Jul 2026 had no update"; past three, how many). The axis is
  marked by month, every few, up to two years, and by year after that, every 1, 2, 5 or 10 —
  as many as the chart's width holds, about one per 70px. Past three dozen months the dots go and
  the line stays; the month nearest the pointer answers (1.0.6).
- **The goal first, and largest** (2026-12-02, the maintainer's choice from three drawn candidates). With a
  FIRE goal, a planning figure and a number of years, the first card on Home is *Years to
  financial independence*: the years at the size of the net-worth figure, a bar of how far the
  portfolio is to the target, `10.2% of the way, target $885,000.`, what the years assume, and
  the way to the FIRE page. It is what the tool is for, and it had been one of four cards the
  same size. When it is drawn, the Years card leaves the row of four and the row fills from its
  list. Without a goal the card is not drawn, and Home starts as it did. What it costs: the
  net-worth card moves down, below the first screen on a short window — net worth stays in the
  header of every page.
- **Then what the newest update changed**: *Since the last update* (the header's dates say when; 2026-12-30) — up to three changed
  rows and two noticed lines from the newest record, and the first thing it decided without
  asking (*Decided without asking: …*, with how many more). A change from $0 shows only where it
  got to. Nothing new is worked out: Home shows what the record holds, so the user back from an
  import sees what moved without looking for it. Not a list of things to do (below): it says what
  happened, and asks for nothing. **There is no page of updates** (2026-12-10, the maintainer: the
  Updates page said again what this card says): every record stays in `imports.json`, which the
  chat reads, and the next import day is in the header, after the day of the last update.
- **Four stat cards**, chosen by two signals, something invested and a FIRE goal (1.0.1). Invested
  with a goal: **Portfolio** (with its dry-powder share), **Years to financial independence** (at
  what reaches the broker, linking to the FIRE page; 1.0.5, in place of FIRE progress), **Invested
  in \<month\>** (pay-yourself-first, from the broker's record), **Total spent in \<month\>** (the
  month's whole spending, committed and everyday beneath it; today's month once it has a
  purchase, otherwise the newest one the statements reach. What is left of the everyday
  amount is Monthly spending's to say, 2026-11-03). Invested, no goal: Portfolio · Years · Invested. Nothing invested:
  Years, when there is a number for it. The rest fill from one list, in order, taking only a card with a
  number: Card interest (only when a statement charged some) · Total spent in \<month\> ·
  A year of subscriptions · Biggest category. So no user sees an empty card.
- **Net worth in one card, cut both ways at once**: one row per `role`, cash split by where it
  is — For FIRE / Set aside / Cash / Cash in \<abroad\> / Owed to you / Other assets (only for
  things that are not money). Each row's bar is as long as its share and coloured by `reach`
  (Spendable today / Taxed to take out / Promised to a goal / Lent out / In property / Held
  abroad); each `NWPARTS` row carries `by`, its reach split, rounded per piece and settled on the
  largest so the pieces sum to the row. Then total assets, less what you owe, and what is
  reachable today. A row appears only when the register has an item with that value. **Both
  cuts total `NW_GLOBAL`**, and rebuild.py refuses to build otherwise.
- The reach colours layer by **the cost of taking money out**, not by an age it unlocks: a
  Canadian RRSP is not locked, it is taxed.

### Spending

- **Every page answers one question, and what serves another question lives where that one is
  asked** (1.0.6, after a round of folding that only made pages shorter: the maintainer, "not serving
  any purpose"). Nothing is folded away; what is not needed for the page's question is moved or
  removed.
- **Monthly spending** — *what did this month cost, and where did it go?* The month on the cursor:
  **Spent in \<month\>** (the headline: everything the month cost, after refunds — how much is in its sum and in the
  category list's *Refunds* row, said nowhere else — with a bar and
  a key splitting it into fixed costs and everyday spending when it has both; then, only for a
  user who has set an everyday amount, one row — the allowance, what is left of it or how far
  over, a thin track bar with an even-pace marker and, for the current month, what a day can
  take); *Against a usual month* as a card once the month has closed; the category list and the
  line-by-line of the chosen category. The biggest category is the list's first row, not a card
  of its own. Until 2026-12-12 the headline was what was left of the everyday amount, which
  needed a plan first and said again what Budget says (the maintainer chose the row under the
  month's spending over moving the page to Stay on track).
- **Yearly spending** — *where did this year's money go?* The year pills, the yearly stat cards — the
  second is the monthly average, today's whatever year is shown, with how many full months it
  takes (which months it leaves out, and why, is said once, under the chart) —
  "What stands out" and the year by category side by side, and the monthly stacked chart, with the
  monthly average a red dashed line (over all categories only) and the months it leaves out greyed
  and marked ×, each with its reason under the chart.
- **A month is left out on Yearly spending** (2026-12-11): a click on a month's bar opens the month against
  the monthly average and one button, *Leave out of the monthly average* or *Count in the monthly
  average again* (`skip_month.py`, `POST /api/month/skip`). A month the tool leaves out by itself
  — a first statement covering part of it, a gap between statements — says why and has no
  button; nor does a month not over yet. In the demo, the box says to open the app.
- **What still waits for an answer is answered beside what it is about** (2026-12-30, the
  maintainer: a question about a category is not a condition of the import). Each open question is
  one row on the page it belongs to, in the page's first card under its total: a purchase from a
  merchant seen for the first time and money sent to someone not named on Monthly spending, in the
  month it happened; money received from someone not named, and pay that changed, on Income; the
  FIRE goal on FIRE. A row says what it is, its day (or how many), *to confirm* in amber, its
  answers in a list set to how it is counted now, *Confirm*, and the amount; the card's corner says
  how many there are. A transfer sent starts at *Choose* and says it is not counted as spending yet.
  Until it is confirmed a purchase counts in the category it is filed in, and the category's list
  marks it *to confirm* too. The same amount moved several times is one row. A suggestion, the
  tool's or AI assist's, is said on the row and never chosen (§6a). There is no Skip and no *confirm
  all*: what is not confirmed stays, and nothing waits for it. The header's count (§6a) opens the
  first one: the month on the page when it has one, else the newest. A missing statement is not here:
  it is answered where statements are added. `asks.py` says where each belongs; `POST /api/confirm`
  writes one answer and the page is drawn again in place. In the demo, none are shown.
- **A merchant is filed into another category on Monthly spending** (2026-12-16, the maintainer
  chose this over a picker on every row and a by-merchant view): a purchase in the chosen category's
  list opens a card under its row — the merchant, how many purchases and how much it has in all,
  the category it is in now, and the categories as pills, the current one marked and not
  pressable. A category picked asks the app first what would move — every purchase of the
  merchant, in every month, from which category, said under the pills — and only *Move to
  \<category\>* writes (`confirm.refile`, `POST /api/refile`, a look and then the write, as closing
  an account); the page is then drawn again in place. One purchase alone is never filed apart from
  its merchant (the maintainer, 2026-12-16: by merchant only). Under the side-by-side columns the
  card sits under its row, not beside the list, which has no room for it. In the demo, the rows open
  nothing. This replaced the monthly
  import's folded *Change a merchant filed earlier* list, so the change has one place.
- **Subscriptions** follows no time.
- No transactions page: a month's purchases are reached through a category on Monthly spending.

### Income

- **Income** — *what came in this year, and from where?* It follows the year only: the year's
  income as one card, its total the headline and the sources under it — Investment and Rewards
  (a card's cash back) carry their explanation, since neither reaches chequing — a line for what
  a borrower paid back, which is never income, and the months by source.
- **Surplus each month** (2026-12-11, the maintainer; it had no place in Get started, and Home's
  *Kept this year* measured it another way): under the year's income, before the chart. Its
  headline is the average a month and the savings rate, its table one row per whole month of the
  year, newest first — income from work, spent, surplus, savings rate — and the average as the
  total row; under it the months of the year that are not counted. It is the savings rate's own
  measure (FINANCE.md §1a), so a gift is never counted as earned; the average waits for three
  months, as the rate does, and the card is hidden in a year with no whole month.
- **Investment income is part of Income** (2026-12-11, the maintainer; it was a page under Stay on
  track). The page is a record of what the broker paid in the year on the pills, nothing more:
  - the **Investment row** of the income card carries its split under it — dividends, interest,
    lending, tax withheld, each only when not zero, and only when there is more than dividends to
    say — and, when some was paid in another currency, the rate it was converted at;
  - **Investment income in {year}, by holding**, a card under the chart: which funds paid the
    dividends, how often each pays (every month, every quarter) and its share — because the months
    swing with the funds' rhythms. It lists the holdings that together paid nine-tenths, then one
    line for the others together. With no dividend in the year, no card.
  - **No average a month and no share of spending**: the average counted only the months that
    paid (#148), and what investment income covers is a FIRE question. **Nothing is summed across
    years** (#147). No month-by-month table: the chart above shows each month's investment income.

### Investing

- **The headline number is Portfolio**, money that is actually invested: the `grow` accounts. It
  is the group's only denominator; dry powder is measured on the accounts at home with a holdings
  file (FINANCE.md §7a), and holdings in other currencies are listed separately.
- **Portfolio**: the stat cards (Set aside only when an account at the broker is set aside — never
  a card that can only say $0, 2026-12-11; the change since the previous update only when it
  measured the same accounts, FINANCE.md §7a), the three ways the portfolio splits — by currency, by kind of
  asset, by account (each as the broker names it, a fund abroad by its institution; 1.0.9, in place
  of the buckets), each ring with nothing in its centre (the portfolio is the card above, 2026-12-30) —
  the holdings table under them, and the exchange-rate card that goes with the
  by-currency split. The dry-powder card is there only when a holding group has a target band.
- **The holdings table** (Portfolio's since 2026-12-11; it was the Holdings page): every
  position, by role or by account, the Accounts column always visible. A fund held in another
  currency shows that amount beside its home-currency value. **A slice of a ring, or its name,
  picks the holdings in it**: the ring dims the rest, the table lists only those (what is set
  aside is in no ring, so in no pick) and says so beside its tabs, with an × to list every one
  again; a second click on the slice does the same. One pick at a time. No line says how to pick:
  the ring answers the pointer (§5b′). An old link to Holdings
  opens Portfolio.
- **Performance**: *Against \<benchmark\>* — the same money bought into the fund `rules.json`
  `benchmark` names, on the days it actually went in, drawn as that fund's daily line against the
  snapshots of the accounts with a holdings file (FINANCE.md §7a), dashed marks where money moved; three stat cards (your growth
  accounts, the same money in the fund, the difference); under a year of history, a note that it
  is too short to judge. With a benchmark named and fewer than two snapshots to compare, the
  chart says how many there are. Then *What you put in, and what the market added*, on the same
  accounts, with a line under it naming the portfolio accounts that have no cost on file.
- **No Rules page, and no rule judged anywhere** (taken off 2026-10-28, until the basics are
  finished). `rules.json` still carries the buckets, the band and the principles; the page shows
  the dry-powder share as a number, with no band, mark or dot, and the old link to Rules opens
  Portfolio.
- Money held in another currency is not a page: its accounts are a card on **Accounts**, its
  funds are rows in **Portfolio**'s holdings table.

### Plan

- **No Emergency fund page** (2026-11-24): counting everything that could be spent today
  counted next month's rent as an emergency fund. Saving toward one is a line of the plan.

- **Budget** — *is my plan holding?* It follows the month cursor and the year (1.0.6). First the
  answer, **Everyday, month by month** (everyday spending against today's everyday amount, the
  overspend in red, the open month faded, and in how many closed months it held); then the plan;
  then **Where the income went** for the month on the cursor (the plan as flows, each marked
  planned, and titled for the plan rather than the paycheque when it asks for more than
  take-home; the everyday amount fanning out into that month's categories — refunds a source
  coming in, an overspend a second source from savings, so every band is its real size and the
  total is Everyday's). No category caps. Below the split, a Funds card appears
  only when the user has a fund: each one's set-aside amount against its goal, what the plan adds,
  and when that pace reaches the goal.
  - **How each month's income is split**: one stacked bar cutting take-home into the committed
    payments (one segment each) / Invest / Everyday / Unallocated, with one
    line per part beneath it. Take-home, Invest and Everyday are sums of `funds.json`
    `plan.flows`, derived at load; Unallocated is what nothing names and stays where the
    paycheque landed.
  - Invest and Everyday can be edited on the page (`.bud-edit[data-pk]`, kept in the
    page's state, §4, never written back). Parts that add to more than take-home get a
    `noteBox`.
- **FIRE** answers *when*: **Years to financial independence** first — one range of years, at
  what really reaches the broker, and one sentence with that pace and the target — how the pace is
  taken (the recent months' average, last month, or the plan) is the pace's sum (2026-12-30); under it what is kept each month, split by its job, with the
  savings rate as the reason (FINANCE.md §1a). Then *Invest more each month*, a slider in dollars,
  the years it saves, and a chart of what is invested growing to the target's dashed line, now and
  with the extra, each line named where it arrives and shaded one point of return either side.
  The target in the first sentence opens where it comes from: the planning figure, what a
  month really costs after FIRE, fixed costs when there are any, the gap between the two (amber
  past 10%), the sum × 12 × 25, and a link to change the figure in Settings.
  Then two stat cards, the progress bar and what is still to go — no Target card: the target is in
  the first sentence (2026-12-30) — and *If you stopped adding today*: the year and the age
  today's money reaches the target alone, in one sentence, and the return assumed.
- **Drawdown & care** answers *will the money last as long as I do?* First the answer, two
  cards side by side: what a steady return gives (*Lasts to 95* or *Runs out at 88*, at the
  return setting) and how often real history did as well (*Lasted in 11 of 46*, in amber under
  nine in ten) — one without the other is the friendly half (1.0.6, the maintainer). Then the ages
  that move it: stop adding, start taking, light care at home, a care home, which home, and an
  **age** chart to 95 (blue adding, green growing alone, amber taking out, then care). The ages
  start where the FIRE page ends (no sentence introduces them) — adding until the year the money reaches the target, taking
  from the year after — and from 55, 80 and 88 when there is no such year. Then *The money* (the
  pot when taking starts, what is taken a year, the withdrawal rate, a shortfall when there is
  one, pensions) and *Care* (each kind and what it costs a month, the whole bill, what more care
  would need) side by side; the what-ifs are the sliders'. Last, *Would it have lasted?* — the
  drawdown replayed through every whole stretch of real years since 1928 (`RET_HIST`, the
  portfolio's mix today, real returns): the worst start and the middle case, one bar per start
  year (green up = what is left, red down = how early it ran out), and a note that this is
  American history and the stretches overlap. Only the years of taking money out are replayed;
  the first day's pot is the steady path's.
- **One name for a month's spending** (2026-11-05, the maintainer): **A usual month** is the average of
  up to twelve full months, unusual ones left out — on Yearly spending and Monthly
  spending's comparison, and the only average of a month's spending the page shows (2026-12-11: the
  year's own average beside it on Yearly spending was a second figure, and is gone). The **Planning figure**
  is the one the FIRE target is built on.
- **The old planning page is gone** (2026-12-11, the maintainer: it was two halves of other
  pages). Until then *Monthly spending* was a page of the planning figure against what is really
  spent; its usual month and bar chart are Yearly spending's, and its planning figure opens from
  the target on FIRE. An old link to it (`#p=base`) lands on Yearly spending. The name *Monthly
  spending* now belongs to the page that was *This month* (above).

### Accounts, and the Monthly import

- **Accounts sits under Home**, right below it in the sidebar (2026-11-03, 2026-11-05): it answers
  *where is my money*, which is net worth opened up, and *is the data in* — Statements was a page
  of its own until 2026-12-11 (the maintainer: one table answers both). **No cards above the
  table**: the header carries net worth and Home cuts the money by purpose; the four it had
  (Net worth · Cash · Invested · You owe) repeated both.

- **An account has one name, on every screen** (2026-12-11, the maintainer): the name the user
  gave it, as typed, then ` ·` and the last four digits of its number — *Primary Chequing ·4471*.
  The Accounts list, both transactions tables, Home's lists, the gaps and
  the monthly import's panel and report all say that, and nothing else; under it the Accounts
  list says the account's kind. A broker's id with letters in it adds no digits (*TFSA*). The
  name is the user's and is never translated; the kind (*Chequing*, 支票) is the tool's word, in
  the page's language (`acct.kind.*`, which the setup screens read too). A document of one
  account is that account; one of several, or none, keeps its own name (*Holdings*, 工资单).
  `names.py` in the update-dashboard scripts is the rule; the build writes each name into
  `ACCT` as `shown`, and the page's `acctName(key)` reads it — no screen puts a name together
  itself. Until then one account was *Primary Chequing*, *BMO 4471*, *BMO chq* and *Chequing
  4471* on four pages. **R11** reads every page, in English and Chinese, for those other forms.

- **No To do page** (taken off 2026-10-28). `tasks.json` and `decisions.json` are still
  written and read by the import; nothing on the page lists them, and an old link opens Home.
- **No Updates page** (taken off 2026-12-10). The newest update is Home's *Since the last update*;
  an old link to Updates opens Home.
- **Accounts**: one row per place money sits — a bank or broker account, a card, a loan, money
  lent. **A home, a car or anything else that is not money (`role: none`) is not an account**: it
  is on Home under Other assets, and here only in the reconciliation (2026-11-03, the maintainer).
  **Grouped by what the money is for** (2026-12-16, the maintainer, after looking at how other
  money apps list accounts — by kind or by role, never by bank): *Portfolio*, *Set aside*, *Cash
  on hand*, *Owed to you*, then *Liabilities*, the biggest account first inside each; each group a
  band in ink with its total and a gap above it. It was by institution, with a column for what
  each account was for and how soon its money could be reached, and that column said one thing
  twice (*Set aside · Reserved for a goal*): the group says the purpose now, and how soon the
  money is reached is said only where the purpose does not already say it — beside the type.
  Four columns, in reading order: the account (its name and number, and beneath it the
  institution, its type and what is true of it — *Taxable on withdrawal*, *Assets abroad*, a
  debt's *Owed on* what it sits on), the balance, the heaviest thing on the row; its **share** —
  on a group's band, of all that is owned; on an account, of its group, and none in a group of
  one; and the date (with the year when it is not this year; amber, with its age on hover, past
  30 days — never a ⚠, which is kept for what is unaccounted for). A balance under a dollar is
  muted. **A typed balance says so** (2026-12-14, the maintainer): a `stated` one, or an
  account abroad (`foreign.json`) — typed, which no file can check — carries a small grey
  *Entered manually* beside it; a checked one carries nothing, so the mark stands out. The open
  account says every balance's source in a *Source* line (statements, the broker's files, typed,
  money lent less its repayments; none yet, before its first file), `srcOf` in the
  page. How current it is is its *As of* line, the days since in amber past 30; the open account
  has no line of its own for the statements, which said the same day again (2026-12-15, the
  maintainer). Its year of statements and the months it misses count only the documents that
  carry its balance (`docsOf`): a broker's export for an account the export values, its own
  statements or downloads for any other — never the activities export that lists a cash account
  and carries none of its balance. **The balance column is in the home currency throughout**: an institution is
  one figure, and an account held in another currency shows its dollar value with its own amount
  beneath and the rate on hover (§7). **No table folds** (2026-12-11, the maintainer: the
  triangle was ugly): a group row is its name and its sum, nothing to click — Accounts by
  institution, Portfolio's holdings by role or account. **A statement still missing is said on its
  account's row**, under the date, in the amber of the ring that marks it: *August statement
  missing*, two months by name, more as a count with every month on hover; with nothing missing,
  nothing (§5c). The **last row is all accounts in the home currency**,
  and beside it what is owned outside accounts and that the two make the header's net worth;
  when they agree nothing more is said (a check that passes is not shown, §5a), when they do not a
  ⚠ with the difference; its explanation states each rate. Money lent is a row like any other; its
  balance opens what was agreed and what has come back. No card for money abroad and none for
  money lent: the table already says both. **What is still unaccounted for sits on its row**
  (2026-11-03, the maintainer): a ⚠ beside the balance of the account a gap belongs to (`gap` in the
  register), or of a borrower gone quiet, with what, why and how to close it on hover; a gap that
  belongs to no account (`standalone`) is one small line above the table. With none, nothing is
  shown — no card saying all is well. The source is `findata/register/accounts.json`, **a
  register, not a second set of books**. Under the table, **What no file shows yet** (`GAPS`, from
  Statements in 1.0.6) — **only when there is something in it**: with nothing missing the card is
  not on the page and its name is not in the sidebar (2026-12-06, the maintainer, of a card that said
  only *Nothing missing*: a wasted place) — and **Every row in your bank accounts** (1.0.1, from Income in 1.0.6;
  like the card above it, there only when there is a row, so a user with no bank statement
  sees no search box over an empty table; with one section left on the page the sidebar lists
  none, a list of one being no list):
  each typed ledger row — transfers, fees and e-Transfers one row each, newest first, sixty at a
  time, the year beside a date that is not this year's — with a search that reads the label and
  the bank's own words, and one pill per account when there is more than one.
- **One account opens beside the list** (the maintainer, 2026-12-06: *where a thing is seen is
  where it is changed*; the window's structure is hers too, a list with the opened thing beside
  it). A click on a row puts that account in a card to the right of the table — its balance, the
  balance's date, its newest statement, what it is for, and **this year's statements**, twelve
  months of marks with their key (§5c) — and the table stays. Under 1120px there
  is no room beside it, so the account takes the table's place, with *All accounts* above it as
  the way back. A mark at the end of the row says it opens (2026-12-26). What can be changed there
  is shown only when the app serves the page.
  **Change what {account} is for** (2026-12-11) turns the card into the four purposes, the current one
  marked and off; picking one asks the app what moves — the portfolio, the money set aside, FIRE
  progress, each as before → after — and one line that net worth does not, then *Cancel* and
  *Change* (`set_role.py`, FINANCE.md §7). A debt, money lent and a closed account have no such
  button. **Close {account}** is next to it; the demo says to open it with the app, and
  money lent has no such button (a loan is settled, not closed). The press turns the card into a
  second screen: the day (today unless changed; between the account's own newest data and
  today), one sentence with the last balance and what net worth does — down by it, up by it for
  a card that still owed, unchanged at 0 — one line on what stays and what stops, then *Cancel*
  and *Close*. The sentence's figures are the app's (`close_account.py`, the page's own sums),
  asked before anything is written, and nothing is written until *Close*; a day out of range
  leaves *Close* off with the reason beside it (6a, rule 9). An account a savings goal, a Budget
  line or a debt still points at gets that reason and only *Cancel*. **Closed accounts are a last
  group under the total** they are no part of, each at $0, with the day it was closed where the
  others carry the day of their balance; opened, one shows that day, the balance before and its
  newest statement, and **Reopen {account}**, which writes at once. Every button and sentence on
  the card says the account by its name, never "this account" or "it" (2026-12-18). Given up: on a wide
  window the card stays open until another row is chosen; an account's name, what it is for and
  its number cannot be changed here yet.
- **Add an account** (2026-12-26, the maintainer's choice of three drawn: beside the list, a row in
  the list, or a window over it) is a button at the head of the list, there when the app serves a
  folder that is set up. The form opens where an account opens: the bank, the name, the type, what
  the money is for (set by the type, as the setup sets it, and free to change; a debt is not
  asked), today's balance, which may be left blank, and the setup's own line on what happens to a
  typed balance. Its first line sends a user who has a file to the monthly import, which reads the
  name and the balance off it: this form is for an account no file shows, and there is no second
  place to drop files. What is missing is marked on its field with the reason under *Add*, and
  nothing typed is lost to a refusal. The account added opens beside the list. An account typed by
  hand that no file has read yet also has **Remove {account}**, on the screen *Not my account* uses:
  what net worth does, that no record is kept, and to close it instead if it was really used.
  Given up: a home or a car cannot be added here, since the page lists none (they are on Home),
  and a typed balance is in the home currency.
- **No Statements page** (taken off 2026-12-11). What arrived each month is the account's: a month
  still missing on its row, this year's twelve in the card it opens (§5c). An old link, and the
  header's dates, open Accounts.

### Settings

- The last row of the sidebar, with a gear (1.1.0). **Three sections, listed on the left the way
  the Claude app lists its settings** — below 1120px, a row of tabs on top —
  each its rows under the tab that names it, with no title saying the name again (2026-12-30):
  a name, one line of what it is where it needs one, the control on the right.
- **Your numbers** (1.0.5, FINANCE.md §8e): the numbers that are the user's to choose, one row
  each, under the four stage names as small headings. The rows are `settings.py`'s table; the
  page lists nothing itself. **A value outside a row's range is kept in its box**, ringed red,
  and a red line under the box says the range from that row of the table and that nothing was
  saved; typing in the box again takes both away (2026-12-11: the box used to go back to the
  old value without a word, and the user could not tell why).
- **AI assist** (1.1.0): a switch, and — on — a *Service* menu (Claude (Anthropic), ChatGPT (OpenAI), DeepSeek, and
  *Ollama on this computer* only when it is running here, without its cloud models), the *API
  key* (pasted, then shown as *Saved* with *Replace*; for Ollama a *Model* menu instead),
  *Usage* (asked this month, on since, merchants it suggested, suggestions you kept) and *What
  was sent* (each request: the day, the service, the merchants). The user chooses a name and
  pastes a key, never an address or a model name. Before a key is saved, two grey lines say
  that unknown merchants go to that company by name and that a key is paid for in advance.
  Turning it off deletes the key. What it is set to lives with the app
  (`.firetoad/`), never in the page or in `findata/`, so the section asks the app when it is
  opened; in the demo, it says it works with the app.
- **Software Update** (2026-12-06, the maintainer; rows since 2026-12-30, the maintainer's pick of
  three drawn candidates, after a Mac's System Settings › General › Software Update: 学习 apple
  精简信息), between AI assist and About, one row a thing. **Installed** — `FIRE Toad 1.4.0` on the
  right. Below it, what the last check found — `Up to date`, `Unable to check for updates: the update
  server could not be reached. Check your internet connection and try again.`, or `Not checked yet.`
  — with `Last checked: today at 14:32` under it and *Check for Updates* on the right (`Checking for
  update…` while it runs). A newer version takes that row's place, above Installed: its name, the
  day it was released (or that it is being downloaded, or downloaded and about to open), *What's
  new ›*, which opens its notes in place as the release gives them (the changes only, without the
  install lines; the Chinese page shows a release's Chinese notes when it carries them, else the
  English with `更新说明暂仅提供英文。`) and *Full release notes ↗*, and **Update Now** on the right:
  asked once in a dialog, it downloads and checks the new version, then the app quits and opens
  again as it (after an import or a save that is writing has finished; `FIRE Toad 1.4.1 is
  downloaded and verified. FIRE Toad will quit and open again…`). A copy that cannot update itself
  (run from Python, or not in Applications) shows *Download from the website ↗* instead, and one
  line saying why. Then *Install new versions automatically*, the switch, on unless the user turns
  it off — moved here from About on 2026-12-06, as Automatic Updates sits in a Mac's Software
  Update. Checking by hand works with the switch off, asks only for the newest version and counts
  nothing (`updates.check_now`). Last, the *Privacy & Terms ↗* link. The app menu's *Check for
  Updates…* (检查更新…), after *About FIRE Toad*, opens this section, and the panel's line about a
  newer version links here (*View update ›*). In the demo, one line says it works with the app.
- **About FIRE Toad** (2026-11-28): *Version*, and under it, only when a newer version is out, that
  it is and *Software Update ›* (2026-12-30: with nothing new it was a second way to the tab
  beside it);
  *Anonymous usage count*, a switch, on unless the user turns it off; the *Privacy & Terms ↗* link.
  A user who said no to 1.2.1's *Check for new versions* finds both switches
  off and one shaded line above them saying so (in About and in Software Update, beside the switch each keeps), with *Keep both off* (2026-12-02, the maintainer:
  ask once more, here only, never a card on the panel); turning either switch on, or *Keep both off*,
  answers it, and nothing is sent until then (`updates.waiting`). Last, *Contact us*,
  a button that opens the user's own mail app on hello@firetoad.app with the version in the
  subject. The switch's state lives with the app (`.firetoad/`, `updates.py`) like AI assist's;
  in the demo, the switch is greyed and one line says it works with the app,
  and *Contact us* still works. **What a switch did is said** (2026-12-01, the maintainer: the app
  acted and the user never saw it): turning one runs the day's check at once, a toast says what came of it
  (`Automatic updates are on. FIRE Toad 1.2.1 is the newest version.`, a version being
  downloaded, a check that got no answer, or that a switch is off), and Software Update's card
  keeps the last result (the section asks the app again every few seconds while a download runs,
  and a toast says how it ended). There is no list of the requests (the maintainer, 2026-12-01); they are logged in `.firetoad/log/updates.jsonl` for support.
- **Nothing technical, and every agreement in one place** (2026-11-29, the maintainer). A switch says what it does in
  one plain sentence. What is sent, to whom, how often and on what terms is written only in
  `PRIVACY.md` / `PRIVACY.zh.md` (隐私与条款 / Privacy & Terms, on the site at /privacy/), and
  About FIRE Toad, Software Update and AI assist each end with the *Privacy & Terms ↗* link, nothing
  around it (2026-12-30). No service that receives
  the request (GitHub, GoatCounter), no internet address and no counting schedule appears in a
  Settings string; S12 in check_design fails one that does. AI assist names the companies, because
  choosing one is the setting.
- **A change is saved as it is made.** No save button and no draft: the number shows at once,
  the local app writes it, and the page loads again when every change has been answered and
  nothing is being typed. A row that differs from its default says the day it was changed and
  offers the way back; a refused or unsaved change puts the old number back and says why in one
  line at the foot of the window.
- **The same control on the number's own page.** The two plan figures are changed on Budget —
  one value, one script, wherever it is typed. Planning spend is changed in Settings only: FIRE
  shows it with what is really spent, and links there.
- **In the demo, a change is shown and not kept**: the demo is nobody's data, and the page says so.

### Glossary

- At the foot of the sidebar, in no group: every finance term and every coined word (§5b′),
  finance terms first, grouped by letter.
- A concept entry may carry a second layer, **Why it works**: folded under the entry on this
  page only, never in the hover. A few short paragraphs on the reason behind the concept, then
  *What people get wrong*. Like the entry it is the same for anyone — no user's numbers, no
  advice ("you should"), and no figure that changes by year (a yearly contribution limit), since
  the page would carry it stale. Entries that share one reason share one text.

## 5. Interaction

- Affordances are **shown, not explained**. Clickability is carried by pill states, hover
  backgrounds, and highlighting or dimming; an "everything" state is an All pill, never a "click
  again to show all".
- Charts have hover tooltips (dark bubble, white text), **one fact per line** — break with
  `<br>`, never string them on `·`.
- Legends isolate a single category on click: the selection is highlighted and the rest dim.
- **Explanations** (§5b′): a term with a dotted underline shows its dictionary entry when it is
  clicked (or Enter on it), in a card that stays until a click elsewhere or Esc, with *In the
  Glossary →* at its foot — the Glossary is one more click, never the first (1.0.7, the maintainer:
  nothing opens by itself, and one click does not take the reader off the page). A tappable
  number shows its sum on hover. Both use one floating light card, clamped to the viewport.
- **There is no `?` mark.** Every explanation is a term or a sum.
- **Changing data from the page** (2026-12-16, the maintainer: FIRE Toad is no longer only a
  dashboard). The page is the app's screen, so a number may be changed where it is read — any
  page may carry the control. Every such control asks the app: one request to the script that
  owns the change (`appPost`), then the page shows what the files now say (`appRefresh`): it takes
  the values `rebuild.py` writes into its file from the app (`GET /api/data`) and is drawn again
  where it is — the page, the month, how far down — never loaded again, which flashed and went
  back to the top (2026-12-16). The page never writes a file itself (S15). On the demo on the website the control is
  greyed or hidden and one line says it works with the app, as in Settings.

## 5a. The top of the page, and the page header

- **The window itself never scrolls** (2026-12-11, the maintainer: like the Claude app). The sidebar
  and `main.main` are the height of the window, each with **38px** above it inside it, and each
  scrolls on its own — the content column with 72px at its foot. (Inside, so that the header's
  right side, when its lines are more than its 92px hold, still shows above the rule.) Content never touches the top of the window. A page change puts the content column back
  at its top; anything that jumps to a place in the page (the Glossary, a Settings row) scrolls
  the column, never the window.
- **Every page has a `.pghead`**, a 1px rule below it and `margin-bottom:20px`:
  - Left: an **eyebrow** (its section, 10.5px uppercase grey) and the **title at 25px**. No
    line of description under it.
  - Right: **Net worth**, on every page, a tappable sum, and under it **one line of dates,
    nothing else** — *Complete to* (the oldest of every required source's newest statement: the
    day all accounts are in up to), *Updated* (the last update) and the next import day — and,
    when the app serves the page, how many answers are waiting. Clicking the dates opens
    Accounts. What is missing is said once, on the account's row there. No line gives today's date: the
    computer's clock does (the maintainer, 2026-12-11).
  - **Once the header has scrolled away, a slim bar keeps its right side** (`#pgBar`, 44px, the
    page's colour with a 1px rule under it): net worth and the same line of dates, drawn by the
    same `drawHeaderMeta()`, and nothing else — the title goes with the page (2026-12-11, the
    maintainer: "only net worth and the dates"). It takes no room in the flow, so nothing moves
    when it comes and goes; a sticky panel in the page (Settings' list, an account's side) sits
    below it.
  - **The two rules line up**: the sidebar wordmark and `.pghead` share `--headh:92px` and are
    both fixed-height with a bottom border, so both rules land on the same y on every page.
    Change the variable, never one side of it.
- The top of the sidebar holds only the coin mark and **FIRE Toad** with the user's name
  beneath (it clicks back to Home): flat colour, no gradients or shadows. No data date there —
  freshness belongs to Accounts.
- **A number in the page header is not repeated in the page**: no page has a Net worth card.
- **Checks never appear on the page.** A page whose checks fail is not built.
- **The page's day is today's** (2026-12-04). Its "today" is the day it was built,
  and the app builds it for today before serving it. A page left open past midnight would go on
  counting ages, the month and what is due from yesterday, so — served by the app — it takes
  today's from the app and is drawn again where it is the next time it is looked at on a later
  day, once the app has answered, and says nothing: what the app can do by itself is not asked of the user (chosen over a line
  with *Reload* on it, which a user who keeps the tab open would have met every morning).
  Only a page the app could not build for today — the folder's data is newer than the app, or
  an import is running — says so, in one line under the heading: `This page still takes Dec 4
  as today and cannot be updated to today yet. Your data is not affected. Reload it later.`
  Such a page does not load itself again. The line names the day by what the page takes as
  today, never as *data as of*: that phrase is the header's, for how far the statements reach.
  The demo, in the app or on the website, never does it and never says it. Given up: a
  reason in the line — a folder newer than the app is explained on the panel only.

## 5b. How copy is written

- ❌ **Never string facts on `·`.** ✅ `·` only between **parallel nouns** — a list of account
  names, a list of tiers — never between sentences.
- **One fact per line**: several data points are label-left / value-right rows (`metaList()`,
  `.meta`), not squeezed into a sentence.
- **Sentences are written as sentences**, with a subject and a full stop:
  `You are 34% of the way to $800,000, on track for Jun 2036.` — not
  `34% of $800,000 · base case (5%) Jun 2036`.
- **Warnings use `noteBox()`** (pale yellow with a `!`), and only for something that needs
  action.
- Plain words over jargon: `after refunds`, not `net of refunds`. A term the page keeps gets a
  Glossary entry.

**The page talks about your money, never about itself.** Lint **S8** scans the page code, not
the user's own prose in the data:

1. **No first person.** The page never says "I": `Last received`, not `Newest I have`.
2. **Conclusions and actions, not provenance.** How a number was made goes in its sum, never in a
   card.
3. **No rule numbers, file names, constant names or account IDs on screen.** A rule is called by
   what it means (`set aside`, not `rule 2`); an account by its name in `accounts.json`.
4. **A status is a status; a report is a report.** A rule on the Investing pages is one line
   computed today, ✓ or how far off. What an update noticed is Home's to say, once.
5. **A warning ends with what you can do.** `Not filed yet — the Sep 5 statement is ready to
   download.`
6. **Numbers about your money, not the pipeline.** Never `10 of 12 sources fresh`; instead
   `Chequing and savings are older than a month`.
7. **No lecturing.** No `worth knowing`, no `read this as`, no `that is X, not Y`. Your own
   principle may be shown, in one sentence, marked as yours.
8. **One thing is said once** (2026-12-30, the maintainer, after Software Update was redrawn as a
   Mac's). Before a sentence goes on a screen, look at what the screen already says. A number the
   header carries is not said again in the page; a card's title does not repeat the page's or the
   tab's; what a button or a confirmation says, the sentence beside it does not; a thing that can
   be clicked looks like it, with no `Click …` line; a word the Glossary defines is not defined on
   the page, and how a number is worked out is its sum; a long explanation folds away or is a link.

The prose fields of `imports.json`, `decisions.json`, `plan.json` and `rules.json` reach the page
too, and the import writes them to the same rules (update-dashboard, Step 7).

## 5b″. Languages (2026-11-25; any number since 2026-12-06)

- **One table says which languages there are**: `update-dashboard/scripts/languages.py`. Each row
  gives the language's name in its own words, its `<html lang>` tag, how its numbers, money and
  percentages are written, how a list of words is sorted, which counts take the singular, its
  macOS name and where the website keeps its pages. A row is `full` (every string written and
  read; in the language list) or `draft` (strings may be missing and show in English; reached
  only by `?lang=`). The page is handed the table as `LANGS`, the panel, the setup, the server,
  the window and the Mac bundle's `CFBundleLocalizations` read it, and the checks loop over it.
  Adding a language is a row there and its column in the string tables, nothing else.
- Every sentence the page shows is a key in `templates/dashboards/strings.json`, one column per
  language, read through `T(key, vars)` / `TN(key, n, vars)` (plurals: `_one` / `_many`, chosen
  by the language's `one` list; `TX(key, n)` for a form only one value takes, such as `1st`) or a
  `data-t` attribute on static markup. The panel's and the setup's sentences are `S` and `W` in
  `local-app/scripts/strings.py`; categories' names are `categories.LABELS`, Settings rows'
  `settings.TABLE`, the banks' download paths `parsers/support.py`. Nothing on screen is typed
  into the page code. **S11** holds it: every key the page reads exists, English and every full
  language are there, no column names a language the table does not, each fills the English
  placeholders (a singular row may add or drop `{n}`), no English is typed into a script string
  or into markup without `data-t` (a string that is data, never shown, says `S11:` on its line),
  and **no code compares the language with a language's code**: what differs between languages
  is in the row or in a string, never in a branch.
- Never build a sentence from pieces in a fixed order: the whole sentence is one key, values go
  in as `{placeholders}`, and so do separators (`common.list_sep`, `common.comma`,
  `common.full_stop`), dates (`common.date_md`, `common.date_mdy`) and ordinals. Dates, money,
  percentages and lists go through the helpers (`dLong`, `cash`, `pctTxt`, `listJoin`…), never
  `MN + " " + year` or `"$" + n`.
- Chinese is written the way a bank or brokerage app writes it, not spoken (the maintainer,
  2026-11-25): 支出 not 开销, 尚未 not 还没, 看板 never 仪表盘. A finance term a newcomer may not know
  is used and given a Glossary entry, not paraphrased. French follows the same rule.
- **One rule says which language a screen speaks** (`languages.choose`): the user's choice,
  `.firetoad/settings.json` `lang`, set in one place once the dashboard exists — Settings › Language,
  each full language in its own name — and, before it does, by the language menu on every setup
  screen and on the setup's last step in the panel (the monthly panel has none); else the first
  of the system's preferred languages that is a full one here; else English. The app opens every
  page with `?lang=` that choice, and sends an address without it
  on with it, so the dashboard, the panel, the setup and the window's title always agree;
  switching POSTs `api/lang` and reloads the page. The menu bar follows the system's language, as
  every Mac app's does. The live demo, outside the app, applies the same rule itself:
  `?lang=`, else the language that copy last switched to, else the browser's languages, else
  English. The choice is never built into the page: the built page depends on `templates/` and
  `findata/` alone, never on the menu or on the language of the machine that built it, so
  switching never leaves it stale (T1). **R10** draws every page in every language but
  English, drafts included, at the narrowest and widest widths: no key names on screen, no
  undefined, no sideways scroll, and `<html lang>` is the row's tag.
- What the user typed (account names, plan lines, holding groups, care tiers) is shown as typed,
  in every language — unless the record carries its own translation beside it, an optional
  `"translations": {"<code>": {"<field>": "<text>"}}` (`{"name": "Emergency fund", "translations":
  {"zh": {"name": "应急金"}}}`; in a map such as `skipMonths` each language's object is keyed
  like the map). The page's `own(o, field)` shows it in the page's language; without it nothing
  changes. The demo user's labels carry Chinese (`tools/demo.py`). Schema 23 moved the old `zh`
  objects here (`tools/migrate_22to23.py`).

## 5b′. Words on a card

A card carries at most three lines of text, and each has one job. Anything that does none of
these jobs is deleted, not shortened.

| line | job | rule |
|---|---|---|
| **label** | names the thing | a noun phrase of at most four words: `Net worth`, `Total spent in Oct`. No verb, no sentence, no colon, no "your". |
| **value** | answers it | one number with its unit; `$838 of $1,300` is still one number. |
| **status** | the one fact the value cannot show | optional; at most seven words, one fact, no `·`, never a restatement of the label, never where a number came from. `On track for May 2039`, `Both transfers landed`. |

- **Explanations are never on the card.** A word that needs one is a **term**: dotted underline,
  click for its entry, and from the entry one more click for the Glossary. A number that needs one is **tappable**:
  hover or tap it for how yours is worked out.
- **A term's entry is a dictionary entry**, the same for anyone: the word, its part of speech,
  one sentence, a formula where there is one, an example in round numbers, *see also*. Never the
  user's numbers, never a name in another language. Words the page coined (`Set aside`, `Held
  abroad`) get an entry too, saying what they mean on this page — and it does not look like a
  dictionary entry: no part of speech, a gold rule down its side, headed *A FIRE Toad word*.
- **A number's explanation is a sum**: the parts as label / value rows, a total line only when
  they add up, then one line of what is in it or left out. It is where the user's own
  descriptions in `plan.json` appear.
- **One name per thing, everywhere.** The Glossary is the authority: a word that is in it is
  spelled that way on every page (`Set aside`, never `Earmarked`).
- **A summary is a row, not a warning.**
- **Money is written one way**: `$1,300`, `−$48.15` (a real minus, before the dollar sign, never
  `$-48.15`); a date as `Oct 25`.
- **No instructions and no provenance in the text.** Not "Click a category to read it on the
  right", not "Projected from each subscription's own rhythm since your newest statement".
- **No subtitles**, on a card or under a page title.

## 5c. What arrived, per account

Statements had a page of its own, one row per file and twelve months across, until 2026-12-11; a
file is the tool's unit, an account is the user's, and one broker export carries several accounts.
So it is read per account now, by one rule (`docMonth`) over the files that carry it (`docsOf`).
Which months are due and which never arrived is `owed.py`'s answer (`STMT_OWED`), the one the
monthly import's first step gives; the page works out neither (2026-12-30: it went by the
calendar, so a savings account was *missing June* for good, though July's statement opened on
May's closing balance and covered June).

- **A month is one of four things for a file**: filed; due and never arrived; not due yet (that
  month's statement has not closed); or nothing — a month it has no statement for at all, before
  its first (`from`), after its last (`until`), its accounts closed (`docOwes`), or one its bank
  sent none for: the statements either side meet, or the user said it cannot be had. **A mark has one
  meaning** (2026-12-06, the maintainer). For an account, a month is missing when any file that
  carries it is; a file asked for on demand is never owed.
- **Only a monthly statement is owed a month at a time** (`live.monthly`: a PDF with a closing
  day). A broker's export or a bank download is a span of rows or a snapshot taken on any day,
  and one taken later covers what an earlier one would have: its months are marked where it was
  filed and never missing, and an old balance is said by the account's date, in amber past 30
  days, as the monthly panel asks for a fresher file by the same age (2026-12-16: an activities
  export of 14 December, every day of November in it, left November missing on every account).
- **"Due" is judged by each statement's own closing day** (`documents[]` in the register), not by
  the calendar month, and from three days after it (`owed.GRACE_DAYS`).
- **The account's row says only what is missing** (§4, Accounts). **No sentence lists what is still to bring** (2026-12-10): the row
  says it once.
- **The account's card draws this year**: twelve months across, three marks — **filled black dot**
  = filed, **hollow amber ring** = due and never arrived, **small grey dot** = not due yet — and
  under them the key, each mark beside two or three words. The current month's column has a deeper
  background (`td.now`). Earlier years are not drawn: what is missing from them is on the row.
- **An account no file carries** — typed by hand at setup — shows no year and nothing missing.
- **A file whose accounts are all closed** owes nothing, and does not hold back *Data as of* under
  the net worth; **a file with a last month** (`until`: a card replaced, its account still there)
  is owed up to that month and not after. Where each file ends is `DOC_ENDED`, worked out by
  `live.py` through `rebuild.py`; the page does not decide for itself whether an account is still
  in use or a document still printed.

## 5d. Measured constraints

Each of these is checked by `check_design.py`.

- **Contrast**: `--muted` is `#75736d` (4.62:1 on a card). It carries the 10.5–11.5px label
  text, so recompute the contrast whenever a grey changes.
- **Line width**: long text is capped so a line stays 60–90 characters — `.meta` 720px, `.say`
  820px, `.note-box` 900px, an alert line 880px, sliders 560px.
- **A card is not drawn far outside its content**: a card holding only one capped list gets
  `.tight` (780px).
- **Stat cards are flex**, `flex:1 1 190px; max-width:340px`, never grid `auto-fit` with a
  fixed maximum, which lays its tracks at the maximum and wraps a fourth card.
- **A page is as long as what it has to say.** A short page is not padded and not merged into
  another (2026-10-29: the rule that every page fill a screen was retired; Home is short on
  purpose).

## 5e. Motion

**The old limit is retired (2026-12-02, the maintainer).** Until that day this section read "two
things only": a page fade, reduced motion, nothing over 500ms, and motion that "never performs
an entrance". It was written when FIRE Toad was a page opened as a file. It is an app now, and
the maintainer wants it to feel modern, so the limit no longer holds. What replaces it is hers to
design and is not written yet; until it is, each new motion is shown to her as a drawn candidate
before it is built.

What moves today:

- **A 120ms fade and 4px rise on page change** in the dashboard, `ease-out`, so a change of page
  is seen without reading the title. Pure CSS:
  `section[data-pg]:not([hidden]){animation:pageIn .12s ease-out}`. Toggling `hidden` replays it
  by itself, once per page change — never on a month switch or a slider drag, which a class
  added in JS would also trigger.
- **The end of the setup**: when the page is built, the toad of the logo hops once (620ms) and
  28 pieces of paper fall once; it is over in 1.75s and does not repeat. The maintainer chose it from
  three drawn candidates (a hop alone, a hop with paper, a hop and then the net worth). The
  reason is the peak-end rule — an experience is remembered by its strongest moment and by its
  end — and the setup is the longest thing a user does here. A judgement, not a measurement:
  nobody has been timed or asked with and without it. What it costs: the move to sorting, which
  used to follow after 1.5s, now waits until the paper has fallen (measured 2.2s).

What still holds, each for its own reason and not for restraint:

- **`prefers-reduced-motion: reduce` turns motion off.** An accessibility floor, not an option;
  at the end of the setup the toad stands still. (Lint L2 forbids only width-based `@media`.)
- **A number does not count up to its value.** The eye reads the false values on the way, and
  this page is read for its numbers. Open to the maintainer like everything else here; it is kept
  because its reason is about being right, not about being quiet.

## 5f. Accumulating years

File size is not the constraint: ten years of ledgers is well under a megabyte and the page still
opens instantly, so data is never split or moved out of the page because there is more of it.
What breaks is **how much fits on one screen**.

- **① The month axis is bounded.** Any chart drawn by month, any selector listing months, gets
  an array **filtered by year** (`MONTHS_IN(viewYear)`) or a **tail window** (`.slice(-N)`).
  Iterating `MONTHS` directly is never allowed.
  - The shape is **year as container, month as cursor**: one row of year pills, always twelve
    month pills (the empty ones `disabled`). The filing grid is the model.
  - `ymLabel()` already appends a short year for a month outside the current year (`Jun ’25`):
    never append it again. `ymFull()` gives "Jun 2026".
- **② A rolling statistic states its window and never means "all of history".** A reference
  value — the monthly average, a category's median — takes a tail window (at most twelve full
  months, `WINDOW` in `usual.py`, worked out at build time) and **says that window on screen**
  ("From 9 full months"), with the real count when there are fewer.
  The gates compose: `covEnd` first (only months where every card has closed), then the window.

## 6. Restraint in copy

- **No footer disclaimer**, and no long redundant explanatory sentences.
- Explanatory text appears only where it is needed, within one line, in small grey type.

## 6a. Screens the user acts on

The panel, the setup and the first-launch dialogs are instructions, and 5b and 6 hold there too.
Nine rules (2026-11-12: the setup's first screen ran a question, its answer, a list
and an instruction together in two paragraphs, and could not be read; the ninth 2026-11-29):

1. **One thing to do per screen, and the heading says it**, verb first: `Bring your last 1–3
   months`, not `Last month's files`.
2. **At most one sentence under the heading**, fifteen words or twenty-five Chinese characters:
   the one thing needed to do it.
3. **Three or more things are a list**, one per line — never strung on commas or semicolons.
4. **A question and its answer are apart.** The question is a small heading; the answer is two
   columns, the item left and the value right, a total on its own last row. Never an answer
   inside a sentence.
5. **Numbers are written as numbers**: `5–10 min`, not `five to ten minutes`.
6. **No reasons, no background, no word of the tool's own** on screen: draft, import record,
   copy of the tool, register, schema. What the user cannot use is cut.
7. **A message appears only when the user can do something about it**, and is always the same
   three parts: what happened, in one sentence; the one thing to do, as one button; what will
   not happen (`Your data stays as it is`), in one sentence.
8. **Blocks of text stand apart**: at most two sentences in a block, space between blocks, small
   grey type for explanation and never under 12px.
9. **The button row is at the foot of the card, in the same place on every screen**: back on
   the left, the one thing to do on the right (a second button beside it, to its left). On a
   screen taller than the window the row stays in view, held at the window's foot. One button,
   one size, on every screen, in six states: normal; hover, a step lighter (the black one) or
   darker (the light one); pressed, a step further; a ring for the keyboard and none for the
   mouse; disabled, faded, with the reason in one line beside it — a button that cannot be
   pressed yet is shown, never left out; busy, disabled and saying what is running
   (`Building your page…`), its own label back when the run ends or fails.

What a run printed is never the screen: it is folded under *Details* and opened only when the run
did not finish. **Nothing a screen says may move what is already on it**: a run that
did not finish is said in a dialog over the page, never in a box pushed into it. The dialog has
two kinds (`applog.py`): *the program stopped* (amber), with the program's own sentence for
why — something the user can usually put right — and *that did not finish* (red), when it broke.
Both carry: one line that the files are still there, *Try again*, *Copy report*, *Close*, and
under them *Details*, folded: the error code, the run and the log as rows (`FT-SETUP-KeyError`,
`3fa9c1d2`), *Show log*, and the run's lines (2026-12-30: the three rows stood open under the
buttons, and *Run* is the tool's word). One fact a line; nothing joined with a dot, here or on any
other screen. A count says what it counts or what is to be done with it: `3 merchants and 2 transfers to
categorize` where there is room (the setup's last screen), `5 to categorize` in the dashboard's
header, which keeps its one short line and opens the first of them (§4, Spending) — never `5 to confirm` — and says nothing on the web, where
no app serves the page and nobody can answer (the live demo). **These screens never change the
dashboard's layout**: the error box, the lists and the tables above are the panel's and the setup's.

**A row that asks every month is where an account no longer used shows up** (2026-12-06): in the
monthly panel's table of what to bring, a row that wants a statement or a balance carries *No
longer use this account?* beneath what it wants, a link to that account on the dashboard's
Accounts page, where it is closed. A statement added for an account already closed is not
imported and is listed with its reason like any other held file, with the two ways on as buttons
beside it: *Reopen this account*, after which the next import reads it, and *Remove*, which
every held file has (below).

**Remove, beside every file** (2026-12-08). Wherever the app lists a file the user added, the
file has *Remove* (移除, Retirer) beside it: the rows of step 1, each file an import did not
take, the setup's list of files. It is the one way to take a file away, and it deletes: the file
goes to the computer's Trash, where it can be put back, and the app never deletes one for good
(`trash.py`). Nothing asks *are you sure* — the Trash is the undo — and a row that is gone is
the answer; only a failure is said, in a line beside the list (*This file could not be
removed.*, or that an import is running). Before it, a file nothing named could be marked *not
to be imported* in its dropdown and confirmed, after which it sat in a second list with an undo,
and a file an import held back had no way on at all: held again by every import, it kept the
app opening on step 2. The maintainer found the dropdown clumsy and of three rows drawn — a
word at the end of every row, an ×, a chip — chose the word; then: delete the file, and keep
only that. The dropdown asks one thing now, which account. Its *Confirm* stays, since one of
its answers adds an account and imports, which a selection alone should not start.

**A broker's account that may be one typed by hand is asked about beside its file** (2026-12-27,
the maintainer, from three drawn: in step 1, before the import; not in step 2, and never
matched without asking). The row says *Confirm the account* in amber, then both accounts by name,
each with its balance, and one button for each answer: *Yes, update My FHSA*, *No, add a new
account*. An account in two files is asked about beside the one that values it. The file is not
imported until every such account in it is answered. An answer is said on the row with *Change*
beside it, for nothing is written before the import; when the broker is not the one typed, it says
that the institution changes too (2026-12-30). No typed account it could be, no question. Step 2
says why each waiting file is not imported and leads back to step 1, whether or not another file can
be imported: the files to import and the files that wait are two counts (`panel.drop_zone`).

**A known account's file of another kind is confirmed with one press** (2026-12-16, the
maintainer, from three drawn: ask once; then: confirm, no second question). An OFX download for an
account whose statements came as PDFs — the account known by its number — says so on its row:
*Primary Chequing ·4471: OFX downloads*, beneath it *Has come as PDF statements.*, and one
button, *Switch to OFX downloads*, beside *Remove*: the kind after is the button's to say, and the
line under the account does not say it again (2026-12-30). Both kinds are read from the data — the
one before from the account's own documents, the one after from the file — and no sentence says
"this kind" (2026-12-18, the maintainer); when the one before cannot be read, only the button is
there. Once pressed, the row says *Primary Chequing ·4471 comes as OFX downloads from now on.* The press adds the document and ends the other kind at its last
month filed (`add_account.switch_format`), and the page goes on to the check: the file is read
there like any other, its questions on their cards, and Import writes it. (The first version
imported on the press itself, past every card, and a bank download's purchases — named by the
payee alone — went untyped and out of spending: testing 1.11.3.) The kind last confirmed is the
account's. The two may take turns
(the maintainer, the same day): a PDF brought again for a period after its document ended is
confirmed the same way, and that document goes on, its `until` taken away; a file of either kind
for a period already covered is held as an overlap, never counted twice. Until then such a file
was never importable, and the app's import moved it to the Trash.

**The import and the setup do not name a folder** (2026-12-08, the maintainer: the apps one
uses do not make one think of a folder). Files are *added* and *removed*; the list is *Files you
added* (已放进来的文件), a file's state *Added*, the held ones *Not imported (1)*, and the button
that opened the folder in Finder is gone. Where the files wait is the app's business, as where
the data lives is. The folder the whole workspace is — chosen at first launch, named in
Settings and in the lines about converting it — is still called one; that is a separate
decision, not taken yet.

**A heading that stays up through its action says the stage** (2026-12-07): step 2 of the
panel reads *Import 2 files* before the import, *Importing 2 files…* while it runs and *2 files
imported* after — 导入 2 个文件, 正在导入 2 个文件…, 已导入 2 个文件. It was one sentence for all
three, and a language with no tense cannot tell them apart. The first is an instruction, like
every step's heading. The number is the files the import files away, never the files in the
folder: one kept back is not counted, and with nothing to file the heading says so — once: no line
under it, no Files row repeating it, only a file kept back with its
reason and its buttons, and under them the way on as a button, by step 1's rule: what is
waiting to be categorized, else the page. These buttons are for a screen
reached anyway, by the bar or a reload: a button that already leads past a step with nothing to do
still does (step 1's, *Continue* after an import), and nothing moves on by itself — the step changes
only at a press (the maintainer, 2026-12-07, asked whether to go on by a button or automatically:
the button, and Skip stays). A label
shown both before and after carries no tense: *Not imported (1)*, 未导入的文件（1 个）,
with each file's reason beneath it and *Remove* beside it. What the import adds is rows under the
heading with no heading of their own (*This will be added* and *Done* stood over them until
2026-12-30), and each says a thing once: the Files row lists every statement, one filed before
marked so, and the counts under it leave the statements out.

**One toast** (2026-12-08). What the app says about itself, and not about the user's money or
files, is a toast: a dark strip at the bottom of the page, over it, with an × that closes it. One
that asks nothing of the user is gone by itself after six seconds; one that carries a link (one
place to go, after the sentence) stays until its × or its link is pressed, since there is
something to do (the maintainer, asked 2026-12-08 whether these should go by themselves too:
keep them). It is the same on the dashboard (Settings says what a switch did in one, and
that a change was not saved), the panel and the setup: one set of `.toast` rules in the three
templates, the dashboard's `toast()` and the app's `panel.toast` drawing the same element.
`FIRE Toad was updated to 1.7.2.` is one, and so is where a newer version stands (*Automatic
updates*, below). It was a line above the panel's steps, and a launch went to the panel to show it, so it
read as something about the import and stayed for the whole launch (the maintainer: not there,
in another form, and one that can be closed; of three drawn — a toast, a banner, a row in
Settings only — the maintainer chose the toast, the same everywhere). The app puts it into the first page it serves after
replacing itself, once (`server.launch_toast`); the built dashboard is not changed. The lines
that a newer version is downloaded, being downloaded, or out followed the same day (the
maintainer's decision). A line about the user's data or folder — the folder's copy of the tool
behind or ahead, an import running — is not a toast and stays above the steps. That the data was
converted says nothing at all (2026-12-10, the maintainer): there was nothing to do about it.

**One bug flag** (2026-12-10, the maintainer). Every bug — the program broke, not something the
user can put right — is said one way, in one place: a small red flag at the top right of the
window, the same on the dashboard, the panel and the setup, over the page, which keeps working.
It opens a box with each bug newest first: one sentence in the user's language (a conversion
that failed, an import whose numbers do not add up, or anything else), the error code, *Send to
us* and *Copy report*. *Send to us* opens the user's own mail app with the report written into an
email to the maintainer (`applog.mailto`); the user reads it and presses Send, and the app sends
nothing itself. The box opens by itself the first time a bug is shown, then only the flag stays,
for the launch. Bugs are: a run that broke (a report of kind `broke`), a request that raised, a
conversion that failed, a ✗ of the money checks after a run that wrote, and a launch that failed
(the system dialog, the same two buttons). A run that stopped on purpose says what to do in its
own amber dialog and is not one; a ⚠ of the checks is not shown at all (it stays in the run's
lines, for the log and the chat). Of three drawn — the flag, a line at the top of the page, a
dialog — the maintainer chose the flag. The server keeps the launch's bugs (`server.App.bug`)
and puts the flag into each page it sends (`server.dressed`, `panel.bug_flag`); the flag reads
every reply the page gets, so a page passes nothing on.

**The setup has a Skip** (1.3.0, 2026-12-02, the maintainer: so a test need not go through the setup every time):
beside the language switch on every setup screen. It opens the dashboard of the folder as it is —
not set up, no data, Settings and the version there — and the app opens on that dashboard from
then on. Home says in one line that the folder is not set up, and the sidebar's way to the panel
reads *Set up →* (开始建账 →) and brings the setup back. Nothing is written to `findata/`: the
dashboard is built from the register the setup would write for no account, held in memory
(`rebuild.blank`), and check_data has nothing to check.

**The setup is six screens and a seventh step, each about one thing** (2026-12-04, the maintainer: "the
flow first, then the look"; the order was the maintainer's choice). Your details, Files
and accounts, Monthly income, Monthly spending, Goal, Build, Categorize (income and spending
were one screen, Money each month, until 2026-12-10; the first two were Files and Accounts
until later the same day; see the two entries below marked *second pass*). What changed, and why:

- **The import day is not asked.** It had a screen to itself; for a few hours it was a row on
  the Build screen; then the maintainer asked what it is for (2026-12-04: "nothing reminds anyone to
  import. Does it need to be in the setup?"). It is in no figure. It dates the "next import"
  card, is said in the page's header and once in the panel, and for a source with no closing day
  (a broker export) it is the day from which the month counts as due. The panel decides what is
  due from how old each account's data is, not from this day. So the setup keeps the day it
  works out (the day after the last statement closes, else the 1st) and Settings is where it
  can be changed. Given up: nobody sees the day unless they look for it. The maintainer has said a
  reminder on that day (a system notification) can come later; when it does, that is the moment
  to ask for the day.
- **Each line of the check on the Build screen can be changed** (2026-12-08, the maintainer: the
  check could only be read). Every line ends in a small *Change* link that opens the screen the
  line was answered on: the name and the year on Your details, the accounts on Files and
  accounts, income on Monthly income, spending and the broker on Monthly spending, the goal on Goal. On that visit the screen has
  one button, *Back to the check*, in place of Back and Next, and it returns straight to the
  Build screen with what was changed; the rail keeps the later steps ticked. A ticked step in
  the rail, pressed on the Build screen, is the same visit: the rail was already a way back, by
  Back and Next, and from the check it now comes straight back too (the maintainer, the same
  day: "do that one as well"). One other way was drawn and not taken: fields typed into on the
  Build screen itself (the amounts would have had a second place to be changed, away from the
  sums beside them, and half the lines are not a field). While the folder is being built, and
  after, the links are gone.
- **The Build screen promises nothing the app cannot do** (2026-12-08, the maintainer, on the
  screen: "can these be set later?"). Under the check it listed, to everyone, *You can add these
  later*: anything in another currency, someone paying back, how the holdings are grouped. The
  app has no place for any of the three; only the chat does. They are not listed. What the
  monthly import does take up is, under *Handled in the monthly import* (2026-12-30; it read *You
  can add these later*), each by name: the files nobody could name, since the import asks which
  account each belongs to, and a bank's CSV download's account, since the download carries no
  balance and the import asks for it (until then that line was the draft's English question,
  in every language).
- **Income and spending are two screens** (2026-12-10, the maintainer: "split the income and
  spending pages"; the income screen is the one she chose of three drawn, one card a pay).
  *Monthly income* has a card for each payer: the bank's description without the word a bank
  puts before a comma, how often and where it was read from in small type ("from the Aug 31
  pay stub", "read from the bank deposits"), *Each time* and the deposit on the right with
  *Change*. *Change* opens the deposit and how often it comes, a choice of four set to what the
  days between deposits show (`pay.py`, FINANCE.md §2); a payer whose rhythm the days cannot
  tell has it open from the start, outlined, with "Your files do not show clearly how often —
  please check". A card with a pay stub lists gross, income tax, CPP, EI, pension or RRSP,
  other deductions and net. A card without one has two buttons the same size, *Add a pay stub*
  and *Type it* (the maintainer: recommend the stub, it is easier and exact, but typing is not
  a hidden link), the reason under them, and *How do I get a pay stub?* folded below. A stub is
  read where it is added: PDF only; one that cannot be read goes to the Trash and the fields
  open, saying so. Typed, any part may be left empty (CPP alone is fine); net is worked out as
  it is typed and, when it is not the deposit, "Gross less the deductions is {net}, not the
  {per} you are paid. Please check" is said under it. The CPP here is what each pay deducts,
  not the pension the Goal screen asks about. A deposit set aside (a bonus, a deposit that came
  once) is one grey line under the cards; income a month is the sum of the cards, the last
  line. *Monthly spending* has everyday spending and what goes to the broker, each with where
  it came from and *Change*, income a month in grey from the screen before, then kept each
  month and the savings rate; that these are a plan, and that the dashboard shows what happens
  from the statements, is said once, above the rows. Not drawn: a screen that subtracts down
  from income (its bars look surer than a draft is), and one question at a time. Taken off
  (2026-12-08): rent, mortgage and loans; what is paid today is in the spending already.
- **After the setup, pay is asked about only when it changed** (2026-12-10, the maintainer's
  choice of two). The monthly import holds each deposit to the plan's pay: within 3% is the
  plan; a rise that is the stub's CPP, EI or both, once the year's maximum is paid, is the plan
  too. A question card is raised, once, when a payer's last two deposits are both off ("{payer}'s
  pay went from {old} to {new}. Has it changed?": *Add the new pay stub*, *Type it*, *No, only
  this once*), when a payer not in the plan pays twice (the same, and *It isn't pay*), and when
  a payer in it has paid nothing for two periods (*It stopped*, *Still paid*). *Type it* opens
  the stub's parts on the card. In Settings, take-home made of each pay says so under it, and a
  new figure asks first, because it clears the breakdown.
- **Categorizing is the seventh step and the user presses it.** The Build screen ended on two
  buttons, the dashboard and categorizing, and a timer pressed the second (it had been made the
  only way on because the setup once ended on the dashboard with 27 answers waiting,
  2026-11-12). Now there is one button: *Categorize them* when something waits, *Open the
  dashboard* when nothing does, and then every step in the rail is ticked. Nothing moves the
  user along without a press. The dashboard opens in the same tab.
  The categorizing view that follows carries the same rail from 860px, five steps ticked and
  Categorize the one the user is on, in place of its line "Last step"; nothing in that rail is
  a link, because the folder is built. The monthly panel is as it was.
  That view has one way out, *Finish*, which goes to the dashboard: the header's *Open the
  dashboard* is not shown there (it was a second exit beside it), and the language link keeps
  the user on the step. The monthly panel does the same on any view whose one button is *Open
  the dashboard* — Done, and the end of an import (2026-12-30).
- **Who this is comes first, as a step of its own** (*second pass*, the maintainer: "the name and the
  like are a step by themselves", and, asked whether after the files or first, chose first).
  The name, which must be given, and the year of birth, which need not. Given up: with no file
  in the folder yet the name is typed, not read off a statement (it is filled in when files are
  already there). The year of birth was on Accounts, then for a few hours on Goal for whoever
  said yes; here everyone is asked, so nobody who answers *Not now* is left with no place to
  give it (Settings still has none).
- **The files and the accounts they give are one screen** (*second pass*). Drop the files and the accounts appear under them with no press
  between; with no file the accounts are typed there. The files become one line, how many
  accounts came out of them, with each file under it for whoever asks; the line stays open
  when a file is one nothing reads. What the uses mean is folded under its question. How long
  the setup takes is said until the first file is in, in one line (*One bank and a broker:
  20–30 min*), its three parts folded under it (2026-12-30). What the user changes on an account is
  kept by the account, not by its row: a file dropped after a change draws the rows again, and
  by row the change landed on another account.
- **Rent is not offered as the example of a later cost** to someone who has just said they pay
  rent: it read as the same question twice.
- **A press that cannot go on says why beside the button** (rule 9 held for a button that is off;
  now for a refusal too): no name, an added account without its bank or name, no choice on Goal,
  a year that cannot be one. Two of these were dropped at the build with nothing said.
- **While the build runs the rail and Skip are off.** A step pressed then drew another screen
  over the run.

Judgements, not measurements: nobody outside has been watched going through either order.

**The setup's steps are a rail down the left** (2026-12-04, the maintainer's choice from three drawn
candidates: the bar as it was with the step names under it, the rail, and no card with the toad
beside each heading). The six screens were a narrow form on an empty page and the two that ask
one question looked unfinished. From 860px wide the steps are a list that stays in the window:
each named, the one you are on marked, one already done ticked and a way back to it (the same as
pressing Back), and the toad at the foot (it carried the time the whole setup takes until
2026-12-30; that is said once, on the files screen). The line *Step 2 of 7: Files and accounts*
is not shown beside the rail, which says it. In a narrower window they are the strokes and that
one line, with the toad beside the name.
Nothing in the rail moves. The first screen says beside each file the account it was read as and
the day its statement ends, or that nothing reads it (the monthly panel always did). Given up:
the day is not the month the mock-up showed — a statement ending 5 September is mostly August,
so the day is said as the accounts screen says it. A judgement, not a measurement.

**The app opens where there is something to do** (2026-12-04: a user with nothing
to do was shown *Done* and last month's import at every launch). Opened — at launch, from the
Dock, by a second double-click — the app asks the panel's own judgement (`panel.current_step`,
through `/open`): a file in the folder that can be read, a question waiting, a statement or a
balance still to get, or a file nobody can name opens the panel on that view; none of them opens
the dashboard. **Once a month** (2026-12-19, the maintainer: not asked to import each time the
app is opened mid-month): what is left to do opens the panel only from the import day
(`profile.json importDay`) until an import has run (`panel.import_waits`); before then the app
opens on the dashboard, and *Monthly import* in its sidebar carries a dot while the import is due.
A file in the folder that can be read still opens the panel any day: the user put it there.
What is not set up is as before: the setup, and after *Skip* the empty dashboard.
The panel asked for by name — the dashboard's *Monthly import →* — is always the panel, its
*Done* view included. A launch with a line of its own — the data converted, the folder's copy of
the tool not the app's — opens on the panel that once, so the line is seen; opened again, it goes
by what is left to do. That the app updated itself is not such a line: it asks nothing, so it is
a toast on whichever page the launch opens on (*One toast*, above). **The panel and the dashboard are one
tab**: every way from the panel to the dashboard (the header's link, *Done*'s button, the first
view's button when nothing is needed, *Turn on AI assist*) opens it in the tab the panel is in,
as the dashboard's way back always did, and *Open the dashboard* lost its ↗ — the arrow is only
for a link that leaves the app (*Download ↗*, *Look it up ↗*). Back from the dashboard is the
panel, loaded again. Given up: the two side by side without opening a second tab oneself; and the
note that an older tab can be closed, which only one panel tells another — the app opened again
onto the dashboard tells no one.

**In the panel the step changes only when the user presses something** (2026-12-06: in
real use steps 2 and 3 moved by themselves). The page forgot which step the user was on: nine
things made it load again — files read in the background, files dropped, a balance saved, a
statement attached, AI assist's suggestions back, the tool's copy refreshed,
Back from the dashboard — and each time it came back on the first thing left to do. Files dropped
on step 1 threw the page to step 2; files read threw the user from step 3 back to step 2; Import
pressed as the reading ended ran, and its result was never shown; and an import's result was on
screen 1.8 seconds before the page moved on. Now the step is in the page's address, so a page
that loads again is on the step it was on, whatever made it load; only the panel just opened,
with no step in its address, lands on the first thing left to do. While files are being read the
two steps that show them come back named, in place; on the other two nothing happens, and the
next press loads the page again. The look before an import waits until the files are read, so
Import is never offered over a page about to load again. An import's result stays on step 2,
where it ran: the month said done above it — *Done*'s own heading, or what is still missing — and
*Open the dashboard* under it (2026-12-19, the maintainer: *Continue*, to a third step, was one
press too many). The page loaded again after it is *Done*. *Finish* moves at once: it is a press.

**The questions come before the import writes** (2026-12-10, the maintainer: why is anything
written before it is reviewed?). The panel is two steps — *get the files, check and import*
(three until 2026-12-19, with *Done* the third; *Done* is now the end of the second) — and the
second shows what the import will add, then the questions it will leave, one card
at a time, then one button: *Import* writes the files and the answers together, and a card
skipped stays as it is filed. The look writes the import into a temporary copy to ask them, so a
card shows on the look exactly what it would after the write (`update.look_questions`); the app
keeps that look while the folder is what it looked at, and draws the step from it. No card is
drawn while the look runs, and when it ends its questions are drawn where the page is: the page
does not load again for them (2026-12-16: the open questions were drawn first, the page loaded
itself again under them when the look ended, and a user part way through was taken back to the
first card; a look run again with a balance did not load it, and its questions were never
drawn). The answers wait in the tab until Import — the page loading again loses none. With nothing to import, step 2
asks the questions an earlier import left and ends on *Finish*. Undo of the last import is gone
with this: a wrong answer was its main use, and it refused once anything had changed since, which
a user saw as a button that did nothing. A file not meant for the import is removed before it
(*Remove*); a write that fails partway still puts everything back.

**What the panel says is worked out from what its screen shows** (2026-12-11, the usability
review). Five sentences had stopped being true, each left behind by a later change to the
screen: one card that stood for two e-Transfers counted as "2 answered"; the note about skipped
cards showed with none skipped; step 1's button said *Import 3 files* after step 2 came to look
first; the setup said "these five screens" after a sixth was added; and Done said the month's
import was done over three accounts' missing statements (below). So: the line over the card
says where the user is — `Step 2 of 2` (it said the step's name too until 2026-12-30, a third
time) — and each segment of the bar carries the step's name for a screen reader; step 1's
button, bottom right, names the step it opens, *Next: Check and import →*,
whether step 2 holds files to import or only questions left (2026-12-15: it said *Categorize 1
transfer* under a bar that said *Check and import*); the count under the cards is of
cards, as `1 of 3` above them is — shown only when there is no line to reach: with one, the bar
counts the way there and `1 of 12` was a second counter beside it (2026-12-30); the note about skipped cards says how many, and only when one
was; the setup counts its screens from the list its rail draws. The selftest's *panel words*
walk reads these back in a browser.
**While something runs the steps are off** (the same day: no going on while
it imports): the bar and every button that leads to a step, as the setup's rail is off while it
builds. The look before an import counts too; it is a few seconds.
Given up: two presses fewer a month (the page went on from the files to the import, and from the
import to the questions, by itself).

**The packaged Mac app is one window, not tabs** (2026-12-06, `local-app/scripts/appwindow.py`):
the same pages, in a window of the app's own, titled FIRE Toad or FIRE蛙 by the page's language;
the panel and the setup do not say the name again as their own wordmark there (2026-12-30).
The Dock brings that window forward and never opens a second; closing it quits the app, and while
an import, the setup or a save is writing it first asks *Quit when it finishes* or *Keep using*.
A link that leaves the app (the site, GitHub, Privacy & Terms, *Download ↗*) opens in the default
browser; everything the browser did for the page — choosing and dropping files, ⌘P, ⌘+ / ⌘− / ⌘0,
⌘[ / ⌘], the window's size and place — the window does. So the tab notes (the newer tab, *the app
has closed*) never show there, and the app does not quit after five idle minutes: the window is
the app. `python3 app.py`, `--no-browser`, the online demo and the site keep the browser.

**The Done screen is three lines** (1.0.7, the maintainer: "does the user need to see the record?"):
how many files were read and how far the data reaches; what net worth did; and the way to the
dashboard. The import's full record — what was noticed, decided, asked — is the tool's: for a
report and the chat; Home shows its newest lines. The three lines are
said from facts the record keeps (`facts`), so they read the same in either language; a
question card's source line is said from its parts in Chinese too.

**A question about a charge helps the user remember it** (1.0.5: "I cannot remember
where this money went"). One card at a time, and on it, from the rows and nothing else
(`recall.py`): each charge's day with its weekday and amount; a rhythm when there is one, in one
line (*every other week · on a Sat · about $140 each time*); what else was paid on those days;
for money moved, what else moved in that account that day and whether another account shows the
other end. *Look it up* searches the web for the merchant's words — only when pressed, only
those words. The buttons are the brand's earlier answer and a suggestion first, then the
categories the user uses most, four shown and the rest under *More*: the order is the user's
habit, never read off the merchant's name. **Not sure is an answer**: it closes the question,
is counted, and is not asked again. The same amount moved several times with no name on it is
one card, and one answer covers them. **The bar is the road to enough**: how many of the cards before *That is enough* are
behind the user, with *3 more, then that is enough* beside it and the share of spending sorted
said as a fact. Which merchants are on that road is decided by money: the biggest, until 95% of
spending is sorted. Money sent that is big or repeats (`confirm.py` `ASK_FIRST`) is
asked before the line is called reached, since it may be spending nobody counted; then the page shows *That is enough*, what is left — the small
merchants, what was answered not sure, the money questions — and the way on or out. A short
list has no line and is simply gone through.

**AI assist on the panel** (1.1.0). It is set in Settings, never on the panel. When AI assist is
off and there are merchants nobody knows, one box above the cards says so in one sentence —
`The app does not know 5 of these merchants. AI assist can suggest a category for each.` —
with *Turn on AI assist* (it opens AI assist in Settings) and *Not now* (it is not asked again),
and one grey line that says what turning it on would send: `Turned on, only these merchant names go to the service you choose. No amounts, dates or accounts.` Turned on in the middle of
categorizing, the service is asked once for the open merchants when the panel loads again. On a
card its answer is a suggestion: its button comes first, edged in the purple the panel uses for
a suggestion, and one line under the buttons says `AI assist's suggestion: Grocery`. It is never
chosen for the user, and there is no *Accept all*.

**Automatic updates** (2026-11-28; as a toast since 2026-12-08). Automatic updates and counting
this copy are both on by default and are announced nowhere: they are shown, and turned off, only
in Settings (Software Update and About FIRE Toad; the maintainer's decision). When a newer version
is out, the packaged app downloads and checks it (`selfupdate.py`) and a toast (*One toast*,
above) says `FIRE Toad 1.3.0 is downloaded. It is installed the next time you open the app.`;
the next launch swaps it in and says `FIRE Toad was updated to 1.3.0.` the same way. While the
download runs the toast says `FIRE Toad 1.3.0 is being downloaded.` and no more: when it is
installed is the downloaded line's to say. The day's check runs at
launch and, on a later day, when the window is come back to (`server.came_back`, 2026-12-30: an
app left open for a week had never looked again); never on a timer, since the anonymous count goes
with it and says the app was used that day. The page on screen says what came of it
(`panel.update_watch`), without being loaded again. All but the download running carry *View
update ›*, Settings → Software Update (its notes, *Update Now*, the website): the one downloaded,
and two more: `FIRE Toad 1.3.0 is available.`, on a copy that does not download by itself (run
from Python, or automatic updates off and a check made by hand), and `FIRE Toad 1.3.0 is out, and
it could not be downloaded automatically.`, when a download did not go through or failed its
checks. Each is said once a launch, on whichever page is open — the dashboard, the panel or the
setup — and one a page (`server.launch_toast`, `panel.update_toast`); Software Update keeps the
state for the whole launch. They were lines above the panel's steps, shown as long as the
state lasted, and only there. A folder whose data is an older shape than the app's is converted by
the app at launch (`convert.py`: backed up, converted, rebuilt, the money checked, everything put
back if a step fails), and the panel says which of the two happened.

**Done rewards the doing, never the numbers** (2026-12-02, the maintainer's choice from three drawn
candidates). After an import the Done view's heading says which month's import is done —
`December's import is done.` — with the toad of the logo beside it, and the toad hops once
(620ms) when the import has just ended; opened again later, it stands still. From the second
calendar month in a row with an import, one line under the heading says the run: `You have
imported 3 months in a row.` (`streak.py`: any day of the month counts, so late is not lost — and
so the line says the import was done, never that it was on time; it said *kept up to date*,
「按时更新」, until 2026-12-30.) A run of one says nothing, and a broken run is never mentioned. When step 1 still lists
something to get — a statement, an export, a balance — the heading says that instead, first:
`Imported. 3 things are still missing.`, the same rows as step 1 under it and a link back to
step 1 (`need_table` returns them, `done_head` draws them), with no toad and no run: an import
is done, but the month is not. The reason: net worth
falls in some months, and a reward tied to a rise would stay away in exactly the months the user
is least willing to open the page — so net worth stays a row below, the same size whether it
rose or fell, and no bar of progress towards the goal is drawn here (it would run backwards in
those months; given up for that). No paper falls here: that is the setup's, which happens once.
A judgement, not a measurement.

## 7. Principles for presenting data

- **The view starts at a year the user chooses**; earlier history stays in `findata/` but does
  not enter it.
- Every source is labelled with its own as-of date. Amounts are kept per currency, home
  currency first, and never mixed into a total. **Two exceptions, both explicit conversions
  carrying their rate**: the header Net worth (`NW_GLOBAL`) and the Accounts table, which shows
  every balance, institution and total in the home currency (2026-11-03, the maintainer: several
  currencies in one column read as a mess), an account held in another currency carrying its own
  amount beneath and its rate on hover. Adding currencies anywhere else is a bug.
- Refunds and negative amounts are shown as green negatives.
- Restraint in labelling chart values: totals on top of bars, amounts in the legend — never a
  number stacked on every data point.
