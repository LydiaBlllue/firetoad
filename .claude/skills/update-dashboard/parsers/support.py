"""support.py — which banks' files the tool reads, in one place.

docs/banks.md and docs/zh/banks.md are written from this table by `tools/banks.py`, and
check_design's S9 fails when either differs from what it would write: a bank marked confirmed
here is confirmed there, and nowhere else says otherwise (2026-11-04).

`status`:
  confirmed    read here from a real file of that bank, and it reconciled
  expected     a standard format the bank offers; not yet seen from this bank
  unconfirmed  a layout taken from others' descriptions; not yet seen from this bank
  no           offered by the bank but not read, and why

A CSV map's `verified` flag in csv_bank.PROFILES has to agree with its row here (S9 checks it).
"""
import re

FORMATS = {
    "pdf": {"en": "PDF statement", "zh": "PDF 对账单", "fr": "Relevé PDF"},
    "ofx": {"en": "OFX / QFX download", "zh": "OFX / QFX 下载", "fr": "Téléchargement OFX / QFX"},
    "csv": {"en": "CSV download", "zh": "CSV 下载", "fr": "Téléchargement CSV"},
    "holdings": {"en": "Holdings export (CSV)", "zh": "持仓导出（CSV）", "fr": "Exportation des placements (CSV)"},
    "activities": {"en": "Activities export (CSV)", "zh": "交易记录导出（CSV）", "fr": "Exportation des activités (CSV)"},
    "ibkr": {"en": "Activity statement (CSV)", "zh": "活动报表（CSV）", "fr": "Relevé d’activité (CSV)"},
}

STATUS = {
    "confirmed": {"en": "✓ Confirmed on a real file", "zh": "✓ 已用真实文件确认", "fr": "✓ Confirmé sur un vrai fichier"},
    "expected": {"en": "Expected to work (a standard format), not yet seen", "zh": "应该可用（标准格式），还没见过真实文件", "fr": "Devrait fonctionner (format standard), pas encore vérifié"},
    "unconfirmed": {"en": "Layout from others' descriptions, not yet seen", "zh": "格式来自他人描述，还没见过真实文件", "fr": "Disposition tirée de descriptions d’autres utilisateurs, pas encore vérifiée"},
    "no": {"en": "✗ Not read", "zh": "✗ 不读取", "fr": "✗ Non lu"},
}

