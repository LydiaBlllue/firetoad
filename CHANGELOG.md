# Changelog

## Unreleased

- **The monthly import is one page.** Each bank has its own heading with Add files, and its accounts
  and files under it; drop a file anywhere on a bank. What is in the file decides the account, so a
  file added under the wrong bank goes to the right one, and the page says so. The files are checked
  by themselves after every change, and beside each is how many entries it adds or why it can't be
  imported. Then one button imports them, and the same page says what was imported and what is still
  missing. There are no steps, no Next and no Skip.
- **Importing no longer waits for categories.** Purchases and transfers to categorize are asked on
  the dashboard, beside each of them. Only what stops a file is asked in the import: whose account
  it is, or a balance the file doesn't give. That holds back the one file, not the others.
- **Accounts lists every account's transactions, beside the list of accounts.** They were the bank
  accounts' only, in a table under the list. Pick an account and its balance and transactions are
  there on the right: a card's purchases and refunds, a broker's trades, dividends and transfers.
  Pick it again, or All accounts, for every account's. The panel stays in view while the list
  scrolls, however many accounts there are.
- **A statement you can't get is marked on its own row**, with Cannot be obtained. An import no
  longer answers that for you: the row stays until the statement is added or marked.
- **Answers given at the end of the setup stay marked as answered** when the page loads again, as on the
  way back from Settings. They were saved, but the page showed them unanswered and called them skipped.
- **A folder whose data could not be converted to a new version can be converted without a new
  version.** The flag at the top right has Try again. Until it is converted nothing can be changed in
  it, and what is refused says why: an import, an answer or a setting could be written into data of the
  older shape (issues 284, 295). The dashboard stays open to read.
- **A conversion that cannot be finished never leaves half of it behind.** Without room for a backup
  nothing is touched; and where putting the backup back was itself interrupted, the next launch
  finishes it (issues 290, 296). Each attempt keeps a backup of its own, two in one second included.
- **A page that cannot be opened says which one, and links to the dashboard**, instead of showing the
  app's internal reply (issues 127, 291).
- **Two launches at the same moment no longer write the app's settings over each other** (issue 126).
- **"Have not arrived yet" says what is missing**: "MasterCard after Sep 20", not "MasterCard to
  Sep 20", which read as the statement that is already there (issue 285).
- **"Since the last update" on Home is about the last import of the day**, not the first (issue 286).
- **A user with no broker, or nothing invested, is not told about either.** "your broker" stood in
  English on Chinese and French pages, and FIRE spoke of what was invested, and of its asset
  allocation, with nothing there (issues 288, 289).
- **Two versions of one statement are compared once**, under the first file, not in full under each
  (issue 293).
- **A space after the account's name where a statement is missing**, in Chinese (issue 294).
- **With the internet turned off for a test, no price is fetched** (issue 168).
- **A file that is damaged is never read as an empty one.** A register that could not be read showed a
  month with nothing to import, and adding an account could have written over it. What is wrong is
  said instead (issue 128).
- **A change that was saved and did not reach the dashboard says so**, under the flag at the top right.
  Until now only an import did; a setting, an answer or an account said it was done (issues 165, 167).
  And the same error met again is one line with a count, not one a time (issue 132).
- **A pay stub that is not used says why.** With take-home pay as one figure, or a net pay that matches
  no pay in the plan, it was filed as if its parts had been kept (issue 129). A stub added over typed
  figures replaces them, and the month's pay follows it (issue 130).
- **A subscription whose price went up is shown at the new price** (issue 185).
- **A loan paid every week or every two weeks counts as the plan's loan** in This month and Month by
  month, and the check no longer warns that it was not seen (issue 110).
- **A short name is not found inside a longer one**: money from Linda is not a repayment from Li (issue
  186). Loans to two people named in Chinese no longer hang on which was added first (issue 131).
- **An OFX download is dated by the last day it covers**, not by its last transaction (issue 222).
- **Setting up by chat and in the app give the same import day** for the same files (issue 232), and a
  goal left for later no longer gets a planning spend nobody chose (issue 231).
- **Home says when what was invested can be shown**, instead of a dash, for a broker with no
  transactions imported yet (issue 230).
- **A file that can never be imported is said to be so in the setup**, not promised to the monthly
  import (issue 224). For the chat: a folder not set up yet sends the first files to the setup (issue
  233), and the check before it counts the seven steps there are (issue 234).

## 1.14.0 — 2026-12-31

- **What waits for your answer is on the dashboard, beside what it is about.** A purchase from a new
  merchant, or money sent to someone the statement doesn't name, is on Monthly spending with its
  category in a list and Confirm; money received, and pay that changed, are on Income; the
  early-retirement question is on FIRE. Until you confirm, a purchase counts in the category it is
  filed in and is marked "to confirm"; a transfer you sent is not counted as spending. "5 to
  categorize" at the top of the page now opens the first of them, not the monthly import. The
  monthly import still asks too. A dot in the sidebar marks each page where something waits, and
  on the page, the month it is in.
- **A dot in the sidebar now always means something waits for you, and goes once it is done.** Yearly
  spending no longer has one for a card's interest, nor FIRE for spending away from your planned
  figure, nor Accounts for a gap in an account: each page still says so.
- **FIRE is drawn in full when nothing is invested each month yet**, as in a new folder after its
  first import. The page stopped after its first sentence (issue 278).
- **Moving a merchant to another category answers the question still open about it.**
- **The dashboard says each thing once.** Where a page repeated what the header, a card beside it
  or a button already said, the second one is gone. Home's net-worth card no longer repeats the
  header's figure, and "Since the last update" no longer repeats its date. FIRE's first sentence
  is now the pace and the target ("At $2,300 a month into your broker, for a target of $885,000");
  how the pace is taken is in its sum. The Target card is gone, and "If you stopped adding today"
  gives the year and the age in one sentence. Accounts says nothing beside its total when it equals
  net worth, only a difference. Portfolio's rings have nothing in their centres. Monthly spending
  says refunds once. Settings rows whose name says it all have no line under them, and About shows
  "Software Update ›" only when there is a new version. In-page links end in › and links that
  leave the app in ↗. DESIGN.md §5b gains the rule: one thing is said once.
- **A card statement is no longer counted twice.** When two downloads of the same card statement
  were added in one import, every purchase on it was recorded twice, and the months it covers
  showed too much spending. A duplicate is now not imported: step 2 lists it under "Not imported"
  with the file it repeats. Two files for the same period with different entries wait for you to
  remove the wrong one: the app says how many entries each has and the balance it closes at, to
  check on your bank's website. A statement that differs from what is already recorded waits too.
  Before a statement is saved, its entries are checked against its totals.
- **Statements already counted twice are corrected when the app updates** (findata schema 31). Each
  is read again from your archive folder and the second copy is taken out; Home says which
  statements changed and by how much. A purchase your bank printed twice stays. If the original is
  gone, nothing is changed and Home asks you to check the statement. Net worth was not affected.
- **The question about a missing statement no longer says the money went out.** Under it stood "Out
  of your" and the account, also when the money had come in, with the dates written 2026-06-06. The
  question itself already names the account, the period and the change, so that line is gone, and so
  is "Until you answer, it counts as I'll download it". A new button beside the answers goes back to
  step 1, where the statement can be added; the answers already given are kept.
- **A missing statement is asked about at every import** until it is added or you say you can't get
  it. It was asked once: after "I'll download it", or a skipped card, it was never asked again. The
  card has no Skip any more, which did the same as "I'll download it".
- **The monthly import and the setup say each thing once.** A line that repeated a heading, a
  button or a line above it is gone: "Step 1 of 2" over the card without the step's name, which
  the bar and the button already say; How to download ends where the bank's path ends; step 2's
  result has no heading of its own and does not count again the statements its Files row lists;
  the line under "Import 3 files" no longer says "Importing…" a second time; "1 of 12" is gone
  where the bar already counts the way to "enough"; a file of a new kind says only what it came as
  before, since its button says what it becomes; and the header's "Open the dashboard" is not
  shown where the one button is that. In the setup, the rail no longer shows the time beside the
  toad, the files screen says how long in one line with the details folded, and the Build screen
  calls each line what the screen before called it.
- **A stopped run's error code, run and log fold under Details**, below Try again, Copy report and
  Close; the dialog is headed "The program stopped."
- **The setup's last screen has Remove beside each file it did not import**, as the monthly import
  does, and says the days in your language.
- **The setup's Build screen lists what the monthly import takes up, by name**, under "Handled in
  the monthly import": the files nobody could name, and a bank download's balance, which in Chinese
  and French was said in English.
- **Done says "You have imported 3 months in a row."** It said "kept it up to date", and a month
  imported late counts in the run too.
- **The setup's last step ends on Finish**, as described, not Save; in the app's own window the
  panel and the setup no longer repeat the name its title bar shows.
- **The website, the READMEs and the guides say each thing once.** The front page opens with one
  line under the question and keeps one point under the picture; setting up is three steps, and
  the FAQ answers are shorter. "My bank isn't on the list" is now part of the banks section, and
  the Privacy & Terms answer is the promise and a link. The supported-banks page gives the brokers
  with no reader one section, saying to type the balance in the monthly import instead of telling
  Claude. Fixed on the way: the install guide pointed at a part of the README that no longer
  exists and now points to Setting up on the website; the Chinese FAQ named a "FIRE tracking"
  switch the app does not have; the Chinese CPP summary read as "each night"; and the privacy
  summary left historical returns out of the market data FIRE Toad fetches.
- **The questions an earlier import left end on Finish**, as the setup's last step does; they
  ended on Save. **A download with no balance says what to do again**: "Enter the balance your
  banking app shows for Primary Chequing ·4471", in the same words as the box beside it.

## 1.13.0 — 2026-12-30

- **A month your bank sent no statement for is no longer "missing".** Some banks send none for a
  month with no activity, and the next statement covers both. Accounts listed that month as missing
  for good, while the monthly import did not. The two now give one answer: a month is missing when
  the balances either side of it do not meet, or when a new statement is three days past its
  closing day. A statement you said you can't get is no longer listed on Accounts either.
- **Savings accounts are compared too.** The app now keeps the period and the two balances of every
  statement of an account that keeps only its balance, so a statement you forgot in the middle is
  noticed (findata schema 30, converted on first start from the statements already in your folder).
- **FIRE Toad looks for a new version while it stays open.** It asked GitHub only when it was
  opened, so an app left open for days never heard of a new version, with "Install new versions
  automatically" on. It now asks once a day, when you first open the app or come back to its window.
- **A downloaded version says so on the page you are on**, with "View update ›" to Software Update,
  where Update Now installs it. It was said only on a page opened after the download, and is
  installed the next time FIRE Toad is opened, as before.
- **Settings › Software Update is shorter.** One row says the version installed, one what the last
  check found, with Check for Updates beside it; a new version is one row with Update Now, its notes
  folded under "What's new". The sentences repeated elsewhere are gone: the version said twice, what
  a check sends (in Privacy & Terms), and what Update Now does (the dialog says it). Settings'
  sections no longer repeat their tab's name as a title, and end with the Privacy & Terms link alone.

## 1.12.1 — 2026-12-30

1.12.0 was prepared but not published: what it held is here, as it now works.

- **Add an account by hand.** Accounts has an "Add an account" button for an account you have no
  statement or export file for: enter its bank, name, type and balance, and it counts in net worth
  at once. A name already used is refused, with the name of the account that has it. An account you
  typed by mistake can be removed, until a file for it has been imported.
- **An investment account typed by hand is no longer counted twice once its broker's file is
  imported.** The import added the account in the file beside the one you typed: $25,000 typed and
  $26,000 in the file read as $51,000. The monthly import now asks, beside the file, whether the
  two are the same account. If they are, the account you typed keeps its name and purpose and is
  updated from the file; when its institution changes with it, step 1 says so. Until you answer, the
  file is not imported, and step 2 says why, with the way back to step 1. If you already have an
  account twice, remove or close the one you typed on Accounts.
- **Performance measures gains only on accounts whose cost is on file.** A portfolio account with a
  typed balance, entered at setup or added by hand, was counted as money the market had added:
  $25,000 typed read as $25,000 earned, on Performance and against the benchmark. Such an account
  still counts in the portfolio, in net worth and in FIRE progress; Performance leaves it out and names
  it. When its first file is imported, or an account is closed or changes purpose, the comparison
  treats its balance as money moved in or out. If you already had such an account, the comparison
  starts again from your last import; nothing is deleted (findata schema 29, converted on
  opening).
- **Closing an account gives one figure for one amount.** A balance of $1,200.50 could read as $1,201
  with net worth going down by $1,200.
- **Changing what an account is for no longer fails the full data check** until the next import.
- **Accounts shows that a row opens.** Each account has a mark at the end of its row; open it to close
  the account or change what it is for.
- **A file that was not added says why until you have seen it.** When you added several files at once
  and one was refused, its reason disappeared as soon as the others were listed. Two of the
  reasons were in English in every language.
- **A file dropped on the dashboard no longer opens in place of the app.** Add files on the monthly import.
- **A file given its account on step 1 is checked on step 2, however you get there.** After you
  attached a statement to an account, added it as a new one, or switched an account to another
  kind of file, "Next: Check and import" and the bar at the top opened step 2 as it was before: an
  old card, lines in English, and no balance to type and no Import until you reloaded the page. All
  of them now start the check. "Continue" beside the file goes on to the check too, and stays on
  step 1 while another file there still asks which account it belongs to.

## 1.11.5 — 2026-12-23

- **The monthly import is two steps, and ends where you import.** Step 2 is now "Check and
  import". When the import finishes, the month is said done right there, under the import's
  result, with "Open the dashboard" beside it; there is no "Continue" to a third step.
- **Leaving step 2 while it checks the files no longer leaves it stuck.** Back on step 2 (or after
  reloading), the page follows the check already running and shows what it found; it used to stay
  on "Checking the files…" with a line in English until you reloaded it again. A task still running
  is named in your language.
- **FIRE Toad asks for the import once a month.** It opens on the monthly import from your
  import day until you have imported, and on the dashboard the rest of the month. While the import
  is due, a dot beside "Monthly import" and the line under net worth say so; the line gives the
  next import day once you have imported. Files you put in the inbox folder still open the import
  any day.
- **FIRE Toad opens where you left it.** Quit on Settings with the sidebar folded, and the next
  launch opens on Settings with the sidebar folded; it used to open on Home every time.
- **The dashboard opens in the app.** Opened any other way — double-clicked from the folder, or
  from a copy synced to another device — it now shows only a line asking you to open it in FIRE
  Toad, instead of a read-only page with its controls greyed out. The live demo on the website
  is unchanged.
- **A statement is asked for three days after its closing day, not on the day itself.** A card
  that closes on the 19th was listed as missing that month's statement on the 19th, before the
  bank had issued it. Banks post the PDF a day or three after the period ends.
- **A statement imported before says so.** Dropped in again, step 1 says beside the file that it
  was imported before, with the day it runs to, and that nothing is recorded twice; step 2
  counts it apart ("1 statement imported before") instead of among the statements to add. The
  import reads it as always: a row since taken out of a ledger comes back, nothing else is added.
- **After switching an account to OFX downloads, step 1 names it as before.** It is listed by
  its own name under its bank ("Primary Chequing ·4471" under BMO), not under "OFX" by an
  internal name. The same holds for any bank download of one account.
- **A typed balance for an account kept from a phone app shows its date and where to read it.**
  Under *Balances you type by hand*, the account now says when its balance was last given and
  which app and page show it.
- **The import's files and dates are in your language.** Step 2 names a broker's files
  ("持仓报告（10月7日）") as it does statements, and a typed balance's date and the next import day
  are written as dates ("截至 9月6日", "下次导入日 1月1日"), as the rest of the page writes them.
- **The dashboard's Chinese is written Chinese throughout, Settings included.** Every Chinese line
  of the dashboard, of Settings › Your numbers and of each bank's "how to get it" reads the way the
  import panel's has since 1.11.4: the register of a bank's or a tax app's, short, and naming what
  it means instead of pointing at it (改为 for 改成, 请输入 for 请填, 「CPP：起领年龄」 for
  「CPP：几岁开始领」; the account, the month or the rule by name where a line said 该, 此 or 它).
  The few import notes that said 您 now say 你, as every other line does.
- **The demo's history starts in January too.** Emma Roy's broker reports and exports are now
  filed for every month from January. Before, they started in June, while her broker activity
  started in January, so the TFSA card showed no statements for January to May. Her portfolio
  and net worth are now recorded every month instead of three times. Every statement she filed
  is now in the repository's `archive/`, so a fresh clone matches the filings.

## 1.11.4 — 2026-12-18

1.11.3 was prepared but not published: what it held is here, as it now works.

- **The demo starts in January 2026.** Emma Roy, the made-up user every page shows before you
  set up, has nothing from 2025 any more: each of her accounts' first statement opens on
  January 1, so January is a whole month and none of hers is left out of the comparisons.
- **Change a category where you see it.** On Monthly spending, click a purchase to open a card
  under it. Pick a category, and the card first shows what would move: every purchase from that
  merchant, in every month, and how much leaves which category. Only then does *Move to …* change
  it, and the page redraws with the new numbers. This replaces the list hidden at the bottom of the
  monthly import's second step.
- **A file of an account you already have, in another format, is taken in.** An OFX download
  for an account whose statements came as PDFs said it could not be imported, and the import
  moved it to the Trash. Its row now names the account and both kinds, as the account's files
  have them (*Came as PDF statements; from now on as OFX downloads*), with one button named for
  the new kind, *Switch to OFX downloads*. The press changes what the account is asked for; the
  file is then checked with the rest, its questions on their cards, before Import writes it. The
  two kinds may take turns, each change one press.
- **A US-dollar bank download chosen at setup is set up in US dollars.** The currency chosen
  beside a bank's CSV on the setup's accounts screen was kept by row and never reached the build,
  so the account was made in Canadian dollars.
- **A statement is offered only the typed accounts it could be.** Attaching a first statement to
  an account typed at setup now offers, and takes, only an account of the same side, kind,
  currency and number — a card's statement is no longer offered a chequing account — and the
  bank's name no longer has to match: "Royal Bank" typed and "RBC" printed are the same account,
  where it used to be added as a second one and counted twice.
- **Not my account.** An account a broker's file lists that is somebody else's money can be taken
  out of every total from its card on the Accounts page; the next export leaves it out.
- **A setup that stops partway can be run again.** A build that failed after writing the folder
  left a half-set-up folder the setup would not open again; the folder now stays the setup's
  until the page is built.
- **A card names the right account after a same-named one is attached.** An older question
  that said "Chequing statement" named the Wealthsimple Chequing once it was attached. A question
  now carries its account; an older one is named by the account its money landed in, and one
  that cannot be told apart names none rather than the wrong one.
- **Import takes only the files the check read.** A file added after the check is left where it
  is, and the result says to check again to read it; it used to be read in the import and called
  a file no program can read.
- **Files moved to the Trash are no longer listed as not recognised** on the import's result.
- **A notes file is not asked "which account?"** once a bank download's account is set up: a
  download's reader is offered only a file it can read, and anything else is said as not
  importable, as it was before.
- **Wealthsimple's Holdings and Activities are named in your language** on the panel's lists.
- **A broker's export no longer leaves a month "missing".** An activities export downloaded in
  December holds November too, but the Accounts page counted it only for the month it was
  downloaded in, and said November's statement was missing for every account it carries. An
  export or a download is now never owed a month at a time, the same rule the monthly import
  already used: it is asked for when the balance it carries is more than a month old.
- **A change you make on the page no longer reloads it.** Changing a setting, leaving a month out
  of the comparisons, or closing, reopening or changing what an account is for in the app now redraws the
  page in place, with the new numbers. Nothing flashes, and you stay on the same page and month at
  the same scroll position.
