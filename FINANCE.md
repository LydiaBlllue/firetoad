# FINANCE.md — the money logic

> This file owns **the money logic**: how the target is computed, how each month is divided, what
> counts as income. `CLAUDE.md` owns how the work is done, `DESIGN.md` owns how the dashboard
> looks, and the user's own decisions — why these numbers, which account does what — are in
> `USER.md`. It says how each figure is worked out and states none of today's: those are in
> `dashboards/figures.md`, which `rebuild.py` writes with the page (D15, T1).

## 1. The goal: FIRE

- The target is **planning spend × 12 × 25** (the 4% rule), and progress is measured on the
  **portfolio** — the money that will be drawn down — not on net worth, which also holds
  earmarked accounts, bank cash and money abroad. Planning spend (`plan.json`
  `planBase`) is set by hand, in Settings; FIRE shows the measured average beside it, opened from
  the target, and warns past 10% of drift, but **never changes the target by itself**.
- **Where these come from.** The 25 is research; the spending figures are this tool's own.
  - Bengen, "Determining Withdrawal Rates Using Historical Data", *Journal of Financial Planning*,
    October 1994: US data from 1926, 50% stocks and 50% intermediate Treasuries, inflation-adjusted
    withdrawals, tax-deferred accounts. 4% never ran out before 33 years; 3 to 3.5% lasted 50.
  - Cooley, Hubbard and Walz (the Trinity study), *AAII Journal*, February 1998: US data, 1926–1995.
  - Pfau, "An International Perspective on Safe Withdrawal Rates", *Journal of Financial Planning*,
    December 2010: 17 countries, 30 years. 4% held in only four of them; Canada was the highest, 4.42%.
  - Anarkulova, Cederburg, O'Doherty and Sias, *Journal of Pension Economics and Finance* 24(3), 2025,
    doi:10.1017/S1474747225000010: 38 developed countries; 2.31% for a couple aged 65 accepting a 5%
    chance of running out.
  - Early Retirement Now, "The Ultimate Guide to Safe Withdrawal Rates", part 1 (2016; a blog, not a
    journal; US data from 1871): a 50/50 portfolio at 4% succeeds 95% of the time over 30 years and
    65% over 60.
  - So 25 fits a retirement of about 30 years and has no margin for a much longer one. The target
    stays × 25 until the user chooses otherwise.
  - The average of up to twelve months, and adding fixed costs to it, have no outside source:
    they are this tool's calibration of the planning figure.
- Net worth covers every account in every currency: the Canadian side plus foreign-currency
  accounts, each converted at the newest rate in `rates.json` (the Bank of Canada's daily rate;
  one the user typed for a currency the bank does not publish). A currency with no rate counts
  as nothing and D9 fails.
- The late-life care model (home care, then long-term care tiers) is data in `plan.json`
  `retirement`. Its `scenarios` and `horizon` drew the three-line trajectory until 1.0.6; nothing
  reads them now (the years to go are §1a's), and they stay in the file so its shape does not
  change.

## 1a. Years to financial independence, and the savings rate

The FIRE page opens with one answer and one lever (`savings.py`, the `SAVINGS` constant); Home
carries the answer as a card. The page opens for anyone it has a number for, a FIRE goal or not:
a target and money reaching the broker are enough (1.0.5). Financial independence is the day the money could carry you, not
the day work stops: past it, working is a choice.

- **The answer**: years until what is invested covers 25 years of the planning figure — or, with
  none set, of what is really spent — at the pace money **really reaches the broker**: the
  average of the last three full months of deposits (`WSDEP`), the plan's investing amount until
  any has been seen. What is invested today counts. n = ln((T + c/r) ÷ (P + c/r)) ÷ ln(1 + r).
- **The return** is the user's setting (§8e, `growth`): 5% a year after inflation unless
  changed — about a 60/40 portfolio's history in `returns.json` (5.2% since 1928; all stocks
  6.8%, 80/20 6.0%) and the figure the savings-rate literature assumes. The years are shown at it
  and one point either side, as a range, never one year. Coast and the drawdown read the same
  setting, so the site never grows money at two rates.
- **The reason**, under the answer: the **savings rate** = (income − spending) ÷ income, the
  ratio of the sums over the last full months — up to twelve, `skipMonths` left out, only months
  with both; fewer than three, no rate. **Income** is what work delivered: ledger rows typed
  Payroll and Other (Other carries a refund, a benefit and rent received, §2); a gift, a
  repayment, a card's cash back and the broker's own income are not in it. Pay the employer
  saves before it reaches the bank (a group RRSP, a match) is not seen, so the rate reads low for
  someone who has it. **Spending** is the month total a usual month is made of (§3a).
- **What is kept, by its job**: the money kept each month split into what is invested (the pace
  above), each saving flow with another destination (an emergency fund), and what has *no job
  yet*. More set aside than kept is said as it is.
- **The lever**: *Invest more each month*, $0 to $1,000 in steps of $50 (`more`), starting at
  what has no job yet. The chart shows what is invested growing to the target now and with the
  extra, each line named where it reaches the target. Both the years and the steps are tables
  the build writes; the page draws the lines and does no other sums.
- **Surplus each month**, on Income (2026-12-11): the same measure month by month — every whole
  month with both (`SAVINGS.months`), those of the year on the pills, and their average once
  there are three. One measure under the one word: Home's *Kept this year*, which counted every
  source of income over the year so far, is gone. The average there is the year's months and the
  rate here the last twelve, so the two agree when the twelve are all in the year. The setup's
  *Planned savings rate* is the plan's, named apart from this one, and says so.