# bank, accounts, format, status, csv profile (when a CSV map exists), how to get it, a note — each {language: text}
SUPPORT = [
    {"bank": "RBC", "accounts": {"en": "Chequing, savings, Visa", "zh": "支票、储蓄、Visa", "fr": "Chèques, épargne, Visa"}, "format": "pdf", "status": "confirmed",
     "how": {"en": "Online Banking → Statements, one PDF per account a month", "zh": "网银 → Statements，每个账户每月一份 PDF", "fr": "Services bancaires en ligne → Statements, un PDF par compte et par mois"},
     "note": {"en": "Reconciled to the totals each statement prints. The best choice for chequing: it names who sent an e-Transfer.",
              "zh": "按每份对账单印的合计核对。支票账户最好用这个：它写着 e-Transfer 是谁转的。", "fr": "Rapproché des totaux imprimés sur chaque relevé. Le meilleur choix pour le compte chèques : il indique qui a envoyé chaque virement Interac."}},
    {"bank": "RBC", "accounts": {"en": "Chequing, savings, Visa", "zh": "支票、储蓄、Visa", "fr": "Chèques, épargne, Visa"}, "format": "ofx", "status": "confirmed",
     "how": {"en": "Account Services → Download Transactions → Money, a date range, all accounts in one file",
             "zh": "Account Services → Download Transactions → Money，选日期范围，所有账户一个文件", "fr": "Account Services → Download Transactions → Money, une plage de dates, tous les comptes dans un seul fichier"},
     "note": {"en": "Checks itself against the bank's balance. It does not name who sent an e-Transfer, so each one is asked.",
              "zh": "按银行给的余额自己核对。不写 e-Transfer 是谁转的，所以每笔都要问。", "fr": "Se vérifie lui-même par rapport au solde de la banque. Il n’indique pas qui a envoyé un virement Interac ; la question est donc posée pour chacun."}},
    {"bank": "RBC", "accounts": {"en": "Chequing, savings, Visa", "zh": "支票、储蓄、Visa", "fr": "Chèques, épargne, Visa"}, "format": "csv", "status": "confirmed", "profile": "rbc",
     "how": {"en": "Download Transactions → Comma Delimited", "zh": "Download Transactions → Comma Delimited", "fr": "Download Transactions → Comma Delimited"},
     "note": {"en": "No balance in the file: the balance your app shows is asked each month. Prefer OFX.",
              "zh": "文件里没有余额：每月要报一次 app 上的余额。优先用 OFX。", "fr": "Aucun solde dans le fichier : le solde affiché dans votre application est demandé chaque mois. Préférez l’OFX."}},
    {"bank": "BMO", "accounts": {"en": "Chequing, savings, Mastercard", "zh": "支票、储蓄、Mastercard", "fr": "Chèques, épargne, Mastercard"}, "format": "pdf", "status": "confirmed",
     "how": {"en": "Online Banking → Statements", "zh": "网银 → Statements", "fr": "Services bancaires en ligne → Statements"},
     "note": {"en": "From October 2026 chequing and savings come as one statement.", "zh": "2026年10月起支票和储蓄合成一份对账单。", "fr": "À partir d’octobre 2026, le compte chèques et le compte d’épargne sont réunis dans un seul relevé."}},
    {"bank": "BMO", "accounts": {"en": "Chequing, savings, US-dollar accounts", "zh": "支票、储蓄、美元账户", "fr": "Chèques, épargne, comptes en dollars américains"}, "format": "ofx", "status": "confirmed",
     "how": {"en": "Account → Transactions → Download → .ofx format, between two dates (two months at most)",
             "zh": "账户 → Transactions → Download → .ofx 格式，选两个日期之间（最多两个月）", "fr": "Compte → Transactions → Download → format .ofx, entre deux dates (deux mois au plus)"},
     "note": {"en": "Checks itself against the bank's balance. The first time, setup asks which account each id in the file is.",
              "zh": "按银行给的余额自己核对。第一次 setup 会问文件里每个编号对应哪个账户。", "fr": "Se vérifie lui-même par rapport au solde de la banque. La première fois, la configuration demande à quel compte correspond chaque identifiant du fichier."}},
    {"bank": "BMO", "accounts": {"en": "Mastercard", "zh": "Mastercard", "fr": "Mastercard"}, "format": "ofx", "status": "expected",
     "how": {"en": "A separate download, from the card's own page → Download → .ofx format",
             "zh": "单独下载：信用卡自己的页面 → Download → .ofx 格式", "fr": "Un téléchargement distinct, depuis la page de la carte → Download → format .ofx"}, "note": {"en": "", "zh": ""}},
    {"bank": "BMO", "accounts": {"en": "Chequing, savings, US-dollar accounts", "zh": "支票、储蓄、美元账户", "fr": "Chèques, épargne, comptes en dollars américains"}, "format": "csv", "status": "confirmed",
     "profile": "bmo",
     "how": {"en": "Account → Transactions → Download → .csv format, one account at a time", "zh": "账户 → Transactions → Download → .csv 格式，一次只下一个账户", "fr": "Compte → Transactions → Download → format .csv, un compte à la fois"},
     "note": {"en": "The file has a section for every account and nothing saying which is which, so a file with rows for "
              "more than one is refused. No balance in it: the balance your app shows is asked. Prefer OFX.",
              "zh": "文件里每个账户占一段，却没写哪段是哪个账户，所以有几个账户的文件会被拒。文件里也没有余额，"
              "要报一次 app 上的余额。优先用 OFX。", "fr": "Le fichier comporte une section par compte sans indiquer laquelle correspond à quel compte ; un fichier qui contient des lignes pour plus d’un compte est donc refusé. Il ne contient aucun solde : le solde affiché dans votre application est demandé. Préférez l’OFX."}},
    {"bank": "BMO", "accounts": {"en": "Mastercard", "zh": "Mastercard", "fr": "Mastercard"}, "format": "csv", "status": "confirmed", "profile": "bmo_card",
     "how": {"en": "A separate download, from the card's own page → Download → .csv format",
             "zh": "单独下载：信用卡自己的页面 → Download → .csv 格式", "fr": "Un téléchargement distinct, depuis la page de la carte → Download → format .csv"},
     "note": {"en": "No balance in it: the balance your app shows is asked.", "zh": "文件里没有余额，要报一次 app 上的余额。", "fr": "Il ne contient aucun solde : le solde affiché dans votre application est demandé."}},
    {"bank": "TD", "accounts": {"en": "Chequing, US-dollar chequing", "zh": "支票、美元支票", "fr": "Chèques, chèques en dollars américains"}, "format": "ofx", "status": "confirmed",
     "how": {"en": "EasyWeb → Download transactions → Quicken or Money", "zh": "EasyWeb → Download transactions → Quicken 或 Money", "fr": "EasyWeb → Download transactions → Quicken ou Money"},
     "note": {"en": "Carries the account's currency and TD's own balance.", "zh": "文件里有币种和 TD 自己的余额。", "fr": "Contient la devise du compte et le solde établi par TD."}},
    {"bank": "TD", "accounts": {"en": "Savings, Visa", "zh": "储蓄、Visa", "fr": "Épargne, Visa"}, "format": "ofx", "status": "expected",
     "how": {"en": "EasyWeb → Download transactions → Quicken or Money", "zh": "EasyWeb → Download transactions → Quicken 或 Money", "fr": "EasyWeb → Download transactions → Quicken ou Money"}, "note": {"en": "", "zh": ""}},
    {"bank": "TD", "accounts": {"en": "Chequing", "zh": "支票", "fr": "Chèques"}, "format": "csv", "status": "confirmed", "profile": "td",
     "how": {"en": "EasyWeb → Download transactions → Spreadsheet (accountactivity.csv)", "zh": "EasyWeb → Download transactions → Spreadsheet（accountactivity.csv）", "fr": "EasyWeb → Download transactions → Spreadsheet (accountactivity.csv)"},
     "note": {"en": "Has a balance column, checked row by row. No currency in it: a US-dollar account is asked. Prefer OFX.",
              "zh": "有余额列，逐行核对。文件里没有币种：美元账户会问一次。优先用 OFX。", "fr": "Comporte une colonne de solde, vérifiée ligne par ligne. Aucune devise n’y figure : la question est posée pour un compte en dollars américains. Préférez l’OFX."}},
    {"bank": "TD", "accounts": {"en": "Visa", "zh": "Visa", "fr": "Visa"}, "format": "csv", "status": "unconfirmed",
     "how": {"en": "EasyWeb → the card → Download transactions → Spreadsheet", "zh": "EasyWeb → 信用卡 → Download transactions → Spreadsheet", "fr": "EasyWeb → la carte → Download transactions → Spreadsheet"},
     "note": {"en": "Same columns as chequing by report, dates MM/DD/YYYY; no real file read yet.", "zh": "据说和支票同样的列，日期是 MM/DD/YYYY；还没读过真实文件。", "fr": "Mêmes colonnes que pour le compte chèques selon les témoignages, dates au format MM/JJ/AAAA ; aucun vrai fichier lu jusqu’ici."}},
    {"bank": "Scotiabank", "accounts": {"en": "Chequing, savings, credit cards", "zh": "支票、储蓄、信用卡", "fr": "Chèques, épargne, cartes de crédit"}, "format": "ofx", "status": "expected",
     "how": {"en": "Online banking → the account → Download → Quicken (QFX)", "zh": "网银 → 账户 → Download → Quicken（QFX）", "fr": "Services bancaires en ligne → le compte → Download → Quicken (QFX)"}, "note": {"en": "", "zh": ""}},
    {"bank": "Scotiabank", "accounts": {"en": "Chequing, savings, credit cards", "zh": "支票、储蓄、信用卡", "fr": "Chèques, épargne, cartes de crédit"}, "format": "csv", "status": "unconfirmed", "profile": "scotia",
     "how": {"en": "Online banking → the account → Download → CSV", "zh": "网银 → 账户 → Download → CSV", "fr": "Services bancaires en ligne → le compte → Download → CSV"},
     "note": {"en": "A download stops at 100 rows: get one statement period at a time.", "zh": "一次最多下载 100 行：按账单期分次下载。", "fr": "Un téléchargement s’arrête à 100 lignes : téléchargez une période de relevé à la fois."}},
    {"bank": "CIBC", "accounts": {"en": "Chequing, savings, credit cards", "zh": "支票、储蓄、信用卡", "fr": "Chèques, épargne, cartes de crédit"}, "format": "ofx", "status": "expected",
     "how": {"en": "Online banking → Download Transactions → Quicken or Money", "zh": "网银 → Download Transactions → Quicken 或 Money", "fr": "Services bancaires en ligne → Download Transactions → Quicken ou Money"}, "note": {"en": "", "zh": ""}},
    {"bank": "CIBC", "accounts": {"en": "Chequing, savings, credit cards", "zh": "支票、储蓄、信用卡", "fr": "Chèques, épargne, cartes de crédit"}, "format": "csv", "status": "unconfirmed", "profile": "cibc",
     "how": {"en": "Online banking → Download Transactions → spreadsheet", "zh": "网银 → Download Transactions → spreadsheet", "fr": "Services bancaires en ligne → Download Transactions → spreadsheet"}, "note": {"en": "", "zh": ""}},
    {"bank": "Tangerine", "accounts": {"en": "Chequing, savings, credit card", "zh": "支票、储蓄、信用卡", "fr": "Chèques, épargne, carte de crédit"}, "format": "ofx", "status": "expected",
     "how": {"en": "Website (not the app) → the account → Download → QFX or Money", "zh": "网页版（不是 app）→ 账户 → Download → QFX 或 Money", "fr": "Site Web (pas l’application) → le compte → Download → QFX ou Money"}, "note": {"en": "", "zh": ""}},
    {"bank": "Tangerine", "accounts": {"en": "Chequing, savings, credit card", "zh": "支票、储蓄、信用卡", "fr": "Chèques, épargne, carte de crédit"}, "format": "csv", "status": "unconfirmed", "profile": "tangerine",
     "how": {"en": "Website → the account → Download → CSV", "zh": "网页版 → 账户 → Download → CSV", "fr": "Site Web → le compte → Download → CSV"}, "note": {"en": "", "zh": ""}},
    {"bank": "Simplii", "accounts": {"en": "Chequing, savings", "zh": "支票、储蓄", "fr": "Chèques, épargne"}, "format": "csv", "status": "unconfirmed", "profile": "simplii",
     "how": {"en": "Online banking → Download → CSV", "zh": "网银 → Download → CSV", "fr": "Services bancaires en ligne → Download → CSV"},
     "note": {"en": "Its QFX download has been reported not to open in other programs.", "zh": "有人反映它的 QFX 在别的软件里打不开。", "fr": "Selon certains témoignages, son téléchargement QFX ne s’ouvre pas dans d’autres logiciels."}},
    {"bank": "EQ Bank", "accounts": {"en": "Savings", "zh": "储蓄", "fr": "Épargne"}, "format": "csv", "status": "unconfirmed",
     "how": {"en": "The account's transactions → the download arrow", "zh": "账户交易页 → 下载箭头", "fr": "Opérations du compte → la flèche de téléchargement"},
     "note": {"en": "Nothing describes its columns: setup reads the first lines with you and maps them.",
              "zh": "查不到它的列格式：setup 会和你一起看前几行，再起草对应表。", "fr": "Aucune description de ses colonnes n’est disponible : la configuration lit les premières lignes avec vous et établit la correspondance."}},
    {"bank": "Any other bank", "accounts": {"en": "—", "zh": "—", "fr": "—"}, "format": "ofx", "status": "expected",
     "how": {"en": "The Money or Quicken choice in online banking", "zh": "网银下载里的 Money 或 Quicken", "fr": "Le choix Money ou Quicken dans les services bancaires en ligne"},
     "note": {"en": "OFX is one standard; a file that does not check itself against its balance is refused, never guessed.",
              "zh": "OFX 是统一标准；对不上自己余额的文件会被拒，不会去猜。", "fr": "L’OFX est une norme commune ; un fichier qui ne concorde pas avec son propre solde est refusé, jamais deviné."}},
    {"bank": "Wealthsimple", "accounts": {"en": "TFSA, RRSP, FHSA, non-registered, crypto", "zh": "TFSA、RRSP、FHSA、非注册、加密", "fr": "CELI, REER, CELIAPP, non enregistré, cryptomonnaie"}, "format": "holdings", "status": "confirmed",
     "how": {"en": "In the app: the holdings report, as CSV", "zh": "在 App 里导出持仓报告（CSV）", "fr": "Dans l’application : le rapport des placements, en CSV"},
     "note": {"en": "What each account holds today, at today's prices.", "zh": "每个账户现在持有什么、按今天的价格值多少。", "fr": "Ce que chaque compte détient aujourd’hui, aux cours du jour."}},
    {"bank": "Wealthsimple", "accounts": {"en": "TFSA, RRSP, FHSA, non-registered, crypto", "zh": "TFSA、RRSP、FHSA、非注册、加密", "fr": "CELI, REER, CELIAPP, non enregistré, cryptomonnaie"}, "format": "activities", "status": "confirmed",
     "how": {"en": "In the app: the activities export, as CSV, a date range", "zh": "在 App 里导出交易记录（CSV），选日期范围", "fr": "Dans l’application : l’exportation des activités, en CSV, pour une plage de dates"},
     "note": {"en": "Deposits, buys, sells and dividends; the exchange rate is taken from it too.",
              "zh": "存入、买入、卖出和分红；汇率也从这里取。", "fr": "Dépôts, achats, ventes et dividendes ; le taux de change en est aussi tiré."}},
    {"bank": "Wealthsimple", "accounts": {"en": "Chequing, US-dollar chequing", "zh": "支票账户、美元支票账户", "fr": "Compte chèques, compte chèques en dollars américains"}, "format": "csv", "status": "confirmed", "profile": "wealthsimple_cash",
     "how": {"en": "In the app: the cash account's activity, as CSV", "zh": "在 App 里导出现金账户的交易记录（CSV）", "fr": "Dans l’application : les activités du compte d’encaisse, en CSV"},
     "note": {"en": "Every cash account in one file; a card purchase is spending, a failed transfer is left out. No balance in it: the app's is asked.",
              "zh": "所有现金账户在同一个文件里；刷卡消费算支出，失败的转账不算。文件里没有余额，会问你 App 上显示的余额。",
              "fr": "Tous les comptes d’encaisse dans un seul fichier ; un achat par carte est une dépense, un virement échoué est écarté. Aucun solde : celui de l’application est demandé."}},
    {"bank": "Wealthsimple", "accounts": {"en": "Credit card", "zh": "信用卡", "fr": "Carte de crédit"}, "format": "csv", "status": "no", "profile": "wealthsimple_card",
     "how": {"en": "In the app: the credit card's activity, as CSV", "zh": "在 App 里导出信用卡交易记录（CSV）", "fr": "Dans l’application : les activités de la carte de crédit, en CSV"},
     "note": {"en": "Recognised, not read yet: no file with a transaction in it has been seen. An empty one is said to be empty.",
              "zh": "能认出，但还不读：还没见过有交易的文件。空文件会直接说明里面没有交易。",
              "fr": "Reconnu, pas encore lu : aucun fichier contenant une opération n’a encore été vu. Un fichier vide est signalé comme vide."}},
    {"bank": "Interactive Brokers", "accounts": {"en": "Individual, TFSA, RRSP", "zh": "个人账户、TFSA、RRSP", "fr": "Individuel, CELI, REER"}, "format": "ibkr", "status": "unconfirmed",
     "how": {"en": "Portal → Performance & Reports → Statements → Activity → the month → CSV → Download",
             "zh": "网页版 → Performance & Reports → Statements → Activity → 选那个月 → CSV → Download",
             "fr": "Portail → Performance & Reports → Statements → Activity → le mois → CSV → Download"},
     "note": {"en": "One file per account for holdings and every movement of money; it is checked against the sums it prints. "
                    "Read on a real statement of an account holding cash; positions, trades and dividends are read from IBKR's guide and not yet seen.",
              "zh": "每个账户一个文件，持仓和每笔资金变动都在里面；会对上它自己印的合计。已用一份只有现金的真实报表读过；持仓、买卖、分红按 IBKR 的说明读，还没见过真实文件。",
              "fr": "Un fichier par compte, pour les placements et chaque mouvement d’argent ; il est vérifié par rapport aux totaux qu’il imprime. "
                    "Lu sur un vrai relevé d’un compte ne détenant que des liquidités ; positions, opérations et dividendes lus d’après le guide d’IBKR, pas encore vus."}},
]