- **Accounts are grouped by what the money is for.** Portfolio, Set aside, Cash on hand, then
  what you owe, each with its total and its share of all you own; inside a group, each account's
  share of it. The bank is said under the account's name, with what is true of the account —
  an RRSP is taxable on withdrawal — where a column used to repeat the group in other words.
  The columns read in order: account, balance, share, date.
- **The questions appear when the check ends, without the page loading again.** Step 2 used
  to show the questions left from before while it checked the files, then load itself again
  when the check ended, which took you back to the first card if you had started. Now no card
  shows until the check has ended, and its questions appear in place.
- **The self-test types a balance and counts the questions.** A cash download that stops for
  two balances is checked in a real browser: once both are typed, the page has to hold every
  question the check asks, or the self-test fails. It is the path the bug fixed before
  1.11.2 was on, and no check took it until now.
- **The Chinese in the app is written formally.** The import page, the setup screens and the
  app's dialogs now read like a bank or tax app (获取本月文件, 识别为, 对账单未注明汇款人, 本人资金),
  and no line points at something with 这 or 那 where it can say the month or the account.
- **The import page says names, not "this" or "that".** Where it knows the file, the account,
  the bank, the date, the amount, the merchant, the folder or the version, it says the name:
  *Which account does mar.pdf belong to?*, *Reopen Primary Chequing ·4471*, *Check again with
  $1,234.56*, *Also paid on Tue, Nov 11*, *The folder "FIRE Toad" … needs updating to FIRE Toad
  1.11.4*. A reason a file is not imported names the bank or the accounts and the files they
  come as, read from your accounts, never assumed. The first-launch welcome no longer says
  "this Mac" on Windows.
- **The app no longer reads screenshots.** A balance from a phone app is typed in, like any
  balance no file carries; a picture dropped in is refused, as any file the app does not read,
  and one put in the folder another way is not imported.
  Accounts kept from a phone app and the balances already recorded for them stay as they are.
  The app is also smaller: it no longer bundles Apple's text recognition.
- **The lists of what the import reads say PDF, CSV and OFX.** They used to add screenshots,
  which are not read as files. The Chinese on the import page is also written more formally.
- **The dashboard names what it is talking about.** Buttons and sentences that said "this
  account", "it", "this month", "this category" or "this merchant" now say the account, the
  month, the category, the merchant or the language by name, in English, Chinese and French:
  *Close Primary Chequing ·4471*, not *Close this account*. A statement gap says which months it
  leaves out of comparisons, and an account tied to a savings goal says what to move before the account is
  marked as not yours, no longer "close this one".
- **A balance abroad is labelled as entered by hand.** The app reads no screenshot now, and an
  account abroad's balance is typed in; the account's *Source* line said *A screenshot of the account*. It
  now says *Entered manually*, with the same mark beside the balance as any other typed one.
- **A bank download's purchases are asked about and counted.** An OFX or CSV download names a
  purchase by its payee alone ("CORNER BAKERY"), and such a row was left without a type: out of
  spending, and in the app nothing asked. It is now a purchase from that payee: a new one asked
  on its card, a known one filed in its category.
- **A guide to using FIRE Toad with Claude.** Besides the app, you can open your folder in Claude
  Code, say "update dashboards" or ask about your money in your own words. The new page,
  [Using FIRE Toad with Claude](docs/with-claude.md), also in Chinese, says when that helps, what it
  needs, what to say, and what it cannot do yet: it is not ready for Windows yet.
- **Privacy & Terms says what Claude Code sends.** When you use FIRE Toad through Claude, what
  Claude reads goes to Anthropic under your own agreement with them: what you say, the import's
  summary, a statement FIRE Toad cannot read itself, the files Claude opens to answer you, and
  your bank's pages when it downloads statements in Chrome. A statement FIRE Toad reads on your
  computer is never opened by Claude.

## 1.11.2 — 2026-12-16

1.10.2, 1.11.0 and 1.11.1 were prepared but not published: what they held is here, as it now works.

- **Wealthsimple's cash accounts are read from their own download.** Wealthsimple now gives
  three activity files — investing, cash and credit card — and the cash one was not recognised.
  It is read now: every account in it, card purchases as spending, a failed transfer left out.
  The download carries no running balance, so the import asks, right where it stops, for the
  balance your banking app shows: the first time to start the books from it, after that to check
  them. When the download covers two accounts, Canadian and US dollars, it asks a balance for
  each, and the questions the import has are shown once the balance is taken.
  Attaching the download to an account keeps the number the broker's exports know it by. What
  reached the broker each month is counted where the deposit lands, so a month is no longer
  missing from it.
- **Interactive Brokers is read.** Its activity statement (CSV) is recognised by what it says:
  the account, its currency, what it holds and every deposit, trade, dividend, tax, interest
  and fee, each checked against the totals the statement prints before anything is kept. An
  account holding only cash is an account like any other. The first statement adds the account
  by itself; the setup drafts it from the same file.
- **A new broker account no longer stops the import.** An account your broker's files list that
  you have not registered used to stop the import and say to edit a file. It is added as a
  long-term investment, and the import says so. If it is for something else, change it on the
  Accounts page with *Change what it is for*.
- **Step 1 of the monthly import is easier to read.** The files to fetch are a list, a bank at a
  time: a mark beside each account — a dashed ring while something is missing, a check when it
  is up to date, a grey page for a file added and not yet imported — and under the name, in grey,
  what it is waiting for. Three months or more in a row are one span ("Missing Oct–Dec"). How to
  download a file is a small ? beside its account, which opens the bank's own steps over the page
  instead of a fold that pushed everything below it down. "An account you no longer use?" is said
  once under the list. The Done screen lists what is still missing the same way.
- **A file FIRE Toad cannot use no longer sits in red every month.** The panel used to call every
  file it could not name "Not recognised", in red, whether it only needed you to say which account
  it is or could never be imported at all. Now it says which: "Which account?" in amber, with the
  question beside it; "Will not be imported" in grey, with the reason — and once the import has
  written, those files go to the Trash (never deleted for good), and the Done screen names them;
  "Cannot be read yet" for a PDF this computer cannot read yet, which stays.
- **Step 2 is called "Check", and every step's button is at the bottom right.** Step 1's button
  reads "Next: Check →", the name the bar gives step 2, whether step 2 holds files to import or
  only questions an earlier import left; it used to say "Categorize 1 transfer" under a bar that
  said "Check and import", which left it unclear which came next. In step 2, the button that
  writes says "Import" when there are files and "Save" when there are only answers.
- **A balance you typed is marked.** On the Accounts page a balance you entered yourself says
  *Entered manually*, because no file checks it; one read from a statement or a broker's file
  carries no mark. An open account says where its balance comes from — and, until its first
  file is added, that it has none yet.
- **An account is dated by the file that carries its balance.** An open account's detail said
  its *Statements* date beside its *As of* date — the same day. The *Statements* line is gone;
  *As of* turns amber past 30 days; the months missing and the year of statements count only the
  files that carry the balance, so a broker's export that lists an account without its balance
  no longer makes it look current.
- **A transfer between brokers is not new saving.** Money moved in from another broker (ATON,
  ACATS) is a transfer, and never counted as a deposit of the month.
- **One broker's file no longer replaces another's positions.** A holdings file replaces the
  positions of the accounts it lists, and no other.
- **A new column in the activities export no longer stops the import.** It is kept.
- **The broker's exports are no longer offered for a file nothing can read.** Either answer
  stopped the import.
- **A file read as not recognised is read again after an update** that teaches the app its
  layout.
- **Wealthsimple's credit card file is recognised.** An empty one says it has nothing to import;
  one with transactions says it is not read yet.
- **Why an import stopped is said in your language**, one sentence after another.
- **Today's figures have a small file of their own.** `dashboards/figures.md` is written with the
  dashboard, and holds net worth, the FIRE target, progress and the rest. `FINANCE.md` now only
  says how each one is worked out. To answer a question about one of them, a chat reads a few
  hundred words instead of the whole rules file. The next update replaces the table that an
  older version kept in your `FINANCE.md`.
- **The broker activity ledger is now `broker_activities.csv`** (was `ws_activities.csv`; data
  schema 28, converted on opening).
- **A double click on a question card no longer skips the next one.** The second press landed on
  the card already leaving and moved on again, so the card after it was never seen.
- **The self-test reads the import panel by marks made for it.** Step 1's list, Done, the files
  being read and the import's result carry `data-check-*` attributes that say what each thing
  is; the self-test reads only those, never how a row is drawn, and says so plainly when it
  cannot find a list instead of taking that for nothing missing. A unit test holds the two
  sides to the same marks. It no longer presses the same question card twice on a busy computer.
- **The self-test never reaches the computer's Trash.** A file a check's import moves to the
  Trash goes to a folder of the run instead (`FIRETOAD_TEST_TRASH`, read by `trash.py`).
- **The self-test's walk through the question cards no longer stops on a busy computer.** When a
  card it pressed was slow to leave, it pressed again whatever skip button it found, and waited
  half a minute for one when the cards had ended. It now presses only inside the card it
  pressed, and says in full what it was waiting for when it does stop. And it starts only once
  the page has finished its own check, which can load the page again under the cards.

## 1.10.1 — 2026-12-12

- **The sidebar stays at the window's left edge at any width.** In a window wider than 1760px —
  full screen on a large display — it used to float with blank page to its left; now the content
  is what is centred. The button that folds the sidebar is always shown, faintly, instead of only
  under the pointer, and the scrollbar no longer covers the end of the net worth and dates at the
  top right.
- **Surplus each month is on Income.** Under the year's income, a row for each whole month —
  income from work, spent, what was left and the savings rate — and their average. Home's surplus
  card, which counted gifts and investment income as earned, is gone.
- **Monthly spending leads with what the month cost.** The big number is what you spent that
  month, split into fixed costs and everyday spending. If you have set an everyday amount in
  your monthly plan, one row under it shows how much of it is left.

## 1.10.0 — 2026-12-11

- **The sidebar folds away.** A button beside the name at the top folds the sidebar to a narrow
  strip that keeps the monthly import and Settings, and the page takes the room. It stays folded
  until you open it again.
- **Investment income is part of Income.** The Investment line shows what it is made of, and a
  card below the chart shows which holdings paid it in the year. Its figures no longer add up every
  year, and the averages that counted only the months that paid are gone.
- **The monthly import says what is true on its screen.** When a statement, an export or a
  balance is still missing after an import, the last step says so and lists them, instead of
  saying the month is done. The line over each step names it; the first step's button says
  Check, which is what it does; one answer counts once; the note about skipped questions shows
  only when you skipped one; and the setup counts its own screens.
- **FIRE蛙 is one name in Chinese.** The monthly import and the setup now say FIRE蛙 in their
  title and header, as the dashboard does; they used to say FIRE Toad.
- **Clearer page names.** This month and Year are now Monthly spending and Yearly spending, and
  Income comes before them in the sidebar.
- **Statements is part of Accounts.** An account's row says which month's statement is still
  missing; open the account to see its year, each mark beside what it means. The cards above the table and the triangles that
  folded a table are gone.
- **An account has one name everywhere.** Every page and the monthly import call an account by
  the name you gave it and the last four digits of its number, such as "Primary Chequing ·4471".
  One account used to appear under up to four names on different pages. A credit card's
  statements now also count when the page says how complete a month is; until now that check
  left out the cards of a folder you set up yourself.
- **Settings says when a number is out of range.** Type a value a setting cannot take, such as
  an import day of 40, and it stays in the box with a red line under it saying what the setting
  takes; nothing is saved until you change it. It used to go back to the old value without a word.
- **Change what an account is for.** Open an account on Accounts and choose cash on hand,
  portfolio, set aside or non-financial; before anything is saved it says how the portfolio, the
  money set aside and FIRE progress change. Until the second update after it, Portfolio shows no
  change since the previous one, which counted the account the old way. Portfolio shows no Set
  aside card when nothing is.
- **Holdings is part of Portfolio.** The table of every holding sits under the three rings; click
  a slice, or its name, to list only the holdings in it, and × to see them all again.
- **Settings and the monthly import are always in view.** The window no longer scrolls as a
  whole: the sidebar and the page scroll on their own, so the two at the foot of the sidebar stay
  put however short the window is. Scroll down a page and a slim bar at the top keeps your net
  worth and its dates.
- **Leave out an unusual month on Yearly spending.** The monthly average and chart of the old
  Monthly spending page are on Yearly spending now, the average a red dashed line; click a month's
  bar to leave it out of the average or count it again. Where the FIRE target comes from opens from the target on FIRE;
  planned spending is changed in Settings.
- **The sidebar lists pages only.** Accounts and Drawdown & care no longer list their cards under
  their names in the sidebar; it looked like a drop-down menu.
- **The Updates page is gone.** Home's *Since the last update* card already showed what the newest
  update changed; it now also shows the first thing that update decided without asking you. The
  next import day is in the page header, under the day of the last one.

## 1.9.0 — 2026-12-10

- **When something goes wrong, a small red flag says so, and you can send it to us.** It sits at
  the top right of every page and the page keeps working. *Send to us* opens your mail app with
  the error report already written in; you read it and press Send. The note that your data had
  been brought up to a new version is gone, and so are the check lines after an import: there
  was nothing to do about either. A bank's interest or fee line is no longer reported as a
  merchant missing from your list.
- **When the red flag appears, the anonymous usage count also counts the error's code.** Only the
  code and the version, such as `FT-IMPORT-KeyError` and 1.9.0, so we know which errors happen
  and how often. It is under the same switch in Settings → About FIRE Toad. The full report still
  reaches us only if you send it.
- **The monthly costs that start once you stop working can be changed in Settings.** The setup
  asks for them beside the pensions and said you could fill them in later; until now nothing
  could. One row under Set a goal: rent you will pay, say, or insurance your job pays today. The
  FIRE page adds it to the actual spending it sets beside your planning spend.
- **The pension rows in Settings behave as they say.** Emptying the CPP or OAS amount now clears
  it, the same as typing 0, and the pension is not counted; before, the old amount quietly came
  back. A folder set up before 1.8.0 no longer shows OAS as coming from your My Service Canada
  account. And the drawdown's *Add in Settings* opens Settings at the pension rows, not at the
  top.
- **Money you lent can be said at the import.** When money goes out to someone the import does
  not know, *I lent it* is now an answer beside *My own account* and *I spent it*: you say who,
  and it is kept as money owed to you, in your net worth, not as spending.
- **A skipped question is not asked again, and the import now says so.** Step 2 reads "Skipped
  ones stay as they are and won't be asked again."
- **A pay stub is recognised whenever you add it.** In 1.8.0 it was recognised only if you had
  added one during the setup; otherwise it was listed as not recognised.

## 1.8.0 — 2026-12-10

- **The setup's pension question says what it asks.** It read like a record of the CPP and OAS
  you hold; it asks what the government will pay you each month after you retire. It now asks
  the age each starts first, then what it pays a month from then, and *How do I fill this in?*
  says what it changes (the drawdown only), where CPP's figure comes from, how OAS is worked out
  from your years in Canada, and that the two may start at different ages.
- **CPP and OAS can be added or changed in Settings.** Four rows under After FIRE: the age each
  starts and what it pays a month from then. The setup said they could be filled in later, and
  until now nothing could. The drawdown's *Not counted* links there.
- **OAS is no longer said to come from your My Service Canada account.** That account estimates
  CPP; OAS follows from your years in Canada. The drawdown names each source by the pension.

- **What an import says when it is done is shorter, and its spending line judges a whole
  month.** It says how net worth moved, whether last month's saving reached the broker, and
  the newest month's purchases against your everyday amount — now the newest month every
  account has reported to its last day. Before, it judged a month a card had only half
  reported, so the month looked cheaper than it was. Gone: each month's spending before and
  after, the number of holdings, statements to download (step 1 lists them) and "every check
  clean"; cash to invest is mentioned only when it is outside your range.
- **Remove a file you added by mistake.** Every file in the monthly import and in the setup has
  *Remove* beside it, the ones an import did not take included. The file goes to your Mac's
  Trash, so you can put it back. It replaces *Not to be imported* in the account menu; a file
  marked that way before is listed again, to remove or to say which account it is.
- **The monthly import and the setup no longer talk about a folder.** You add files and remove
  them; *Open folder* is gone.
- **The setup's last screen no longer says "You can add these later" about things the app cannot
  add.** Other currencies, someone paying you back and how your holdings are grouped were listed
  there for everyone; the app has no place to set them. Files that were not recognised are still
  listed: the monthly import is where you say which account each belongs to.
- **The setup's last check can be changed.** Each line on the last screen before the build has a
  *Change* link: it opens the screen that line was answered on, and one button there brings you
  straight back to the check. A ticked step on the left does the same from that screen.
- **The monthly import asks its questions before it imports, in three steps instead of four.**
  Once the app has checked your files, the same step shows what they will add and asks what the
  files cannot say — which category a new shop belongs in, what an e-Transfer was. *Import* then
  writes the files and your answers together; a question you skip keeps the category it has.
  Nothing is written before you press Import, so *Undo the last import* is gone. An import that
  fails partway still puts everything back as it was.
- **A category AI assist suggests is used only when you pick it.** Skipping its question, or
  finishing with questions left, keeps the category the import gave.
- **Pay stubs in the setup, and income and spending on two screens.** *Monthly income* shows
  one card for each pay: what arrives each time and how often, read from your deposits (every
  week, every two weeks, twice a month or once a month; a second job counts, a bonus is named
  and left out). Add a PDF pay stub from your payroll site and the card shows gross pay, income
  tax, CPP, EI, pension or RRSP and other deductions, and how often you are paid is certain; or
  type any of them yourself. The stub is kept with your statements. *Monthly spending* shows
  everyday spending and what goes to the broker, with what you keep and your savings rate.
  Before, one deposit was doubled and "twice a month" said to everyone, and rent and loans were
  asked though what you pay today is already in your spending.
- **The import asks when your pay changes, and only then.** When two deposits in a row differ
  from your plan by more than 3%, a new payer pays twice, or a pay stops for two pay periods,
  the import asks once. The months your CPP or EI is paid in full for the year are not a
  change. In Settings, changing take-home pay says first that it clears each pay's breakdown.
- **Only files FIRE Toad can read can be added**: PDF, CSV, OFX and screenshots, in the setup
  and the monthly import alike. Any other file is refused at once, with the reason.

## 1.7.3 — 2026-12-08

- **Statements that share a day can be imported.** When a bank prints the last day of one
  statement as the first day of the next (RBC does), the two now meet instead of being held as an
  overlap; before, they stayed in the folder and the app opened on step 2 of the monthly import
  every time.
- **"FIRE Toad was updated" is a short notice you can close.** After an update it shows at the
  bottom of whichever page opens, with an × to close it, and goes by itself after a few seconds. It
  no longer sits above the monthly import's steps, and an update no longer opens the monthly
  import when there is nothing to do there. The notices in Settings close the same way.
- **The other update notices moved there too.** That a new version is downloaded, being
  downloaded, or available is now said once at the bottom of whichever page you open, the
  dashboard included, not above the monthly import's steps. One with something to do (*View
  update*) stays until you close it or follow it.

## 1.7.2 — 2026-12-07

- **FIRE Toad speaks French.** Choose Français under Settings › Language, or on any setup screen;
  a Mac set to French opens the app in French. Numbers, money and dates are written the Canadian
  French way (1 234,50 $).

## 1.7.1 — 2026-12-07

- **The language is chosen in Settings.** Settings has a Language section, with each language in
  its own name; the globe in the sidebar and the monthly import's language menu are gone. The setup
  screens still have their own, since they come before the dashboard.

## 1.7.0 — 2026-12-07

- **Close an account you no longer use.** On the Accounts page, open an account and close it from
  a day you choose: it shows what closing does to net worth before anything is saved. A closed
  account counts as 0 from that day, its statements are no longer asked for, and it no longer
  holds back how far your data counts as complete; its history stays, and it can be reopened. A
  statement or export that shows a closed account still in use is held and asked about. Your
  data is converted the first time this version opens it.