## 2. Income: in the system

- **Payroll** is what lands in the account whose `feeds` include "Income" (`accounts.json`).
- **Income a month, as the setup drafts it** (`pay.py`, 2026-12-08), is measured from the pay
  deposits in every statement the user brings, never assumed. Each payer into each account is a
  source (the bank's description with its digits taken out). A source's usual deposit is the
  median, after any deposit more than 1.5 times the rest is set aside (a bonus, back pay: said,
  and counted in no month). How often it pays is read from the days between deposits: every week
  (52 a year), every two weeks (26 a year, told by three deposits a fortnight apart), twice a
  month (24), once a month (12). A month of income is the sum over the sources. One deposit that
  nothing followed for 45 days is a one-off and is set aside too. Where the days cannot tell
  (two deposits fourteen days apart; one deposit and less than a month of statements) the
  screen says it is not sure. It was the commonest deposit of the newest statement, doubled:
  twice the income of someone paid once a month, about 8% short for someone paid every two
  weeks, and a second job not seen. The figure is a draft of a declaration (§8b): what the user
  types is what is kept, and what actually arrived is the year by source, a fact.
- **A pay stub says what a deposit is made of** (schema 25, `parsers/paystub.py`, 2026-12-10; every register
  has the pay stub document since schema 26, `pay.stub_doc`).
  It is read for gross pay, income tax (federal and provincial together), CPP or QPP, EI, a
  pension or group RRSP, the rest of the deductions, net pay, the pay date and the pay period,
  and nothing else (never the SIN, the address or the employer). It is read only if gross less
  the deductions is net to the cent; a stub that does not add up is typed instead. It is tied
  to the payer whose deposit is its net, to the cent, within three days of its pay date, and
  then how often that payer pays is the stub's, not a guess from the days. The parts are kept
  per pay on the income flow's `pay` (§8b) with the stub they came from, or `typed`; a part not
  typed is `null`, and only a breakdown with every part is held to the sum (D34). The stub is
  filed in `archive/` like a statement (`filings.json`, T2). What the employer takes into a
  pension or RRSP before pay arrives is saving no bank row shows; it is kept, and not yet
  counted in the savings rate.
- **After the setup, pay is held to the plan each month** (`pay.drift`). A deposit within 3% of
  the plan's is the plan's. A rise equal to the stub's CPP, its EI or both, to within 1%, is the
  year's maximum paid, not a raise. The import asks, once each: when a payer's last two
  deposits are both more than 3% off; when a payer not in the plan pays twice; when a payer in
  it has paid nothing for two of its pay periods. The answers write `pay` and take-home
  (`confirm.py`); a stub added after *Add the new pay stub* fills the pay whose deposit is its
  net. A take-home with no `pay` (typed as one figure, or changed in Settings, which clears
  `pay` and says so first) is held to nothing.
- **Not income**: transfers between your own accounts; a counterparty paying you back (their
  ledger is the register document that carries `counterparty`, and D10 checks that every
  matching e-Transfer is typed Repayment); dividends and interest that stay with the broker.
- **Money from family** (a parent paying toward tuition, support sent from abroad) and other
  gifts are income, on the **Gift** line and never pay. Money that went straight into the broker
  shows in no ledger, and the export cannot say whose it was: the user declares it in `plan.json`
  `brokerGifts` (date, amount, currency, why, and `counted` when only part of the deposit was
  for the user), D29 holds each to a deposit in the export, and a US-dollar one counts at today's
  rate. **Government** money (a tax refund, the
  GST/HST credit, a benefit) is counted with Other income. Rent, a bill, cash taken
  out and a bank's fee are money out, never income: they are spending (§3a).
- Investment income (dividends, interest, stock lending, withholding tax) is the Investment line
  of the year's income on the Income page, split into those four under it, with the holdings that
  paid the dividends; every figure is the year's (2026-12-11: its own page summed every year, and
  averaged only the months that paid). It is not part of the income the savings rate is measured
  on (§1a), which is what work delivered.
- **Rewards** — a card's cash back, points turned into money — are income, on a line of their
  own in the year by source and never pay. The import files a card credit that names cash back
  or a redemption into `rewards.csv` (a fact, tagged with its statement like every row); like
  investment income, it never reaches chequing: it stays on the card.

## 3. The budget method: pay-yourself-first

- The `saving` flow to the broker in `funds.json` goes out each month in **one or more transfers**,
  before anything else is spent.