# Every bank and broker the page names, in its order, with the one way to start. A broker with no
# row in SUPPORT has no reader yet; the page still names it, so a user can see that it was looked at.
INSTITUTIONS = [
    ("RBC", "bank", {"en": "**OFX**: one download carries every account. If you receive many e-Transfers, use the PDF statement "
                     "for chequing instead: it names who sent each one, so nothing has to be asked.",
                     "zh": "**OFX**：一次下载包含所有账户。如果你常收 e-Transfer，支票账户改用 PDF 对账单："
                     "它写着每笔是谁转的，就不用一笔笔回答。"}),
    ("BMO", "bank", {"en": "**OFX** for chequing, savings and US-dollar accounts, in one download. The Mastercard is a separate "
                     "download from the card's own page: the **CSV** (it asks the balance your app shows) or the **PDF "
                     "statement** (it asks nothing).",
                     "zh": "支票、储蓄、美元账户用 **OFX**，一次下完。Mastercard 要在信用卡自己的页面单独下载："
                     "用 **CSV**（要报一次 app 上的余额）或 **PDF 对账单**（什么都不用报）。"}),
    ("TD", "bank", {"en": "**OFX** first; the CSV if the OFX will not read.", "zh": "先用 **OFX**；读不了再用 CSV。"}),
    ("Scotiabank", "bank", {"en": "**OFX** first; the CSV if the OFX will not read.", "zh": "先用 **OFX**；读不了再用 CSV。"}),
    ("CIBC", "bank", {"en": "**OFX** first; the CSV if the OFX will not read.", "zh": "先用 **OFX**；读不了再用 CSV。"}),
    ("Tangerine", "bank", {"en": "**OFX**, from the website rather than the app; the CSV if it will not read.",
                           "zh": "用网页版下载 **OFX**（app 里没有）；读不了再用 CSV。"}),
    ("Simplii", "bank", {"en": "**CSV**.", "zh": "**CSV**。"}),
    ("EQ Bank", "bank", {"en": "**CSV**; the first time, setup reads its columns with you.", "zh": "**CSV**；第一次 setup 会和你一起认它的列。"}),
    ("Any other bank", "bank", {"en": "**OFX**, if online banking offers a Money or Quicken download. If not, the **PDF statement**: "
                                "Claude reads it by hand.",
                                "zh": "网银里有 Money 或 Quicken 下载，就用 **OFX**。没有的话用 **PDF 对账单**，由 Claude 手读。"}),
    ("Wealthsimple", "broker", {"en": "**The CSV exports** each month: holdings and activities and, with a cash account, its own "
                                "activity download, whose balance is asked from the app.",
                                "zh": "每月导出 **CSV**：持仓、交易记录；有现金账户的，再导出它自己的交易记录，余额按 App 上显示的填。"}),
    ("Interactive Brokers", "broker", {"en": "**The Activity Statement as CSV** each month, one per account: holdings and every movement "
                                       "of money are in it, and nothing has to be set up in IBKR first.",
                                       "zh": "每月下载 **Activity Statement（CSV）**，每个账户一份：持仓和每笔资金变动都在里面，不用先在 IBKR 里做任何设置。"}),
]
OTHER_BROKERS = ["Questrade", "RBC Direct Investing", "TD Direct Investing", "BMO InvestorLine",
                 "CIBC Investor's Edge", "Scotia iTRADE", "National Bank Direct Brokerage", "Qtrade", "Any other broker"]