- **Statements:** a grey dot means not due yet; a month with no statement at all is left empty.
- **Your notes file is now `USER.md`.** It was `OWNER.md`; what you wrote in it is unchanged. The
  rename happens when this version converts your data, with the same backup as the rest.
- **Every currency is shown with the rate it was valued at.** An account in another currency
  shows, on hover, the rate it was valued at and that rate's date. The investing page's US-dollar
  card now covers every currency your broker holds, each with its own rate, and says so when a
  currency has no rate yet; the split by currency names each one.
- **Changing the language no longer leaves the dashboard out of date.** In 1.6.0 the page kept the
  language it was built in, so after a switch in the language menu the checks said the dashboard
  was not what your data builds, though it showed the right language. The language is no longer
  built into the page: the app opens the dashboard in the language you chose, and a page opened
  as a file follows your browser, or the language you last chose in that copy.
- **The monthly import stays on the step you are on.** It changes step only when you press
  something: files dropped or read in the background no longer move the page, and an import's
  result stays until you press Continue. While an import or an undo runs, the steps are off.
- **The import says where it is.** Step 2 reads *Import 2 files*, then *Importing 2 files…*, then
  *2 files imported*, and counts only the files that will be imported, not one kept back. With
  nothing to import it says so once, and a step with nothing to do has a button to the next.

## 1.6.0 — 2026-12-07

- **Home leads with your goal.** With a FIRE goal and planned spending, the first card is how
  many years are left, as large as your net worth, with a bar for how far you have come; the next
  shows what the newest import changed. Without a goal, Home is as before.
- **Done says which month's import is done**, and from the second month in a row, how many months
  you have kept it up to date.
- **Setup asks your details first**: your name, and the year you were born if you like; then your
  files and accounts on one screen.
- **The Chinese setup's first screen says 准备** for the last 1–3 months' files, as the website does.
- **Exchange rates come from the Bank of Canada, and are kept by day.** Money in US dollars was
  valued at your broker's own rate, spread included, and money in another currency at the rate
  you typed at setup. Now every currency you hold is valued at the Bank of Canada's daily rate,
  fetched at each import and once a day when the app opens, so your net worth can move a little
  between imports. A currency the bank does not publish keeps the rate you typed. All rates live
  in one table, `rates.json`, and your home currency is written down (Canadian dollars).
  Your data is converted the first time this version opens it. Privacy & Terms now lists the
  market data FIRE Toad fetches; none of it carries anything about you.
- **The website** shows setup in four steps, the details screen first, and the Chinese page shows
  AI assist's settings in Chinese. The download button for the Mac you are on says "Your Mac".
- **Every word on the dashboard comes from its string table.** Four pieces of old page code that
  wrote English straight onto the page are gone, and a check now fails any English typed into the
  page code, so the Chinese page cannot show an English line.
- **A menu of languages instead of a switch.** The dashboard's sidebar, the panel and the setup
  each have a language menu, and every one of them reads one list of languages, so a new language is
  added in one place. With no choice made, FIRE Toad speaks the first of your Mac's preferred
  languages it has in full, else English; the language in `profile.json` is no longer read.
- **Numbers, money and dates are written the way each language writes them**: chart axes,
  percentages, the import record's amounts and the panel's questions included. In Chinese, a
  date has no spaces inside it anywhere: Settings says 每月26日, the panel joins months with 、
  and says a day as 8月11日（周二）, as the dashboard already did.
- **French is written in full, as a draft**: every sentence of the dashboard, the panel, the setup
  and the banks' download tips, with numbers as 1 234,50 $. It opens with `?lang=fr` and joins the
  language menu once it has been read through.

Your data's shape changes (schema 23): a label you typed carried its Chinese in a `zh` object beside
it; that object now sits under `translations`, keyed by language, where French or any other
language goes beside it. The app converts your folder by itself the first time it opens, after a
backup; from a chat, run `python3 tools/migrate.py`.

## 1.5.0 — 2026-12-06

- **A file is recognised by what it says, not by its name.** The panel used to go by the
  filename alone, so statements renamed by a browser, an earlier archive or by hand were all
  listed as not recognised, although the import could read them. Now the panel, the import and
  the chat recognise a file the same way: a statement by the account it prints, a Wealthsimple
  export by its columns (whatever it is called), a bank download by its layout. The name only
  decides when the contents cannot.
- **A file is read once.** What each file is gets kept, so opening the panel never waits on a
  stack of PDFs: a file not yet read shows *Reading…* for a moment, and a renamed file is not
  read again.
- **A file nothing recognises gets a question beside it**: which account it belongs to, or that
  it is not a statement and stays out of the import. The answer is kept for that file; files
  left out are listed under the table and can be asked again. The question that attached a first
  statement to an account typed at setup is now this one.
- **An OFX download for accounts set up with PDF statements says so**, instead of "no account in
  it", and is not offered the PDF statements' accounts: a file is only ever pointed at an account
  whose reader can read it.
- **"Still needed" counts what is already in the folder, month by month.** It used to compare
  how many files there were with how many months were missing, so four statements for five months
  listed all five, and copies of one month could hide another. A statement now counts for the
  month it ends in, and for every account it prints; an export in the folder says so. The download
  tips no longer ask you to keep the bank's file name.
- **A card you no longer have stops being asked for.** A statement in the register can say the
  last month it is expected (a card replaced by another, an account closed); nothing after it is
  listed as still needed.
- **A card paid off reads $0.00**, not −$0.00, when its balance is typed as zero.

Nothing that is sent has changed.

Your data's shape changes (schema 21): a document's filename pattern no longer carries the name
an earlier archive gave its files. The app converts your folder by itself the first time it
opens, after a backup; from a chat, run `python3 tools/migrate.py`.

## 1.4.1 — 2026-12-06

- **Check for updates yourself.** Settings → Software Update shows your version, when it last
  checked and what it found. Check for Updates asks for the newest version at once, and a new one
  comes with what it changes and Update Now. FIRE Toad › Check for Updates… in the menu bar opens
  it. Install new versions automatically has moved here from About.
- **TD chequing is confirmed**: a real TD download, OFX and CSV, read and reconciled, the OFX to
  TD's own balance and the CSV row by row. The banks page says so; TD savings and the Visa stay
  expected until a file of theirs is read.
- **A CSV account's currency is asked.** A bank's CSV names no currency (an OFX does), so a
  US-dollar account read from one was filed as Canadian. The setup's accounts screen now offers
  Canadian or US dollars beside the balance of every account read from a CSV, and the question
  the interview asks names the currency too.

A check by hand sends GitHub the same request as the day's check, and is not counted
([PRIVACY.md](PRIVACY.md)). Your data's shape is unchanged.

## 1.4.0 — 2026-12-06

- **A missing statement no longer stops the setup or the import.** When a statement's opening
  balance is not the closing balance of the one before and more than seven days lie between their
  periods, the stretch between is recorded as missing and everything else is written. Its months
  are left out of comparisons, the Accounts page names it, and one question asks whether you will
  download it or it cannot be had.
- **A late statement goes into its place.** Added later, it fills the gap and the balances join
  up again.
- **A file that does not fit is held, not the whole import.** When the balances differ but the
  periods meet or overlap, that file stays in the inbox with its reason; the panel and the setup
  list what was held, in English and Chinese.
- **December on a January statement is dated right.** Until now the BMO bank statement for
  January dated its December rows a year late, so December showed the year before's rows. The
  conversion to 1.4.0 puts back the ones the statements in your archive can speak for.
- **Known limit**: a download covering part of a month, then that month's PDF statement, overlap,
  so the statement is held.

Nothing that is sent has changed.

Your data's shape changes (schema 20: `findata/ledgers/statements.csv`, one row per statement,
its period and its opening and closing balances; a gap is worked out from it, never stored). The
app converts your folder by itself the first time it opens, after a backup, filling it from the
statements already in your archive; from a chat, run `python3 tools/migrate.py`.

## 1.3.4 — 2026-12-06

- **FIRE Toad has its own window.** The Mac app shows the monthly panel, the setup and the
  dashboard in one window of its own, not in a browser tab. Clicking FIRE Toad in the Dock again
  brings that window forward instead of opening another tab, and closing the window quits the
  app (⌘Q and Quit in the Dock still do). If an import, the setup or a save is still being
  written, quitting asks first: quit when it finishes, or keep using FIRE Toad.
- **What the browser did, the window does**: links to the website, GitHub or Privacy & Terms
  open in your browser; choosing and dragging in statements, Print (⌘P), zoom (⌘+, ⌘−, ⌘0),
  Back and Forward (⌘[, ⌘]) and copy and paste work as before; the window keeps its size, place
  and zoom. The menu bar is in your Mac's language. `python3 app.py` keeps the browser.
- **The dashboard counts from today again.** The app builds the page for today before showing
  it, but since 1.2.0 it could miss the day the page was built on, so a page with more data
  went on counting ages, the month and what is due from the day of the last import.
- **A page left open past midnight brings itself to today** the next time you look at it. If the
  app cannot bring it up to date yet, a line under the heading says so.

Nothing that is sent has changed. Your data's shape is unchanged.

## 1.3.3 — 2026-12-06

- **Several months of one account, dropped together, go in by their dates.** They were put in
  order by the date in each file's name, and a name an earlier archive gave a statement starts
  with the day it was filed away: months filed away on the same day went in alphabetically, April
  before February, and the next one stopped the import with "a statement in between is missing"
  though none was. The order is now the period each statement prints, whatever the files are
  called.

Nothing that is sent has changed. Your data's shape is unchanged.

## 1.3.2 — 2026-12-06

- **FIRE蛙 in every Chinese sentence.** The dashboard's Settings already named the app FIRE蛙; the
  monthly panel, the setup, the app's own windows (the welcome, choosing your folder), the
  dashboard's line when the app has closed and the Chinese list of supported banks said
  FIRE Toad. They all say FIRE蛙 now. English is unchanged, and so is your folder's name.

Nothing that is sent has changed. Your data's shape is unchanged.

## 1.3.1 — 2026-12-04

- **The setup in six steps, down the left.** Files, Accounts, Money in and out, Goal, Build,
  Categorize: from 860px wide they are a list beside the screen, the current one marked, each
  finished one ticked with a way back to it. Narrower, the bar and one line as before. Each screen
  is about one thing. The import day is no longer asked: the setup works it out (the day after your
  last statement closes, else the 1st) and Settings is where to change it.
- **Each file says what it was read as**: beside each file on the first screen, the account and
  the day its statement ends, or *Broker export*, *Phone screenshot* or *Not recognised*.
- **Rent is asked.** "Do you pay rent or a mortgage each month?" Fixed costs are never in the
  files, so the planned savings rate used to leave rent out; it shows a dash until you answer.
- **The goal question is yours to answer.** The heading says what is tracked; *Show me* and
  *Not now*, neither chosen for you, and *Next* waits for one. The second choice says *Not now*
  again (in 1.3.0 it read *Skip*, the same word as the way out of the setup). The year of birth
  is asked there, of whoever says *Show me*.
- **A press that cannot go on says why**, beside the button: no name, an added account without
  its bank or name, no choice on Goal, a year of birth that cannot be one.
- **Categorizing is the last step, and you press it**: one button at the end (*Categorize them*,
  or *Open the dashboard* when nothing waits) where two stood and a timer pressed the second. The
  categorizing view keeps the six steps down the left, and *Finish* is the one way out. The toad
  hops and paper falls when the page is built.
- **The app opens where there is something to do**: on the monthly panel when a file, a question
  or a statement waits, on the dashboard when nothing does. A launch with a message of its own
  (updated to a new version, data converted) opens on the panel once, so it is seen. The panel's
  ways to the dashboard open in the same tab, so going back and forth no longer leaves tabs behind.
- **An open dashboard keeps the app running.** The app quits five minutes after the last request,
  and a dashboard left open and read made none, so Settings and the way to the panel stopped
  working with nothing said. It now tells the app every 30 seconds that it is open; if the app has
  closed, it says so above the heading.

Nothing that is sent has changed. Your data's shape is unchanged.

## 1.3.0 — 2026-12-03

- **The app updates itself** (自动安装新版本, on unless you turn it off). Once a day it checks for
  a new version; the packaged app downloads it, installs it only if our signature and Apple's
  notarisation check out and it is the version asked for, and switches to it the next time you
  open FIRE Toad. The panel says once which version it was updated to. A copy run from Python
  is told a new version is out, with a link to the download.
- **An older folder is converted for you**: when a new version stores data in a new shape, the
  app backs up `findata/` and `dashboards/` first, converts, rebuilds and checks the money; if
  any step fails, the backup is put back and the panel says what to do.
- **Anonymous usage count** (匿名使用统计, on unless you turn it off), its own switch beside
  automatic updates: a count and the version number, never who. Both switches are shown, and
  turned off, only in Settings, About FIRE Toad. The panel no longer asks about the check.
- **What a switch did is said.** Turning one says what came of it at once, and the line under
  *Version* keeps the last result: up to date (with the day it was checked), a version being
  downloaded, downloaded and waiting for the next launch, a download that did not go through
  (with a link to the website), or a check that got no answer. The list of every request is
  gone from Settings; the requests are still logged in `.firetoad/log/updates.jsonl`.
- **Privacy & Terms says what 1.3.0 does**: automatic updates and the anonymous usage count,
  each with its own switch, what happens after a 1.2.1 no, and where each request can be checked,
  in `PRIVACY.md`, `PRIVACY.zh.md` and on the site at /privacy/.
  Settings still names no service a request goes to (check_design S12).
- **If you said no to checking for new versions in 1.2.1**, both new switches stay off after the
  upgrade and nothing is sent; Settings, About FIRE Toad says so once and lets you choose, or keep
  both off. A folder that never answered, and a new one, start with both on.
- **Skip on the setup**: the dashboard of a folder not set up yet, with Settings and the version,
  and the app opens there until you choose *Set up →*. Nothing is written into your data.
- **Set up with no statement at all.** The setup works with an empty `inbox/`: type each
  account's balance, and the dashboard is built from those. A typed balance is marked as typed
  (Accounts says *Not set* for one left blank, and no total counts it); the panel asks for each
  one again every month (a home once a year). Pages that need a statement or a broker's export
  say what to drop instead of drawing empty.
- **A later statement joins the account you typed.** When a statement arrives for an account
  you set up by hand, the panel asks which typed account it belongs to (or a new one); joined,
  the statement's balance replaces the typed one and the panel says the difference.
- **The disk image shows how to install again.** The 1.2.2 disk images opened in Finder's plain
  window, without the picture that says to double-click FIRE Toad; the build now draws it, and a
  release build stops if it cannot.
- **The setup's buttons**: back on the left, the next step on the right, the row stays at the
  foot of the window; one size on the panel and the setup, with hover, pressed and keyboard
  focus states.

Your data's shape changes (schema 19: a typed balance is told apart from a statement's). The app
converts your folder by itself the first time it opens, after a backup; from a chat, run
`python3 tools/migrate.py`.

## 1.2.2 — 2026-12-02

- **Privacy & Terms** (隐私与条款): every promise FIRE Toad makes about your data, and the terms
  you use it under, in one document — `PRIVACY.md` and `PRIVACY.zh.md`, and on the website at
  firetoad.app/privacy and firetoad.app/zh/privacy, linked from every page's footer. It says
  what stays on your Mac, what Check for new versions and AI assist send and to whom, how to turn
  each off, what you can check, Claude Code, the website, backups, that it is not financial
  advice, and the MIT license's no-warranty terms.
- **Settings in plain words**: *Check for new versions* says in one sentence what it does,
  including that it counts, anonymously, how many people use FIRE Toad; the *What is sent* list
  is replaced by one line linking to Privacy & Terms, and AI assist links there too. *What was
  sent* keeps every request, in plain words, a day's counts as one line. The panel's question
  says the same in plain words.
- **The rule, so it stays this way**: Settings never names who receives a request, the internet
  address or the counting schedule; Privacy & Terms does (`check_design` S12, planted by the
  selftest). The site FAQ, both READMEs, `SECURITY.md` and `DESIGN.md` point to the document.
- **Setup stops plainly when it found no account**: if the files you added held no statement
  FIRE Toad could read (a screenshot, say), step 6 now says so, tells you to add a bank or
  card statement (PDF or OFX) or a broker's CSV, or to add an account by hand, and *Build it*
  stays off. Before, it stopped with "the scaffold refused: 1". Any other stop now gives its
  reason instead of a number.
- **Your folder, named the way Finder names it**: in Chinese, the message after *Create my
  folder* says ~/文稿 rather than ~/Documents (and 桌面, 下载 likewise). The folder on disk is
  unchanged.
- **The website** says "Contact us" in English, not "Tell us" (Chinese stays 联系我们).

Nothing that is sent has changed. Your data's shape is unchanged.

## 1.2.1 — 2026-11-29

- **Check for new versions** (检查新版本), off until you turn it on. The panel asks once, on Done
  after an import: "Tell you when there is a new version?", with Turn on and Not now the same
  size; either answer ends the asking. On, the app asks GitHub for the newest version number at
  most once a day, when it starts, and a newer one shows as one line above the panel's steps with
  a link to the download.
- **What it sends, and nothing else**: with the check on, the app also counts this copy on
  GoatCounter, the counter the website uses: once a day with the version number, and once more
  the first time each week, each month and when the check is first turned on. No amount,
  merchant, account or file, no cookie and no id of the copy; the four counts exist because a
  copy that carries no id cannot be told apart from one day to the next. A request that fails
  waits for the next day and never stops the app.
- **Settings has a third section, About FIRE Toad** (关于 FIRE蛙): the version, the switch, What
  is sent, What was sent (every request the check made, one line each), and Contact us (联系我们),
  which opens your own mail app with hello@firetoad.app.
- **The promises say so**: the website's FAQ in both languages, `README.md`, `README.zh.md` and
  `DESIGN.md` describe the check and what it sends.
- **The website** (already live): two download buttons, one for each kind of Mac, with "Which
  Mac do I have?"; an answer to "Is the download safe?"; a four-link top bar; `llms.txt` at the
  domain's root; Contact us under the banks and in the footer; the Chinese pages in full
  sentences, with the Chinese dashboard in their pictures.

Your data's shape is unchanged.

## 1.2.0 — 2026-11-27

- **The dashboard in Chinese** (看板中文). Every page, chart, hover, empty state, Glossary entry and
  Settings row has its English and Chinese side by side in `templates/dashboards/strings.json`
  (about 1,100 sentences); the page reads them through `T()`. It opens in the language the panel
  uses, and a switch under Settings (中文 / English) changes it in place and tells the app, so the
  panel follows. The live demo opens in the language of the site page it was opened from. Dates,
  months, plurals and lists are written each language's way; the 15 categories use their Chinese
  names. What the user typed is shown as typed.
- **The English was read again on the way**: one name for one thing (Portfolio, Fixed costs,
  Planned spending, Cash on hand, Monthly average, Surplus, Savings goals, Data as of, Cash to
  invest, Available now, Taxable on withdrawal…), no metaphors (pot, dry powder, no slack), and
  finance terms a newcomer may not know get a Glossary entry (asset allocation, percentage point).
  Facts checked against canada.ca: non-registered gains are taxed when sold, unused FHSA room
  carries forward only up to $8,000, an RRSP closes by 71.
- **New checks**: S11 (every sentence in both languages, same placeholders) and R10 (every page
  drawn in Chinese at 800 and 1760px); selftest plants a sentence with no Chinese.
- **The Emergency fund page is gone, and so is Home's Months covered card.** It counted every
  account that could be spent today, so next month's rent in chequing read as an emergency fund,
  and a person with nothing set aside could read as inside their range. Saving toward an
  emergency fund stays a line of the plan, like any other goal. The emergency range left the
  Settings page with it; a range already stored is kept in `plan.json` and read by nothing.