- Whether the rule held is judged on the deposits reaching the broker (`WSDEP`), because they run
  ahead of the bank statement: where the broker has a cash account in front (a chequing account
  the bank's transfers land in), the deposits into it alone, in the home currency — read from its
  own ledger once it keeps one, from the activities export for the months before (2026-12-14:
  Wealthsimple moved the cash accounts' rows out of that export) — and never the moves on from
  it into the investing accounts, which would count the same money twice (`deposits.py`).

## 3a. What spending is

**Spending is money that leaves and buys nothing you still own — whatever paid it** (2026-10-29,
for someone starting out as much as for someone who invests). A card purchase, a debit purchase, and from chequing: rent,
a bill, a payment to anyone outside the register, cash taken out, a bank's fee or interest
charged, money sent to family. Each is a row in `spending.csv`; a chequing one keeps its ledger
row too (so the chain closes) and is tagged with that account's spending tag, which every chequing
account has; D30 fails a row typed as spending that is not in `spending.csv`. **Not spending**:
money between your own accounts (one abroad included), investing, a card payment, lending, being
repaid, a loan's principal.

- **Fifteen categories in two groups** (`categories.py`, the one definition):

  | group | categories | counts for |
  |---|---|---|
  | bills | Housing, Bills | the spending FIRE is planned on; never the everyday amount |
  | everyday | Groceries, Dining, Transport, Shopping, Software & tools, Entertainment, Health, Travel, Family & gifts, Cash, Fees & interest, Other | the everyday amount, and the spending FIRE is planned on |
  
  The user may move a category to another group (`plan.json` `categoryGroups`).
- **Spending that ends before FIRE** is a mark on a category, not a kind of spending: `plan.json`
  `notInFire`, Education (tuition, books, exams, credential assessments) by default. It counts like
  any other category today, and is left out of the FIRE target.
- **A merchant is filed once and asked once.** `merchants.json` wins; a merchant it does not know
  takes the starter map's category (`setup/data/starter_merchants.json`: public chains, and words
  that name a kind of business — DENTAL, MASSAGE, PHARMACY) or Other, and is asked. A pharmacy is
  Health, a phone or internet plan Bills. A workspace filed before the fifteen categories has
  every merchant held against the map once (schema 12): a better fit is asked as a suggestion and
  nothing moves until the user confirms it.
- **A chequing row is filed by its type**: a till purchase and a payment by its payee, looked up
  like any merchant; a bill by its payee too, or Bills (a tax: Housing); rent Housing, cash Cash,
  a fee or charged interest Fees, a fee given back a negative Fees row.
- **A subscription is a mark, not a category.** A charge that repeats — one price to the cent
  in most of the months a merchant is paid, or an amount that holds month to month seven times
  in ten — is marked at build time (`categories.recurring`), whatever it bought; the
  Subscriptions page lists the marked charges. A brand seen once can never be one. A
  Rent, cash and fees are never marked.
- **A bill paid once a year is spread when months are compared.** Insurance for the year, a
  card's annual fee: one large row in one month makes that month look unusual and the others
  cheap. A merchant the user says is paid once a year (`merchants.json` `every: "year"`), or
  whose charges come back eleven to thirteen months apart within a tenth of the amount, has its
  rows marked at build time (`categories.yearly`), and every comparison between months — a
  usual month, a category's usual, the planning baseline — counts a twelfth of each in the twelve
  months from the one it was paid in. A month's own total and the year's keep it whole. Rent and
  cash are never spread.
- **A month the user says was not usual is left out of every comparison** — a move, a long trip,
  a one-off repair (`plan.json` `skipMonths`, with the reason). It still counts in its own total
  and the year's. The user leaves a closed month out, or counts it again, from its bar on Yearly spending
  (`skip_month.py`, D35); a month the tool leaves out by itself (§4a) is not theirs to count.
- **Money sent to someone nobody named** is a transfer until the user says otherwise, because a
  program cannot tell a parent from the user's own account abroad; answered with a category
  (on Monthly spending, or `confirm.py --set N=Family`) it becomes spending.

### A month adds up

Every row of spending is in exactly one part, so the parts always sum to the month's total:

> **spent = committed + everyday**

| part | what is in it | measured against |
|---|---|---|
| committed | the payments the user declared: each `committed` flow's payment that month, or its payments when it is paid every week or every two weeks (`fixed.py`) | the `committed` flows |
| everyday | everything else spent, whatever its category — a phone bill included | the `everyday` flow |

**Fixed costs are only what the user declared** (1.0.7). A category says what a
thing is, not whether it was promised: the setup's everyday figure counted every bill while the
page left the Bills category out, and a phone bill nobody declared sat in neither line of the
plan. Now the parts of a month are the lines of the plan, one for one: a declared payment is
found the way D21 proves it (the row within a dollar or one per cent of the flow, or one
payee's rows that add up to it); a flow that is an estimate across several bills is stood for
by the `bills` group's rows in its months. Anything else is everyday; to keep a bill out of
everyday, declare it. The category groups now decide only that, and colour and order.

Money that leaves and nobody has named is a transfer, outside the sum, until the user answers.

**A month as the page shows it** (1.0.7): each category is what was bought in it;
what came back is one line, *Refunds*, and the month's total is said "after $X of refunds", so a
refund never makes another category look like most of the month. A month whose statements have
not all reached its last day says which stop short and where. **A first month is a full month
only if every source with spending in it covers its first day** — a statement is taken to open
the day after the same date a month before its closing day — otherwise it is left out of every
comparison, as a user's own skipped month is, and says why (`MONTH_SKIP`).

**There is one word for each part**, and a part the month does not have is not shown.
The same words are used in the page, this file, the code and the register. A reader is never asked to learn these rules first: the page shows their own
month split, and the definitions wait behind the question mark.

- **Not sure is an answer** (1.0.5). A merchant the user cannot place is filed Other and marked
  `unsure` in `merchants.json`, so it is not asked again and can be counted apart from what was
  never asked; money moved that the user cannot place stays as the import typed it. Either way
  the question in `decisions.json` is closed with the answer *Not sure*. Nothing is guessed in
  its place: what helps the user remember (`recall.py`) is the days, the rhythm and the day's
  other charges, read from the rows — a rhythm is a fact, not a category.

## 3b. Guilt-free spending

The monthly waterfall, from `funds.json`:

1. Invest — the `saving` flow to the broker
2. Everyday — the `everyday` flow; below that line there are no categories and no caps
3. Whatever everyday is left stays where it is

These are the flows of §8b: `saving` and `everyday`. A `committed` flow — rent, a mortgage, a loan — sits above them and is paid before
anything is chosen; `income` is the whole paycheque, before it.


## 3c. Refunds

Spending is counted **net of refunds**. A refund is a fact on a card statement, so it is a row in
`spending.csv` like the purchase it gives back: dated the day it posted, in the statement it came
from, with a **negative** amount and **the purchase's category**. Every total that adds spending
rows up — the month, a category, the year, the average the planning figure is calibrated on — is
therefore after refunds without any of them knowing refunds exist.

- **A refund points at a purchase**: an earlier row on the same card at the same merchant, with
  at least that much not yet refunded. A fee or interest credit (an annual-fee rebate) has no
  merchant; it gives back a charge the card made, so it points at an earlier fee or interest row
  on that card and takes its category. D24 holds every negative row to this.
- **What points at nothing is not a refund.** Cash back is a reward, income (§2). A credit for
  a purchase made before the books begin, or one that points at nothing on the card, the import
  leaves out of spending and lists (`credit not filed`) for the user. Counting it would lower
  the spending baseline with money that was never spent.
- **A refund lands in the month it posted**, not the month of the purchase, so a category can be
  negative in a month with a large refund and nothing else. The month's total is still exact; a
  chart that stacks categories cannot stack a negative one, so it takes it off the top of the
  month's bar as a hatched band and labels the month with its net — the bars add up to the
  year's total.
- A card payment (`PAYMENT`, `THANK YOU`, a transfer in) is neither spending nor a refund.

## 4. The rhythm

- **Import day** (`profile.json` `importDay`): statements and the broker export go into
  `inbox/`, then say "update dashboards".
- Each quarter: go through Investing → Rules and Investing → Checkpoints.

## 4a. Statements that are missing, late or out of order (1.4.0)

**A missing month is a state, not an error.** The import files whatever it can, records the
stretch it does not have as a *gap*, and says so. Only a statement that cannot be right is
refused, and it holds back only itself.

Every statement filed leaves one row in `statements.csv` (facts layer): the account, the
statement tag its rows carry, the period it prints, and its opening and closing balances — a
card's previous and new balance, owed positive, as printed. The opening is the one the statement
prints, else its first row's balance before that row's amount. A batch is put in order by the
period each statement prints, never by its filename.

**An account that keeps only its balance** — a savings account, whose statement feeds no ledger —
leaves its row too (schema 30, 2026-12-30), so a month its bank sent no statement for is told from
one that is missing. The row says that and no more: such a statement is never held for a mismatch
or an overlap, since no row of it could be counted twice, and its gap leaves no month out of
comparisons, since its money in and out was never in them.

A bank's download into a ledger (CSV or OFX) leaves a row too, for the rows it adds: from its
first new row to its last, the balance before the first and after the last. It is compared like
a statement, so a statement, then a download, then a statement is continuous when the balances
meet. An OFX file is named and dated by the last day it covers (its `DTEND`), which is its
balance's day; the row still ends on its last transaction, since a statement may begin before that
day. A card's download leaves none: it prints no balance that belongs to a day. Ledger rows
with no `statements.csv` row are worked out from the rows when the next statement of that account
arrives, so a neighbour is never missed. A ledger row dated outside its statement's period is an
error (D32).

Two neighbouring statements of one account are compared, closing against opening:

| balances | dates | verdict | what happens |
|---|---|---|---|
| equal | any | **continuous** | filed. A bank that sends no statement for a month with no activity leaves equal balances either side |
| unequal | more than **7 days** apart | **gap** | both filed; the days between are a gap |
| unequal | touching or overlapping | **mismatch** | the statement being added stays in `inbox/` with its reason |

Seven days because a bank moves its closing day a day or two around a weekend. A pair with a
balance missing on either side is not compared. A statement whose period overlaps one already
filed is a mismatch too.

**A statement is in the books once** (schema 31, 2026-12-30). A statement is one account's one
period, and `update.py in_books` decides, before a row of it is planned, what the books hold of
it — a ledger and a card alike, on disk and in the same import:

| the books hold | what happens |
|---|---|
| none of its rows | recorded; one imported before whose rows are gone is recorded again |
| exactly its rows | nothing is recorded, whether it came in an earlier import or in this one |
| something else | the file stays in `inbox/` with its reason, and what is recorded stays as it is |

Two files in one import that are the same statement and do not say the same both stay in `inbox/`
until the user removes one. Amounts and the closing balance are compared, never names. A purchase
the bank printed twice is two purchases. Before a statement is saved, the rows the books would
then hold are held against the statement's own, which add up to the totals it prints; a
difference keeps that file back and says by how much. A bank's download has no period of its
own, so it is still compared row by row, with the books and with what the same import adds.

**One day can belong to two statements.** Some banks print the day one statement closes as the
day the next opens (*From June 25 to July 24*, then *From July 24 to August 25*), and a row of
that day is in either. Two periods that share only that boundary day meet there and do not
overlap; the balances decide as above — equal is continuous, unequal a mismatch — and with a
balance missing on either side the one being added is held, since nothing proves the day's rows
are not in both. A download's first new row on the books' last day is the same case.

**A gap** runs from the day after the earlier statement closes to the day before the later one
opens. It carries the balance on each side and their difference — the net of everything that
moved in it, with no rows. It is never stored: it is worked out from `statements.csv` each time
(`statements.py`), so a statement that arrives late changes it everywhere at once.

- **Months.** Every calendar month a gap touches is incomplete, unless the account keeps only its
  balance: it is left out of every
  comparison and average, the way a user's own skipped month is (`MONTH_SKIP`), and says which
  account is missing. A month's own total stays as it is.
- **Net worth** is not affected: a balance is always the newest statement's.
- **The Accounts page** lists each gap that leaves months out, with its account, its days and the
  balances either side.
- **What is missing has one answer** (`owed.py`, 2026-12-30), read by the statements to fetch
  (`fetch.py missing`, the monthly import's list) and by the Accounts page: the months after
  the last statement, each from three days past its closing day, and the months whose statement
  would have closed inside a gap. A month between two statements that meet is not missing. What is
  due after the last statement cannot be told from a month the bank sent nothing for until the
  next one arrives.
- **A question.** Each gap asks at every import (`decisions.json`) until its statement arrives:
  download it later, or it cannot be had. A question left unanswered counts as *download it later*.
  *Cannot be had* takes it off the statements to fetch and off the Accounts page; its months stay
  out of comparisons.
- **A ledger's balance chain** may jump across a gap, and only there (D1).

**A statement uploaded late** — inside a gap, or before the first one — goes where its period
puts it, and the ledger is put back in date order, each statement's rows in the order it prints
them. The gap closes if both ends meet, shrinks if one does, and splits in two if neither does;
a question about a gap that closed is answered by the statement itself. Rows already filed keep
their categories and types; the late statement's rows are categorised by what is known today.

**One statement holds back only itself.** A mismatch, an overlap, a transcription that does not
add up, or two identical files named as different documents: that file stays in `inbox/` with
its reason, and every other file, every other account and the page are written. For its account
the held statement is simply missing — the next one is filed after a gap — until it is fixed and
dropped again. The setup does the same: it finishes, and lists what it held and why. What still
stops a whole run is what would leave the books torn or needs the user first: a file nobody can
name (in the chat), a download that needs the balance the banking app shows, a broker export
with an account or a column nobody has seen.

**Every reason is said in the user's language.** The import records each reason as a key and
its values (`local-app/scripts/strings.py`); the panel and the setup say it in English or
Chinese, and the chat and the log keep the English sentence.

## 5. The tool landscape

This workspace is all of it. No budgeting app, no cloud connector; the data exists only in this
folder.

## 6. Naming

The interface and the documents do not call the dashboard a "barbell" (the strategy itself may
still be called that). The categories are fixed and English, fifteen of them (§3a).

## 7. Earmarked accounts

An account whose `role` is `set-aside` in the register is set aside for a purpose — a first
home, an emergency fund. It is outside Portfolio and outside the dry-powder denominator, whatever
it holds, and it shows "—" in the percentage column. It is one value of one axis (§8a); the
`exclude.accounts` list `rules.json` used to carry said the same thing twice and is gone since
findata schema 7.

What an account is for is the user's to say, at the setup and at any time after: the Accounts
page opens an account and offers the four purposes a user owns money for — cash on hand,
portfolio, set aside, non-financial — and `set_role.py` writes the choice (2026-12-11). It
writes `role` and the `reach` that follows from it (`scaffold.reach_for`, the interview's own
rule: set aside is spoken for, non-financial is locked, an RRSP in the portfolio costs, money
abroad stays abroad), and nothing else. Net worth does not move; the
portfolio, the money set aside and FIRE progress do, and the screen says by how much before
anything is written. The snapshots earlier updates recorded are history and keep the accounts
they had, so Portfolio does not compare today's figures with an update that measured other
accounts — the difference would be the change of purpose, not the market's — until an update
made after it (§7a). A debt has no
purpose of its own, money lent stays a loan, and a closed account is in no total — all three are
refused.

## 7a. What a gain is measured on

A gain is what an account is worth less what was put into it. A holdings file gives both, the
value and the book value, and the activities export the deposits. A portfolio account with a
typed balance, or a savings account at a bank, gives the value alone: what was put in and what
was earned cannot be told apart. So (2026-12-26, `tracked.py`):

- **Counted in full**: the portfolio, net worth, FIRE progress. Every account, however its
  balance is known.
- **The accounts with a holdings file only, on both sides of the sum**: what the market added,
  the comparison with the benchmark, the change since the previous update, and the dry-powder
  share. Returns names the accounts it leaves out. The funds abroad carry their own gain and
  count in the first of the four.

A snapshot of `investment_history.json` says which accounts it measured (`accounts`, each one's
value, and `measured`, their sum), beside the whole portfolio (`cadInv`, the FIRE line's). An
account that joins between two updates is money in, and one that leaves is money out, at its
value: a typed account whose first file arrives, one that is closed, one whose purpose changed.
None of them is a gain or a loss. An account opened at the broker between two updates joins the
same way, so what it earned before its first update is not compared.

A snapshot from before schema 29 kept only the total. Where a typed account may have been in it,
`measured` is null and the comparison starts after it.

## 8. The model: balance items and flows

> **Both halves are live**: 8a since findata schema 4, 8b since schema 5 (2026-09-10;
> `tools/migrate_3to4.py` and `tools/migrate_4to5.py` move a workspace). Nothing in this section
> is a figure.

### 8a. A balance item

Every place money sits, and every thing owed, is one row with five axes. Each total the page
shows reads exactly one axis, so a home, a mortgage, a car loan or a pension is an ordinary row
and needs no special case.

| axis | values | what reads it |
|---|---|---|
| `side` | asset · liability | net worth = Σ assets − Σ liabilities, every currency |
| `role` | grow · set-aside · buffer · owed · none | Portfolio, the number FIRE is measured on, is `grow`; net worth by purpose is one slice per role (For FIRE, Set aside, Cash — split into home and abroad —, Owed to you, Other assets); §7's earmarked accounts are `set-aside`; money lent is `owed`; `none` is only for what is not money (a home, a car) |
| `reach` | today · costs · spoken · lent · locked · abroad | the reach table: no gate; taxed on the way out; reachable but spoken for; back only as it is repaid; not liquid; across a border |
| `value` | export · statement · stated | how the balance is known: `export` from a file the broker produced, `statement` from any evidence the user dropped in — a bank statement, a screenshot of an app, a balance read off it and typed into `banks.json` or `foreign.json` — for an account a document covers, and `stated` typed by hand with an `asof`, the one value nothing can re-derive: a home, and since schema 19 any account no document covers yet — a bank account's typed balance in `banks.json`, an investment account's in the register itself (`src` none). A balance left blank is null, never 0, and is in no total until it is typed or a statement brings it |
| `against` | the asset a liability sits on | the reach table shows equity: a home less its mortgage, on the `locked` row |

- **Every balance is signed from the user's side**, in every file: what they have is positive,
  what they owe is negative. A credit card owing $500 is −500; one paid $90 past zero is +90,
  and counts as spendable cash, because the bank owes her the difference. A statement prints a
  card's balance as the amount owed; the import turns it once, when it writes the file, and
  nothing downstream turns it again.
- A home is `asset · none · locked · stated`. It counts in net worth, not in Portfolio and not in
  dry powder. On the reach cut it is "In property", net of what is secured against it;
  on the by-purpose card it is "Other assets".
- A mortgage is `liability` with `against: home`. A credit card is `liability` with no `against`.
- **Money lent** is `asset · owed · lent · stated`, kind `Lent`, one row per borrower. The user
  declares `agreed` — what the borrower owed on a date, in the loan's currency (`cur`) — and
  `names`, the names the borrower appears under on a statement. What is owed today is derived:
  the agreed amount, less every ledger row typed `Repayment` that names the borrower after that
  date, plus every row typed `Lent` that does (`loans.py`). The row's `balance` is a copy the
  import writes and D23 re-derives. It counts in net worth ("Owed to you", "Lent out"), not in
  Portfolio, not in dry powder, and a repayment is never income nor a loan spending. Settling
  a new amount with the borrower means a new `agreed`; nothing before it is counted again.
  Money out answered *I lent it* at an import (2026-12-10) makes the borrower's row the first
  time, by the name typed: owed nothing the day before the row, so the row itself is what is
  owed; the next answer with the same name adds to it. A name may be in any script.
- An account a broker export shows that is not the user's money — opened in their login for
  someone else — is not a row. It goes in the register's `notOwned` list (`id`, `whose`, `why`,
  `asof`), and every read of a broker export drops it, so it reaches no total, position or
  income figure. The setup asks; after it, an export carrying an account in neither list adds it
  as an investment (2026-12-14), and *Not my account* on the account's card moves it into
  `notOwned` (`not_mine.py`, 2026-12-16): the row and its place in the documents go, the export's
  rows stay where they are, counted nowhere.
- **An account typed by hand** (`value: "stated"`) is the same row whether the setup or the Accounts
  page wrote it (`typed_account.py`, 2026-12-26; `scaffold.typed_row` makes both), and counts from the
  day it is typed; a balance left blank is unknown, never 0. Two accounts at one bank may not share
  a name, and two whose balances sit in `banks.json` may not at any bank, since that file is joined
  by the name alone. One typed by mistake is removed, row and balance, as if never typed; only
  while no file has read it, no fund, plan line or debt points at it, and it is not money lent.
  Any other account is closed, so that its history stays. When a broker's file lists an account
  that may be a typed one — both investments, the kinds not contradicting each other — the user
  says whether it is (`add_account.broker_new`, 2026-12-27): the typed row then takes the
  broker's number and is valued by the broker's holdings, keeping its name and purpose, or a new
  account is added. Until they say, every file that lists it waits, for the two would count the
  same money twice.
- **An account the user has closed** carries `closed`, the day it stopped (written by
  `close_account.py`, and taken away again by its `--reopen`). The row is never deleted, and that
  is the difference from `notOwned`: the money was the user's, so the ledger, the filed
  statements, the earlier points of the net-worth history and every transfer to or from the
  account stay what they were — a transfer to it is still money moved between the user's own
  accounts. From that day one thing changes, asked in one place (`live.py`): **the account is in
  no total, and nothing is asked of it.** Its last balance stays on the row as the record of what
  it held and counts as 0 (a known 0, unlike a balance left blank, which is unknown); its
  statement is not listed as still to get; it is not "data gone stale"; and it does not hold back
  how far the cards count as complete, so the usual month, the baseline and the savings rate go
  on advancing. What a closed account held at the broker or abroad is taken out once, before
  any sum, where the totals are worked out (`live.holdings_in_use`, `live.foreign_in_use`): the
  files keep the rows, no total reads them, and the money abroad that net worth adds is
  `foreign.json`'s total less what closed accounts held (until 2026-12-07 it was the file's whole
  total, and closing the only account abroad stopped the rebuild). A document that carries
  several accounts ends only when every one of them is closed. **A document can also stop while its account goes on** — a card replaced by another
  product keeps its balance and prints no more statements: that is the document's `until`, the
  last month it printed one. **It is a month, not a day** (the maintainer, 2026-12-06, asked why and
  kept it): statements come one a month, so the question is which one is the last, and the last
  statement on hand says so; a day does not — a card cancelled on the 5th may or may not print
  that month's statement, and a wrong guess asks for one that never comes, for good. `closed`
  is a day because the balance counts as nothing from that day on. What is given up: the two
  ends are written in two units. The months up to it are still owed, none after; once its last
  statement is in it is not "gone stale" and holds nothing back either, and the account stays
  in every total. `live.py` answers for both (`doc_end`, and `doc_done`: its last month is filed), so the list of
  files to fetch, the page's filing grid, *Data as of* and the stale-statement note cannot
  disagree (until 2026-12-06 only the list of files read `until`). A statement or a bank's
  download that runs past the closing day is held in the inbox, alone, until the user says
  which it is, reopened or left out; one that ends on or before it is the last statement
  arriving late, and is read. A broker's export dated after the closing day that still shows the
  account at work, a position with a value or an activity after that day, is held the same way. Not allowed, and refused with the reason: a closing day earlier than the
  account's own newest data, an account a fund sits on, a plan line pays or saves into, or a
  debt is secured against, and money lent (settle the loan). D33 holds a register edited by hand
  to the same, and an `until` to being a month with nothing filed after it. What is given up: a card closed with charges after its last statement never
  reports them, and the months after count as complete without them; and closing a card that
  still owes money raises net worth by what it owed, which is what the books then say.
- Dry powder is not an axis: `rules.json` names the symbols, counted inside `grow`.
- The two cuts of net worth — by purpose, by reach — read the same rows and agree by
  construction. The assert stays, because `against` netting is new and negative equity is a real
  case.

### 8b. A flow

Every monthly line of the plan is one row with five axes. The waterfall is the flows in kind
order.

| axis | values | what reads it |
|---|---|---|
| `kind` | income · committed · saving · everyday | the waterfall, top down; §3's pay-yourself-first is `saving` placed before `everyday` |
| `amount` | per month, or `null` when never given | the waterfall; `null` counts as nothing and reads *Not set* |
| `starts` | absent, or `fire` | a flow that begins only after FIRE — rent a user will pay but does not yet — is out of this month's split and inside the planning figure |
| `until` | a date, or open | the FIRE projection drops a flow after its end — a loan paid off |
| `afterFire` | keep · drop | rent keeps, a mortgage payment drops, property tax keeps |
| `pays` | the liability it repays | the principal part is saving, not spending |
| `estimate` | absent, or `true` | one figure for several bills; D21 notes it and does not look for one payment of that size |
| `to` | `broker` (the default), a fund's key, or an account's key | pay-yourself-first counts only the broker |

- **A number never given is `null`, not 0** — take-home, the investing transfer, the everyday amount,
  `plan.json` `planBase` and `profile.json` `born`. The page says *Not set* where it would show
  one, `dashboards/figures.md` says the same, and what is a share of a missing number (the
  target, progress, the drawdown) is not drawn. A $0 that looks like a fact is the failure this
  rule exists for.
- **Unallocated** is income less every other kind. It is a hard constraint: below zero the plan
  does not hold and the page says so in red.
- **Planning spend** is still set by hand and §1's target is still planning spend × 12 × 25.
  The calibration beside it is the measured average of bills, housing and everyday spending (§3a) plus
  every committed flow marked `keep` that spending does not already show: one that starts at
  FIRE, and a repayment (`pays`). Rent or a tax paid today is in spending, so it is not added. What used to be
  `plan.json` `imputedRent` is an ordinary committed flow with `starts: "fire"`.
- **The calibration is an average, not a median.** It covers up to the last twelve usable months, so
  the big months count, which a lifetime of spending also has to pay for. It needs three months,
  and the drift warning reads it. It sets nothing.
- **A fund is the user's own** (2026-11-03). `funds.json` `funds` is a list, empty or absent
  when there are none. Each has a `key`, a `name`, the `account` (a register key, an asset) whose
  money it is a label on, and optionally a `goal`, a `by` month, a `why`, and `saved` — an amount
  and its `asof`, as the user says it. What the plan adds is a `saving` flow with `to` naming the
  fund, so it is a line of the split like any other. Nothing is moved into a fund and no
  statement can say what is in one, so `saved` is never advanced by the page: *At this pace* is
  `saved` plus that flow from `asof`, and the user restates `saved` when it changes. A month's
  leftover goes to no fund by itself. D13 fails a fund on an account the register does not have
  or on a liability, and a saving flow whose `to` is no fund and no account, and warns when what
  is set aside on one account is more than it holds.
- **A committed flow is declared, not observed.** D21 matches each one paid today against the
  ledgers the way the investing transfers are matched against the broker's activities — a
  payment of that size in the two whole months before the newest ledger date, or one paid every
  week or every two weeks that comes to it over a year (`fixed.in_parts`) — and reports an
  unmatched one.

### 8c. What is deliberately simplified

- **Principal and interest.** Without the loan's own ledger the split is unknown, so a payment
  with `pays` is counted whole as committed.
  Estimating an amortization table would be guessing; bringing the loan statement in as a ledger
  is the honest fix, and it belongs with the parsers.
- **A `stated` value has no evidence behind it.** It is the only number in the workspace nothing
  can re-derive, so it gets its own staleness rule — a home is not stale at thirty days, a car
  is — and FIRE progress stays on Portfolio, which never contains one.
- **`role` is this tool's own vocabulary.** A user who does not earmark money uses `grow`,
  `buffer` and `none`, and the by-purpose card simply has fewer slices.

Mapping today's `feeds` onto the axes: Portfolio → asset · grow · today (registered retirement
accounts: costs); Earmarked → asset · set-aside · spoken; Bank cash → asset · buffer · today;
Debts → liability; a foreign-currency account → asset · abroad, role per account.

### 8d. The FIRE goal and card interest (1.0.1)

- **The FIRE goal is a declaration**: `plan.json` `fire` `{goal, asked}`. Setup asks once, in plain
  words, whether retiring early is something they are working toward; skipped leaves it out. It
  changes by saying so. Never answered reads as yes for someone with money invested, so no page
  an investor had disappears, and as no otherwise; the next import asks once.
- **The page measures no emergency fund.** Counting every account that could be spent today
  counted next month's rent as an emergency fund. Money saved toward one is a saving flow in the
  plan (§8b), like any other goal. A debt's `due` (`now` · `later`, `debts.py`) stays in the
  register, checked by D19, for when debts are modelled; nothing on the page reads it today.
- **Card interest** is a fact, never a verdict: the Interest total each card statement prints,
  which the card parsers already read to reconcile, kept one row per statement in
  `card_interest.csv` (0.00 included). Never read off a merchant name. The first import after
  1.0.1 reads it out of every card statement already in `archive/`. It stays spending where the
  statement lists it as a row; the file only says how much was interest. Shown only when there is
  some: Home's first fill card (the last 12 months, split by card), a line in Yearly spending's *What
  stands out*.
  No rate is read, and the page never says what to do.
- **Government pensions** in the drawdown: `plan.json` `retirement.pensions`, each
  `{name, monthly, from, asof}` — CPP and OAS as the user gives them, in today's dollars, said by
  the user and never estimated here: CPP from their My Service Canada estimate, OAS from their
  years in Canada after 18. Asked at setup, and four rows of Settings (§8e: `cppFrom`, `cpp`,
  `oasFrom`, `oas`) change them later. A `source` label written before 2026-12-10 is still shown;
  without one the page names the source by the pension. A monthly of 0 is not counted. From
  the age each starts they pay part of what is taken out (spending and care), so the portfolio
  takes only the rest; a pension that starts before the drawdown does not add to the pot. The FIRE
  target is unchanged: it still has to carry the years before the pensions start.
- **When the money runs out** in the drawdown (1.0.5): the portfolio stays at nothing from that
  month on — it is not a loan, and the plan assumes no borrowing. What it could not pay after
  that is the **shortfall**: spending and care, less any pensions, month by month to the plan's
  last year, added up in today's money. A plain sum: no interest, and no word on where the money
  would come from. If the money runs out before care begins there is no "extra needed for care"
  to state, only the age it ran out; the shortfall carries the rest.

### 8e. The user's settings (1.0.5)

Some numbers are no statement's to state: what a
month is planned to cost, what goes to the broker, the day of the import. They are declarations,
and `settings.py` is the one table of them — each row a key, where the value already lives in
`findata/register/`, its kind, its legal range and, where one exists, a default.

- **One value, in the data.** The page is handed the table with each value (`SETTINGS`). What a
  setting is changed to is written to the register, never kept in the browser: a number that
  lived only on one screen was a second source nothing else could read.
- **Changed as it is made.** There is no draft and no save button. The page recomputes at once
  and hands the value to the local app, which writes it through `setting.py` — the same script a
  chat calls — under the one lock, rebuilds, and runs the money checks. The day goes beside it in
  `plan.json` `changed`. A row with a default can go back to it.
- **Shown, not kept, in the demo.** The live demo has no app to write for it, so a change is
  shown and not kept, and the page says so. A page opened from disk is not drawn at all
  (DESIGN.md §4).
- **A sum is not one number.** A plan figure made of several flows (two paycheques) is shown and
  not editable as one: which line a new total would change is the user's to say.
- D31 holds every stored value to the table's range.
- The rows: the import day, planning spend, the return after inflation
  (`growth`, §1a), the monthly costs that start once work stops (`laterCosts`, 2026-12-10: the
  committed flow with `starts: "fire"`, §8b; a first value makes the row the setup makes), take-home
  pay, what goes to the broker, the everyday amount; and, after FIRE,
  the two government pensions as four rows (2026-12-10) — the age CPP starts (60–70) and what it
  pays a month from then, the same for OAS (65–70). The age comes first because the amount
  follows from it. They live in `plan.json` `retirement.pensions` (§8d); a new amount drops the
  entry's old `source` label and dates it `asof`.