BALANCE_ONLY = {"en": "No reader yet. **Balance only**: once a month, tell Claude the account's total from the app or website. "
                "It counts in net worth; the Investing pages do not show what it holds.",
                "zh": "还没有读取方式。**只记余额**：每月从 App 或网站看一次账户总值，告诉 Claude。"
                "它算进净资产，但投资页面看不到它持有什么。"}
INSTITUTIONS += [(b, "broker", BALANCE_ONLY) for b in OTHER_BROKERS]

TITLE = {"en": "Supported banks and brokers", "zh": "支持的银行和券商"}
INTRO = {"en": "Which files FIRE Toad reads, institution by institution. Every file has to reconcile before it is "
    "let in: a statement to the totals it prints, an OFX download to the bank's own balance, a CSV to "
    "its balances or to the balance your app shows.",
    "zh": "FIRE蛙 能读哪些银行、券商的哪些文件。每个文件都要先核对通过才收进来：对账单要对上它印的合计，"
    "OFX 要对上银行给的余额，CSV 要对上文件里的余额或 app 上的余额。"}
GUIDE_HEAD = {"en": "Which to use", "zh": "用哪种"}
GUIDE = {"en": ["**OFX / QFX** — the first choice. One download carries every account at the bank, for the dates you pick, "
     "and it checks itself against the bank's balance.",
     "**PDF statement** — the most complete: it names who sent an e-Transfer and prints totals to check against. "
     "But it is one file per account a month.",
     "**CSV** — the last choice. Most carry no balance, so the balance your app shows is asked each month.",
     "**Balance only** — when none of these can be read: the total from the app, once a month. It counts in net "
     "worth, with no transactions behind it.",
     "Whatever you download, pick a **date range**, never \"since last download\": the bank moves that mark every "
     "time you download."],
    "zh": ["**OFX / QFX**：首选。一次下载包含这家银行所有账户，日期自己选，还会自己对上银行的余额。",
     "**PDF 对账单**：信息最全，写着 e-Transfer 是谁转的，印着合计可以核对。但每个账户每月一份。",
     "**CSV**：最后选。多数文件没有余额，每月要报一次 app 上的余额。",
     "**只记余额**：以上都读不了的时候，每月报一次 app 上的总数。算进净资产，但没有交易明细。",
     "不管下载哪种，都选**日期范围**，不要选「上次下载以来」：每下载一次，银行都会改这个标记。"]}