- **Setup and the panel call everyday accounts Cash on hand** (日常资金), the name the dashboard
  uses for that money, in place of Everyday money, which read like the plan's Everyday line. The
  panel's Chinese reads as a finance tool rather than speech: the account purposes are 日常资金,
  长期投资, 专款专用 and 非金融资产, and spending is 支出 throughout (每月日常支出, 每月规划支出).
  Take-home pay on the Settings page is 每月税后收入. In English, Growing is now Long-term investments and Owned, not money is Non-financial assets.
- **Bucket is now holding group** (持仓分组) in the glossary and the panel: a reader new to
  investing does not know what a bucket is. `rules.json` still calls them `buckets`; nothing moves.
  How it works said the Portfolio page splits by bucket; it has split by account since 1.0.9.
- **Settings says who charges for AI assist, and how**: you add credit with the company you
  picked, and each time FIRE Toad asks, a little is taken from it at that company's prices. It no
  longer gives a price ("less than a cent a month"), which did not hold for every company.
- **The website**: "Every number adds up" is now the end of "No bank login", since reading the
  statement itself is what lets the app check it against the totals the bank printed; the three
  points sit in one row. The Chinese front page asks 离财务自由，还有几年？

## 1.1.0 — 2026-11-25

- **AI assist** (AI 辅助), off until you turn it on: for a merchant the app does not know, it
  suggests a category, and you still choose. In Settings you pick Claude, ChatGPT or DeepSeek and
  paste your own API key, or pick Ollama if it already runs on this computer — no address, no
  model name. It is asked once an import, with the merchant names and the fifteen category names
  and nothing else, never about more than 50 merchants. Settings shows how often it was asked,
  how many of its suggestions you kept, and every merchant sent. Turning it off deletes the key.
- **The panel asks once**: when there are merchants nobody knows, one box offers to turn AI assist
  on, or not. On a card, AI assist's suggestion is the first button, marked, with one line under
  the buttons; it is never chosen for you, and nothing accepts them all at once.
- **Models that think before they answer get room to answer**: they came back empty before.
- **A negative amount is written −$991.30 in the setup and the panel**, never $-991.30: a credit
  card's balance on the setup's accounts screen showed the minus after the dollar sign.
- **The front page says how to set up**: a section before the monthly steps — bring 1–3 months,
  check what the app filled in, build your page — with a picture of each screen, and an entry in
  the top bar (Setting up / 建账).
- **The front page and both READMEs have a section on AI assist**: what it does, which AI, what it
  costs, what is sent and how often, and what you can check — with a card and the Settings section
  as pictures. Two answers under Questions say it too.
- **When AI assist cannot answer, it says why**: the key was not accepted, the account has no
  credit, the service is busy, or there is no connection, with the one thing to do about it. The
  merchants are asked again once that is put right. An answer cut short still gives the
  suggestions it got to.
- **Settings in two sections, Your numbers and AI assist**, listed on the left (tabs on a narrow
  window), and **Settings is the last row of the sidebar**, with a gear.
- **The demo user is on her way to retiring early**: Emma's pay has had a raise, and the raise
  goes to the broker — $2,300 a month, with her rent and everyday amount as they were. The demo
  now says about 15 to 18 years to financial independence, in her late forties; at $700 a month
  it said 29 to 37, later than an ordinary retirement.
- **The site has its first "FIRE questions"**: four questions people ask on the way to
  financial independence, each answered on one page in English and Chinese, with its sources and a
  way to work it out — how much you need to retire early, whether 4% lasts 40 or 50 years, when to
  take CPP, and why a raise often doesn't raise your savings. More follow as each one's sources are
  checked; nothing links to a page that isn't up. The top bar says what each link is: FIRE
  questions, A month with the app, and on a question's page, About the app.
- **The front page shows the FIRE questions too**: a section after "What it tells you" with the
  questions that are up, each with its one-line answer, and a link to all of them.
- **The front page leads with the years**: "How many years until work is optional?", with the FIRE
  page beside it as the answer, in English and Chinese. Its title says a free FIRE tracker for
  Canada. A new question for someone not planning to retire early; "Do I need Claude?" moved to
  the install guide. The line about accounts abroad is gone until the app can set them up.
  A fourth point says AI assist is there if you want it, and two answers name it.