NOTE = {"en": "This page is written from the tool's own table (`parsers/support.py`); a status changes only "
        "when a real file has been read.",
        "zh": "这一页由工具自己的表（`parsers/support.py`）生成；只有读过真实文件，状态才会改。"}


MARK = {"confirmed": "✓", "expected": "○", "unconfirmed": "○", "no": "✗"}
LEGEND = {"en": "✓ read here from a real file and reconciled · ○ should work, not yet confirmed on a real "
          "file · ✗ not read · — no reader here (a PDF statement can still be read by Claude, by hand)",
          "zh": "✓ 已用真实文件读过并核对通过 · ○ 应该可用，还没用真实文件确认 · ✗ 不读取 · "
          "— 没有现成的读取方式（PDF 对账单仍可由 Claude 手读）"}
# an institution's name where a language calls it something else, and the punctuation each writes
NAMES = {"zh": {"Any other bank": "其他银行", "Any other broker": "其他券商"},
         "fr": {"Any other bank": "Toute autre banque", "Any other broker": "Tout autre courtier"}}
PUNCT = {"en": (": ", " (", ")"), "zh": ("：", "（", "）"), "fr": ("\u00a0: ", " (", ")")}
TABLES = {
    "bank": (("pdf", "ofx", "csv"), {"en": ("Bank", "PDF statement", "OFX / QFX", "CSV"), "zh": ("银行", "PDF 对账单", "OFX / QFX", "CSV")},
             {"en": "Banks", "zh": "银行"}, {"en": "Banks: how to download each", "zh": "银行：每种怎么下载"}),
    "broker": (("holdings", "activities", "ibkr"), {"en": ("Broker", "Holdings export", "Activities export", "Activity statement"),
                                                    "zh": ("券商", "持仓导出", "交易记录导出", "活动报表")},
               {"en": "Brokers", "zh": "券商"}, {"en": "Brokers: how to export", "zh": "券商：怎么导出"}),
}
RECOMMEND = {"en": "Recommended", "zh": "推荐"}