- **On a phone, the front page says it is a download for Mac only**: the picture comes right under
  the question, and the download and demo buttons give way to that line (no phone or Windows
  version; the demo opens in any computer's browser and is too narrow on a phone), a button
  that sends the link on (the phone's share sheet, or a copy that says where to paste it) and a
  small link to the demo anyway.
  Same in the closing band.
- **The page's sentences fit every user**: "1 account at 1 institution", "1 day ago", and a past
  year's notes no longer say "this year"; card interest, an empty month and the monthly transfer
  to the broker read right whatever the numbers. The page check now draws the page for a user
  with one account, for an update made yesterday and for an earlier year, reads every word back,
  hover text and chart labels included, and stops on a sentence like these.

## 1.0.9 — 2026-11-17

- **An app for Intel Macs, and older macOS for both**: the download for Apple silicon now opens on
  macOS 11 or later (it needed macOS 14), and a second download, for Intel Macs, on macOS 10.15 or
  later. Each is built on the same Python 3.12, not on whatever Python the building Mac has.
- **The front page, README and install guide say which Macs it runs on**, with how to check, and
  link both downloads: Apple silicon (macOS 11 or later) and Intel (macOS 10.15 or later).
- **The front page says what a month asks of you**: three things to do — get the files, import,
  categorize — each with what you do and what the app does, and then the result. The panel's
  pictures show only its card.
- **A year with only a few months says which months**: "Income in Aug–Sep 2026", not "Income in
  2026"; the biggest month is named only among three or more, and only when it stands out.
- **A card that needs three full months says how long until it is ready**: "Ready after two more
  full months", not "Needs three full months".
- **The setup drafts the everyday amount from every month you bring**, averaged, not from the
  newest statement alone.
- **An old panel tab says it is no longer the one in use**: opened again in another tab, or
  FIRE Toad closed since.
- **Plainer words**: "Cash at the broker", not "Idle cash"; a transfer goes to "an account you
  haven't added", not one "not in the register". With no investing bucket set, Home and Portfolio
  no longer show "Dry powder 0.0%" beside the cash.
- **Portfolio splits by account**: the third ring shows which account the money sits in, as your
  broker names it, in place of the buckets.
- **A ring with one slice is drawn whole**: a portfolio all in one currency showed an empty ring.

## 1.0.8 — 2026-11-17

- **Download for Mac downloads the app**: the front page's button fetches the newest disk image
  directly, instead of opening the list of releases; so do the links in the README and the install
  guides, which keep the releases page for older versions.
- **The site has its own address**: https://firetoad.app. The old one forwards to it, so every
  link already shared still works; the README links go straight there.
- **The front page answers what people ask before trying a budget app**: is it really free, why
  switch from a spreadsheet, does it make you log in to the bank again, do you sort every purchase.
- **Download for Mac is the front page's main button**; the live demo is the second. The front
  page is in warm greys, so the pictures of the app sit on it like paper.
- **Each of the four monthly steps has its own picture on the front page**, taken from the app on
  the demo's data at every release.
- **The import panel counts in plain words**: "1 question", "3 statements", and the questions are
  in step 3, where they are.
- **A question in step 3 is easier to read**: a purchase is said once, as a sentence ("$50.16 paid
  on Sat Aug 8 with your MasterCard 5518.", the account named as step 1 names it), a shop's card asks "What did you buy here?", what else was paid that day sits
  quietly below it, a transfer's day reads "Tue Aug 11", and "for now" is a whole sentence: "Until
  you answer, it counts as Other income".
- **Step 2 names the files in Chinese** when the panel is in Chinese, as step 3 already did.

## 1.0.7 — 2026-11-16

- **What arrived for investing is judged by the total.** More than planned no longer reads as
  "No transfer arrived yet" or "Move the rest".
- **No limit on how many holdings**, and the setup no longer writes one in.
- **Net worth is the exact sum rounded once**, so Accounts and the header agree to the dollar.
- **A card paid past zero says so** where it is counted as money: "credit in your favour".
- **Your return setting says what your mix earned**: "Your mix today earned about X% a year after
  inflation from 1928 to 2025" — a fact, not advice.
- **A word's meaning opens when you click it**, in place; the Glossary is one more click.
- **Fixed costs are only what you declared** (rent, a mortgage, a loan). Everything else spent
  is everyday, a phone bill included, so the month's parts are the lines of your plan.
- **A month says what its statements reach**; refunds are one line instead of shrinking a
  category; a first month that not every statement covers from the 1st is not a "full month".
- **A bill paid from the bank asks who it went to**, so it and the same bill on a card are one
  subscription; Subscriptions says how many months it needs to see one.
- **Common single-asset ETFs know what they hold** (a starter list; yours always wins). Balanced
  funds are still asked.
- **The Done screen is three lines** — files read and how far they reach, net worth, the way to
  the dashboard — in English or Chinese; question cards say where a charge came from in Chinese.
- **The live demo has a front page that says what FIRE Toad is**, in English and Chinese: the
  demo and the download, the four monthly steps, the questions it answers, which banks it reads
  and six plain answers before you try it. Built by `docs/site/make.py`, with a sitemap, so a
  search can find it. The README's demo link opens the demo itself.
- **The live demo no longer says "open FIRE Toad"** beside the questions waiting: on the web there
  is no app to answer them in.
- **The screenshots are current** (they still showed 1.0.1 and the old name), and the demo's
  waiting question is one a real import asks, so the Chinese panel says it in Chinese.

## 1.0.6 — 2026-11-16

- **Each page answers one question.** Nothing is folded away; what answers another question moved
  to where that one is asked. *Budget* now answers whether the plan is holding: everyday month by
  month first (it moved from Year), then the plan, then where the month's income went (it moved
  from This month), with the month and year to choose. *This month* keeps what is left to spend
  and where it went; the month's total is a sentence, and a usual month is compared only once the
  month has closed. *Updates* shows one update in full and lists every update to choose from.
  *Statements* says first what is still to bring, and the grid gives each source's latest date;
  what no file shows yet moved to *Accounts*. *Investment income* lists the holdings that paid
  nine-tenths and the rest in one line.
- **Drawdown & care starts where FIRE ends, and its answer says both halves.** The money is
  added until the year the FIRE page reaches the target and taken from the year after (it used to
  start from adding nothing from today). The answer is two cards: what a steady return gives, and
  how often real history did as well. The ages and the chart come next; then the money and care
  side by side; then the history. Nothing on it is folded.
- **Income is one question**, what came in and from where. Every row in your bank accounts moved
  to *Accounts*, all years, newest first. *Kept* left the page: the one share of income is the
  savings rate on FIRE.
- **Net worth over time says when a month is missing.** A month with no update used to be crossed
  by a solid line as if it were known; the line across it is dashed now, and the caption names it.
  Past two years the axis is marked by year, past three dozen months the dots give way to the
  line, and the labels never crowd at a narrow window.

- **The page is today's when you open it.** It used to count ages, the month and what is due
  from the day it was last built; the app now rebuilds it first when that day is not today.
- **A month that has ended but whose statements are not all in** says so, instead of "still
  open".
- *Smaller*: Budget's flow of the month is drawn at the width it is shown, and reads in a narrow
  window; the drawdown chart's ages no longer collide at the start, and a label near its right
  edge is no longer cut off. The months-to-go sums of the old three-line chart are gone.

## 1.0.5 — 2026-11-15

- **The setup ends with everything in place** (2026-11-15). When the first import leaves
  merchants or transfers to categorize, the setup goes straight on to them in the same window —
  "Last step: what the files could not say" — and the last answer opens the dashboard. The
  monthly import is not met until the first month.
- **Money sent to Wealthsimple is a transfer, even before its export is in.** A first setup
  from bank statements alone filed a twice-monthly deposit to the broker as a purchase, asked
  you to categorize it, and counted it as a subscription.
- **Years to financial independence** (the FIRE page, and a card on Home). One answer: how many
  years, at what really reaches your broker each month, until what you have invested covers 25
  years of your planning figure — a range, 4% to 6% a year after inflation. Under it, what you
  keep each month and what it does: invested, set aside, and what has no job yet — that is your
  savings rate, as the reason. One lever: *Invest more each month*, in dollars, with the years it
  saves and a chart of both. It replaces the FIRE page's three-line trajectory. Financial
  independence is when work becomes a choice, not when it stops.
- **Your return after inflation is a setting.** 5% a year unless you change it — about what a
  60/40 portfolio did over the last century; someone all in stocks may say 7. The years, Coast
  and the drawdown all use it.
- **Settings: the numbers that are yours to choose** (2026-11-14: someone wants three
  months of emergency fund, someone six to nine). A new page at the foot of the sidebar lists
  them — the emergency range, the import day, planning spend, take-home pay, what goes to the
  broker, the everyday amount — and a change is saved as you make it: no save button, the day it
  changed beside it, and a way back to the default. It needs the app; a page opened as a file
  shows the numbers and does not change them. In a chat, `setting.py` is the same change.
- **The Emergency fund has your range.** Three to six months until you say otherwise. The page
  shows where your money stands against it — below, inside or above — and the one fact that
  follows: how much more reaches the lower end, or how much is beyond the upper one. It never
  says what to do with it.
- **A change to a plan figure is kept.** Planning spend (Monthly spending) and the two plan
  figures on Budget used to change only in the browser and reset at the next update. They are
  settings now: changed on the page, written to your data.
- *Under the page*: a usual month and the emergency fund's months are computed once, at build
  time (`usual.py`), and the page is handed the result — every page reads as it did. `settings.py`
  is the one table of adjustable numbers; D31 holds a stored value to its range.
- *More sums computed once* (2026-11-15): each category's usual month and the average the
  planning figure is calibrated on (`usual.py`), and the FIRE target, progress, months to go at
  each return and the coast age (`fire.py`) are worked out at build time; FINANCE.md's figures
  table is written from the same numbers. The page keeps the FIRE sums to redraw while a number
  is being changed, and a new check (R8) fails when the two stop agreeing. Every page reads as it
  did.
- *The drawdown too* (2026-11-15): how long the money lasts, what is there the day the drawing
  starts, what late-life care would need and how many starting years on record the plan
  survives are worked out at build time, at the ages the page starts from (`drawdown.py`). Those
  ages (55, 80, 88) were written into the page; the page reads them now. R8 holds the page's own
  sums to these as well.
- **Money that has run out stays at nothing, and the page says what is short** (2026-11-15:
  a person can owe; a portfolio cannot). In the drawdown, the months after the
  portfolio ran out went on subtracting, as if it could be borrowed against without limit at
  its own rate of return. It stays at nothing now, and a new line, *Shortfall*, adds up what is
  still to pay from that age to the plan's last year — spending and care, less any pensions, in
  today's money, with nothing assumed about where it comes from. When the money runs out before
  care begins, *Extra needed* says so instead of a number that was mostly that gap.
- **The Emergency fund no longer charges a loan twice** (2026-11-15). Every debt on
  no asset was taken off the money in full, and its monthly payment was also counted in what a
  month costs — so someone with a student loan larger than their cash read zero months. Only
  what is *Due now* is taken off (a card's balance); a debt *Paid over time* is listed and left
  in, because what leaves each month is its payment. A card-only user's page reads as it did.
- **A long page says what is further down** (2026-11-15). Drawdown & care opens with
  one line per section — *The money*, *Care*, *Would it have lasted?* — each carrying what it
  comes to and opening its detail in place; the sliders and the chart stay as they were. Income
  & chequing shows the newest eight chequing rows and offers the rest. In the sidebar the
  current page lists its sections under it, the one in view marked, and a thin chevron folds
  them — or a whole stage. A new check (R9) notes any other page past a screen and a half.
- *The last of the first name inside a folder* (2026-11-15). The app's own folder in a
  workspace is `.firetoad` and its lock `.firetoad.lock`; they were `.jade` and `.jade.lock`. A
  folder that has the old one has it renamed, with everything in it, the first time the new
  version touches it, and a lock still held under the old name is still respected. The
  environment variable for a model's key is `FIRETOAD_AI_KEY`; the old name still works. Nothing
  a user sees changes.
- **Categorizing: less to recall, and "not sure" is an answer** (2026-11-15: "I cannot
  remember where this money went"). A question about a merchant now shows each charge's day with
  its weekday, a rhythm when there is one, and what else you paid that day; *Look it up*
  searches the web for the merchant's words, only when you press it. Four likely categories
  first, by what you use most. *Not sure* closes a question for good and is counted. The same
  amount sent several times with no name on it is one question. Progress is the share of your
  spending that is sorted: at 95% the page says that is enough and what is left can wait — on
  one real first import that was 5 merchants, where 58 questions were waiting. Money sent with
  no name on it is asked before that when it is $500 or more, or the same amount more than once:
  a rent paid by e-Transfer and left as a transfer is spending nobody counted.
- **The roadmap you read is the release roadmap** (2026-11-13): the file is
  RELEASE-ROADMAP.md, where it was ROADMAP.md, so it reads as what it is, the plan of what is
  released next. A sync removes the old file from a folder once the new one is there.

## 1.0.4 — 2026-11-13

- **The sidebar follows the way to FIRE** (2026-11-13). The pages are grouped by how
  far along you are, not by topic: *Get started* (Accounts, This month, Year, Income & chequing,
  Subscriptions, Monthly spending, Emergency fund), *Set a goal* (FIRE), *Stay on track* (Budget and
  the four investing pages), *After FIRE* (Drawdown & care). Home stays on top; Updates,
  Statements and the Glossary sit at the foot, for every stage. No page is added or removed and
  every old link still lands; Money in & out, Plan, Investing and Monthly import are no longer
  group names. Setup, the monthly import and the dashboard had each been sorting the product a
  different way.
- **From the first full run on a fresh account** (2026-11-12, on real statements):
  - *Opened again, it opens.* The app answers the Dock: opening it while it is running shows
    the panel again, and Quit quits. Before, a second double-click did nothing and only Force
    Quit let it start over.
  - *The folder keeps up by itself.* The app brings the folder's copy of the tool to its own
    version on launch and says nothing; "this folder's copy of the tool differs in 6 places" is
    gone. A sync no longer drops the lines the setup added to `.gitignore`.
  - *Skipped means no.* Skipping the early-retirement question no longer shows the FIRE pages to
    anyone with money invested, and the first import no longer asks it again.
  - *A chain the starter map knows is filed, not asked.* Three months of the demo's statements
    went from 12 questions to 2. What is left is counted by what it is — "3 merchants and 2
    transfers to categorize" — at the end of the setup, which now sends you to categorize them
    before the dashboard; the page's header says "5 to categorize" on its one line, its layout
    as it was.
  - *The setup reads as a list, not a paragraph.* Screen 1 asks for the last 1–3 months, with
    what to bring one per line and "How long?" answered in a small table; the last screen shows
    your answers as rows, warns when the plan asks more than the pay, and folds what the run
    printed under *Details*. The rules are DESIGN.md 6a.
  - *The accounts are a table, already filled in.* One account a row with what it is used for
    chosen for you; you change only what is wrong, and what the choices mean is under the table.
    An account on a broker's export can be marked *Not mine*: it is left out of every figure and
    the export is still read.
  - *The monthly import is one step at a time.* Four views under the same bar as the setup:
    get the files (a table of what is still needed, the drop zone, what is in the folder),
    import (the check runs by itself; one button), categorize (one item at a time, the
    likeliest three answers and *More*), done. No folder path, no "see what would happen".
  - *A transfer asks whose account it is.* Money out to an account not listed opens on *My own
    account* and *I spent it* (a category only then), not on Groceries, Dining, Housing. *My own
    account* answers every transfer with that account, in or out, and is remembered
    (`senders.json` `ownAccounts`): the next import types it and does not ask.
  - *A file nobody can name no longer stops the app's import.* It is left in the folder and
    said; everything else is imported. One screenshot among 28 files had left a first import
    undone while the setup said the page was ready; the setup now says so when its first import
    did not write, and no longer asks for screenshots it cannot use yet.
  - *The setup does the sums.* Step 3 shows take-home, fixed costs and everyday spending, each
    filled in from the files, and works out two lines: what is kept each month, and its share
    of take-home pay. They read the same whether money is moved out first or kept after
    spending, so nobody is asked which they do; the transfer to the broker is a row only when
    the files show one. The boxes for a planning figure and for "rent you do not pay today"
    are gone. Step 4 asks one plain
    question — do you want to see when your investments could pay for your spending? — and
    only a yes brings the two optional lines (costs that start once work stops, government
    pensions).
  - *The panel no longer waits on a file nobody can name.* Such a file stays in the folder, and
    used to keep the panel on "get the files" with an *Import* button that counted it and had
    nothing to import. The panel now opens on what can be done — readable files, else what is
    waiting to be categorized, else what is still to download — the button counts only files
    that can be read, every view ends with the button that goes on, and the setup's
    *Categorize them* opens that view. The import day screen says the last day a statement
    closes and the day after it, one fact a line; the goal screen says a blank is fine.
  - *Safety net is now Emergency fund.* The name most people already use for it. The page and
    its numbers are the same; the glossary keeps one entry for it instead of two.
  - *"Spent in October" is now "Total spent in October".* On Home, This month and The year: the
    card is everything bought, bills included, and its name now says so.
  - *"Take-home pay" is now "Income a month".* Income is not always a paycheque, so the setup,
    Budget, This month and Emergency fund say income: "Where the income went", "How each
    month's income is split", "Without income". How the figure is worked out is unchanged.
  - *The model setting left the panel.* Its card — a service address, a model name and a key,
    in a drawer of its own — was never tried against a real service and never designed. It is
    off as before; `ai.py . set` still sets it. It comes back when it has a design.
  - *An error you can report, and a log.* A run that stops opens a dialog over the page —
    nothing on the page moves — with *Try again*, *Copy report*, the error code
    (`FT-SETUP-KeyError`), the run's id and the log, one a line; a launch that fails shows the
    same in a system dialog. The panel and the setup no longer join facts with a dot anywhere. The app keeps its own log from the first line
    of a launch, at `~/Library/Logs/FIRE Toad/firetoad.log` (Console shows it): what it did
    and every failure with its code — never what a run printed, which carries amounts.
  - The yearly-returns fetch says "the source has answered its limit for today" where it said
    `KeyError: 'series'`.
- **One double-click, and a folder nobody has to choose** (2026-11-12, from the
  first run on a fresh account). The disk image shows the app alone: double-clicked there, it
  copies itself into Applications (~/Applications on an account that is not an administrator),
  opens from there and ejects the disk image, so there is no drag and no second double-click.
  The disk image's window and its note are in English only: a picture cannot follow the
  system's language, and two languages at once read as clutter.
  The first launch asks *Create my folder* or *Open my folder* in the system's language (Chinese
  or English, one at a time; the panel too, until a language is chosen there), instead of
  "Make one" (one what?) and a folder picker: the folder is made in Documents as FIRE Toad,
  FIRE Toad 2 when that name belongs to something else, and a notification says where. A folder
  picked that already holds other things gets a FIRE Toad folder inside it instead of an error.
- **A signed download** (2026-11-12): `FIRE Toad.app` and its disk image are signed
  with a Developer ID and notarised by Apple, each with its ticket stapled, so a Mac opens the
  download with a double-click and no visit to System Settings, offline too. The install page,
  both READMEs and the note in the disk image say so; the "Open Anyway" steps are gone.
  The build uses `uv` for PyInstaller when it is installed, as it now is on the build machine.
  The app's Info.plist now carries its version (it said 0.0.0, which Finder's Get Info showed).
- **Jade Toad is FIRE Toad** (2026-11-12): the name says what it is for. In Chinese,
  FIRE蛙. The app is `FIRE Toad.app` (bundle id `app.firetoad.local`), the download
  `FIRE-Toad-<version>.dmg`, the repository `firetoad` and the live demo
  lydiablllue.github.io/firetoad/ (the old demo address stops working; the old repository
  address forwards). The first launch under the new name copies the settings the old one
  remembered, so the same folder opens. Kept under the first name, because people's machines
  already hold them: the `.jade/` folder and `.jade.lock` in a workspace, `JADE_AI_KEY`, the
  Keychain entry a model's key is saved under, and the data guard's hook marker. The entries
  below this one keep the name they were written under.
- **How to open the download, where you will see it** (2026-11-08). The disk image
  now shows the app, the Applications folder to drag it onto, and a one-page note in both
  languages on the first launch; `docs/install.md` (and the Chinese page) walks the first launch
  on macOS 15 and on macOS 14 and earlier, with the words each dialog uses, and says why macOS
  asks; README and the release notes point there instead of saying it three different ways.
- **The signed build, ready for a Developer ID** (2026-11-08): `build/build.py --sign`
  now signs every one of the app's libraries on its own with the hardened runtime, then the
  bundled Python framework, then the app; `--deep` had left most of them unsigned, which
  notarisation refuses. The entitlements file did not parse (a `--` inside an XML comment), so a
  signed build could not have succeeded at all. `--notarize` sends the app, staples it, then the
  disk image, and stops with Apple's log when the answer is not Accepted. `--sign -` runs the
  same path ad hoc: the app, hardened, makes a folder, builds and imports a month and reads a
  screenshot. What is left is the Developer ID itself; the build's own help says the four steps.
- **A new folder holds no one's data** (2026-11-08): *Make one* used to fill the
  folder with the demo user's accounts until the setup replaced them; it now writes only the
  tool and a profile.json that says the folder is not set up yet, so the wizard starts on an
  empty folder and the first data in it is yours. Before the setup, the dashboard's address
  opens the wizard. The app no longer carries the demo's data at all.
- **The arrow** (2026-11-08): opening the disk image shows the window most Mac
  downloads have — the app on the left, the Applications folder on the right, an arrow between
  them and "drag Jade Toad onto Applications" under it in both languages, the first-launch note
  below. Finder lays it out at build time (`build/dmg_art.py` draws the picture and holds the
  window's geometry); a layout written without Finder came out blank on macOS 26. The build
  refuses while another disk of the same name is mounted, which is what silently broke it.

## 1.0.3 — 2026-11-08 — a panel you can read without knowing the tool

Structure before features (2026-11-08): nothing new to learn, less to know. The
signed download planned for this version waits for a developer account and moves to 1.0.4;
until then the first launch is one visit to System Settings → Privacy & Security → Open Anyway.

- **Found by the first full simulation on the demo user** (2026-11-07): the panel crashed
  when a broker export was missing (a placeholder in the strings table clashed with the
  helper's own parameter; a test now forbids it); the setup wizard did not pre-fill the name
  the statements carry; the draft offered no investing figure when deposits land straight in a
  TFSA or RRSP instead of passing through a chequing account at the broker.
- **And by the same simulation with an OFX download instead of PDFs** (2026-11-07): the wizard
  now asks which bank an OFX file is from (the file names its accounts by number only) and puts
  the answer on those accounts; a setup from an OFX or CSV download no longer crashes on its
  closing day ("any time"); the everyday figure drafted from a download spanning months is one
  month's — the last full one — not the whole span. Both paths now build the same workspace.
- **Answering the merchants, redone** (2026-11-07): the money questions first; the
  merchants with a suggestion (a known chain, a model's guess) as one list with *Accept all*,
  each still changeable; the merchants nobody knows one card at a time, biggest first, with
  the amount and the count, the likeliest categories first and "Other" last, skip or leave the
  rest, and the share of spending still in Other falling as you go. A card slides away when
  answered (120 ms, none for anyone who asked their system for less motion).
- **A panel you can read without knowing the tool** (2026-11-08): step 3 shows what
  the import did as a card — files read, what they held, questions raised, anything stopped —
  in your language, with the program's own lines under a fold; every question is stored as its
  facts (the amount, the date, who sent it, the merchant) and said by the panel in your language,
  the English sentence kept for the chat; the fifteen categories have Chinese names on screen
  (the keys in the data stay English); the wizard lost its first screen — the environment
  check appears on the Files screen only when something is missing, naming it with the one
  command, and Next stays shut until it is there (six screens now).
- **Structure, not features** (2026-11-08): the panel is a desktop page now — two
  columns from 1000px, what you do on the left, what the program does on the right, one column
  below that; the dashboard's header says how many answers wait and, when the app serves the
  page, links to the panel; the one-writer lock is the core's as well as the app's (`jlock.py`),
  so an import started in the chat while the app imports is refused, and the other way round.
- **Who sent it, answered once** (2026-11-07): an e-Transfer from a named sender is
  asked once — "from Alex Ng, what is it?" — and the answer becomes their rule in
  `senders.json`; the next one from them is typed and not asked. The rule used to live only in
  the user's notes for Claude, which the app never reads. A bank that prints no sender name
  still asks each time.
- **Answers that survive a closed tab, and a way to change one** (2026-11-07): each answer is
  written the moment it is given (one at a time, by the question's own id, so the numbering
  cannot drift); Save at the end only confirms what was left. Under the questions, the merchants
  already filed, biggest first, each with its category to change — every purchase of it moves,
  past and future (`confirm.py --refile`). The selftest answers the questions in a real browser
  after the wizard builds, saves, and refiles a merchant.

## 1.0.2 — 2026-11-07

- **A second way in, beside Claude** (2026-11-06): `python3 app.py`
  serves the dashboard and a monthly panel on `127.0.0.1` — Bring · Import · Questions · Result —
  through the scripts' own `run()`s, so a month done by tapping in the browser is the month the
  import skill would have done: the dry run, then *Go* with the lines streaming in, *Undo*, the
  open questions as pills saved at once. The server is the standard library, loopback only, a
  token in the path, one writer at a time (`.jade.lock`), and no financial logic of its own; the
  selftest's *local app* check imports one month through both doors and expects identical
  `findata/`.
- **The month closes in the panel** (2026-11-06): files dropped on the panel land in
  `inbox/` under their own names and are named at once; a balance no file carries is typed
  into the row that asks for it, or read off a phone screenshot — Apple Vision on this computer,
  the amounts on the image offered as pills, the likeliest first, nothing written until one is
  tapped — and written by a new verb, `balance.py`, which this chat uses too: by register key,
  the register's copy following, refused where a ledger or a loan already says the figure.
- **A double-clickable app** (2026-11-06): `python3 build/build.py` packages the tool,
  its Python and the demo into `dist/Jade Toad.app` (a `.dmg` beside it; a zip on Windows and
  Linux). The first launch asks where your folder is, or makes one, and remembers it outside the
  workspace; every launch compares the folder's copy of the tool with the app's and offers to
  refresh it, and refuses to write when the folder's data is a newer shape than the app builds.
  The build never carries a workspace. Ad-hoc signed until a Developer ID is given.
- **Setup without Claude** (2026-11-06): a folder that still holds the demo opens on a
  wizard instead of the panel — is the computer ready, drop last month's files, one card per
  account with *what is this money for*, the month's money in and out with the files' own
  suggestions, the one FIRE question, the import day, build. The answers land in the setup's own
  answers file and the same scaffold, rebuild and first import run; a question skipped stays
  unanswered, never guessed. What the screens do not cover is listed as left for the chat.
- **The panel says what to do** (2026-11-07): five numbered steps — get this month's
  files · put them here · import · answer a few questions · done — with the step you are at lit
  and one line of what to do next; under each missing file, *How do I get it?* with the bank's
  own download path; plain states (still missing · in inbox · up to date) instead of the
  tool's words; and the whole panel in Chinese or English, switched in the header. The setup
  wizard speaks the same two languages (2026-11-07).
- **A model, by choice** (2026-11-06, steps 3 and 4): off by default; the panel's last card
  turns it on with your own key (an OpenAI-compatible service or Anthropic) or a model on this
  computer (Ollama). It is asked one thing only — what category a merchant none of the maps
  know belongs to — with the merchant string and the fifteen category names and nothing else.
  Its answer is a suggestion you confirm, marked with a dot, never the filing; the key stays in
  the Keychain, every exchange is logged in the workspace, one merchant costs one call.
- `tools/sync.py` now carries `tools/` into a workspace (2026-11-06): the migration tests import
  `tools/migrate.py`, and without it the release-level checks failed in every workspace.

## 1.0.1 — 2026-11-06

- **Every example in the parsers' notes, the tests and the fixtures is invented** (2026-11-06):
  account numbers, a branch number and amounts that had come from real statements are replaced.
- **Unit tests** (2026-11-05): `tests/` holds one test per rule for the pure modules — `flows.py`
  (the plan's sums) and `loans.py` (what is still owed) — with their edges pinned (a repayment on
  the agreed day, a null amount against a zero) and one known gap written down as an expected
  failure; then `categories.py` (the groups, a brand read off a statement string, a charge that
  repeats, a yearly one), `layout.py` and `clock.py` against a temporary folder — 60 tests, two
  known gaps; and `tools/migrate.py` end to end — the demo as each release shipped it
  (`tests/fixtures/schema9`, `schema18`) is migrated to the tool's schema, reconciled, built, and
  migrated again to prove nothing moves. Standard-library `unittest`; `checks.py --level release` runs them first and skips
  them in a workspace that has none. The parsers stay under fixtures, the checkers under the
  selftest.
- **Every script a month goes through has a `run()` beside its `main()`** (2026-11-05): status,
  update, confirm, rebuild, propose and scaffold do the work in `run(root, …, say=None)` and
  return the exit code, every line the CLI prints and the script's own result (`verbs.py`);
  `main()` only parses arguments and prints. Nothing changes for the CLI or the skills — 25
  invocations were held byte-for-byte to their output before the change — and the selftest's
  *two doors* check now proves run() and the CLI agree. Groundwork for a second way in that needs
  no Claude plan (ROADMAP, 2.0.0).
- **One page for both kinds of user** (2026-11-05). The sidebar is 18 pages in four
  sections — Money in & out, Plan, Investing, then Accounts and the monthly import — in the order
  someone starting out reads them; page keys are unchanged. The FIRE goal is said once (setup asks;
  an import asks someone who never answered and has nothing invested) and the FIRE pages wait for
  it. Home's four cards are chosen by two signals, something invested and a FIRE goal, and filled
  from one list, so no user sees an empty card.
- **Safety net**, a new page: how many months the money you can reach today would last without a
  paycheque — Spendable today less what in it is invested and what is owed on no asset, over the
  spending baseline plus the repayments paid today. Money abroad is a line of its own. It judges
  nothing.
- **Card interest**: the interest each card statement printed is kept, one row per statement; the
  first import after this version reads it from every card statement already filed. Shown only
  when there is some — a Home card, a line on Year, an amber dot on Year while the newest
  statement charged it.
- **CPP and OAS in the drawdown**: the estimates from your My Service Canada account pay part of
  what is taken out from the age each starts. Not given, the page says they are not counted.
- **Every row in chequing** on the Income page: transfers, fees and e-Transfers one by one, with a
  search and a pill per account.
- **Card by card** (2026-11-05). Accounts sits right under Home; Income is *Income &
  chequing*; Spending baseline is *Monthly spending*. **A usual month** is the one name and the
  one sum for a month's spending — everything spent, averaged over up to twelve full months — on
  This month, Monthly spending, Safety net and Investment income. Accounts' cards show the money
  (net worth, cash, invested, what you owe) and Updates shows the next update; cards that repeated
  another page are gone. Portfolio no longer shows a dollar more than Home.
- **Cards and tables are drawn by two components**, `StatCard` and `DataTable`, where nine copies
  of one helper and hand-aligned headings used to be; check_design's S10 fails one written by hand.
- **Checks in three levels**: whether the money is right runs by itself after an edit and at the
  end of an import; *check the page* and *check before a release* (`checks.py --level page |
  release`) run when asked. The browser check now reaches every sidebar entry in a short window
  (R6) and draws the page for every kind of user (R7). Sync keeps the page and fault counts a
  user's README states in step with the tool. 65 selftest faults.

- **A page of the banks and files the tool reads** (2026-11-04): `docs/banks.md` and
  `docs/zh/banks.md`, bank by bank — which file, whether it has been confirmed on a real one, how to
  download it, what to know. Written from one table (`parsers/support.py`) by `tools/banks.py`;
  check_design's S9 fails when a page differs from the table, or when a CSV map is marked
  confirmed in one place and not the other. One selftest fault (62).

- **A bank's OFX or QFX download, for any bank** (2026-11-04). One reader
  (`parsers/ofx.py`) for the standard most Canadian banks offer as *Money* or *Quicken*: every
  account in the file with the bank's id for it (kept as `ofxId`), its type and currency, a unique id
  per transaction and the bank's own balance. Each row's balance is worked back from the bank's, so
  a download has to join the ledger's last balance, and a card or balance-only account has to land
  on the bank's figure: nothing is asked. A file is named by the ids inside it, not its name. BMO's
  two-letter codes ("[DN]") are spelled the way its PDF spells them, so rows type as before. On a
  real BMO download, two months of chequing matched the PDF ledger row for row and the books ended
  on the bank's balance to the cent; on a real RBC one, chequing matched row for row and the
  eSavings, Find & Save and Visa each landed on the bank's figure. An id that ends in the account
  number the register already has (RBC's) is matched without being asked. Setup drafts accounts from it and asks which bank and which
  account each id is. A debit purchase's merchant no longer keeps "Debit Card Purchase," in its name
  (it made every BMO debit merchant look new, PDFs included).

- **A bank's own CSV download** (2026-11-03: lower the barrier for banks with no PDF
  parser). One reader, `parsers/csv_bank.py`, follows a `csv` map kept on the register's
  document — which column is the date, the description, the money out and in, the balance — that
  setup drafts from the file itself, with starting points for TD, Scotiabank (current and older),
  CIBC, Tangerine and Simplii, taken from open-source importers since no bank publishes its
  columns, each marked unconfirmed until a real file has been read. A card's owed balance is
  told apart from a chequing balance by which way the rows follow, and a Scotiabank download cut
  at its 100-row limit is refused. A download overlapping
  the last one has its repeated rows left out; one with a running balance reconciles by it, and
  one without stops for the balance the banking app shows (`update.py --balance`). The selftest
  puts the demo's newest chequing month back in as a download and expects it back exactly, and
  a card download has to be refused with a wrong balance and taken with the right one.
  - **RBC's download, confirmed on a real one**: one file for every account, each row
    naming its account, so a download is split by account and each is fitted on its own. Its 28
    chequing rows matched the ledger read from the PDFs one for one. A balance-only account counts
    only the rows after the balance on hand, an account with nothing new is not asked about, every
    balance still needed is asked at once, and a card's balance is said the way the app shows it
    (owed positive, in credit negative). A second drop of the same file adds nothing.

- **The repository says what a user can rely on, and no more** (2026-11-03). The
  product notes, the competitor survey and the internal plan left the repository; ROADMAP.md is
  what you will be able to do next and the version rule. The README's data section became *Why
  you can trust it*: your data, your numbers, and the people behind it.

- **One mark, one meaning, and a demo that is not stale** (2026-11-03). On Accounts an
  old balance is its date in amber with its age on hover; ⚠ means only "unaccounted for". The demo
  is dated by its own newest data on the page as it already was in the checkers (`clock.py`, one
  module for both), so the live demo no longer shows every balance as old.
- **CONTRIBUTING.md and SECURITY.md**: how to report a problem without sharing a statement, and
  a privacy problem privately (GitHub's private reporting is on). Pull requests are not taken for
  now; ideas come as issues.

- **One rule for version numbers** (2026-11-03), at the top of ROADMAP.md: a version a
  workspace takes with a sync is a patch, one that also needs a migration is a minor, a change of
  technology is a major.

- **The demo user is an ordinary saver** (2026-11-03: less complex, more general).
  Emma Roy, 32, banks at one bank (chequing, savings, a MasterCard) and invests in a TFSA and an
  RRSP, three index funds and a bond band of 15–25%. No single stocks, crypto, FHSA, US dollars,
  foreign money or loan; 5 accounts where there were 14. `tools/demo.py` writes all of it again,
  benchmark included. Two tool changes came with her: "Invested this month" counts deposits
  straight into an investment account when there is no doorway account, and the band on Home
  and Portfolio is named after its bucket ("Bonds") unless it is the dry-powder one.
- **The selftest no longer leans on the demo's accounts.** The money-lent and exchange-rate
  faults plant their own loan and rate; a parser the demo user does not use is held to an
  ordinary month rendered on the spot. And a tamper fault with nothing to tamper is now a fault
  not planted, not a fault caught: it had been passing without testing anything.

- **What is still unaccounted for sits on its row** (2026-11-03). The card at the foot of
  Accounts is gone: a ⚠ beside the balance of the account a gap belongs to, its story on hover; a
  gap that belongs to no account is one line above the table; with none, nothing is shown.

## 1.0.0 — 2026-11-03

The first public release. It gathers everything built under the old two-digit numbers: the
entries of what was called 1.3 come first, then those of 1.2, 1.1 and 1.0 under their old names.
Three-digit versions from here on (2026-11-03).


- **The four smaller things a first user noticed** (2026-11-03).
  - A page slides in and never fades: a fade held by a throttled browser read as a blank page.
  - Subscriptions says what one is — anything charged again and again, a parking app as well as
    a streaming service.
  - A committed flow can be `estimate: true`, one figure for several bills; D21 notes it instead of
    warning every run, and setup writes it when the user gives one figure for several.
  - An import records how long each stage took (`seconds` in its record; the summary adds rebuild
    and the checks), and the setup draft says how long it took. Tokens are the app's to count.

- **Accounts lists accounts, in dollars** (2026-11-03). A home, a car or anything else
  that is not money is no longer a row: it is on Home under Other assets, and the last row says
  what it adds to make net worth. Every balance is in dollars — an institution is one figure, an
  account in yuan or US dollars shows its own amount beneath and the rate on hover (DESIGN.md §7
  names the table as one of the two places currencies are converted). A date from another year
  carries its year on Home too.

- **A table taller than the window folds** (2026-11-03). Accounts by institution and
  Holdings by group show only their group rows, each with how many accounts or holdings it holds,
  when the table would run past the bottom of the window; a click opens one. A short table stays
  open. On a long workspace both fold; on one with four accounts nothing does.

- **A narrow window collapses instead of cutting off** (2026-11-03). The page works
  from 800px (it needed 1120). Below 1120px cards that sit side by side stack, a table drops its
  secondary `.opt` columns (Accounts' *For*, Holdings' *Accounts* and *Qty*), and a long value
  wraps. `check_render` adds 800px; L1 and L2 follow. Checked on two users' pages at 800, 900,
  1000 and 1119px.

- **Accounts reads at a glance** (2026-11-03). The *Held in <currency>* and *Money
  lent* cards are gone; the table says both. It is four columns now — the account with its type
  and number beneath, what it is for in one line, the date, the balance — the biggest institution
  and account first, another currency's group row with roughly what it is in dollars, and a
  balance under a dollar muted. Each institution is a band in ink, rows have room, a broker's long
  account number is cut to its last four, and a date from another year carries its year. A borrower gone quiet moves to the card of what is missing.

- **Accounts sits under Home; Records is the Monthly import** (2026-11-03). Records held
  two kinds of page: Accounts answers where the money is, which is net worth opened up, and
  Updates and Statements answer whether the data is in and what each update changed. Accounts
  moves under Home, and the other two are the *Monthly import* group, the word the user
  already uses. 17 pages, 5 groups, as before.

- **The import day defaults to the 1st** (2026-11-03), not the 26th. Any day works;
  setup asks, and the one that suits the user is the right one. A workspace keeps its own.

- **Home shows what the month cost** (2026-11-03). The fourth card is *Spent in
  <month>*, the whole month's spending with bills & housing and everyday beneath it, in place of
  what is left of Everyday, which stays on This month. Before a purchase in today's month it shows
  the newest month the statements reach.

- **Six things a first user tripped on** (2026-11-03).
  - A bill paid in parts is seen: D21 adds up one payee's debits in a month, and when nothing
    matches it names the nearest payee and amount instead of saying the payment appears nowhere.
  - A browser's copy number on a statement's name (`October 13, 2026 (1).pdf`) is named, not
    asked about: the second account in a batch where the register has one, otherwise the statement
    it copies, which is never written twice. A selftest check holds both.
  - The open page in the sidebar's *Waiting for data* fold is white on the dark pill, not grey.
  - Every saving flow that does not go to the broker is a named line of the split; none is drawn
    as "—".
  - Reading a PDF no longer prints pypdf's and fontTools' font warnings.
  - Setup asks a pick-one question in the form and a typed amount in chat, and after an
    interrupted form goes on in chat.

- **Funds a user names, built but not announced** (2026-11-03). The code is in —
  `funds.json` `funds`, a Funds card on Budget when one exists, D13's checks and two selftest
  faults (61) — and nothing in setup, the demo or the guides offers it: customisation arrives
  with 2.0.
- **A download holds only what a user runs** (2026-11-03). `.gitattributes` leaves the
  demo site, its deploy workflow, the diagram sources, the demo generator and the competitor survey
  out of a release's zip; they stay in the repository, and the documents link there. The zip passes
  every checker and the selftest on its own.

- **No pay and nothing invested read as a plan, not a failure** (2026-11-03). D13 no
  longer fails a plan with no pay: it is living off savings, a note; a plan above some pay is a
  warning naming the gap. Budget says how each month is planned, not how a paycheque is split.
  With an empty pot, Drawdown says there is nothing to draw from yet instead of "runs out at" the
  user's own age, FIRE says the target is not getting closer, and the US dollars card and the
  Holdings rate line appear only when something is held in US dollars. A selftest check sets the
  demo's pay to $0 and expects a clean run.

- **The preset funds are gone** (2026-11-02; findata schema 18, `tools/migrate_17to18.py`).
  Their roles were too rigid, and an overspent month took money from a trip on the page. Leftover
  everyday money now stays where it is. The migration keeps each fund in `decisions/`. Custom funds
  are on the roadmap. Two selftest faults went with them (59 faults).

- **Big buys are gone for now** (2026-11-02; findata schema 17, `tools/migrate_16to17.py`).
  The threshold, the card, the fund role and the word asked a first-time reader to learn something
  before the basics were solid, and misread a cash withdrawal or a large grocery trip. Everything
  everyday counts against Everyday. The migration keeps what it removes in `decisions/`, so it can
  come back. On the roadmap once the basics are done.

- **Education is an ordinary category** (2026-11-02; findata schema 16,
  `tools/migrate_15to16.py`). It was a group of its own because tuition ends, which mixed what money
  bought with whether it continues after FIRE. A month now has three parts, and `plan.json`
  `notInFire` marks what stays out of the FIRE target, Education by default. The target does not change.

- **The tool uses the page's words** (2026-11-02; findata schema 15,
  `tools/migrate_14to15.py`). The `allowance` flow is `everyday`, and the category groups are
  `bills`, `everyday` and `education`, in the register, the code and the documents.

- **One name, and a month that adds up** (2026-11-02: two users could not say what
  the allowance was). Free to spend, Everyday and allowance were one thing under three names; the
  page says Everyday. Spent in a month is shown split into bills & housing, everyday, and big buys
  or education when the month has them, and the Big buys card appears only when there is one. Setup
  ends with the user's last full month in one sentence.

- **A chequing account's bills and cash count as spending after setup** (2026-11-02;
  findata schema 14, `tools/migrate_13to14.py`). Setup gave a chequing account a spending tag only
  if its first statements showed a debit purchase, and the import quietly skipped the rest, so bills
  and cash were in no figure. Every chequing account now has the tag, D30 fails a row typed as
  spending that is not in `spending.csv` (61 faults), and the migration files what was missed.
- **Ready means ready** (2026-11-02). `ready.py` passed, then an encrypted statement
  stopped the draft with a traceback, because pypdf needs `cryptography` for it. `ready.py` now
  checks both, and a missing one is said in a sentence.
- **The selftest answers for the tool, not for the inbox or an optional browser** (2026-11-02).
  It copied the real `inbox/`, so one statement preflight could not name failed 13 checks;
  the copy's inbox is now empty. Without playwright, the two render faults say "not run" instead
  of failing, and setup's last step no longer offers the download.
- **More of a first import is sorted, and the frequent ones come first** (2026-11-02).
  The starter map grows to 729 public Canadian chains and kinds of business, and the one table to confirm is
  ordered by how often a merchant appears, after any question about money.
- **A plan above take-home is not called a paycheque** (2026-11-02). With take-home of
  $0 the flow chart said Take-home $3,150. It now says Planned, is titled for the plan, says the
  gap under it, and marks each committed line planned: a chart of the plan shows no payment as made.

- **A chequing statement whose amounts sit alone on a line is read** (2026-11-02). A long
  description can wrap so its last line holds only the amounts; the BMO parser refused the whole
  statement, and the RBC parser took the first amount for words. Both now read it, and the selftest
  renders that shape for both.
- **A new plan figure reaches the page** (2026-10-30). Every page turn saved the planning figure,
  the allowance and the other plan numbers in the browser, so an open or reopened page kept the old
  ones after a rebuild, and the target did not move. An edit now holds only until the built value changes.
- **FINANCE.md names the research behind the × 25** (2026-10-30), what it does not cover, and
  which spending figures are the tool's own.
- **The Spending baseline is an average now, not a median** (2026-10-30). Three months' median
  swung with whichever months were latest, and left the big months out. It covers up to twelve usable
  months, and the drift warning reads it. It sets nothing.
- **The page says its version again**: the sidebar had read v1.0 through 1.1 and 1.2.
- **Home's net-worth rows open to their accounts** (2026-10-30). "How much cash, and
  where" had only a total on Home and a table sorted by bank on Accounts. Click Cash, or any row,
  and it lists the accounts behind it in place; the amounts sum to the row.
- **A gift that went straight into the broker counts** (2026-10-30). Family support
  wired to a brokerage account reached no bank ledger, so the income page never saw it. `plan.json`
  `brokerGifts` declares such a deposit; it lands on the month's Gift line, and D29 fails one the
  broker's export does not show.
- **Money from family is Gift; Rent is no longer an income source** (2026-10-30). Family
  support was counted with Other income, hiding how much of the income it was. It has the Gift
  line now, and a question about money from no named sender offers it. A received row typed Rent
  counts with Other.
- **The README is short, and says what you need** (2026-10-30). Both languages: what it is, a table
  of what it takes (a paid Claude plan, the desktop app on Mac or Windows, Python, a statement), how
  to start, each month, your data. The pages, the monthly run, the checkers and the folder moved to
  `docs/how-it-works.md`; what was new in each release is here. It no longer suggests a folder that
  syncs between devices.
- **Net worth over time, on Home** (2026-10-30). Every import has kept a point a month and nothing
  drew them. One line, what really was, nothing projected.
- **The FIRE chart has a span: 1 year, 5 years, 10 years, To FIRE** (2026-10-30). It was always
  twenty-five years, with the real months squeezed into its left edge. To FIRE, the default, stops
  just past the month the middle return arrives; a span short of the target says so, and its axis
  fits what it shows, so the one-year view shows whether the portfolio is keeping to the plan. The
  Actual line's tooltip said net worth; it is the portfolio.
- **Cash back imported before 1.3 is found again** (findata schema 13, `tools/migrate_12to13.py`).
  Every card statement in `archive/` is read again by its parser, and a cash-back or redemption
  credit not yet in `rewards.csv` is written there with its statement's tag.
- **Cash back is income, on a line of its own** (2026-10-30, from a user's
  report). A card's cash-back redemption sat as a credit nobody claimed. The import now files a
  card credit that names cash back or a redemption into `rewards.csv` — a fact, tagged with its
  statement — and the Income page shows it as **Rewards** in the year by source, with a Glossary
  entry: income, never pay, and like investment income it never reaches chequing. D2 holds
  every reward row to a known statement tag. The selftest puts a cash-back credit on a card
  statement and expects it in rewards.csv, out of spending, and on the page.
- **The selftest passes when run as root** (2026-10-30). The all-or-nothing case
  made the import's last step fail by turning `archive/` read-only, which root writes through:
  in a cloud session the run succeeded and the case reported a failure. It now puts a file
  where the folder should be, which stops anyone.
- **A bill paid once a year is spread when months are compared** (2026-10-30, designed in 1.2).
  A merchant the user says is yearly (`merchants.json` `every: "year"`), or whose charges come
  back a year apart within a tenth of the amount, is marked at build time
  (`categories.yearly`); a usual month, a category's usual and the planning baseline count a
  twelfth of it in each of the twelve months from the one it was paid in, while the month's and
  the year's totals keep it whole. Found by itself only once there is a year of rows; until
  then, said. The selftest marks one merchant yearly and expects its rows marked and no other.
- **An account seen only in payments is asked about by its number** (2026-10-30).
  A card-only user's statements show every payment coming from a chequing account that was
  never registered, so net worth was the card's debt; a chequing ledger showed three other
  account numbers. `seen_accounts.py` reads an account number where it is shaped like one —
  masked, two groups joined, or ten digits and more — in a row that moves money between
  accounts. Setup's question about missing accounts now lists each one, with how often and how
  much moved; the import says when a new one appears. The selftest points one transfer at an
  unregistered account and expects it named, and the demo's own transfers to name none.
- **Pay that arrives by e-Transfer is offered as pay** (2026-10-30). Money in from no
  named sender waited as Other income however regular it was. When the same amount came in at
  least two earlier months, the question now suggests Pay, and answering it retypes the ledger
  row; money in is answered with what it was — Pay, Other income, Own money, Paid back — on the
  panel and in `confirm.py`. A question saved to `decisions.json` now keeps its suggestion and
  the row it lands on, which it had been dropping: a transfer answered as spending (1.2) never
  reached `spending.csv` in a real import. The selftest puts the same e-Transfer in three
  statements and expects Pay suggested and the row retyped once confirmed.
- **A renamed statement is still recognised, and a shared filename is told apart by the
  account it prints** (2026-10-30). An upload that turns spaces and commas into
  underscores (`April_16_2026.pdf`) is read as the bank's own name. Two documents under one
  pattern — a card and a chequing account, both `<Month D, YYYY>.pdf` — were told apart by the
  close day the name carries; the statement's printed account now decides, and the close day is
  only the fallback. The archived name carries the account's tag either way. The selftest drops
  one statement renamed and the card under the chequing's date, and expects both filed right.
- **Big buys sit beside Free to spend** (2026-10-30). The card was the last on This
  month, under the chosen category's purchases, so a long list pushed it off the screen. It is
  the other half of the month — every purchase at or over the threshold — so it now shares the
  top row: the total, how many and which fund paid, the four largest, and when there are none,
  what would land there.
- **The page fits the screen it is on** (2026-10-30). A chart's drawing was a fixed
  940-wide `viewBox` scaled to the card, so its height and its text grew with the window's
  width: on a 32-inch screen it fitted, on a laptop the monthly chart sat below the fold and a
  card was seen by halves. Every chart is now drawn at the card's real width, with a height
  that follows the window's height, and redrawn when the window changes. On Year, "What stands
  out" and the year by category sit side by side, the category rows are tighter, and the year
  pills have room under them. R3 also fails a chart drawn narrower than its own box, which is
  what a pinned height does now that the drawing is not stretched.
- **Every merchant gets the fifteen categories, not only the old subscriptions** (2026-10-30;
  findata schema 12, `tools/migrate_11to12.py`). The move to fifteen categories re-filed
  only what had been Subscription, so a user's other merchants stayed in the seven old ones: a
  pharmacy in Shopping, a dentist and a phone plan in Other, and Health, Bills and Education
  stayed empty. The migration holds every merchant against the starter map and asks each better
  fit as a suggestion, moving nothing; `confirm.py` shows *filed as* beside *suggested*, and
  `--ok` takes the suggestion. A refund follows the merchant it refunds. The starter map grows
  from 137 patterns to 173: pharmacies are Health, with the words that name a kind of care
  (DENTAL, PHYSIO, MASSAGE, OPTOMETRY), phone and internet providers it lacked, common software
  tools, language and course providers, and a card's annual fee and interest as Fees. The
  selftest puts a copy back at schema 11 with a merchant in the wrong category and expects it
  asked, untouched, then moved once confirmed.
- **The monthly import as taps ships with the tool** (2026-10-30). The `monthly-import` skill
  draws a panel of everything to bring this month — statements, exports, screenshots, balances
  no file carries, open questions — each with the one button that moves it forward, from
  `monthly-import/scripts/status.py`, which reads the register and never writes. It had lived in
  one workspace only, and `tools/sync.py`, which replaces `.claude/skills` whole, removed it on
  every sync. Question choices are the fifteen categories, and a suggestion is the pill
  selected. An account read off a phone screenshot can say where with `capture` (CLAUDE.md).

### Built as 1.2 (on `main` 2026-10-29)

- **R4 retired** (2026-10-29). "A page should fill a screen" warned on Home on every run, and
  Home is short on purpose; a warning nobody acts on only teaches everyone to skip the output.
  DESIGN.md §5d now says a page is as long as what it has to say.
- **Spending is what it is, not how it was paid** (2026-10-29, designed for the target user;
  findata schema 11, `tools/migrate_10to11.py`). Rent, a bill, a payment to a payee, cash taken
  out and a bank's fee leave chequing and are spending: the import writes each to spending.csv
  beside its ledger row, as it did a debit purchase, and a fee given back is a refund of it. The
  seven categories are fifteen in three groups, defined once in `categories.py` and baked into
  the page as `CATS` (48 constants): *fixed* (Housing, Bills) is never measured against the
  allowance, *for a time* (Education) is never in the FIRE target, *everyday* is both. The user
  can move a category (`plan.json` `categoryGroups`). Subscription is no longer a category: a
  charge that repeats — one price to the cent most months, or an amount that holds month to
  month — is marked at build time, whatever it bought, and the Subscriptions page and "never a
  big buy" read the mark (D5 retired). The calibration no longer adds rent paid today on top of
  spending that already holds it. A transfer to someone nobody named can be answered as
  spending (`confirm.py --set N=Family`), and rent sent by e-Transfer is typed Rent. A bill is
  named by its payee, never by "pre-authorized". The starter map knows telecoms, utilities,
  airlines, tuition payment services and software tools (Software & tools, in green). Every category has its own colour, Other grey: the eight validated slots in their order first, six further hues after them. Seven colours stay; the other categories share a grey
  rest band. The migration moves each Subscription merchant to the starter map's category or
  Other, and asks. The selftest checks the repeats, the calibration and the groups.

- **No false alarms on a first import** (2026-10-29). Three rules ended a clean
  first import with exit 2. D4 called two identical charges on one statement a duplicate; a
  statement is imported whole, so they are two purchases and now a note — what D4 still fails is
  one purchase under two statements of an account, which is how a real double import looks. D15
  read the figures table without its sign, so a card-only user's negative net worth disagreed
  with the page. S4 called README's and the import skill's pointers to the holdings export broken
  in a workspace with no broker; a data file a script of the tool reads by that name is in the
  right place whether or not this user has one. The selftest plants the cross-statement
  duplicate and runs a quiet first import (58 faults).
- **Start here, in words** (2026-10-29). README's first screen links the live demo and the way
  in: the Claude desktop app's Code tab (not Chat), this folder, *set this up*. The start section
  is five steps with no git and no terminal — download the ZIP, choose the folder, drop the
  files, say it — in English and Chinese. The screenshots a step are still to come.
- **Every suggestion confirmed in one table** (2026-10-29: one question a merchant
  was 104 questions). `update-dashboard/scripts/confirm.py` lists every open item numbered, with
  what it was filed as; `--write --ok --set 3=Shopping` answers them all at once — merchants.json,
  every spending row of that merchant and decisions.json follow, and the page is rebuilt. A
  merchant seen once is refused as a Subscription. New merchant questions now carry the merchant
  as `match`.
- **A second account after the first** (2026-10-29). `setup/scripts/add_account.py`
  drafts the register row and the monthly document of every account in `inbox/` the register
  does not have, with the scaffold's own code; the import after it is the account's first, and
  now creates its line in banks.json (it used to skip an account banks.json did not list, so net
  worth stayed put). Found on the way: setup wrote a new ledger's header without `type` and
  `label`, so every row the first import typed in it was unreadable. The columns are said once
  (`layout.LEDGER_COLS`), an import repairs a short header it finds, and D22 fails one (59 faults).
- **Spending only, if that is all you bring** (2026-10-29). A page whose data has
  not arrived — Income with no chequing statement, Investment income with no broker activity,
  the Investing pages, FIRE and Drawdown with nothing invested — moves into one folded
  *Waiting for data* group at the foot of the sidebar, saying what it waits for, and comes back
  by itself when the data does. Found on a card-only setup run end to end: the Portfolio page
  printed "1 on undefined NaN" with no exchange rate (fixed); the scaffold left the demo's
  fx.json behind, which warned on the first import (it now clears the demo's snapshots too);
  five selftest cases planted nothing in such a workspace and reported their rule as broken
  (a mutation that changes nothing is now *not exercised*); and the round trip of a user's
  card disagreed with the register by a credit the books never filed (the synthetic statement
  now carries it).
- **Every chequing row gets a type** (2026-10-29: 64 rows were left blank). The
  import now recognises a **Bill** (property tax, insurance, a phone or internet plan, utilities,
  a pre-authorised payment), **Government** money (a tax refund, the GST/HST credit, a benefit —
  counted with Other income), **Cash** taken out at a machine, and a transfer to or from an
  account the register does not have, which is typed Transfer and asked. FINANCE.md §2 says
  where each one counts.
- **Ready before it starts** (2026-10-29). Setup's first step is now
  `setup/scripts/ready.py`: Python, the PDF reader and what is in `inbox/`, with the one command
  for anything missing, before a single question. The skill says up front that setup is five
  steps and about twenty minutes, starts each message with where it is, and runs the first
  import as step 4 instead of leaving it for later.
- **A number you never gave is not shown as one** (2026-10-29). A question skipped
  at setup used to land as $0 take-home, $0 investing and a 1990 birth year, and the page showed
  them as facts. Setup now writes `null`; Home, Budget and FIRE say *Not set* with the way to set
  it, the target and the drawdown are not drawn without their inputs, and the figures table in
  FINANCE.md says Not set too. D13 accepts a null amount in an income, saving or allowance flow
  and stops comparing the split with an income nobody gave; D15 expects Not set exactly where a
  number is missing. check_render no longer measures a chart the page has hidden. The selftest
  builds a copy with all five unanswered.
- **The selftest gives an answer on a user's own data** (2026-10-29). A fault
  with nothing to plant it in — a fund to overclaim, in a workspace with no fund — crashed the
  whole run with an IndexError and no verdict. It is now listed as not exercised, and the rest
  runs. In the demo, which carries one of everything, the same case is still a failure.
- **The live demo on a phone** (2026-10-29). The demo's front door shows a phone the screenshots,
  in Chinese or English by the phone's language, with a button that sends the link to a
  computer; a wide screen goes straight to the page.

### Built as 1.1

- **Setup leaves nothing of the demo user behind** (2026-10-28). On a fresh clone it cleared the
  demo's ledgers and rewrote the register, but the demo's statements stayed in `archive/` beside
  the new user's and `CLAUDE.md` went on loading the demo's `OWNER.md`. The scaffold now removes
  every `archive/` file carrying one of the demo register's tags (anything else there stays) and
  writes an empty `OWNER.md` from `setup/data/owner_stub.md` — the same stub `tools/sync.py`
  gives a workspace that has none, now kept in one place. Only after the answers have built
  without error, so a refused setup changes nothing; the selftest runs it on a demo copy both ways.

- **Investment income fills its page** (2026-10-28). The page was under a screen (R4), and its
  months swing — January, April and July twice the others — with nothing to say why. A **By
  holding** card answers it: each fund that paid dividends, how often it pays (every month, every
  quarter), what it paid and its share. `WSINC` rows carry `by`, the month's dividends by fund.

- **The year's stacked bar counts refunds** (2026-10-28). A refund lands in the month it posted,
  so a category can be below zero in a month; the Year page's "Each month, by category" chart
  drew that category as nothing, and its labels added up to more than "Spent" above them. A
  month's refunds are now a hatched band taken off the top of its bar, the month is labelled
  with its net, and hovering the band names what came back. FINANCE.md §3c says so.

- **A fresh clone checks clean** (2026-10-28). The demo is a snapshot nobody imports into, so
  its exchange rate aged with the calendar while nothing else in it moved, and a clone a few
  weeks old greeted its first run with a stale-rate warning (D9). For a workspace with
  `demo: true`, D9 and D20 now count age from the demo's own newest data — the latest bank as-of
  date or ledger row — instead of today; the data is not touched, so the build stays
  idempotent. A user's workspace is measured against today as before. A new fault (D9) plants a
  rate months older than the demo's data and expects the warning: 57 faults.

- **A first import is already mostly sorted** (2026-10-28, from a user whose first import
  put every purchase in Other). `setup/data/starter_merchants.json` maps about ninety common
  Canadian chains — grocery chains and Costco, gas stations, fast food and delivery, pharmacies,
  transit, streaming — to a category. For a merchant the workspace's own `merchants.json` does
  not know, the import files it as the starter map suggests and still asks it in
  `decisions.json`, the suggestion as the default; a merchant neither knows stays Other. No
  pattern suggests Subscription (a first sighting never repeats yet), so a streaming service
  starts as Entertainment. Public chain names only.

- **A chequing statement with long descriptions is read** (2026-10-28, from a user whose
  nine BMO chequing statements were all refused). A description that wraps so its amounts land
  on the second or third line is joined back into one row (`bmo_banking`; `rbc_banking` already
  did this), and a number pypdf reads with a space beside its comma — `1 ,215.05`, `3, 000.00` —
  closes up for every parser before it is matched. `tools/fixtures.py` rows can ask for both
  (`wrap`, `split`); the selftest renders a BMO and an RBC statement with them and expects every
  row back whole.

- **A Mastercard in credit is read** (2026-10-28). A BMO Mastercard paid past
  zero prints its balances with `CR` — "Total balance $100.00 CR", and on the next statement
  "Previous total balance … CR" — and the parser could not find its summary, so the statement
  went to be read by eye. It now reads them as a closing balance below zero, the way the Visa's
  CREDIT BALANCE is read, and the import stores it as credit (schema 10). `tools/fixtures.py`
  can render a Mastercard that closes in credit (`overpay`) or opens in it; the selftest reads
  one of each.

- **Your data stays out of a public clone** (2026-10-28). Setup, when it
  writes a real workspace, adds `findata/`, `dashboards/` and `decisions/` to `.gitignore` and
  installs `setup/scripts/guard.py` in the clone's pre-commit hook: a commit carrying the user's
  data while the repository has any remote is refused (G1). `.gitignore` alone could not do it —
  the demo's `findata/` is tracked, and a tracked file stays tracked. The demo's data, with
  `demo: true`, commits as before; `sync.py --install-guard` chains the same check in front of
  the deny list. Selftest makes a clone with a remote and expects the demo through and the user
  refused.

### Built as 1.0

The tool is the repository; every workspace, the author's included, is an instance of it.

- **To do comes off the page** (2026-10-28). The maintainer's call. The page, its sidebar dot and the
  "Worth a second look" check are gone; an old link opens Updates. The import still writes its
  questions to `decisions.json` and asks them in the conversation. 17 pages.

- **The dry-powder band is not judged any more** (2026-10-28, with Rules). Home's Portfolio card
  and Portfolio's Dry powder card show the share as a number; the ✓/⚠, the "short of the floor"
  line, the holdings-limit mark and the Portfolio dot in the sidebar are gone. `rules.json` keeps
  the band.

- **One sign for every balance** (2026-10-28, findata schema 10). The register wrote what the
  user owes as negative; `banks.json` wrote a card's balance as the amount owed, and the build
  turned it back with an absolute value that assumed a card can only be owed. A card paid past
  zero was therefore subtracted from net worth: one $928 in credit lowered it by $928 and put the
  Accounts total $1,857 away from the header. Every file now signs a balance from the user's
  side — owed is negative, credit positive — the import turns a statement's figure once, and the
  build reads it as written; a card in credit counts as spendable cash. `tools/migrate_9to10.py`
  turns the `debts` in an existing `banks.json`.

- **Home loses its to-do list; Records stays open** (2026-10-28). The maintainer's call, with Rules:
  "What needs you today" is gone from Home; what waits is on To do, and the sidebar dots still
  mark a page that needs a look. Records no longer folds away at the foot of the sidebar.

- **Records, written to the card rules, and the last `?` goes** (2026-10-28). To do's cards open
  their counts, and a task says when it is due rather than when it was added. Updates puts the
  file count with the files. Accounts names each account's role and reach in the page's own
  words instead of the register's (`grow · today` became *For FIRE*, *Spendable today*), dates
  read `Oct 25`, and the total in dollars opens its conversion; the lines about where balances
  come from and how currencies are kept are gone, as are the yes/no rows under money held abroad
  and under money lent. Statements keeps the import day and how many sources are older than a
  month. With every group moved over, the `?` mark and its code are gone from the page.

- **Rules comes off the page, for now** (2026-10-28). The maintainer's call: rules done well are hard,
  and the basics come first. The page, its sidebar dot and the rule lines on Home are gone; the
  dry-powder band is still judged on Portfolio and, when it is broken, on Home. `rules.json` keeps
  everything it held, and D26 stands down while no page runs a principle (its planted fault
  goes with it: 55). 18 pages.

- **Plan, written to the card rules** (2026-10-28). Budget's rows lost their `?` marks: Invest,
  Everyday, Big buys, the travel fund, committed payments and Unallocated are terms, and each
  fixed amount opens what it is for. The funds' descriptions moved behind their balances. FIRE's
  three cards open their sums (portfolio over target, target less portfolio, the planning figure
  times 12 times 25). The returns on the trajectory are read from the scenarios rather than
  written out. Drawdown & care and the replay keep their numbers and lose their paragraphs: one
  grey line says every figure is in today's money, one says the history is American and the
  stretches overlap, and a warning box is left only where the plan needs action. Spending
  baseline gets a label, and its comparison rows open their working.

- **The Glossary leaves Records** (2026-10-28). It is a reference for reading the page, not a
  record, so it sits on its own at the foot of the sidebar, below Records and above the version.
  Still 19 pages in 5 groups; S4 now reads every heading-less group in the order a reader sees it.

- **A coined word does not look like a dictionary entry** (2026-10-28). *Bucket*, *Set aside*,
  *Kept* and the rest are this page's own words, not finance terms; their entry drops the part
  of speech and carries a gold rule and the heading *A word on this page*, in the explanation
  and on the Glossary page alike.

- **Investing, written to the card rules** (2026-10-28). Portfolio's four cards lost their `?`
  marks and captions: Portfolio, Set aside, Dry powder and Holdings are terms, and each number
  opens its sum (the accounts, the symbols against the denominator, the band). The US-dollar card
  is three plain rows. Performance's cards say *Growth accounts*, *Same money in* the benchmark
  and *Difference*; the price sources are gone from the page, and the note that a short
  comparison says little is one grey line instead of a warning. What you put in and what the
  market added are terms (*book value*, *unrealized gain*), and the paragraph under them is gone.
  Holdings calls the funds abroad *Held abroad* and a set-aside account *Set aside*; the P&L
  footnote is gone. On Rules, each rule's detail is one sentence, its composition behind the
  number.

- **Income, written to the card rules** (2026-10-28). Income, Spent and Kept each open their
  sum; *Kept* and *Paid back* are terms, and Investment is the Glossary's *investment income*
  rather than a `?`. The coverage line under the chart (ledger date ranges strung on `·`) is
  now only "Oct 2026 is still open" when it is. Investment income's four cards lost their
  explanations to their sums and to *tax withheld*; the months read `Jan`, not `2026-01`; tax
  withheld is no longer green, the colour of money coming back; the source and rate list under
  the table is gone.

- **DESIGN.md holds rules only** (2026-10-28). It states what is true today; how each rule came
  about — the dates, the measurements, what was there before — moved to *How the design rules
  came about* at the end of this file. Rules that described pages long gone (Overview's donuts,
  Month by Month, the Cash flow page, the Insights and Tasks tabs) were dropped, and the ones that
  had drifted from the page were corrected: the sidebar is 210px in five sections, no page has a
  description line, Home is in no pill list.

- **Spending, written to the card rules** (2026-10-28). This month, Year and Subscriptions keep
  a label, a number and at most one fact per card; the long captions (coverage lines, "click a
  category…", how the 30-day list is projected) are gone, and each number opens its sum. What
  stands out names the merchant that takes a quarter of Dining or more, whichever it is, instead
  of one written into the page. Negative money reads `−$61`, never `$-61`. The explanations are
  a light card with a heading, a formula, a labelled example, and a total line on a sum.

- **Words on a card, and a Glossary** (2026-10-28). DESIGN.md §5b′ sets what a card may say: a
  label of at most four words, one number, and at most one fact under it; no subtitles, on a
  card or under a page title. A word that needs explaining is a term (dotted underline, hover for
  its dictionary entry, click for the new Glossary page under Records); a number that needs
  explaining opens its sum when hovered or tapped. Home and the header are written that way;
  `Earmarked` is `Set aside` everywhere, and the reach cut is Spendable today / Taxed to take
  out / Promised to a goal / Lent out / In property / Held abroad. 19 pages.

- **The header says two dates** (2026-10-27). "Numbers as of Oct 25. Everything is filed and
  nothing is waiting." is now *Complete to* (the day every account is in up to) and *Updated*
  (the last update), each explained behind its `?`. What is missing or waiting is To do's to say.

- **Home: net worth in one card** (2026-10-27). The by-purpose and the by-reach cards were the
  same accounts sliced twice, and the slices nearly coincide. One card shows both now: a row per
  purpose with the accounts it counts, its bar coloured by how easily it can be reached, total
  assets, less what you owe, and one line for what is reachable today.

- **Home says Portfolio** (2026-10-27). Home's first card read *Invested* while the Investing
  page showed the same number as *Portfolio*; one figure, two names. It is Portfolio on both now,
  as it is in FINANCE.md's figures table.

- **To do: one place for what waits on you** (2026-10-27). Three things waited for you on two
  pages, each with its own count: the questions an update left and the checks wanting a decision
  (on Updates), and the open tasks (on Tasks). They are one page now, To do, first in Records,
  with one count and one dot; Tasks is gone (an old link to it opens To do), and Updates keeps
  only the record of each update. The header says "questions" rather than "items", because it
  counts only those. 18 pages.

- **Plan: when, and whether it lasts** (2026-10-27). Coast & care asked two questions: *when do
  you get there* and *does the money last*. The coast sentence (the age today's money reaches the
  target with nothing added) moved to FIRE, under the trajectory; the page is Drawdown & care, and
  gains *Would it have lasted?* — the same drawdown replayed through every whole stretch of real
  years since 1928, mixed like the portfolio is today (`RET_HIST`, from the new
  `findata/ledgers/returns.json`: Damodaran's annual returns and BLS inflation, fetched by
  `prices.py` once a year). It gives how many stretches lasted, the worst start and the middle
  case, and says plainly that this is American history and the stretches overlap. Baseline is
  Spending baseline. The "year you lean hardest" stops once less than a year of spending is left
  (it read 2,090% on a pot of a few dollars). D28 fails a history with a year missing; the
  selftest plants it (56 faults).

- **Performance, against one fund you could have bought instead** (2026-10-27). Investing's
  Overview held what you own and how it did on one page. It is Portfolio now (what you hold, how
  it splits, the US-dollar rate), and Performance is a page of its own: the same money bought
  into the fund `rules.json` `benchmark` names (VT in the demo), on the days it actually went in,
  drawn as that fund's daily line against the growth accounts' snapshots, with the difference and
  — under a year — a note that the span is too short to judge; then what you put in against what
  the market added. The prices (adjusted close, and the Bank of Canada's USD/CAD) are fetched by
  the new `prices.py` into `findata/ledgers/prices.json` when an import needs them, so the page
  still reads nothing at runtime. D27 fails prices for another fund and warns when they stop more
  than a week before the newest snapshot; the selftest plants both (55 faults). 18 pages.

- **Income follows the year** (2026-10-27). The page was "Overview" in the sidebar and half of it
  followed the month cursor, for a donut of two paycheques. It is Income now, on the year alone;
  the year by source carries the two notes the month card had (investment income never reaches
  chequing; what a borrower paid back is not income) and the chart's colours.

- **Spending is what was spent; Budget is the plan** (2026-10-27). Monthly plan held both the
  month (Free to spend, the paycheque flow) and the plan (the split, the funds), so picking a month
  at the top changed half the page, and the allowance was judged on two pages. This month now
  carries the whole month — Free to spend, three stat cards, the paycheque flow, the categories and
  big buys on a card of their own; Year gains "Inside the allowance, month by month"; the plan and
  the funds are Budget, in the Plan group, with no month pills. How the plan is holding is gone:
  its lines were Free to spend, the Rules page's pay-yourself-first and the funds card. The flow
  now draws refunds as a source coming in, so its total is the one Free to spend shows (it dropped
  them before and overstated the month), and a category in it opens the detail pane.

- **Net worth by purpose, defined** (2026-10-27). The rows were Invested / Earmarked / Cash /
  Other assets, with no definition on the page, and "Other assets" had become wherever an account
  with no other role landed — deposits abroad included, though they are cash. The rows are now
  For FIRE, Set aside, Cash, Cash in <abroad>, Owed to you and Other assets (things that are not
  money), each naming the accounts it counts, with its exact definition behind its ?. The
  definitions live in rebuild.py PART_ROWS; a row with no accounts is not shown.

- **Every investing rule on one page** (2026-10-27). The rules were in three places: the high-level
  ones on Overview, the detailed ones on Rules, the dates on Checkpoints. Rules now lists each
  high-level rule as it stands today, the detailed rules filed under it (rules.json notes, `under`),
  and under each of those its dates. The Overview card and the Checkpoints page are gone (17 pages);
  the sidebar's Rules dot carries a passed date too. D26 fails a note filed under a rule no
  principle checks.

- **High-level rules on the Investing overview** (2026-10-27). The card showed only what the page
  happened to compute — the band and the transfers — so the user's most broken rule never
  appeared on it. rules.json `principles` now lists her rules in her words, each naming a check
  run on today's data: pay yourself first, the dry-powder band, a reason and a date ahead for every
  holding in a named bucket, each holding in the account `placement` says it belongs in, earmarked
  money kept out, money abroad never dry powder (and the holdings cap, where one is set). Without
  `principles` the card shows what it always did. The detailed rules stay on Rules. D26 fails a
  principle naming a check the page lacks, read from the page code.

- **The portfolio is split three ways** (2026-10-26). The Investing overview's one chart was
  "the Canadian side across your buckets", though more than half of that side was in US dollars.
  It is now three donuts of the same portfolio: by currency, by kind of asset, and by the buckets
  the rules are written in (at the broker, where they apply). A holding's kind comes from the
  export's security type — cash, crypto, a precious metal, a single stock — and, for an ETF,
  from rules.json `assetClass`; a fund abroad says it in foreign.json. D25 warns on a holding
  with no kind and fails a kind the page has no slice for.

- **Spending is net of refunds** (2026-10-26). A credit on a card statement that gives back an
  earlier purchase on the same card — or, for an annual-fee or interest credit, a charge the card
  made — is filed by the import as a negative `spending.csv` row in that purchase's category, so
  the month, the categories, the year and the medians are all after refunds. A credit that points
  at nothing (cash back) stays out and is listed for the user as before. A refund of a big buy
  goes back to the Big buys fund. **D24** holds every negative row to a purchase on the same card,
  in its category, never more than was spent there; FINANCE.md §3c. Before this, every refund the
  import met was dropped and the purchase stayed in spending at full value.

- **Money you lent is in net worth** (2026-10-26). A loan is a register row with `role: owed` and
  `reach: lent`: the amount the borrower owed on an agreed date, less every repayment the ledgers
  show since, plus any further lending (`loans.py`, read by the build, the import and the
  checker). Net worth gains an "Owed to you" row and the reach table a "Lent out" row; the
  Accounts page has a card per borrower — still owed, paid back so far, last repayment — and a
  warning once nothing has come back for six months. Any number of borrowers; an e-Transfer
  naming one is typed `Repayment` coming in and the new type `Lent` going out, never income or
  spending. D19 knows the two new axis values, D23 re-derives each loan. Before this, a loan
  vanished from net worth the day it was made, and only its repayments showed, as a grey line.

- **The product is 玉蟾 · Jade Toad** (2026-09-14). It was Jade Rabbit. The maintainer wanted a name from
  Chinese myth that is a woman's, an animal's and a goal's at once, and the toad is all three: in the
  earliest telling (《淮南子》) Heng'e reaches the moon and becomes its toad, and 蟾宫折桂 — plucking
  the cassia in the toad palace — is the idiom for reaching a hard goal, which is what a FIRE number
  is. The mark is the Majiayao frog motif (c. 2500 BCE: round head, one spine, four bent limbs,
  three toes) inside a full moon; `docs/logo.svg` is the source, the sidebar coin and `docs/hero.png`
  are drawn from it, and the wordmark is still the one `PRODUCT` constant the page reads, never typed.
  The repository is named `jade-toad` and public since 2026-09-15; the old address redirects.
- `templates/dashboards/` holds the page code with every constant empty. `rebuild.py` builds
  `dashboards/` from the template and `findata/`, and lint **T1** fails if a page is edited in
  place or a template carries data. About twenty constants that used to live only in the HTML —
  the classified chequing rows, the net-worth history, the tasks, the filing grid, the planning
  assumptions, the investment theses and checkpoints — are findata files now.
- `tools/sync.py` pushes the tool into a workspace and touches nothing that is the user's;
  `tools/demo.py` generates the demo user's whole `findata/`. The scrub-and-scan release line is
  gone: there is nothing to scrub.
- `OWNER.md`, loaded by `CLAUDE.md`, is where one person's banks, traps and decisions live. The
  three governing documents say nothing about anyone.
- The `setup` skill writes a whole workspace from an interview; the investment page checks one
  thing (`rules.json` buckets against their target bands) and shows the rest as the user's notes.
- **The page talks about your money, never about itself** (2026-09-10). The maintainer: "the UI
  language has too much AI in it." Copy that said "I", explained how a number was made, or put
  rule numbers and file names on screen was rewritten; DESIGN.md §5b carries the seven rules and
  lint S8 holds the page code to them.
- `alerts.json` is retired (findata schema 3; `tools/migrate_2to3.py` moves a workspace). Each
  update now appends one record to `imports.json` — the files, what changed, what was noticed,
  what was decided without asking, what the user was asked — and every item still waiting for
  the user sits in `decisions.json`. A new **Data → Updates** page renders both; the Portfolio
  page computes its rule status today instead of showing the sentences of one import for months;
  and one sentence under the net worth in the page header says how far the numbers reach, what is
  still missing and how many items are waiting. `profile.json` carries `schema`, and `sync.py`
  refuses to copy a tool that builds a newer shape than the workspace has.
- **Setup starts from the files** (2026-09-12). The first real clone showed the interview was
  about thirty answers typed by hand into a shape only the scaffold knew. Now the user drops last
  month's files first and `setup/scripts/propose.py` drafts the answers from them: every PDF is
  offered to every parser, the broker exports are recognised by their columns, and the draft
  carries the accounts (bank, product, kind, number, balance, closing day), the monthly files
  (filename pattern, parser, where each lands) and a first plan (take-home from payroll, the
  investing amount from what reached the broker, an allowance from the cards) — with where each
  value came from, and the questions the files cannot answer. On the author's own August files it
  found 15 of 20 accounts and all 9 monthly files; the scaffold refuses a draft while a question
  is open, and the same files become the first import. The parsers now also report the product,
  the holder and the kind printed on a statement. Two scaffold fixes the run exposed: a refused
  setup no longer clears the demo ledgers first, and accounts abroad get a screenshot document so
  preflight can name the screenshots. The selftest drafts a setup from the synthetic statements.
- **The cash-flow rows are derived, and the Cash flow page is gone** (findata schema 9, 2026-09-10).
  `cashflow.json` was the one copy in the workspace nothing re-derived: the monthly income rows
  the Income page reads are sums of the typed ledgers, and are computed at build now
  (`cashflow_rows` in rebuild.py) — a retyped e-Transfer changes the page on the next rebuild
  instead of waiting for someone to rewrite the table. The counterparty (someone repaying a loan)
  is `counterparty` on their ledger's row in the register's `documents[]`, where D10 reads it.
  The Cash flow page itself went at the maintainer's word — nothing on it was worth a page; the
  pay-yourself-first check lives on Home and Monthly plan, judged on the broker's record. D22
  warns on a cash-flow ledger row with no type, since an untyped row now counts in nothing.
- **A fund's contribution is a flow** (findata schema 8, 2026-09-10). The `monthly` a fund used to
  carry was the one line of the plan not written as a flow; it is a `saving` row with `to: <fund
  key>` now, the page and D13 read it there, and D13 fails a fund that still carries `monthly`.
- **Set aside is an axis, not a list** (findata schema 7, 2026-09-10; `tools/migrate.py` moves a
  workspace through every step it is behind). `rules.json` `exclude.accounts` said the same thing
  as `role: set-aside` in the register; the Investing pages now read the axis and D19 fails a
  rules.json that still carries the list. `value: statement` is defined as "from any evidence the
  user dropped in", screenshots included (FINANCE.md §8a).
- **findata/ is three folders** (schema 6, 2026-09-10; `tools/migrate_5to6.py` moves a workspace).
  One per layer of the information model, split by who writes the file: `register/` (the user's
  declarations), `ledgers/` (the facts the import writes), `history/` (what each update leaves
  behind). Nothing inside a file changes; the register still names files bare, and every script
  resolves them through `layout.py`. The folder is still `findata/` (iCloud for Windows drops any
  folder named `data`).
- **Spending reads This month, then Year** (2026-09-10, the redesign's IA). The page that opens
  one month up — by category, with the line-by-line of the chosen slice — comes first and gains
  a fourth card, everyday spending against the allowance; the year page (total, by category,
  month by month, what stands out) comes second. The month is what gets looked at every week.
- **The Insights page is absorbed** (2026-09-10, the redesign's IA). Its lines had three different
  readers: what stood out about the year now sits on the Spending overview and follows the year
  being viewed, how the plan is holding (pay-yourself-first, the allowance, the funds) sits on
  Monthly plan, and the one check that wants a decision — a subscription whose merchant appeared
  once — sits on Updates under "Worth a second look". 20 pages.
- **Statements are read by parsers** (2026-09-10). `.claude/skills/update-dashboard/parsers/`
  holds one module per institution and kind — `rbc_banking`, `rbc_visa`, `bmo_banking`,
  `bmo_mastercard` — and `documents[].parser` in the register names which one reads a file.
  `scripts/parse.py` returns rows signed the ledger's way, dated with the right year, with a
  running balance, and reconciled the way the register says; the sign of a bank row is solved
  from the printed balances rather than guessed from the words. Step 1 of the import runs the
  parser first and reads by hand only what it refuses. `tools/pdfgen.py` writes PDFs from the
  standard library and `tools/fixtures.py` renders the demo's ledgers back into statements in
  the real text shapes, so the selftest holds every parser to 32 synthetic statements plus one
  tampered total it must refuse (38 faults); in a user's workspace it also runs the parsers
  over every real statement in `archive/`. Needs `pypdf`, optional: without it the import reads
  by hand as before. D14 rejects a parser name the tool does not have.
- **The monthly plan is flows** (findata schema 5, 2026-09-10; `tools/migrate_4to5.py` moves a
  workspace). `funds.json` `plan.flows` holds one row per thing that happens to the paycheque —
  `income`, `committed` (rent, a mortgage, a loan, each with `until`, `afterFire`, `pays` where
  they apply), `saving`, `allowance` — and the take-home, invest and allowance figures are sums
  of them, read from one module (`flows.py`) by the page, rebuild.py and the checkers. The
  Monthly plan bar shows the committed payments first; Unallocated no longer claims to feed the
  funds. `plan.json` `imputedRent` is a committed flow that starts at FIRE, and the Baseline
  page's calibration adds every committed flow that continues after FIRE. Lint D21 looks for each
  committed payment in the ledgers and warns when none moved; selftest plants one (37). The
  setup interview asks what is paid before anything is chosen.
- **Every account row carries five axes** (findata schema 4, 2026-09-10; `tools/migrate_3to4.py`
  moves a workspace). `side` / `role` / `reach` / `value` / `against` replace the net-worth words
  that used to sit in `feeds`, and each total on the page reads exactly one axis: net worth reads
  `side`, the by-purpose card `role`, the reach table `reach` (netting a liability into the row of
  the asset it names), dry powder the rules' symbols inside `grow`. A home is an ordinary row —
  `asset · none · locked · stated` — and so is the mortgage on it. The demo's reach table had
  been dropping "Spoken for" and showing "Across a border $0" whenever there was nothing
  abroad; rows are now present exactly when the register has an item with that value. Lint D19
  rejects an illegal pair and D20 insists a stated balance carries a date; selftest plants both.
  The setup interview asks what each account is for instead of which tag it gets.
- **The information model is written down** (2026-09-10). CLAUDE.md names the five layers
  everything in a workspace sits in — evidence, facts, history, declarations, derived — with one
  writer each, and the rules that follow (one fact per layer, verified copies only, no back-edges,
  access by key, the page reads nothing at runtime). FINANCE.md §8 adopts the target shape for
  the register: a balance item with five axes (`side`, `role`, `reach`, `value`, `against`) and a
  flow with five (`kind`, `amount`, `until`, `afterFire`, `pays`), so a home, a mortgage and a
  fixed payment are ordinary rows. Design only — `rebuild.py` still reads `feeds`; the code lands
  with findata schema 4.
- **One dashboard** (2026-09-10). The investment dashboard was merged into the main page as the
  Investing group — Overview, Holdings, Rules, Checkpoints, Foreign — ending two sidebars, two
  templates and a Portfolio page that repeated the Overview. `rebuild.py --write` removes a built
  `investment_dashboard.html` whose template is gone. Data became **Records**, a secondary group
  closed at the foot of the sidebar; Data sources became **Statements**; the foreign-currency page
  is named by `foreign.json` and hidden when there are no accounts abroad; Coast & drawdown is
  Coast & care.
- **The skill docs are checked the way README is** (2026-09-13). The three SKILL.md files are
  what Claude reads before every import and setup, and nothing checked them: update-dashboard
  still named `dashboards/ly_finance_dashboard.html` and "both dashboards" three days after the
  page became one file, workspace-checks said the selftest plants "fifteen" faults when the table
  held 42, and `docs/pipeline.py` still drew a release step that no longer exists. S4 now resolves
  every path a skill hands the reader, in prose and in its fenced commands; S6 reads a skill's
  `LINT:FAULTS` marker and its prose the way it reads README's; `docs/pipeline.py` takes its
  counts from the code. Two planted faults cover the new checks. The first run found two more
  stale lines: an `inbox/README.txt` the import was told to keep updated, which the register's
  `documents[]` replaced, and the retired mock-up files still named as decision records.
- **README says what leaves the computer** (2026-09-13). "Nothing leaves your computer" was true of
  the files and false of their contents: what Claude reads to do its part — the rows a parser
  pulls out, a statement no parser can read, the user's answers — goes to Anthropic like anything
  said in Claude Code. The three front doors (README, README.zh, the Chinese guide) now say so.
  Doing better than saying so — a local orchestrator that hands the model only a summary and the
  items needing judgement — is the next step, not this one.
- **The import is one local run** (2026-09-14). `update-dashboard/scripts/update.py` does
  Steps 0–7 of the skill for every file a parser can read — names the files, parses and
  reconciles each statement, files the purchases by merchant, writes the ledgers and the
  register's copies, rebuilds, checks, archives, appends the update record and the queue of
  decisions — and prints a summary, never the rows. What reaches the model is what a program
  cannot decide: a file it could not name or read, a row it could not type, a merchant seen for
  the first time, an e-Transfer with no name on the other side. The selftest strips the newest
  statement of every document out of a copy of the demo, runs the script on the synthetic
  statement, and expects the demo's own rows back, the checkers clean, the rebuild idempotent
  and a second drop to write nothing. The front doors now say what leaves the computer and what
  does not: a statement a parser read never does. Found on the way: the Mastercard fixture
  printed the merchant and the city with no space between them when the merchant was long; and
  the first dry run on a real workspace showed RBC downloads arrive as `20260819.pdf`, a name
  the register cannot match — such a PDF is now offered to every parser and named by the
  account the statement prints, the way setup drafts the register.
- **Who it is for, and which banks come next** (2026-09-15). The maintainer's call: people in a
  similar situation — a paycheque, accounts at the big five banks, one of the three brokers most
  people use. README says so, and names the parser order: RBC and BMO exist; TD, Scotiabank and
  CIBC next; then Questrade and Interactive Brokers beside Wealthsimple. Until a bank has a
  parser its statements are read by hand, and README says that too.
- **A statement read by eye is transcribed, not written** (2026-09-15). The maintainer's call: no
  new parsers for now; a bank without one is read by the model. So that path goes through the
  same script: the model hands the rows and the printed totals back as JSON (`update.py --hand`),
  the script reconciles them the way it reconciles a parser's — chain from opening to closing,
  debits and credits against the totals — refuses what does not add up, and files what does
  like everything else. The selftest takes the savings statement's parser away, drops it under
  a name nothing matches, expects the stop, then the demo's own rows back from a transcription,
  and a refusal for one that is ten dollars off.
- **The demo is complete on the day it shows** (2026-09-15). The maintainer's call: a first visitor
  sees a finished page, not "three statements are still missing". The demo's chequing and
  savings ledgers now run to the Sep 5 statement (the one due on its Sep 8 "today"), the
  documents that started in May or June carry `from` so the grid stops owing months before
  they existed, and the broker exports are filed every month since June. The header reads
  "Everything due has arrived" apart from the two open items, which stay: they are the queue
  the page is for. The unnamed $200 e-Transfer the demo asks about is now a real row in the
  ledger, typed Other income meanwhile, as the record says.

## How the design rules came about

Moved out of DESIGN.md on 2026-10-28, so the rules there can stay short. Newest last.

- **2026-08-11** — The Spending dashboard redesign: DESIGN.md is written from everything the
  maintainer said that day. White cards on a pale ground, small grey uppercase labels, big numbers,
  the seven English categories and their colours, settled against a published dashboard style
  the maintainer liked.
- **2026-08-13** — The dashboard shows data from the start of the user's first full year. FIRE
  gets its own page; the trajectory chart's x-axis is anchored at that year so it does not drift
  across a new year. Income joins the monthly and yearly views in its own blue family. The
  Overview's charts are made symmetrical: income donut left, spending donut right. (Overview was
  later split up; see 2026-09-06.)
- **2026-08-14** — Overview loses its five stat cards. Page subtitles are deleted. "At a
  glance", one status row per tab, goes on Home. A compact layout: tighter padding, gaps and
  rows.
- **2026-08-20** — The investment pages are English too; the one language exception is gone.
  Definitions go in a `?`, one or two sentences — the first version was too long. The headline
  number of the investing pages is Portfolio, money actually invested.
- **2026-09-06** — The big UI review, measured page by page on the maintainer's 32-inch screen:
  - Desktop only. The page widened from 1280 to 1760px and the narrow-screen block went; what
    widens is the charts and tables, not the cards.
  - Charts lost their fixed heights: a fixed height with a `viewBox` had kept the trend chart at
    940×190 inside a 1434px box. Removing it took the drawing to 1434×290.
  - `--muted` went from `#898781` (3.50:1, below AA) to `#75736d` (4.62:1). A rule status line
    had run 242 characters across 1252px, so long text got caps. A 1306px card wrapped around
    720px of content looked unfinished, so `.tight`. Four stat cards in grid `auto-fit` fitted
    three, so flex.
  - Six pages held under 520px; the direction was to add content that answers the page's own
    question, not to merge pages.
  - Navigation moved from six top tabs, which had wrapped onto two lines, to a left sidebar,
    picked from two mock-ups. Every page got a `.pghead`, 38px of top margin ("the whole thing
    sits too high up"), and a shared `--headh` so the two dividing lines align.
  - The sidebar's `data through` line was deleted: it took the newest date of every source while
    three were past 30 days, reporting the best case as the general one.
  - Copy: no facts strung on `·` ("splitting sentences with dots… is exhausting to read"); one
    fact per line; sentences as sentences; warnings in a box. Eight tooltips were split onto
    lines.
  - The filing grid, in a paper-planner look: dot, ring, grey dot, judged by each statement's
    own closing day.
  - Motion, two things only: a 120ms page fade, and reduced motion honoured. Measured: page
    change fires it once, a month switch or a slider drag never.
  - The Transactions page was deleted: by category covers it. Chequing line by line, search by
    merchant and filter by account went with it, and are on the roadmap.
- **2026-09-07** — The budget is rebuilt as guilt-free spending: the old category caps had
  contradicted the money rules all along. The first version rendered a Chinese sentence from the
  data onto a card, hence `zh_` fields the page never reads. Home drops everything by month. The
  Accounts page is added, because the account list had to be assembled by hand from four files.
  Net worth by purpose and by reach on Home, after the idea of reporting the rings inside one
  net worth from Irene Zhu's 10-Year Wealth Dashboard — layered here by the cost of taking money
  out, since a Canadian RRSP is taxed rather than locked. Accumulating years: the year selector
  had never been read by the Year chart, and three years of test data showed 24 month pills on
  two rows and eighteen labels reading `Aug ’24 2024`; hence year as container, month as cursor,
  and every rolling statistic stating its window.
- **2026-09-08** — The Accounts table gets a total in the home currency, the second of the two
  places currencies are added. The import day moves to the 26th.
- **2026-09-10** — One dashboard: the investment dashboard, a second file with its own sidebar,
  becomes the Investing group. Records becomes a secondary group; Data sources is renamed
  Statements. The Updates page replaces a Rule status list that had shown one import's sentences
  as the state of things for months. Insights is absorbed. The page stops talking about itself
  ("the UI language has too much AI in it"): no first person, no provenance, no rule numbers.
  The header's pipeline strip ("Built · 3 checks ✓ · 10/12 sources fresh") becomes one sentence
  about the numbers.
- **2026-10-26** — Money in another currency stops being a page: its accounts move to Accounts,
  its funds to Holdings.
- **2026-10-27** — The whole-dashboard map: one page, one question, one kind of time. Spending
  becomes This month then Year; Investing gains Performance; Plan becomes FIRE, Drawdown & care
  and Spending baseline; Income follows the year only; every investing rule moves onto Rules.
  To do takes the waiting cards from Updates and the whole Tasks page. Home's two net-worth
  cards become one. The header's sentence becomes two dates ("no filler").
- **2026-10-28** — Words on a card: a label, one number, at most one fact; terms with a dotted
  underline and a Glossary, numbers that open their sum; no subtitles ("every word is designed").