def slug(text):
    """The anchor GitHub gives a heading: lower case, punctuation dropped, spaces to hyphens."""
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def render(lang):
    """How to choose, then a grid per kind of institution (a mark per kind of file, each name a link to
    its own section), then each institution's recommendation and its files' how and why."""
    i = lang if lang in TITLE else "en"
    colon, op, cl = PUNCT.get(i, PUNCT["en"])
    name = lambda b: NAMES.get(i, {}).get(b, b)

    def cell(rows):
        if not rows:
            return "—"
        if len({r["status"] for r in rows}) == 1:
            return MARK[rows[0]["status"]]
        # one bank, one kind of file, a different answer per account (BMO's card has not been seen)
        return " · ".join(f"{MARK[r['status']]} {r['accounts'][i]}" for r in rows)

    lines = [f"# {TITLE[i]}", "", INTRO[i], "", f"## {GUIDE_HEAD[i]}", ""]
    lines += [f"{n}. {g}" for n, g in enumerate(GUIDE[i], 1)]
    for kind, (cols, head, title, _) in TABLES.items():
        lines += ["", f"## {title[i]}", "", "| " + " | ".join(head[i]) + " |", "|---|" + ":---:|" * len(cols)]
        for b, k, _rec in INSTITUTIONS:
            if k != kind:
                continue
            rows = [r for r in SUPPORT if r["bank"] == b]
            lines.append(f"| [{name(b)}](#{slug(name(b))}) | "
                         + " | ".join(cell([r for r in rows if r["format"] == c]) for c in cols) + " |")
    lines += ["", LEGEND[i], ""]
    for kind, (_, _, _, details) in TABLES.items():
        lines += [f"## {details[i]}", ""]
        for b, k, rec in INSTITUTIONS:
            if k != kind:
                continue
            lines += [f"### {name(b)}", "", f"**{RECOMMEND[i]}**{colon}{rec[i]}", ""]
            rows = [x for x in SUPPORT if x["bank"] == b]
            for r in rows:
                what = " — ".join(t for t in (r["how"][i], r["note"][i]) if t)
                lines.append(f"- {MARK[r['status']]} {FORMATS[r['format']][i]} · {r['accounts'][i]}" + (f"{colon}{what}" if what else ""))
            if rows:
                lines.append("")
    lines += [f"*{NOTE[i]}*", ""]
    return "\n".join(lines)
