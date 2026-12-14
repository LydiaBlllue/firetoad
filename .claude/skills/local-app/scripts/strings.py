"""strings.py — every word the panel says, in one place, in every language (languages.py).

The panel is instructions, and instructions are read in the user's language. So each string
lives here once per language, the page picks one at render time (`?lang=` on the panel,
remembered in .firetoad/settings.json; before a choice is made, the system's language —
`languages.choose`), and nothing in panel.py or the template carries a sentence of its own.
A count is two rows, `key_one` and `key_many`, and `t(..., n=)` picks by the language's rule. A string says what to DO, in plain words: never a file name where a bank's name will do,
never a tool's word (ledger, register, reconcile) where the user's will do.

    t("zh", "s1")                      → "拿到这个月的文件"
    t("en", "missing", n=2, months="Oct, Nov")

A key missing in one language falls back to English, so a draft language still renders; a full
language has every key (check_design S11).
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                "update-dashboard", "scripts"))
import languages  # noqa: E402  the languages, their plural rules and the one rule for which is spoken

LANGS = languages.CODES

S = {
    # — header
    "subtitle": {"en": "This month's import", "zh": "本月导入", "fr": "L’importation du mois"},
    "intro": {"en": "Once a month: get the files, put them here, import, categorize what is left. The highlighted step is where you are.", "zh": "每个月：拿到文件 → 放进来 → 导入 → 给剩下的归类。高亮的那一步就是你现在该做的。", "fr": "Chaque mois : obtenez les fichiers, déposez-les ici, importez-les, puis classez ce qui reste. L’étape en surbrillance est celle où vous en êtes."},
    "open_dash": {"en": "Open the dashboard", "zh": "打开看板", "fr": "Ouvrir le tableau de bord"},
    "import_day": {"en": "your import day is the {day}", "zh": "你的导入日是每月{day}日", "fr": "votre jour d’importation est le {day}"},
    # — the steps
    "s1": {"en": "Get this month's files", "zh": "拿到这个月的文件", "fr": "Obtenir les fichiers du mois"},
    "s2": {"en": "Put them here", "zh": "放进来", "fr": "Les déposer ici"},
    "s3": {"en": "Import", "zh": "导入", "fr": "Importer"},
    "s4": {"en": "Categorize what is left", "zh": "给剩下的归类", "fr": "Classer ce qui reste"},
    "s5": {"en": "Done", "zh": "完成", "fr": "Terminé"},
    "lead_todo_one": {"en": "{n} thing still to get — the rows marked “still missing” below say what and how.",
                  "zh": "还有 {n} 样没拿到——下面标着「还缺」的行写了是什么、怎么拿。", "fr": "Il reste {n} élément à obtenir — les lignes « manquant » ci-dessous indiquent quoi obtenir et comment."},
    "lead_todo_many": {"en": "{n} things still to get — the rows marked “still missing” below say what and how.",
                  "zh": "还有 {n} 样没拿到——下面标着「还缺」的行写了是什么、怎么拿。", "fr": "Il reste {n} éléments à obtenir — les lignes « manquant » ci-dessous indiquent quoi obtenir et comment."},
    "lead_unnamed_one": {"en": "{n} file could not be recognised. Say which account it is, or remove it — see step 1.", "zh": "有 {n} 个文件未能识别。请在第 1 步选择它所属的账户，或将其移除。", "fr": "{n} fichier n’a pas été reconnu. Indiquez à quel compte il appartient, ou retirez-le — voir l’étape 1."},
    "lead_unnamed_many": {"en": "{n} files could not be recognised. Say which account each is, or remove it — see step 1.", "zh": "有 {n} 个文件未能识别。请在第 1 步选择各自所属的账户，或将其移除。", "fr": "{n} fichiers n’ont pas été reconnus. Indiquez à quel compte chacun appartient, ou retirez-le — voir l’étape 1."},
    "lead_inbox": {"en": "Files are in. Next: step 3, press “See what would happen”.",
                   "zh": "文件已经放进来了。下一步：第 3 步，点「先看看会发生什么」。", "fr": "Les fichiers sont déposés. Ensuite, à l’étape 3, cliquez sur « Aperçu de l’importation »."},
    "lead_questions_one": {"en": "The import is done. {n} question waits for you in step 3.",
                       "zh": "导入完成了。第 3 步有 {n} 个问题等你回答。", "fr": "L’importation est terminée. {n} question vous attend à l’étape 3."},
    "lead_questions_many": {"en": "The import is done. {n} questions wait for you in step 3.",
                       "zh": "导入完成了。第 3 步有 {n} 个问题等你回答。", "fr": "L’importation est terminée. {n} questions vous attendent à l’étape 3."},
    "lead_done": {"en": "Everything is up to date. Nothing to do until the next statements arrive.",
                  "zh": "都是最新的。等下一批对账单出来之前没有事要做。", "fr": "Tout est à jour. Rien à faire avant l’arrivée des prochains relevés."},
    # — step 1 rows
    "st_todo": {"en": "still missing", "zh": "还缺", "fr": "manquant"},
    "st_inbox": {"en": "added ✓", "zh": "已放进来 ✓", "fr": "fichier ajouté ✓"},
    "st_ok": {"en": "up to date", "zh": "已是最新", "fr": "à jour"},
    "st_optional": {"en": "only if it changed", "zh": "有变化才要", "fr": "seulement en cas de changement"},
    "kind_statement": {"en": "bank statement (PDF)", "zh": "银行对账单（PDF）", "fr": "relevé bancaire (PDF)"},
    "kind_export": {"en": "export file (CSV or OFX)", "zh": "导出文件（CSV 或 OFX）", "fr": "fichier d’exportation (CSV ou OFX)"},
    "kind_shot": {"en": "phone screenshot", "zh": "手机截图", "fr": "capture d’écran du téléphone"},
    "kind_typed": {"en": "a number you type", "zh": "手填一个数", "fr": "un montant que vous saisissez"},
    "missing": {"en": "{doc}: {n} missing ({months})", "zh": "{doc}：缺 {n} 份（{months}）", "fr": "{doc} : il en manque {n} ({months})"},
    "doc_ok": {"en": "{doc}: up to date", "zh": "{doc}：已是最新", "fr": "{doc} : à jour"},
    "doc_inbox": {"en": "{doc}: added", "zh": "{doc}：已放进来", "fr": "{doc} : fichier ajouté"},
    "export_line": {"en": "{what} export (newest {asof})", "zh": "{what} 导出（最新到 {asof}）", "fr": "exportation {what} (données jusqu’au {asof})"},
    "how": {"en": "How do I download from {bank}?", "zh": "怎么从 {bank} 下载？", "fr": "Comment télécharger depuis {bank} ?"},
    "how_bank_generic": {"en": "Sign in to {bank} online banking → Statements → download last month's PDF, then drop it below. Any file name will do.",
                         "zh": "登录 {bank} 网银 → 对账单（Statements）→ 下载上个月的 PDF，然后放到下方。文件名可以任意。", "fr": "Connectez-vous aux services bancaires en ligne de {bank} → Statements → téléchargez le PDF du mois dernier, puis déposez-le ci-dessous. Le nom du fichier n’a pas d’importance."},
    "how_tail": {"en": "Then drop it below. Any file name will do.", "zh": "然后放到下方。文件名可以任意。", "fr": "Puis déposez-le ci-dessous. Le nom du fichier n’a pas d’importance."},
    "how_shot": {"en": "Open {capture}. Take a screenshot, then press “Read a screenshot” below — or just type the amount and the date.",
                 "zh": "打开 {capture}，截图；然后点下面的「读截图」——或者直接填金额和日期。", "fr": "Ouvrez {capture}. Faites une capture d’écran, puis cliquez sur « Lire une capture d’écran » ci-dessous — ou saisissez simplement le montant et la date."},
    "how_typed": {"en": "Open the {inst} app, find {name}, and type the balance it shows today with the date.",
                  "zh": "打开 {inst} 的 App，找到 {name}，把今天显示的余额和日期填进来。", "fr": "Ouvrez l’application {inst}, trouvez {name} et saisissez le solde affiché aujourd’hui, avec la date."},
    "people_line": {"en": "{who} paid something back? Only then: drop the new ledger file (last one {last}).",
                    "zh": "{who} 还钱了吗？有才需要：放进新的流水文件（上一份到 {last}）。", "fr": "{who} vous a remboursé quelque chose ? Seulement dans ce cas : déposez le nouveau fichier de registre (le dernier : {last})."},
    "all_ok": {"en": "Up to date: {list}", "zh": "已是最新：{list}", "fr": "À jour : {list}"},
    "other_balances": {"en": "Balances you type by hand ({n})", "zh": "手填的余额（{n} 个）", "fr": "Soldes saisis à la main ({n})"},
    "asof": {"en": "as of {date}", "zh": "截至 {date}", "fr": "au {date}"},
    "never": {"en": "never", "zh": "从未", "fr": "jamais"},
    "amount_ph": {"en": "the amount the app shows", "zh": "App 上显示的金额", "fr": "le montant affiché dans l’application"},
    "save": {"en": "Save", "zh": "保存", "fr": "Enregistrer"},
    "read_shot": {"en": "Read a screenshot", "zh": "读截图", "fr": "Lire une capture d’écran"},
    "cands_note": {"en": "the amounts on the image, likeliest first — check, then Save", "zh": "图上的金额，最像的排第一——核对后按保存", "fr": "les montants de l’image, du plus probable au moins probable — vérifiez, puis cliquez sur Enregistrer"},
    "cands_none": {"en": "no amount found on the image; type it", "zh": "图上没认出金额，手填吧", "fr": "aucun montant trouvé dans l’image ; saisissez-le"},
    "near": {"en": "near", "zh": "旁边是", "fr": "près de"},
    "date_read": {"en": "date read", "zh": "读到日期", "fr": "date lue"},
    # — step 2
    "drop": {"en": "Drop the files here", "zh": "把文件拖到这里", "fr": "Déposez les fichiers ici"},
    "or_choose": {"en": "or choose files", "zh": "或选择文件", "fr": "ou choisissez des fichiers"},
    "waiting": {"en": "Files you added", "zh": "已放进来的文件", "fr": "Fichiers ajoutés"},
    "none_waiting": {"en": "A PDF statement, a CSV or OFX export, or a screenshot.", "zh": "PDF 对账单、CSV 或 OFX 导出、截图都可以。", "fr": "Un relevé PDF, une exportation CSV ou OFX, ou une capture d’écran."},
    "none_waiting_files": {"en": "A PDF statement, or a CSV or OFX export.", "zh": "PDF 对账单，或 CSV、OFX 导出。", "fr": "Un relevé PDF, ou une exportation CSV ou OFX."},
    # — a file nothing names (identify.py, 1.5.0): why, and the user's answer, kept for that file
    "why_new_account": {"en": "A statement of an account not registered yet.", "zh": "这是尚未登记的账户的对账单。", "fr": "Le relevé d’un compte qui n’est pas encore répertorié."},
    "why_ambiguous": {"en": "It could be more than one of your accounts.", "zh": "可能属于多个账户，无法自动判断。", "fr": "Il pourrait correspondre à plus d’un de vos comptes."},
    "why_unread": {"en": "No statement FIRE Toad can read is in this file.", "zh": "文件中没有可读取的对账单。", "fr": "Ce fichier ne contient aucun relevé que FIRE Toad peut lire."},
    "why_pypdf": {"en": "PDFs cannot be read on this computer yet.", "zh": "本机暂时无法读取 PDF。", "fr": "Les PDF ne peuvent pas encore être lus sur cet ordinateur."},
    "why_no_shot_doc": {"en": "An image; no account is kept from screenshots.", "zh": "这是图片，没有账户通过截图记录。", "fr": "Une image ; aucun compte n’est suivi au moyen de captures d’écran."},
    "why_no_ofx_doc": {"en": "An OFX download. These accounts are registered with other files (such as PDF statements), and no OFX document is registered for them, so it is not imported.",
                       "zh": "这是 OFX 下载文件。这些账户目前按其他文件（如 PDF 对账单）登记，登记中没有对应的 OFX 文档，因此不会导入。", "fr": "Un téléchargement OFX. Ces comptes sont répertoriés avec d’autres fichiers (comme des relevés PDF) et aucun document OFX n’est répertorié pour eux ; il n’est donc pas importé."},
    "why_empty": {"en": "A download with no transactions in it: nothing to import.", "zh": "这个下载文件里没有交易，不需要导入。", "fr": "Un téléchargement sans aucune opération : rien à importer."},
    "why_not_yet": {"en": "FIRE Toad does not read this kind of download yet.", "zh": "FIRE蛙 暂时还不读这种下载文件。", "fr": "FIRE Toad ne lit pas encore ce type de téléchargement."},
    "reading": {"en": "Reading…", "zh": "正在识别…", "fr": "Lecture…"},
    "attach_q": {"en": "Which account is it?", "zh": "这个文件属于哪个账户？", "fr": "De quel compte s’agit-il ?"},
    "ask_docs": {"en": "Your accounts", "zh": "已登记的账户", "fr": "Vos comptes"},
    "ask_typed": {"en": "Accounts you typed", "zh": "手动填写的账户", "fr": "Comptes saisis à la main"},
    "ask_saving": {"en": "Saving…", "zh": "正在保存…", "fr": "Enregistrement…"},
    "attach_new": {"en": "A new account", "zh": "新账户", "fr": "Un nouveau compte"},
    "attach_go": {"en": "Confirm", "zh": "确认", "fr": "Confirmer"},
    # Remove, beside every file the user added (2026-12-08): the file leaves the app, for the computer's
    # Trash (trash.py). The one way to take a file away; "not to be imported" and its list are gone.
    "file_remove": {"en": "Remove", "zh": "移除", "fr": "Retirer"},
    "file_removing": {"en": "Removing…", "zh": "正在移除…", "fr": "Retrait…"},
    "file_busy": {"en": "An import is running. Remove the file when it has finished.", "zh": "正在导入，结束后再移除。", "fr": "Une importation est en cours. Retirez le fichier une fois qu’elle est terminée."},
    "file_not_removed": {"en": "This file could not be removed.", "zh": "未能移除此文件。", "fr": "Ce fichier n’a pas pu être retiré."},
    "attach_running": {"en": "Attaching the statement and importing it…", "zh": "正在关联并导入该对账单…", "fr": "Association du relevé et importation…"},
    "attach_done": {"en": "{name}: the statement says {after} on {date}; you had typed {before}. Difference: {diff}. The statement's balance is kept.",
                    "zh": "{name}：对账单显示 {date} 余额为 {after}，手动填写为 {before}，差额 {diff}。以对账单余额为准。", "fr": "{name} : le relevé indique {after} au {date} ; vous aviez saisi {before}. Écart : {diff}. Le solde du relevé est conservé."},
    "attach_done_none": {"en": "{name}: the statement says {after} on {date}. It replaces the balance you typed.",
                         "zh": "{name}：对账单显示 {date} 余额为 {after}，已取代手动填写的余额。", "fr": "{name} : le relevé indique {after} au {date}. Ce solde remplace celui que vous aviez saisi."},
    "export_q": {"en": "Not registered yet: {name} ({kind}, {money}). What is this money for?", "zh": "尚未登记：{name}（{kind}，{money}）。这笔钱的用途是？", "fr": "Pas encore répertorié : {name} ({kind}, {money}). À quoi sert cet argent ?"},
    "export_pick": {"en": "Choose what it is for", "zh": "选择用途", "fr": "Choisir son usage"},
    "export_added": {"en": "Added. The import reads its balance from the export.", "zh": "已登记，导入时从导出文件读取余额。", "fr": "Ajouté. L’importation lit son solde dans l’exportation."},
    "export_not_mine": {"en": "Kept as not yours: it is in no figure.", "zh": "已标记为不是你的钱，不计入任何数字。", "fr": "Indiqué comme ne vous appartenant pas : il n’entre dans aucun chiffre."},
    "attach_added": {"en": "Added as a new account. Its statements import as usual from now on.", "zh": "已添加为新账户，此后其对账单照常导入。", "fr": "Ajouté comme nouveau compte. Ses relevés s’importeront normalement dorénavant."},
    "attach_next": {"en": "Continue", "zh": "继续", "fr": "Continuer"},
    "saved": {"en": "saved", "zh": "已保存", "fr": "enregistré"},
    "already": {"en": "already here", "zh": "已经有了", "fr": "déjà présent"},
    "refused": {"en": "refused", "zh": "没放进去", "fr": "refusé"},
    # a file of a kind nothing reads, refused at the upload (identify.ACCEPTS, 2026-12-10)
    "refused_format": {"en": "FIRE Toad cannot read this kind of file. It takes PDF, CSV, OFX and screenshots.",
                       "zh": "这种格式读不了，只收 PDF、CSV、OFX 和截图",
                       "fr": "FIRE Toad ne lit pas ce type de fichier. Il accepte PDF, CSV, OFX et captures d’écran."},
    # — step 3
    "dry": {"en": "See what would happen", "zh": "先看看会发生什么", "fr": "Aperçu de l’importation"},
    "go": {"en": "Import", "zh": "导入", "fr": "Importer"},
    "dry_hint": {"en": "Checking the files…", "zh": "正在检查文件…", "fr": "Vérification des fichiers…"},
    "dry_running": {"en": "looking at the files…", "zh": "正在检查文件…", "fr": "examen des fichiers…"},
    "dry_stop": {"en": "The import stops on the lines marked above. Nothing was changed.", "zh": "导入在上面标出的地方停下了，什么都没改。", "fr": "L’importation s’arrête aux lignes signalées ci-dessus. Rien n’a été modifié."},
    "dry_plan": {"en": "Answer what the files cannot say, then import.", "zh": "先回答文件里看不出的问题，再导入。", "fr": "Répondez d’abord à ce que les fichiers ne disent pas, puis importez."},
    "go_running": {"en": "importing…", "zh": "正在导入…", "fr": "importation en cours…"},
    "go_busy": {"en": "Importing…", "zh": "正在导入…", "fr": "Importation…"},
    "go_done": {"en": "The page is rebuilt.", "zh": "页面已重建。", "fr": "La page a été régénérée."},
    "go_failed": {"en": "the import failed and nothing was written; the lines say why", "zh": "导入失败，什么都没写；上面的行说了原因", "fr": "l’importation a échoué et rien n’a été enregistré ; les lignes en indiquent la raison"},
    "failed_lines": {"en": "that failed; the lines say where", "zh": "失败了；上面的行说了在哪", "fr": "échec ; les lignes indiquent où"},
    "running_busy": {"en": "{verb} is running — the lines below follow it.", "zh": "正在进行：{verb}——下面的行是它的进度。", "fr": "{verb} : en cours — les lignes ci-dessous suivent sa progression."},
    "held": {"en": "{verb} is running elsewhere (since {since}); wait for it.", "zh": "别处正在进行：{verb}（从 {since} 起），等它结束。", "fr": "{verb} : en cours ailleurs (depuis {since}) ; attendez la fin."},
    # — step 3's result card (drawn from the import's summary, never from its lines)
    "r_dry_h": {"en": "This will be added", "zh": "将要加入的内容", "fr": "Ce qui sera ajouté"},
    "r_done_h": {"en": "Done", "zh": "已完成", "fr": "Terminé"},
    "r_files": {"en": "Files", "zh": "文件", "fr": "Fichiers"},
    "r_none_read": {"en": "nothing to import", "zh": "没有可导入的文件", "fr": "rien à importer"},
    "r_counts": {"en": "In them", "zh": "里面有", "fr": "Contenu"},
    "c_statements_one": {"en": "{n} statement", "zh": "{n} 份对账单", "fr": "{n} relevé"},
    "c_statements_many": {"en": "{n} statements", "zh": "{n} 份对账单", "fr": "{n} relevés"},
    "c_ledger rows": {"en": "{n} account rows", "zh": "{n} 行账户流水", "fr": "{n} lignes de compte"},
    "c_purchases": {"en": "{n} purchases", "zh": "{n} 笔消费", "fr": "{n} achats"},
    "c_refunds_one": {"en": "{n} refund", "zh": "{n} 笔退款", "fr": "{n} remboursement"},
    "c_refunds_many": {"en": "{n} refunds", "zh": "{n} 笔退款", "fr": "{n} remboursements"},
    "r_by_hand_one": {"en": "{n} file no program can read: a person has to", "zh": "{n} 个文件程序读不了，得人来读", "fr": "{n} fichier qu’aucun programme ne peut lire : une personne doit le faire"},
    "r_by_hand_many": {"en": "{n} files no program can read: a person has to", "zh": "{n} 个文件程序读不了，得人来读", "fr": "{n} fichiers qu’aucun programme ne peut lire : une personne doit le faire"},
    "r_untyped_one": {"en": "{n} row nobody could type", "zh": "{n} 行没人认得出是什么", "fr": "{n} ligne que personne n’a pu classer"},
    "r_untyped_many": {"en": "{n} rows nobody could type", "zh": "{n} 行没人认得出是什么", "fr": "{n} lignes que personne n’a pu classer"},
    "r_unknown": {"en": "Not recognised ({n})", "zh": "没认出来的文件（{n} 个）", "fr": "Non reconnus ({n})"},
    "r_unknown_ask": {"en": "Assign them in step 1", "zh": "在第 1 步指定所属账户", "fr": "Attribuez-les à l’étape 1"},
    "r_stopped": {"en": "Stopped", "zh": "停下了", "fr": "Arrêté"},
    # — a file kept in the inbox while everything else is written (1.4.0): the reason, in the
    # user's language, from the key and values the import recorded (update.py plan.hold)
    "gap_between": {"en": "{from} to {to} (missing in between)", "zh": "{from}至{to}（中间缺失）", "fr": "entre {from} et {to} (période manquante)"},
    "list_sep": {"en": "; ", "zh": "；"},
    "r_held": {"en": "Not imported ({n})", "zh": "未导入的文件（{n} 个）", "fr": "Non importés ({n})"},
    "r_gaps_one": {"en": "{n} missing statement period recorded; those months are left out of comparisons", "zh": "已记录 {n} 段缺失的对账单期间，相关月份不参与月度对比", "fr": "{n} période de relevé manquante enregistrée ; ces mois sont exclus des comparaisons"},
    "r_gaps_many": {"en": "{n} missing statement periods recorded; those months are left out of comparisons", "zh": "已记录 {n} 段缺失的对账单期间，相关月份不参与月度对比", "fr": "{n} périodes de relevé manquantes enregistrées ; ces mois sont exclus des comparaisons"},
    "r_nothing_written": {"en": "Nothing was written.", "zh": "什么都没有写入。", "fr": "Rien n’a été enregistré."},
    "r_changed": {"en": "What changed", "zh": "变了什么", "fr": "Ce qui a changé"},
    "r_noticed": {"en": "Noticed", "zh": "顺带发现", "fr": "Observations"},
    "r_raw": {"en": "Details", "zh": "详情", "fr": "Détails"},
    # — the questions, said from their facts
    "qs_credit_named": {"en": "{amount} came in by e-Transfer on {date} from {who}. What was it?", "zh": "{date}收到 {who} 的 e-Transfer {amount}。这是什么？", "fr": "{amount} reçu par virement Interac le {date} de {who}. De quoi s’agissait-il ?"},
    "qs_credit": {"en": "{amount} came in by e-Transfer on {date}, with no sender named. What was it?", "zh": "{date}收到一笔 e-Transfer {amount}，对账单没写是谁。这是什么？", "fr": "{amount} reçu par virement Interac le {date}, sans nom d’expéditeur. De quoi s’agissait-il ?"},
    "qs_sent": {"en": "{amount} left by e-Transfer on {date} to someone you have not named. What was it?", "zh": "{date}转出一笔 e-Transfer {amount}，给了没登记的人。这是什么？", "fr": "{amount} envoyé par virement Interac le {date} à une personne que vous n’avez pas nommée. De quoi s’agissait-il ?"},
    "qs_account_to": {"en": "{amount} went to an account you haven't added, on {date} ({desc}).", "zh": "{date}有 {amount} 转到一个你还没添加的账户（{desc}）。", "fr": "{amount} a été versé le {date} dans un compte que vous n’avez pas ajouté ({desc})."},
    "qs_account_from": {"en": "{amount} came from an account you haven't added, on {date} ({desc}).", "zh": "{date}有 {amount} 从一个你还没添加的账户转来（{desc}）。", "fr": "{amount} est arrivé le {date} d’un compte que vous n’avez pas ajouté ({desc})."},
    "qs_merchant": {"en": "{merchant} — the first time it appears. Which category?", "zh": "{merchant}——第一次出现。算哪一类？", "fr": "{merchant} — première apparition. Quelle catégorie ?"},
    "qs_merchant_starter": {"en": "{merchant} — the first time it appears; a known chain, filed as {cat}.", "zh": "{merchant}——第一次出现；常见连锁店，暂记为 {cat}。", "fr": "{merchant} — première apparition ; chaîne connue, classée dans {cat}."},
    "qs_statement": {"en": "{doc}: no statement from {from} to {to} ({diff} moved with no detail). Download it, or say it cannot be had.", "zh": "{doc}缺少 {from} 至 {to} 的对账单（其间净变动 {diff}，无交易明细）。请下载补齐，或确认无法取得。", "fr": "{doc} : aucun relevé entre {from} et {to} (variation de {diff} sans détail). Téléchargez-le, ou indiquez qu’il est impossible à obtenir."},
    "opt_Download": {"en": "I'll download it", "zh": "去下载", "fr": "Je vais le télécharger"}, "opt_Unavailable": {"en": "Can't get it", "zh": "拿不到了", "fr": "Impossible de l’obtenir"},
    # pay held to the plan after the setup (pay.drift, 2026-12-10): asked only when it changed
    "qs_pay_changed": {"en": "Pay from {payer} went from {old} to {new}. Has it changed?",
                       "zh": "{payer} 的工资从 {old} 变成 {new}，变了吗？",
                       "fr": "La paie de {payer} est passée de {old} à {new}. A-t-elle changé ?"},
    "qs_pay_new": {"en": "Another pay? {payer} paid {new} more than once.",
                   "zh": "多了一份工资？{payer} 入账不止一次，每次 {new}。",
                   "fr": "Une autre paie ? {payer} a versé {new} plus d’une fois."},
    "qs_pay_stopped": {"en": "Has pay from {payer} stopped? Nothing has come in since {date}.",
                       "zh": "{payer} 的工资停了吗？{date}以后没有入账。",
                       "fr": "La paie de {payer} s’est-elle arrêtée ? Rien n’est arrivé depuis le {date}."},
    "opt_Stub": {"en": "Add the new pay stub", "zh": "放新工资单", "fr": "Ajouter le nouveau bulletin"},
    "opt_Typed": {"en": "Type it", "zh": "自己改", "fr": "La saisir"},
    "opt_Once": {"en": "No, only this once", "zh": "不是，只这一次", "fr": "Non, seulement cette fois"},
    "opt_NotPay": {"en": "It isn't pay", "zh": "不是工资", "fr": "Ce n’est pas une paie"},
    "opt_Stopped": {"en": "It stopped", "zh": "停了", "fr": "Elle s’est arrêtée"},
    "opt_Still": {"en": "Still paid", "zh": "还在", "fr": "Toujours versée"},
    "q_pay_stub_next": {"en": "Add the pay stub with next month's statements; the import reads it.",
                        "zh": "把工资单和下个月的对账单一起放进来，导入时会读它。",
                        "fr": "Ajoutez le bulletin avec les relevés du mois prochain ; l’importation le lira."},
    "qs_fire": {"en": "Is retiring early (FIRE) something you are working toward? The FIRE pages show only for yes.", "zh": "提前退休（FIRE）是你在努力的方向吗？FIRE 页面只在「是」时出现。", "fr": "Visez-vous une retraite anticipée (FIRE) ? Les pages FIRE ne s’affichent que si vous répondez oui."},
    "opt_Pay": {"en": "Pay", "zh": "工资", "fr": "Salaire"}, "opt_Family or gift": {"en": "Family or gift", "zh": "家人或礼物", "fr": "Famille ou cadeau"},
    "opt_Other income": {"en": "Other income", "zh": "其他收入", "fr": "Autre revenu"}, "opt_Own money": {"en": "Own money", "zh": "自己的钱", "fr": "Mon propre argent"},
    "opt_Paid back": {"en": "Paid back", "zh": "还款", "fr": "Remboursement"}, "opt_Transfer": {"en": "Transfer", "zh": "转账", "fr": "Virement"}, "opt_Yes": {"en": "Yes", "zh": "是", "fr": "Oui"}, "opt_No": {"en": "No", "zh": "不是", "fr": "Non"},
    # — step 4
    "q_intro": {"en": "The import filed everything it could. Tap an answer on each of these, then save once.", "zh": "能归类的都已归好。下面这些每条点一个答案，最后保存一次。", "fr": "L’importation a classé tout ce qu’elle pouvait. Choisissez une réponse pour chacun des éléments ci-dessous, puis enregistrez une seule fois."},
    "q_none": {"en": "Nothing to categorize. Anything the next import cannot file appears here.", "zh": "没有要归类的。下次导入归不了类的会出现在这里。", "fr": "Rien à classer. Tout ce que la prochaine importation ne pourra pas classer apparaîtra ici."},
    "filed_as": {"en": "for now:", "zh": "现在记为：", "fr": "pour l’instant :"},
    "tab_newer": {"en": "FIRE Toad was opened again in another tab. This one can be closed.", "zh": "FIRE蛙 已在另一个标签页里重新打开，这个可以关掉。", "fr": "FIRE Toad a été rouvert dans un autre onglet. Vous pouvez fermer celui-ci."},
    "tab_closed": {"en": "FIRE Toad is closed, so this tab no longer updates. Open FIRE Toad again to carry on; this tab can be closed.", "zh": "FIRE蛙 已经关闭，这个标签页不会再更新。要继续，就重新打开 FIRE蛙；这个标签页可以关掉。", "fr": "FIRE Toad est fermé : cet onglet n’est plus mis à jour. Rouvrez FIRE Toad pour continuer ; vous pouvez fermer cet onglet."},
    "q_for_now": {"en": "Until you answer, it counts as {cat}.", "zh": "回答之前，先算作「{cat}」。", "fr": "Tant que vous n’avez pas répondu, ce montant est compté dans « {cat} »."},
    "q_paid1": {"en": "{amount} paid on {day} with your {acct}.", "zh": "{day}用 {acct} 付了 {amount}。", "fr": "{amount} payé le {day} avec votre {acct}."},
    "q_paid1_na": {"en": "{amount} paid on {day}.", "zh": "{day}付了 {amount}。", "fr": "{amount} payé le {day}."},
    "q_paidn_one": {"en": "{amount} in {n} purchase with your {acct}.", "zh": "用 {acct} 付了 {n} 笔，共 {amount}。", "fr": "{amount} en {n} achat avec votre {acct}."},
    "q_paidn_many": {"en": "{amount} in {n} purchases with your {acct}.", "zh": "用 {acct} 付了 {n} 笔，共 {amount}。", "fr": "{amount} en {n} achats avec votre {acct}."},
    "q_paidn_na_one": {"en": "{amount} in {n} purchase.", "zh": "{n} 笔，共 {amount}。", "fr": "{amount} en {n} achat."},
    "q_paidn_na_many": {"en": "{amount} in {n} purchases.", "zh": "{n} 笔，共 {amount}。", "fr": "{amount} en {n} achats."},
    "q_into": {"en": "Into your {acct}.", "zh": "进了 {acct}。", "fr": "Versé dans votre {acct}."},
    "q_out_of": {"en": "Out of your {acct}.", "zh": "从 {acct} 转出。", "fr": "Retiré de votre {acct}."},
    "q_ask_buy": {"en": "What did you buy here?", "zh": "在这里买的是什么？", "fr": "Qu’avez-vous acheté ici ?"},
    "q_ask_for": {"en": "What was it for?", "zh": "这笔是付什么的？", "fr": "À quoi servait ce paiement ?"},
    "q_same_day1": {"en": "Also paid that day", "zh": "那天还付了", "fr": "Payé aussi ce jour-là"},
    "seen_n": {"en": "seen {n}×", "zh": "出现 {n} 次", "fr": "vu {n} fois"},
    "in_ledger": {"en": "answered in its ledger, not here", "zh": "要在流水里改，这里改不了", "fr": "se traite dans son registre, pas ici"},
    "save_answers": {"en": "Finish", "zh": "完成", "fr": "Terminer"},
    "q_money_h": {"en": "First, the money questions", "zh": "先是钱的问题", "fr": "D’abord, les questions d’argent"},
    "q_accepted": {"en": "accepted — change one below if you like", "zh": "已接受——下面还可以单独改", "fr": "accepté — vous pouvez en modifier un ci-dessous"},
    "q_change": {"en": "change", "zh": "改", "fr": "modifier"},
    "q_unknown_h": {"en": "Merchants nobody knows ({n}), biggest first", "zh": "没人认识的商户（{n}），按金额从大到小", "fr": "Commerçants inconnus ({n}), par montant décroissant"},
    "q_unknown_intro": {"en": "One at a time. Tap a category, or skip — a skipped one stays Other and is asked again if it comes back.",
                        "zh": "一次一个。点一个类别，或者跳过——跳过的先记「其他」，下次再出现再问。", "fr": "Un à la fois. Choisissez une catégorie ou passez — un commerçant passé reste dans « Autre », et la question reviendra s’il réapparaît."},
    "q_meta_one": {"en": "{amount} in {n} purchase", "zh": "{n} 笔，共 {amount}", "fr": "{amount} en {n} achat"},
    "q_meta_many": {"en": "{amount} in {n} purchases", "zh": "{n} 笔，共 {amount}", "fr": "{amount} en {n} achats"},
    "q_skip": {"en": "Skip", "zh": "跳过", "fr": "Passer"},
    "q_skip_all": {"en": "Leave the rest Other", "zh": "其余都先记「其他」", "fr": "Laisser le reste dans « Autre »"},
    "q_other_now": {"en": "Other is {pct}% of spending", "zh": "「其他」现在占支出 {pct}%", "fr": "« Autre » représente {pct} % des dépenses"},
    "q_other_after": {"en": "after this one → {pct}%", "zh": "答完这条 → {pct}%", "fr": "après celui-ci → {pct} %"},
    "q_left": {"en": "{n} left", "zh": "还剩 {n} 条", "fr": "Reste : {n}"},
    "q_cards_done": {"en": "That is all of them.", "zh": "都过完了。", "fr": "C’est tout."},
    "q_paid_to": {"en": "Paid to (optional), e.g. Fido", "zh": "付给谁（可不填），比如 Fido", "fr": "Payé à (facultatif), p. ex. Fido"},
    "q_more": {"en": "More", "zh": "更多", "fr": "Plus"},
    "q_brand": {"en": "you filed other {brand} charges as {cat}", "zh": "你之前把别的 {brand} 归为 {cat}", "fr": "vous avez classé d’autres achats {brand} dans {cat}"},
    "q_undo_card": {"en": "Back", "zh": "上一条", "fr": "Retour"},
    "q_saved_one": {"en": "saved", "zh": "已存", "fr": "enregistré"},
    "q_saving_one": {"en": "saving…", "zh": "存中…", "fr": "enregistrement…"},
    "q_save_failed": {"en": "not saved — the lines under step 3 say why", "zh": "没存上——第 3 步下面的行说了原因", "fr": "non enregistré — les lignes sous l’étape 3 en indiquent la raison"},
    "q_resume": {"en": "Each answer is saved as you give it; close the tab and come back any time.", "zh": "每答一条就存一条，随时关掉再回来。", "fr": "Chaque réponse est enregistrée dès que vous la donnez ; vous pouvez fermer l’onglet et revenir à tout moment."},
    "m_title": {"en": "Merchants already filed ({n}) — change one", "zh": "已归类的商户（{n}）——可以改", "fr": "Commerçants déjà classés ({n}) — modifier"},
    "m_intro": {"en": "Every purchase of that merchant moves with it, past and future.", "zh": "改一个，这家商户过去和以后的每一笔都跟着变。", "fr": "Tous les achats chez ce commerçant suivent ce changement, passés et futurs."},
    "m_none": {"en": "none yet", "zh": "还没有", "fr": "aucun pour l’instant"},
    "m_more": {"en": "show all {n}", "zh": "显示全部 {n} 个", "fr": "tout afficher ({n})"},
    "m_moved_one": {"en": "moved: {n} purchase", "zh": "已改：{n} 笔", "fr": "déplacé : {n} achat"},
    "m_moved_many": {"en": "moved: {n} purchases", "zh": "已改：{n} 笔", "fr": "déplacés : {n} achats"},
    # said only when one was skipped, with how many (2026-12-11: it showed with none skipped)
    "unanswered_keep_one": {"en": "You skipped {n}. It stays as it is and won't be asked again.", "zh": "跳过了 {n} 个，保持原样，以后不会再问。",
                            "fr": "Vous en avez passé {n}. Il reste tel quel et ne sera plus demandé."},
    "unanswered_keep_many": {"en": "You skipped {n}. They stay as they are and won't be asked again.", "zh": "跳过了 {n} 个，保持原样，以后不会再问。",
                             "fr": "Vous en avez passé {n}. Ils restent tels quels et ne seront plus demandés."},
    "saving": {"en": "saving answers…", "zh": "正在保存答案…", "fr": "enregistrement des réponses…"},
    "saved_rebuilt": {"en": "answers saved — the page is rebuilt", "zh": "答案已保存——页面已重建", "fr": "réponses enregistrées — la page a été régénérée"},
    "not_saved": {"en": "not saved; the lines under step 3 say which answer was refused", "zh": "没保存；第 3 步下面的行说了哪条被拒绝", "fr": "non enregistré ; les lignes sous l’étape 3 indiquent quelle réponse a été refusée"},
    # — step 5
    "done_read": {"en": "Read", "zh": "读了", "fr": "Lu"},
    "done_files_one": {"en": "{n} file", "zh": "{n} 份文件", "fr": "{n} fichier"},
    "done_files_many": {"en": "{n} files", "zh": "{n} 份文件", "fr": "{n} fichiers"},
    "done_reach": {"en": ", up to {date}", "zh": "，数据到 {date}", "fr": ", jusqu’au {date}"},
    "done_nw": {"en": "Net worth", "zh": "净值", "fr": "Valeur nette"},
    "last_import": {"en": "Last import: {date}", "zh": "上次导入：{date}", "fr": "Dernière importation : {date}"},
    "no_import": {"en": "No import yet.", "zh": "还没有导入过。", "fr": "Aucune importation pour l’instant."},
    # — the folder's tool copy
    "tool_newer": {"en": "This folder was made by a newer FIRE Toad. Update the app to use it. Nothing is changed until then.", "zh": "这个文件夹是更新版的 FIRE蛙 建的。请先更新应用。在那之前不会改动任何东西。", "fr": "Ce dossier a été créé par une version plus récente de FIRE Toad. Mettez l’application à jour pour l’utiliser. Rien n’est modifié d’ici là."},
    "tool_migrate": {"en": "This folder was made by an older FIRE Toad and has to be converted first. Your data stays as it is.", "zh": "这个文件夹是旧版 FIRE蛙 建的，要先转换。你的数据不会动。", "fr": "Ce dossier a été créé par une version antérieure de FIRE Toad et doit d’abord être converti. Vos données restent intactes."},
    "tool_differs": {"en": "This folder was made by an older FIRE Toad. Update it to match this version. Your data stays as it is.", "zh": "这个文件夹是旧版 FIRE蛙 建的。把它更新到这个版本，你的数据不会动。", "fr": "Ce dossier a été créé par une version antérieure de FIRE Toad. Mettez-le à jour pour qu’il corresponde à cette version. Vos données restent intactes."},
    "refresh_copy": {"en": "Update", "zh": "更新", "fr": "Mettre à jour"},
    "refresh_running": {"en": "updating this folder…", "zh": "正在更新这个文件夹…", "fr": "mise à jour du dossier…"},
    "refresh_done": {"en": "Updated.", "zh": "已更新。", "fr": "Mis à jour."},
    "refresh_failed": {"en": "The update did not finish. The lines above say why.", "zh": "更新没完成。上面几行写了原因。", "fr": "La mise à jour n’a pas abouti. Les lignes ci-dessus en indiquent la raison."},
    # — AI assist on the panel (DESIGN.md 6a, "AI assist"): the first-time question, and a suggestion on a card
    "ai_ask": {"en": "The app does not know {n} of these merchants. AI assist can suggest a category for each.",
               "zh": "这里有 {n} 个商户 app 不认得。AI 辅助可以给每个建议一个类别。", "fr": "L’application ne connaît pas {n} de ces commerçants. L’assistance IA peut suggérer une catégorie pour chacun."},
    "ai_ask1": {"en": "The app does not know this merchant. AI assist can suggest a category.",
                "zh": "这个商户 app 不认得。AI 辅助可以建议一个类别。", "fr": "L’application ne connaît pas ce commerçant. L’assistance IA peut suggérer une catégorie."},
    "ai_turn_on": {"en": "Turn on AI assist", "zh": "打开 AI 辅助", "fr": "Activer l’assistance IA"},
    "ai_not_now": {"en": "Not now", "zh": "不用了", "fr": "Pas maintenant"},
    "ai_nothing_sent": {"en": "Turned on, only these merchant names go to the service you choose. No amounts, dates or accounts.",
                        "zh": "打开后，只把这几个商户名发给你选的服务，不发金额、日期和账户。", "fr": "Une fois l’assistance activée, seuls ces noms de commerçants sont envoyés au service que vous choisissez. Aucun montant, aucune date, aucun compte."},
    "ai_asking": {"en": "Asking AI assist…", "zh": "正在问 AI 辅助…", "fr": "Interrogation de l’assistance IA…"},
    # — Check for new versions (2026-11-28, the maintainer approved the mock): asked once on Done, off
    # by default; the line above the steps when a newer version is out (updates.py)
    "upd_new": {"en": "FIRE Toad {latest} is available.", "zh": "FIRE蛙 {latest} 现已推出。", "fr": "FIRE Toad {latest} est disponible."},
    "upd_get": {"en": "Download ↗", "zh": "下载 ↗", "fr": "Télécharger ↗"},
    "upd_view": {"en": "View update ›", "zh": "查看更新 ›", "fr": "Voir la mise à jour ›"},   # Settings › Software Update (2026-12-06)
    "upd_staged": {"en": "FIRE Toad {latest} is downloaded. It is installed the next time you open FIRE Toad.",
                   "zh": "FIRE蛙 {latest} 已下载，下次打开 FIRE蛙 时自动更新。", "fr": "FIRE Toad {latest} est téléchargé. La mise à jour sera installée à la prochaine ouverture de FIRE Toad."},
    "upd_done": {"en": "FIRE Toad was updated to {to}.",
                 "zh": "FIRE蛙 已更新到 {to}。", "fr": "FIRE Toad a été mis à jour à la version {to}."},
    "dismiss": {"en": "Dismiss", "zh": "关闭", "fr": "Fermer"},
    # — a bug: the flag at the top right of every page (panel.bug_flag, 2026-12-10, the maintainer)
    "bug_flag": {"en": "Something went wrong", "zh": "出错了", "fr": "Un problème est survenu"},
    "bug_other": {"en": "Something went wrong in FIRE Toad.", "zh": "FIRE蛙 出了错。", "fr": "Un problème est survenu dans FIRE Toad."},
    "bug_convert": {"en": "Your data could not be brought up to this version. Nothing was changed: it is as it was.",
                    "zh": "你的数据没能升级到这一版。什么都没有改，数据和原来一样。",
                    "fr": "Vos données n’ont pas pu être mises à niveau pour cette version. Rien n’a été modifié : elles sont intactes."},
    "bug_check": {"en": "The import finished, but the numbers do not add up.", "zh": "导入完成了，但账没有对上。",
                  "fr": "L’importation est terminée, mais les montants ne concordent pas."},
    "bug_send": {"en": "Send to us", "zh": "发给我们", "fr": "Nous l’envoyer"},      # the toast's x, read aloud
    # while it downloads, and when the download did not go through (2026-12-01: what the app does is said)
    "upd_downloading": {"en": "FIRE Toad {latest} is being downloaded. It is installed the next time you open FIRE Toad.",
                        "zh": "正在下载 FIRE蛙 {latest}，下次打开 FIRE蛙 时自动更新。", "fr": "FIRE Toad {latest} est en cours de téléchargement. La mise à jour sera installée à la prochaine ouverture de FIRE Toad."},
    "upd_failed": {"en": "FIRE Toad {latest} is out, and it could not be downloaded automatically.",
                   "zh": "FIRE蛙 {latest} 已发布，自动下载未成功。", "fr": "FIRE Toad {latest} est sorti, mais il n’a pas pu être téléchargé automatiquement."},
    "ai_sug": {"en": "AI assist's suggestion: {cat}", "zh": "AI 辅助的建议：{cat}", "fr": "Suggestion de l’assistance IA : {cat}"},
    # why AI assist gave no suggestion, and the one thing to do about it (ai.py WHY says the same in the import's lines)
    "ai_fail_key": {"en": "{svc} did not accept the key. Put in a new one in Settings, under AI assist.",
                    "zh": "{svc} 不接受这个密钥。到「设置」的「AI 辅助」里换一个。", "fr": "{svc} n’a pas accepté la clé. Entrez-en une nouvelle dans les Réglages, sous « Assistance IA »."},
    "ai_fail_credit": {"en": "The {svc} account has no credit left. Add credit on its website.",
                       "zh": "{svc} 账户里没有余额了。到它的网站充值。", "fr": "Le compte {svc} n’a plus de crédit. Ajoutez du crédit sur son site Web."},
    "ai_fail_busy": {"en": "{svc} is busy right now. Try again in a few minutes.", "zh": "{svc} 现在很忙。过几分钟再试。", "fr": "{svc} est occupé en ce moment. Réessayez dans quelques minutes."},
    "ai_fail_network": {"en": "{svc} could not be reached. Check the internet connection.", "zh": "连不上 {svc}。看一下网络。", "fr": "Impossible de joindre {svc}. Vérifiez la connexion Internet."},
    "ai_fail_closed": {"en": "{svc} is not open on this computer. Open it first.", "zh": "这台电脑上的 {svc} 没有打开。先打开它。", "fr": "{svc} n’est pas ouvert sur cet ordinateur. Ouvrez-le d’abord."},
    "ai_fail_error": {"en": "{svc} did not answer.", "zh": "{svc} 没有回答。", "fr": "{svc} n’a pas répondu."},
    "ai_fail_cut": {"en": "{svc}'s answer reached its length limit before it got to every merchant. Ask again to send only the rest.",
                    "zh": "{svc} 的回答超过了长度上限，没写完，有些商户还没有建议。点「再问一次」，只问剩下的。", "fr": "La réponse de {svc} a atteint sa limite de longueur avant de couvrir tous les commerçants. Cliquez sur « Redemander » pour n’envoyer que le reste."},
    # after the reason: putting it right comes first, choosing yourself is the way on (2026-11-20, the maintainer)
    "ai_fail_go_on": {"en": "Once it is put right, press Ask again. If you'd rather not wait, you can choose the categories yourself and carry on.",
                      "zh": "修好以后点「再问一次」。不想等的话，也可以自己选类别，接着往下做。", "fr": "Une fois le problème réglé, cliquez sur « Redemander ». Si vous préférez ne pas attendre, vous pouvez choisir les catégories vous-même et continuer."},
    "ai_fail_go_on_cut": {"en": "If you'd rather not wait, you can choose the categories yourself and carry on.",
                          "zh": "不想等的话，也可以自己选类别，接着往下做。", "fr": "Si vous préférez ne pas attendre, vous pouvez choisir les catégories vous-même et continuer."},
    "ai_again": {"en": "Ask again", "zh": "再问一次", "fr": "Redemander"},
    "settings": {"en": "Settings", "zh": "设置", "fr": "Réglages"},
    # — the panel, one step at a time (2026-11-12): what each view is called and says
    "first_last": {"en": "Last step: what the files could not say", "zh": "最后一步：文件里看不出来的", "fr": "Dernière étape : ce que les fichiers n’indiquaient pas"},
    "v_step": {"en": "Step {i} of {n}: {name}", "zh": "第 {i} 步，共 {n} 步：{name}", "fr": "Étape {i} sur {n} : {name}"},
    # the three steps by name: the line above the card says which one this is (the bar has no words)
    "v_name_1": {"en": "Get the files", "zh": "取文件", "fr": "Obtenir les fichiers"},
    "v_name_2": {"en": "Check and import", "zh": "检查并导入", "fr": "Vérifier et importer"},
    "v_name_3": {"en": "Done", "zh": "完成", "fr": "Terminé"},
    # step 1's button: it opens step 2, which looks at the files before anything is written
    "v1_go_one": {"en": "Check {n} file", "zh": "检查 {n} 个文件", "fr": "Vérifier {n} fichier"},
    "v1_go_many": {"en": "Check {n} files", "zh": "检查 {n} 个文件", "fr": "Vérifier {n} fichiers"},
    "v1_h": {"en": "Get this month's files", "zh": "拿到这个月的文件", "fr": "Obtenir les fichiers du mois"},
    "v1_s": {"en": "Download these from your bank, then drop them below.", "zh": "从银行下载这些文件，然后拖到下面。", "fr": "Téléchargez-les auprès de votre banque, puis déposez-les ci-dessous."},
    "v1_none_h": {"en": "Nothing to get this month", "zh": "这个月没有要拿的", "fr": "Rien à obtenir ce mois-ci"},
    "v1_none_s": {"en": "Every account is up to date.", "zh": "每个账户都是最新的。", "fr": "Tous les comptes sont à jour."},
    "v1_day": {"en": "Next import day", "zh": "下次导入日", "fr": "Prochaine date d’importation"},
    "v2_h_one": {"en": "Import {n} file", "zh": "导入 {n} 个文件", "fr": "Importer {n} fichier"},
    "v2_h_many": {"en": "Import {n} files", "zh": "导入 {n} 个文件", "fr": "Importer {n} fichiers"},
    "v2_none_h": {"en": "Nothing to import", "zh": "没有可导入的文件", "fr": "Rien à importer"},
    # the same heading while the import runs and once it has ended (2026-12-07, the maintainer: Chinese has no
    # tense, so one sentence for before, during and after could not be told apart)
    "v2_run_one": {"en": "Importing {n} file…", "zh": "正在导入 {n} 个文件…", "fr": "Importation de {n} fichier…"},
    "v2_run_many": {"en": "Importing {n} files…", "zh": "正在导入 {n} 个文件…", "fr": "Importation de {n} fichiers…"},
    "v2_done_one": {"en": "{n} file imported", "zh": "已导入 {n} 个文件", "fr": "{n} fichier importé"},
    "v2_done_many": {"en": "{n} files imported", "zh": "已导入 {n} 个文件", "fr": "{n} fichiers importés"},
    "v3_h": {"en": "Categorize what is left", "zh": "给剩下的归类", "fr": "Classer ce qui reste"},
    "v3_none_h": {"en": "Nothing to categorize", "zh": "没有要归类的", "fr": "Rien à classer"},
    "v3_h_n": {"en": "Categorize {what}", "zh": "归类 {what}", "fr": "Classer {what}"},
    "v4_h": {"en": "Done", "zh": "完成", "fr": "Terminé"},
    # Done after an import: said for the doing, and the run of months from the second on
    # (streak.py). Never a word about the numbers here (2026-12-02).
    "done_h": {"en": "{month}'s import is done.", "zh": "{month}的导入完成了。", "fr": "{month} : importation terminée."},
    # the import ran, but something step 1 lists is still to come: said first, not "done" (2026-12-11)
    "done_short_h_one": {"en": "Imported. {n} thing is still missing.", "zh": "导入好了，还缺 {n} 项。",
                         "fr": "Importation faite. Il manque encore {n} élément."},
    "done_short_h_many": {"en": "Imported. {n} things are still missing.", "zh": "导入好了，还缺 {n} 项。",
                          "fr": "Importation faite. Il manque encore {n} éléments."},
    "done_short_back": {"en": "Back to step 1", "zh": "回到第 1 步", "fr": "Retour à l’étape 1"},
    "done_run": {"en": "You have kept it up to date {n} months in a row.", "zh": "你已经连续 {n} 个月按时更新。",
                 "fr": "Vous tenez vos comptes à jour depuis {n} mois consécutifs."},
    "month_names": {"en": "January,February,March,April,May,June,July,August,September,October,November,December",
                    "zh": "1月,2月,3月,4月,5月,6月,7月,8月,9月,10月,11月,12月",
                    "fr": "Janvier,Février,Mars,Avril,Mai,Juin,Juillet,Août,Septembre,Octobre,Novembre,Décembre"},
    "col_account": {"en": "Account", "zh": "账户", "fr": "Compte"}, "col_need": {"en": "Still needed", "zh": "还缺", "fr": "Encore requis"},
    "col_file": {"en": "File", "zh": "文件", "fr": "Fichier"}, "col_is": {"en": "Read as", "zh": "认出为", "fr": "Reconnu comme"},
    "no_longer": {"en": "No longer use this account?", "zh": "不再使用该账户？", "fr": "Vous n’utilisez plus ce compte\u202f?"},
    "held_reopen": {"en": "Reopen this account", "zh": "重新启用该账户", "fr": "Rouvrir ce compte"},
    "up_to_date": {"en": "Up to date", "zh": "已是最新", "fr": "À jour"}, "in_folder": {"en": "Added", "zh": "已放进来", "fr": "Fichier ajouté"},
    "need_newer": {"en": "A newer one", "zh": "更新的一份", "fr": "Un fichier plus récent"}, "need_balance": {"en": "Today's balance", "zh": "今天的余额", "fr": "Le solde d’aujourd’hui"},
    "not_read": {"en": "Not recognised", "zh": "没认出来", "fr": "Non reconnu"},
    # what helps a person remember (recall.py), "not sure" as an answer, and the line that says enough
    "q_sorted": {"en": "Sorted {pct}% of your spending", "zh": "已归类 {pct}% 的支出", "fr": "{pct} % de vos dépenses classées"},
    "q_line": {"en": "enough", "zh": "够了", "fr": "suffisant"},
    "q_to_line": {"en": "{n} more, then that is enough", "zh": "再答 {n} 个就够了", "fr": "Encore {n}, et ce sera suffisant"},
    "q_lookup": {"en": "Look it up", "zh": "查一下", "fr": "Rechercher"},
    "q_lookup_tip": {"en": "Searches the web for these words. Nothing else is sent.", "zh": "用这几个字在网上搜一下。别的什么都不发。", "fr": "Recherche ces mots sur le Web. Rien d’autre n’est envoyé."},
    "q_when": {"en": "Each purchase", "zh": "每一笔", "fr": "Chaque achat"},
    "q_each": {"en": "Each one", "zh": "每一笔", "fr": "Chaque opération"},
    "q_more_n": {"en": "…and {n} more", "zh": "……还有 {n} 笔", "fr": "… et {n} autres"},
    "q_same_days": {"en": "Also paid those days", "zh": "那几天还付了", "fr": "Également payé ces jours-là"},
    "q_same_day_acct": {"en": "Also in this account that day", "zh": "那天这个账户还有", "fr": "Aussi dans ce compte ce jour-là"},
    "q_nothing_else": {"en": "Nothing else moved.", "zh": "没有别的进出。", "fr": "Aucun autre mouvement."},
    "q_match": {"en": "Looks like the other end: {name}, {date}", "zh": "看起来另一头在：{name}，{date}", "fr": "Contrepartie probable : {name}, {date}"},
    "q_every_week": {"en": "every week", "zh": "每周", "fr": "toutes les semaines"},
    "q_every_2weeks": {"en": "every other week", "zh": "每两周", "fr": "toutes les deux semaines"},
    "q_every_month": {"en": "every month", "zh": "每个月", "fr": "tous les mois"},
    "q_on_weekday": {"en": "on a {day}", "zh": "都在{day}", "fr": "le {day}"},
    "q_same_amount": {"en": "the same amount each time", "zh": "每次金额相同", "fr": "le même montant chaque fois"},
    "q_about": {"en": "about {amount} each time", "zh": "每次大约 {amount}", "fr": "environ {amount} chaque fois"},
    "q_month_start": {"en": "at the start of the month", "zh": "在月初", "fr": "en début de mois"},
    "q_month_end": {"en": "at the end of the month", "zh": "在月底", "fr": "en fin de mois"},
    "q_weekdays": {"en": "Mon,Tue,Wed,Thu,Fri,Sat,Sun", "zh": "周一,周二,周三,周四,周五,周六,周日", "fr": "lun.,mar.,mer.,jeu.,ven.,sam.,dim."},
    "q_unsure": {"en": "Not sure", "zh": "不确定", "fr": "Je ne sais pas"},
    "q_one_answer": {"en": "One answer covers all {n}.", "zh": "答一次，{n} 笔都算。", "fr": "Une seule réponse vaut pour les {n}."},
    "q_group_out": {"en": "{amount} left the account {n} times, to someone with no name on it. What was it?", "zh": "{amount} 转出去了 {n} 次，对方没有名字。这是什么？", "fr": "{amount} est sorti du compte {n} fois, vers un destinataire sans nom. De quoi s’agissait-il ?"},
    "q_group_in": {"en": "{amount} came in {n} times, with no name on it. What was it?", "zh": "{amount} 进来了 {n} 次，没有名字。这是什么？", "fr": "{amount} est entré {n} fois, sans nom. De quoi s’agissait-il ?"},
    "q_enough_h": {"en": "That is enough", "zh": "够了", "fr": "C’est suffisant"},
    "q_enough_p": {"en": "{pct}% of your spending is sorted. The rest can wait.", "zh": "{pct}% 的支出已经归类。剩下的可以以后再说。", "fr": "{pct} % de vos dépenses sont classées. Le reste peut attendre."},
    "q_left_small_one": {"en": "Left as Other: {n} small merchant, {amount}", "zh": "留在「其他」：{n} 个小商户，共 {amount}", "fr": "Laissé dans Autre : {n} petit commerçant, {amount}"},
    "q_left_small_many": {"en": "Left as Other: {n} small merchants, {amount}", "zh": "留在「其他」：{n} 个小商户，共 {amount}", "fr": "Laissés dans Autre : {n} petits commerçants, {amount}"},
    "q_left_unsure": {"en": "Not sure: {n}, {amount}", "zh": "不确定：{n} 个，共 {amount}", "fr": "Réponses « Je ne sais pas » : {n}, {amount}"},
    "q_left_money": {"en": "Money in, and small amounts out, with no name: {n} to answer", "zh": "没写名字的进账和小额转出：{n} 个要回答", "fr": "Entrées d’argent et petites sorties sans nom : {n} à traiter"},
    "q_do_money": {"en": "Answer those {n}", "zh": "回答这 {n} 个", "fr": "Les traiter ({n})"},
    "q_do_small": {"en": "Sort the small ones too", "zh": "小的也归一下", "fr": "Classer aussi les petits commerçants"},
    "q_finish": {"en": "Done", "zh": "完成", "fr": "Terminé"},
    "q_of": {"en": "{i} of {n}", "zh": "第 {i} 个，共 {n} 个", "fr": "{i} sur {n}"},
    # a transfer out to an account not listed: whose it is first, a category only if it was spent
    "own_account": {"en": "My own account", "zh": "我自己的账户", "fr": "Mon propre compte"},
    "spent_it": {"en": "I spent it", "zh": "是一笔消费", "fr": "C’est une dépense"},
    "lent_it": {"en": "I lent it", "zh": "借给别人", "fr": "Je l’ai prêté"},
    "lent_to": {"en": "Who did you lend it to?", "zh": "借给谁？", "fr": "À qui l’avez-vous prêté ?"},
    "lent_ph": {"en": "A name or what you call them", "zh": "名字或称呼", "fr": "Un nom ou un surnom"},
    "lent_save": {"en": "Save", "zh": "记下", "fr": "Enregistrer"},
    "lent_need": {"en": "Enter who you lent it to", "zh": "先写借给谁", "fr": "Indiquez à qui vous l’avez prêté"},
    "spent_on": {"en": "On what?", "zh": "花在哪一类？", "fr": "Dans quelle catégorie ?"},
    "q_next": {"en": "Next", "zh": "下一个", "fr": "Suivant"},
    "q_done_n": {"en": "{n} answered", "zh": "已回答 {n} 个", "fr": "Réponses : {n}"},
    "more_h": {"en": "More", "zh": "更多", "fr": "Autres options"},
    "filed_before": {"en": "Change a merchant filed earlier", "zh": "修改以前归过类的商户", "fr": "Modifier un commerçant déjà classé"},
    # — a run that stopped: a code, one line, the text to copy (applog.report), where the log is
    "err_copy": {"en": "Copy report", "zh": "复制报告", "fr": "Copier le rapport"}, "err_copied": {"en": "Copied", "zh": "已复制", "fr": "Copié"},
    "err_log": {"en": "Log", "zh": "日志", "fr": "Journal"},
    "err_code": {"en": "Error code", "zh": "错误代码", "fr": "Code d’erreur"}, "err_run": {"en": "Run", "zh": "运行编号", "fr": "N° d’exécution"},
    "err_safe": {"en": "Your files are still here.", "zh": "你的文件都还在。", "fr": "Vos fichiers sont toujours là."}, "err_stopped_h": {"en": "The program stopped here.", "zh": "程序在这里停下了。", "fr": "Le programme s’est arrêté ici."}, "err_try": {"en": "Try again", "zh": "再试一次", "fr": "Réessayer"}, "err_close": {"en": "Close", "zh": "关闭", "fr": "Fermer"}, "err_show": {"en": "Show log", "zh": "显示日志", "fr": "Afficher le journal"}, "err_details": {"en": "Details", "zh": "详情", "fr": "Détails"},
    "err_start": {"en": "FIRE Toad could not start.\n\n{code}\n{message}", "zh": "FIRE蛙 没能启动。\n\n{code}\n{message}", "fr": "FIRE Toad n’a pas pu démarrer.\n\n{code}\n{message}"},
    # — the app's first launch (app.py), before there is a folder: the system's language, one at a time
    "welcome": {"en": "Welcome to FIRE Toad. Everything it keeps is in one folder on this Mac.",
                "zh": "欢迎使用 FIRE蛙。它的所有内容都放在这台 Mac 上的一个文件夹里。", "fr": "Bienvenue dans FIRE Toad. Tout ce qu’il conserve se trouve dans un seul dossier sur ce Mac."},
    "create_folder": {"en": "Create my folder", "zh": "新建文件夹", "fr": "Créer mon dossier"},
    "open_folder": {"en": "Open my folder", "zh": "打开文件夹", "fr": "Ouvrir mon dossier"},
    "choose_again": {"en": "Choose again", "zh": "重新选择", "fr": "Choisir de nouveau"},
    "quit": {"en": "Quit", "zh": "退出", "fr": "Quitter"},
    "choose_prompt": {"en": "Choose your FIRE Toad folder", "zh": "选择你的 FIRE蛙 文件夹", "fr": "Choisissez votre dossier FIRE Toad"},
    "not_a_folder": {"en": "This is not a FIRE Toad folder: {path}", "zh": "这不是 FIRE蛙 文件夹：{path}", "fr": "Ce n’est pas un dossier FIRE Toad : {path}"},
    "your_folder": {"en": "Your folder: {path}", "zh": "你的文件夹：{path}", "fr": "Votre dossier : {path}"},
    # — the packaged app's own window (appwindow.py, 2026-12-06): its title in the page's language,
    # and the question when it is closed while something is being written
    "win_title": {"en": "FIRE Toad", "zh": "FIRE蛙", "fr": "FIRE Toad"},
    "quit_busy_import": {"en": "An import is still running. Quitting now would stop it before it finishes.",
                         "zh": "导入正在进行，现在退出会使它中途停止。", "fr": "Une importation est encore en cours. Quitter maintenant l’interromprait avant la fin."},
    "quit_busy_setup": {"en": "The setup is still running. Quitting now would stop it before it finishes.",
                        "zh": "建账正在进行，现在退出会使它中途停止。", "fr": "La configuration est encore en cours. Quitter maintenant l’interromprait avant la fin."},
    "quit_busy_save": {"en": "Your changes are still being saved. Quitting now would stop the save before it finishes.",
                       "zh": "更改正在保存，现在退出会使保存中途停止。", "fr": "Vos modifications sont encore en cours d’enregistrement. Quitter maintenant interromprait l’enregistrement avant la fin."},
    "quit_when_done": {"en": "Quit when it finishes", "zh": "完成后退出", "fr": "Quitter une fois terminé"},
    "quit_keep": {"en": "Keep using FIRE Toad", "zh": "继续使用", "fr": "Continuer à utiliser FIRE Toad"},
    "win_ok": {"en": "OK", "zh": "好", "fr": "OK"}, "win_cancel": {"en": "Cancel", "zh": "取消", "fr": "Annuler"},
    # — its menu bar, in the system's language like every Mac app's
    "m_about": {"en": "About FIRE Toad", "zh": "关于 FIRE蛙", "fr": "À propos de FIRE Toad"},
    "m_check_updates": {"en": "Check for Updates…", "zh": "检查更新…", "fr": "Rechercher les mises à jour…"},
    "m_hide": {"en": "Hide FIRE Toad", "zh": "隐藏 FIRE蛙", "fr": "Masquer FIRE Toad"},
    "m_hide_others": {"en": "Hide Others", "zh": "隐藏其他", "fr": "Masquer les autres"},
    "m_show_all": {"en": "Show All", "zh": "全部显示", "fr": "Tout afficher"},
    "m_quit": {"en": "Quit FIRE Toad", "zh": "退出 FIRE蛙", "fr": "Quitter FIRE Toad"},
    "m_file": {"en": "File", "zh": "文件", "fr": "Fichier"},
    "m_close": {"en": "Close Window", "zh": "关闭窗口", "fr": "Fermer la fenêtre"},
    "m_print": {"en": "Print…", "zh": "打印…", "fr": "Imprimer…"},
    "m_edit": {"en": "Edit", "zh": "编辑", "fr": "Édition"},
    "m_undo": {"en": "Undo", "zh": "撤销", "fr": "Annuler"}, "m_redo": {"en": "Redo", "zh": "重做", "fr": "Rétablir"},
    "m_cut": {"en": "Cut", "zh": "剪切", "fr": "Couper"}, "m_copy": {"en": "Copy", "zh": "拷贝", "fr": "Copier"},
    "m_paste": {"en": "Paste", "zh": "粘贴", "fr": "Coller"}, "m_select_all": {"en": "Select All", "zh": "全选", "fr": "Tout sélectionner"},
    "m_view": {"en": "View", "zh": "显示", "fr": "Présentation"},
    "m_actual": {"en": "Actual Size", "zh": "实际大小", "fr": "Taille réelle"},
    "m_zoom_in": {"en": "Zoom In", "zh": "放大", "fr": "Zoom avant"}, "m_zoom_out": {"en": "Zoom Out", "zh": "缩小", "fr": "Zoom arrière"},
    "m_reload": {"en": "Reload Page", "zh": "重新载入页面", "fr": "Recharger la page"},
    "m_history": {"en": "History", "zh": "历史记录", "fr": "Historique"},
    "m_back": {"en": "Back", "zh": "返回", "fr": "Précédent"}, "m_forward": {"en": "Forward", "zh": "前进", "fr": "Suivant"},
    "m_window": {"en": "Window", "zh": "窗口", "fr": "Fenêtre"},
    "m_minimize": {"en": "Minimize", "zh": "最小化", "fr": "Placer dans le Dock"}, "m_zoom": {"en": "Zoom", "zh": "缩放", "fr": "Réduire/agrandir"},
    "m_front": {"en": "Bring All to Front", "zh": "前置全部窗口", "fr": "Tout ramener au premier plan"},
}

# Why the import kept a file back, or stopped (update.py plan.hold / plan.stop): one key each, said
# in the user's language on the panel and at the end of the setup (1.4.0, R8). The chat and the
# log keep the English sentence the import prints.
HOLD = {
    "h_mismatch": {"en": "The {doc} statement to {upto} does not follow the statement beside it ({closed} on {closed_on}, then {opened} on {opened_on}). Check the file, then add it again.",
                   "zh": "{doc}截至{upto}的对账单与相邻对账单衔接不上（{closed_on}余额 {closed}，{opened_on}余额 {opened}）。请核对文件后重新上传。", "fr": "Le relevé {doc} au {upto} ne fait pas suite au relevé voisin ({closed} le {closed_on}, puis {opened} le {opened_on}). Vérifiez le fichier, puis ajoutez-le de nouveau."},
    "h_overlap": {"en": "The {doc} statement to {upto} covers {from} to {to}, part of which is already recorded ({other_from} to {other_to}).",
                  "zh": "{doc}截至{upto}的对账单期间为{from}至{to}，与已记录的期间（{other_from}至{other_to}）重叠。", "fr": "Le relevé {doc} au {upto} couvre la période du {from} au {to}, dont une partie est déjà enregistrée (du {other_from} au {other_to})."},
    "h_hand_sum": {"en": "{doc}: the transcription does not add up to the statement's totals. Check it, then add it again.",
                   "zh": "{doc}：转录内容与对账单合计不符。请核对后重新上传。", "fr": "{doc} : la transcription ne correspond pas aux totaux du relevé. Vérifiez-la, puis ajoutez-la de nouveau."},
    "h_hand_shape": {"en": "The transcription of this file is not in a form the import can read.", "zh": "该文件的转录格式无法读取。", "fr": "La transcription de ce fichier n’est pas dans un format lisible par l’importation."},
    "h_hand_doc": {"en": "The transcription names a document that is not registered ({doc}).", "zh": "转录内容指向未登记的文件类型（{doc}）。", "fr": "La transcription désigne un document qui n’est pas répertorié ({doc})."},
    # a statement that runs past the day its account was closed (live.py): the panel puts the two
    # ways on beside it, held_reopen and file_remove
    "h_closed": {"en": "{acct} is closed, but a statement for it was dropped in.", "zh": "{acct} 已停用，但收到了该账户的对账单。",
                 "fr": "{acct} est fermé, mais un relevé de ce compte a été déposé."},
    "s_needs_balance": {"en": "The {doc} download has no running balance for {acct}. Enter the balance your banking app shows.",
                        "zh": "{doc}下载文件没有{acct}的余额。请填写网上银行显示的当前余额。", "fr": "Le téléchargement {doc} ne contient pas de solde progressif pour {acct}. Entrez le solde qu’affiche votre application bancaire."},
    "s_export_accounts_one": {"en": "{file} contains {n} account that is not registered ({ids}). Say below what it is for.",
                          "zh": "{file} 包含 {n} 个未登记的账户（{ids}），请在下面选择它的用途。", "fr": "{file} contient {n} compte non répertorié ({ids}). Indiquez ci-dessous à quoi il sert."},
    "s_export_accounts_many": {"en": "{file} contains {n} accounts that are not registered ({ids}). Say below what each is for.",
                          "zh": "{file} 包含 {n} 个未登记的账户（{ids}），请在下面逐一选择用途。", "fr": "{file} contient {n} comptes non répertoriés ({ids}). Indiquez ci-dessous à quoi sert chacun."},
}
# Dates, lists and sentences as each language writes them: the panel's helpers read these, never
# the language's name (strings.day, months, the page's TN and srcSay).
S.update({
    **{f"month_{i}": {"en": m, "zh": f"{i}月", "fr": f} for i, (m, f) in enumerate(zip(
        ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
        ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juill.", "août", "sept.", "oct.", "nov.", "déc.")), 1)},
    "list_sep": {"en": ", ", "zh": "、", "fr": ", "},
    "comma": {"en": ", ", "zh": "，", "fr": ", "},
    "sentence_gap": {"en": " ", "zh": "", "fr": " "},
    "label_colon": {"en": ": ", "zh": "：", "fr": "\u00a0: "},
    "full_stop": {"en": ". ", "zh": "。", "fr": ". "},
    "date_md": {"en": "{mon} {d}", "zh": "{mon}{d}日", "fr": "{d} {mon}"},
    "date_mdy": {"en": "{mon} {d}, {yyyy}", "zh": "{yyyy}年{mon}{d}日", "fr": "{d} {mon} {yyyy}"},
    "date_wd": {"en": "{wd} {date}", "zh": "{date}（{wd}）", "fr": "{wd} {date}"},
    "date_day_1": {"en": "{n}", "zh": "{n}", "fr": "{n}er"},
    # where an import says a row came from ("Primary Chequing statement to Jul 5"), said again
    "src_to": {"en": "{acct} statement to {date}", "zh": "{acct} 对账单（到 {date}）", "fr": "Relevé {acct} jusqu’au {date}"},
    "src_to2": {"en": "{acct} statement to {date}, {date2}", "zh": "{acct} 对账单（到 {date}），{date2}",
                "fr": "Relevé {acct} jusqu’au {date}, {date2}"},
    # Finder's names for the home folders, as a notification says where the folder was made
    "finder_Documents": {"en": "Documents", "zh": "文稿", "fr": "Documents"},
    "finder_Desktop": {"en": "Desktop", "zh": "桌面", "fr": "Bureau"},
    "finder_Downloads": {"en": "Downloads", "zh": "下载", "fr": "Téléchargements"},
})
S.update(HOLD)


def _row(table, lang, key, kw):
    """The row for `key`: with a count `n`, the form the language says it in (`key_one` /
    `key_many`, languages.plural) when the table has the pair, else `key` itself."""
    if "n" in kw:
        r = table.get(f"{key}_{languages.plural(lang, kw['n'])}")
        if r:
            return r
    return table.get(key)


def t(lang, key, **kw):
    """The string for `key` in `lang` (English when the language has none), formatted. A
    placeholder may not be called `lang` or `key` (the panel crashed on `{key}` once a broker
    export was missing, 2026-11-07, found by the first full simulation). A count says its own
    plural: with `n`, the row `key_one` or `key_many`, by the language's rule — "1 file", "3
    files", 「0 fichier」."""
    text = languages.text(_row(S, lang, key, kw), lang)
    if text is None:
        return key
    try:
        return text.format(**kw) if kw else text
    except (KeyError, IndexError):
        return text


def month(lang, m):
    """'2026-11' → 'Nov' / '11月' / 'nov.'; anything else as it is."""
    m = str(m or "")
    if len(m) == 7 and m[4] == "-" and m[5:].isdigit():
        return t(lang, f"month_{int(m[5:])}")
    return m


def months(lang, ms):
    return t(lang, "list_sep").join(month(lang, m) for m in (ms or []))


def day(lang, iso):
    """A date as the panel says it: "Oct 23", 「10月23日」, 「23 oct.」."""
    y, m, d = iso.split("-")
    return t(lang, "date_md", mon=month(lang, f"{y}-{m}"), d=date_day(lang, int(d)))


def day_s(lang, iso):
    """A date with its year: "Mar 6, 2026", 「2026年3月6日」."""
    if not iso:
        return ""
    y, m, d = iso.split("-")
    return t(lang, "date_mdy", mon=month(lang, f"{y}-{m}"), d=date_day(lang, int(d)), yyyy=y)


def date_day(lang, d):
    """The day as a date writes it: "1" / 「1er」 (`date_day_<n>` where a language has one)."""
    return t(lang, f"date_day_{d}", n=d) if f"date_day_{d}" in S else str(d)


def wday(lang, iso):
    """A date with its weekday: "Tue Aug 11", 「8月11日（周二）」."""
    import datetime as _dt
    w = t(lang, "q_weekdays").split(",")[_dt.date.fromisoformat(iso).weekday()]
    return t(lang, "date_wd", date=day(lang, iso), wd=w)


def full_stop(lang):
    """What ends a sentence before the next one: ". " / 「。」."""
    return t(lang, "full_stop")


# The strings the page needs after load (progress hints, prompts): each key once
# (tests/test_panel_words.py).
JS_KEYS = ("r_dry_h", "r_done_h", "r_files", "r_none_read", "r_counts", "c_statements", "c_ledger rows", "c_purchases", "c_refunds",
        "r_by_hand", "r_untyped", "r_unknown", "r_unknown_ask", "r_stopped", "r_nothing_written", "r_changed", "r_noticed",
        "r_held", "r_gaps", *HOLD, "held_reopen", "file_remove", "file_removing", "file_busy", "file_not_removed",
        "r_raw",
        "q_money_h", "q_accepted", "q_change", "q_unknown_h", "q_unknown_intro",
        "q_meta", "q_paid_to", "q_skip", "q_skip_all", "q_other_now", "q_other_after", "q_left", "q_cards_done", "q_more", "q_brand", "q_of", "q_next", "q_done_n", "unanswered_keep", "own_account", "spent_it", "lent_it", "lent_to", "lent_ph", "lent_save", "lent_need", "spent_on", "save_answers", "go", "dry_hint",
        "q_undo_card", "q_saved_one", "q_saving_one", "q_save_failed", "q_resume", "m_moved",
        "q_sorted", "q_line", "q_to_line", "q_lookup", "q_lookup_tip", "q_when", "q_each", "q_more_n", "q_same_days", "q_same_day_acct",
        "q_nothing_else", "q_match", "q_every_week", "q_every_2weeks", "q_every_month", "q_on_weekday", "q_same_amount", "q_about",
        "q_month_start", "q_month_end", "q_weekdays", "q_unsure", "q_one_answer", "q_group_out", "q_group_in", "q_enough_h", "q_enough_p",
        "q_left_small", "q_left_unsure", "q_left_money", "q_do_money", "q_do_small", "q_finish",
        "filed_as", "tab_newer", "tab_closed", "q_paid1", "q_paid1_na", "q_paidn", "q_paidn_na", "q_into", "q_out_of", "q_for_now", "q_ask_buy", "q_ask_for", "q_same_day1", "seen_n", "in_ledger",
        "dry_running", "dry_stop", "dry_plan", "v2_h", "v2_none_h", "v2_run", "v2_done", "go_running", "go_busy", "go_done", "go_failed",
        "failed_lines", "saving", "saved_rebuilt", "not_saved", "saved", "already", "refused", "refused_format",
        "cands_note", "cands_none", "near", "date_read", "refresh_running", "refresh_done", "refresh_failed",
        "ai_ask", "ai_ask1", "ai_turn_on", "ai_not_now", "ai_nothing_sent", "ai_asking", "ai_sug",
        "ai_fail_key", "ai_fail_credit", "ai_fail_busy", "ai_fail_network", "ai_fail_closed", "ai_fail_error", "ai_fail_cut", "ai_fail_go_on", "ai_fail_go_on_cut", "ai_again",
        "err_copy", "err_copied", "err_log", "err_code", "err_run", "err_safe", "err_stopped_h",
        "err_try", "err_close", "err_show", "err_details",
        "attach_q", "attach_new", "attach_go", "ask_saving",
        "attach_running", "attach_done", "attach_done_none", "attach_added", "attach_next",
        "export_added", "export_not_mine", "export_pick",
        "q_pay_stub_next", "save")
JS_KEYS += ("list_sep", "comma", "sentence_gap", "label_colon", "date_md", "date_wd", "src_to", "src_to2", "date_day_1",
         *(f"month_{i}" for i in range(1, 13)))


def js_strings(lang):
    """The strings the page needs after load (progress hints, prompts), as a dict for one language."""
    # a count's two forms travel together; the page picks one by the language's rule (TN)
    forms = [f for k in JS_KEYS for f in (k, k + "_one", k + "_many") if f in S]
    out = {k: languages.text(S[k], lang) for k in forms}
    # a pay question answered by typing shows the setup's own names for a stub's parts
    out.update({k: languages.text(W[k], lang) for k in W if k.startswith("w_stub_") and k[7:] in
                ("gross", "tax", "cpp", "ei", "pension", "other", "net", "off")})
    return out


# ---------------------------------------------------------------- the setup wizard
W = {
    "w_title": {"en": "Set up your folder", "zh": "建账", "fr": "Configurer votre dossier"},
    "w_step": {"en": "Step {i} of {n}: {name}", "zh": "第 {i} 步，共 {n} 步：{name}", "fr": "Étape {i} sur {n} : {name}"},
    "w_s1": {"en": "Your details", "zh": "基本信息", "fr": "Vos renseignements"}, "w_s2": {"en": "Files and accounts", "zh": "文件和账户", "fr": "Fichiers et comptes"},
    "w_basic_h": {"en": "Enter your details", "zh": "填写你的基本信息", "fr": "Saisissez vos renseignements"},
    "w_s5": {"en": "Goal", "zh": "目标", "fr": "Objectif"},
    "w_s7": {"en": "Build", "zh": "生成", "fr": "Génération"},
    # the sixth step is the categorizing the panel shows after the build (2026-12-04)
    "w_s8": {"en": "Categorize", "zh": "归类", "fr": "Classement"},
    # why a press could not go on, beside the button (DESIGN.md 6a rule 9; agreed 2026-12-04)
    "w_why_goal": {"en": "Choose one first", "zh": "先选一个", "fr": "Choisissez d’abord une option"},
    "w_why_name": {"en": "Enter your name first", "zh": "先填你的名字", "fr": "Entrez d’abord votre nom"},
    "w_why_born": {"en": "Enter the year of birth as four digits, for example 1993", "zh": "出生年要填四位数，例如 1993", "fr": "Entrez l’année de naissance en quatre chiffres, par exemple 1993"},
    "w_why_added": {"en": "Enter this account's bank and name first", "zh": "先填这个账户的银行和名字", "fr": "Entrez d’abord la banque et le nom de ce compte"},
    # the example of a cost that starts later, for someone who already said they pay rent
    "w_back": {"en": "Back", "zh": "上一步", "fr": "Retour"}, "w_next": {"en": "Next", "zh": "下一步", "fr": "Suivant"},
    # the readiness check, shown on the files screen only when something is missing
    "w_need_h": {"en": "Before the statements can be read", "zh": "读对账单之前还缺一样东西", "fr": "Avant de pouvoir lire les relevés"},
    "w_py_old": {"en": "Python {v} is too old — {min} or newer is needed (python.org)", "zh": "Python {v} 太旧——需要 {min} 或更新（python.org）", "fr": "Python {v} est trop ancien — la version {min} ou une version plus récente est requise (python.org)"},
    "w_pdf_missing": {"en": "the PDF reader is missing — statements cannot be read until it is installed. In a terminal:", "zh": "缺 PDF 读取器——装上之前读不了对账单。在终端里运行：", "fr": "le lecteur PDF est manquant — les relevés ne peuvent pas être lus tant qu’il n’est pas installé. Dans un terminal :"},
    "w_need_then": {"en": "Then reload this page.", "zh": "装好后刷新这一页。", "fr": "Rechargez ensuite cette page."},
    "w_nothing": {"en": "nothing to report", "zh": "没有要报告的", "fr": "rien à signaler"},
    # 2 files
    "w_files_h": {"en": "Bring your last 1–3 months", "zh": "准备最近 1–3 个月的文件", "fr": "Réunissez les fichiers de vos 1 à 3 derniers mois"},
    "w_how_long": {"en": "How long?", "zh": "要多久？", "fr": "Combien de temps ?"},
    "w_files_q": {"en": "Any file names will do: each file is recognised by what it contains.", "zh": "文件名可以任意，程序按文件内容识别。", "fr": "Peu importe le nom des fichiers : chacun est reconnu d’après son contenu."},
    "w_files_1": {"en": "Bank and card statements (PDF or OFX)", "zh": "银行和信用卡对账单（PDF 或 OFX）", "fr": "Relevés bancaires et de carte de crédit (PDF ou OFX)"},
    "w_files_2": {"en": "Broker exports (CSV)", "zh": "券商导出（CSV）", "fr": "Exportations de courtier (CSV)"},
    "w_files_3": {"en": "Screenshots of accounts abroad", "zh": "境外账户的截图", "fr": "Captures d’écran de comptes à l’étranger"},
    "w_long_1": {"en": "Download from each bank", "zh": "从每家银行下载", "fr": "Téléchargement auprès de chaque banque"}, "w_long_1v": {"en": "5–10 min", "zh": "5–10 分钟", "fr": "5 à 10 min"},
    "w_long_2": {"en": "These {n} screens", "zh": "这里的 {n} 屏", "fr": "Ces {n} écrans"}, "w_long_2v": {"en": "5–8 min", "zh": "5–8 分钟", "fr": "5 à 8 min"},
    "w_long_3": {"en": "Categorize what is left", "zh": "给剩下的归类", "fr": "Classer ce qui reste"}, "w_long_3v": {"en": "5–10 min", "zh": "5–10 分钟", "fr": "5 à 10 min"},
    "w_long_sum": {"en": "One bank and a broker", "zh": "一家银行加一家券商", "fr": "Une banque et un courtier"}, "w_long_sumv": {"en": "20–30 min", "zh": "20–30 分钟", "fr": "20 à 30 min"},
    "w_refused_format": {"en": "{name}: FIRE Toad cannot read this kind of file. It takes PDF, CSV, OFX and screenshots.",
                         "zh": "{name}：这种格式读不了，只收 PDF、CSV、OFX 和截图",
                         "fr": "{name} : FIRE Toad ne lit pas ce type de fichier. Il accepte PDF, CSV, OFX et captures d’écran."},
    "w_drop": {"en": "Drop files here", "zh": "把文件拖到这里", "fr": "Déposez les fichiers ici"}, "w_or_choose": {"en": "or choose files", "zh": "或选择文件", "fr": "ou choisissez des fichiers"},
    "w_none_yet": {"en": "nothing yet", "zh": "还没有文件", "fr": "rien pour l’instant"},
    # Remove, beside a file on the setup's screen: the panel's words (file_remove and the three after it)
    "w_file_remove": S["file_remove"], "w_file_removing": S["file_removing"],
    "w_file_busy": S["file_busy"], "w_file_not_removed": S["file_not_removed"],
    "w_saving": {"en": "saving …", "zh": "正在保存…", "fr": "enregistrement…"}, "w_reading": {"en": "saved — reading the files …", "zh": "已保存——正在读文件…", "fr": "enregistré — lecture des fichiers…"},
    "w_drafted_one": {"en": "✓ {n} account drafted from these files", "zh": "✓ 从这些文件里起草了 {n} 个账户", "fr": "✓ {n} compte préparé à partir de ces fichiers"},
    "w_drafted_many": {"en": "✓ {n} accounts drafted from these files", "zh": "✓ 从这些文件里起草了 {n} 个账户", "fr": "✓ {n} comptes préparés à partir de ces fichiers"},
    # 3 accounts
    "w_name_l": {"en": "Your name", "zh": "你的名字", "fr": "Votre nom"},
    "w_name_says": {"en": " (the statements say {who})", "zh": "（对账单上写的是 {who}）", "fr": " (les relevés indiquent {who})"},
    "w_name_ph": {"en": "your name", "zh": "你的名字", "fr": "votre nom"},
    "w_born_l": {"en": "Year of birth (optional)", "zh": "出生年（可不填）", "fr": "Année de naissance (facultatif)"},
    "w_born_ph": {"en": "e.g. 1993", "zh": "例如 1993", "fr": "p. ex. 1993"},
    "w_acc_q": {"en": "Each account is filled in for you. Change only what is wrong.", "zh": "每个账户都已替你填好，只改不对的。", "fr": "Chaque compte est déjà rempli pour vous. Modifiez seulement ce qui est inexact."},
    "w_no_balance": {"en": "no balance in the files", "zh": "文件里没有余额", "fr": "aucun solde dans les fichiers"},
    "w_cur_CAD": {"en": "Canadian dollars", "zh": "加元", "fr": "Dollars canadiens"},
    "w_cur_USD": {"en": "US dollars", "zh": "美元", "fr": "Dollars américains"},
    "w_cur_csv": {"en": "the download does not say the currency", "zh": "下载文件未注明币种", "fr": "le téléchargement n’indique pas la devise"},
    "w_call_it": {"en": "what you call it", "zh": "你怎么叫它", "fr": "le nom que vous lui donnez"},
    "w_bal_ph": {"en": "the balance the app shows", "zh": "App 上显示的余额", "fr": "le solde affiché dans l’application"},
    "w_debt": {"en": "Debt", "zh": "负债", "fr": "Dette"},
    "w_missing": {"en": "Is an account missing?", "zh": "少了哪个账户？", "fr": "Il manque un compte ?"},
    "w_missing_tail": {"en": "Add it with today's balance.", "zh": "加上它，填今天的余额。", "fr": "Ajoutez-le avec le solde d’aujourd’hui."},
    "w_add_acc": {"en": "+ add an account", "zh": "+ 加一个账户", "fr": "+ ajouter un compte"},
    "w_ofx_q": {"en": "{file} is a bank download that names its accounts by number, not the bank. Which bank is it from?",
                "zh": "{file} 是银行下载的文件，里面只有账号没有银行名。它来自哪家银行？", "fr": "{file} est un téléchargement bancaire qui désigne ses comptes par numéro, sans nommer la banque. De quelle banque provient-il ?"},
    "w_ofx_ph": {"en": "the bank's name, e.g. RBC", "zh": "银行名，例如 RBC", "fr": "le nom de la banque, p. ex. RBC"},
    "w_inst_ph": {"en": "bank or broker", "zh": "银行或券商", "fr": "banque ou courtier"}, "w_balance_ph": {"en": "balance", "zh": "余额", "fr": "solde"},
    "w_col_acc": {"en": "Account", "zh": "账户", "fr": "Compte"}, "w_col_bal": {"en": "Balance", "zh": "余额", "fr": "Solde"}, "w_col_for": {"en": "Used for", "zh": "用途", "fr": "Utilisation"},
    "w_roles_h": {"en": "What do these mean?", "zh": "这些是什么意思？", "fr": "Que signifient ces choix ?"},
    "role_not-mine": {"en": "Not mine", "zh": "不是我的", "fr": "Ne m’appartient pas"}, "role_not-mine_why": {"en": "someone else's money: left out of every figure", "zh": "别人的钱：不算进任何数字", "fr": "l’argent de quelqu’un d’autre : exclu de tous les chiffres"},
    "role_debt_why": {"en": "subtracted from what you own", "zh": "从你的资产里扣掉", "fr": "soustraite de ce que vous possédez"},
    "role_buffer": {"en": "Cash on hand", "zh": "日常资金", "fr": "Liquidités disponibles"}, "role_buffer_why": {"en": "cash I spend from or keep on hand", "zh": "日常收支用的银行账户和现金", "fr": "l’argent que je dépense au quotidien ou que je garde sous la main"},
    "role_grow": {"en": "Long-term investments", "zh": "长期投资", "fr": "Placements à long terme"}, "role_grow_why": {"en": "invested for the long run — the portfolio", "zh": "为长期增值持有，计入投资组合", "fr": "investi pour le long terme — le portefeuille"},
    "role_set-aside": {"en": "Set aside", "zh": "专款专用", "fr": "Mis de côté"}, "role_set-aside_why": {"en": "already has a purpose: a first home, an emergency fund", "zh": "已经有用途：首付、应急金", "fr": "déjà affecté à un but : une première maison, un fonds d’urgence"},
    "role_none": {"en": "Non-financial assets", "zh": "非金融资产", "fr": "Actifs non financiers"}, "role_none_why": {"en": "a home, a car — counted, neither growing nor spent", "zh": "房产、汽车等，计入净值，不算投资，也不算日常资金", "fr": "une maison, une voiture — comptées dans la valeur nette, sans être ni placées ni dépensées"},
    # 4 money
    # income and spending, two screens (2026-12-10); income is a card a pay, with its pay stub
    "w_s_income": {"en": "Income", "zh": "每月收入", "fr": "Revenus"},
    "w_s_spend": {"en": "Spending", "zh": "每月支出", "fr": "Dépenses"},
    "w_income_h": {"en": "Check your income each month", "zh": "核对每月收入", "fr": "Vérifiez vos revenus du mois"},
    "w_income_q": {"en": "One card for each pay. Add a pay stub and you see the gross pay and the deductions.",
                   "zh": "每份工资一行。有工资单就放进来，看得到税前和扣款。",
                   "fr": "Une carte par paie. Ajoutez un talon de paie pour voir le salaire brut et les retenues."},
    "w_spend_h": {"en": "Check your spending each month", "zh": "核对每月支出", "fr": "Vérifiez vos dépenses du mois"},
    "w_income_prev": {"en": "Income a month (previous step)", "zh": "每月收入（上一步）", "fr": "Revenus mensuels (étape précédente)"},
    "w_per_time": {"en": "{amt} a pay", "zh": "每次 {amt}", "fr": "{amt} par paie"},
    "w_from_stub": {"en": "from your pay stub of {day}", "zh": "来自 {day}的工资单", "fr": "selon votre talon de paie du {day}"},
    "w_from_bank": {"en": "read from your bank deposits", "zh": "从银行入账读出", "fr": "lu dans vos dépôts bancaires"},
    "w_stub_payer": {"en": "Pay on your pay stub", "zh": "工资单上的工资", "fr": "Paie du talon de paie"},
    "w_stub_put": {"en": "Add a pay stub", "zh": "放工资单", "fr": "Ajouter un talon de paie"},
    "w_stub_type": {"en": "Type it", "zh": "自己填", "fr": "Le saisir"},
    "w_stub_why": {"en": "Add your latest pay stub: the gross pay, the deductions and how often you are paid are read in one go.",
                   "zh": "放一张最近的工资单，税前、扣款和多久发一次都能一次读准",
                   "fr": "Ajoutez votre dernier talon de paie : le brut, les retenues et la fréquence de paie sont lus d’un coup."},
    "w_stub_how": {"en": "How do I get a pay stub?", "zh": "怎么拿到工资单", "fr": "Comment obtenir un talon de paie ?"},
    "w_stub_how_a": {"en": "On your employer's payroll site (ADP, Ceridian Dayforce, Workday and the like), open Pay statements and download the latest one as a PDF.",
                     "zh": "在公司的发薪网站（如 ADP、Ceridian Dayforce、Workday）打开“Pay statements”或“工资单”，下载最近一张 PDF。",
                     "fr": "Sur le site de paie de votre employeur (ADP, Ceridian Dayforce, Workday, etc.), ouvrez les relevés de paie et téléchargez le dernier en PDF."},
    "w_stub_pdf_only": {"en": "Only a PDF pay stub downloaded from the payroll site. For a photo or a scan, choose Type it.",
                        "zh": "只收发薪网站下载的 PDF 工资单；照片或扫描件请点「自己填」",
                        "fr": "Seulement un talon de paie PDF téléchargé du site de paie. Pour une photo ou un scan, choisissez « Le saisir »."},
    "w_stub_unread": {"en": "This pay stub could not be read. Please type it.", "zh": "这张工资单读不出来，请自己填",
                      "fr": "Ce talon de paie n’a pas pu être lu. Veuillez le saisir."},
    "w_stub_off": {"en": "Gross less the deductions is {net}, not the {per} you are paid. Please check.",
                   "zh": "税前减扣款是 {net}，和到手 {per} 对不上，请核对",
                   "fr": "Le brut moins les retenues donne {net}, et non les {per} reçus. Veuillez vérifier."},
    "w_stub_gross": {"en": "Gross", "zh": "税前", "fr": "Brut"},
    "w_stub_tax": {"en": "Income tax", "zh": "所得税", "fr": "Impôt sur le revenu"},
    "w_stub_cpp": {"en": "CPP", "zh": "CPP", "fr": "RPC"},
    "w_stub_ei": {"en": "EI", "zh": "EI", "fr": "AE"},
    "w_stub_pension": {"en": "Pension or RRSP", "zh": "养老金或 RRSP", "fr": "Régime de retraite ou REER"},
    "w_stub_other": {"en": "Other deductions", "zh": "其他扣款", "fr": "Autres retenues"},
    "w_stub_net": {"en": "Net", "zh": "到手", "fr": "Net"},
    "w_files_stub": {"en": "A pay stub too, if you have one: then the next steps need nothing more",
                     "zh": "有工资单也一起放进来，下一步就不用再放",
                     "fr": "Un talon de paie aussi, si vous en avez un : les étapes suivantes n’en demanderont pas d’autre"},
    "w_told_stub": {"en": "Pay stub", "zh": "工资单", "fr": "Talon de paie"},
    "w_money_q": {"en": "This is your plan for a month, worked out from your files. Change what is wrong. The dashboard shows what actually happens, from your statements.", "zh": "这些是你每月的计划，从你的文件里算好了，只改不对的。看板上显示的实际数，按你的流水算。", "fr": "Voici votre plan pour un mois, calculé à partir de vos fichiers. Modifiez ce qui est faux. Le tableau de bord montre ce qui se passe vraiment, d’après vos relevés."},
    "w_take": {"en": "Income a month", "zh": "每月收入", "fr": "Revenus mensuels"},
    "w_take_none": {"en": "No payroll deposit in these statements. What is your income a month?", "zh": "这些对账单里没有工资入账。你每月收入多少？", "fr": "Aucun dépôt de paie dans ces relevés. Quels sont vos revenus par mois ?"},
    "w_invest": {"en": "To the broker", "zh": "转去券商", "fr": "Versé au courtier"},
    "w_everyday": {"en": "The everyday amount — guilt-free, no categories", "zh": "日常支出额度：不分类别，自由支配", "fr": "Le budget courant — à dépenser librement, sans catégories"},
    "w_everyday_sug": {"en": "From what your cards spent, an everyday amount of {sug} a month is suggested. Keep it, or change it",
                       "zh": "按卡上的消费，每月日常额度建议 {sug}。就这个，或者改掉", "fr": "D’après les dépenses de vos cartes, un budget courant de {sug} par mois est suggéré. Gardez-le ou modifiez-le"},
    "w_amonth": {"en": "a month", "zh": "每月", "fr": "par mois"},
    "w_keep": {"en": "continues after FIRE", "zh": "退休后还要付", "fr": "se poursuit après FIRE"}, "w_ends": {"en": "ends by then", "zh": "到那时已付完", "fr": "prend fin d’ici là"},
    "w_rent": {"en": "Monthly costs that start once you stop working", "zh": "不工作之后每月新增的开销", "fr": "Frais mensuels qui commencent quand vous cessez de travailler"},
    "w_planbase": {"en": "Planning spend a month, for the FIRE target (the everyday figure is the usual start)", "zh": "算 FIRE 目标用的每月规划支出（通常从日常额度起步）", "fr": "Dépenses prévues par mois, pour la cible FIRE (on part habituellement du budget courant)"},
    # 5 goal
    # the heading names what is tracked ("track this" did not), and neither answer is chosen
    # for the user; under it, what reaching it means (2026-12-02)
    "w_goal_h": {"en": "See when your investments could pay for your spending", "zh": "看看投资什么时候够你花", "fr": "Voyez quand vos placements pourraient couvrir vos dépenses"},
    "w_goal_show": {"en": "Show me", "zh": "要看", "fr": "Afficher"},
    # rent is asked, not looked for: the files seldom show it in a form a program can name
    "w_yes": {"en": "Yes", "zh": "是", "fr": "Oui"}, "w_no": {"en": "No", "zh": "不是", "fr": "Non"}, "w_goal_skip": {"en": "Not now", "zh": "先不用", "fr": "Pas maintenant"},
    "w_goal_hint": {"en": "You can turn it on later.", "zh": "以后可以再打开。", "fr": "Vous pourrez l’activer plus tard."},
    "w_pens_q": {"en": "Government pensions after you retire", "zh": "退休后政府发的养老金", "fr": "Pensions de l’État après la retraite"},
    "w_pens_sub": {"en": "Not what you hold today: what the government will pay you each month after you retire.",
                   "zh": "这不是你现在存了多少，是退休后政府每月发给你的钱。",
                   "fr": "Pas ce que vous détenez aujourd’hui : ce que l’État vous versera chaque mois après la retraite."},
    "w_pens_how": {"en": "How do I fill this in?", "zh": "怎么填？", "fr": "Comment remplir ?"},
    "w_pens_how_effect": {"en": "What it changes: only the drawdown. From the age each starts, it pays part of your spending, so less is taken from your investments. Left blank, the FIRE target is the same and the plan is only more cautious.",
                          "zh": "影响什么：只用于「提取期」，从开始领的那岁起替你付一部分支出，投资里少取一些。不填不影响 FIRE 目标，计划只是偏保守。",
                          "fr": "Ce que cela change : le décaissement seulement. Dès l’âge où chacune commence, elle paie une partie de vos dépenses, et l’on puise moins dans vos placements. Laissé vide, la cible FIRE ne change pas ; le plan est seulement plus prudent."},
    "w_pens_how_cpp": {"en": "CPP: the estimate in your My Service Canada account.",
                       "zh": "CPP：My Service Canada 账户里的估算金额。",
                       "fr": "RPC : l’estimation de votre compte en ligne de Service Canada."},
    "w_pens_how_oas": {"en": "OAS: the full amount × your years in Canada after age 18 ÷ 40, counting at most 40. The full amount is the one canada.ca gives for the current quarter.",
                       "zh": "OAS：全额 × 18 岁以后在加拿大住的年数 ÷ 40，最多算 40 年。全额以 canada.ca 当季公布的为准。",
                       "fr": "SV : le montant complet × vos années au Canada après 18 ans ÷ 40, au plus 40. Le montant complet est celui que canada.ca donne pour le trimestre."},
    "w_pens_how_age": {"en": "The age each starts: CPP between 60 and 70, OAS between 65 and 70, and the two may differ. The later it starts, the more it pays a month. If unsure, put 65.",
                       "zh": "几岁开始领：CPP 60–70 岁，OAS 65–70 岁，两个可以不同，晚领每月更多。拿不准就填 65。",
                       "fr": "L’âge du début : le RPC entre 60 et 70 ans, la SV entre 65 et 70 ans, et les deux peuvent différer. Plus elle commence tard, plus elle verse chaque mois. En cas de doute, indiquez 65."},
    "w_pens_amount": {"en": "a month from then", "zh": "那时每月发多少", "fr": "par mois dès lors"},
    "w_from_age": {"en": "starts at age", "zh": "几岁开始领", "fr": "âge du début"},
    "w_goal_blank": {"en": "Leave blank what you do not know; you can add it later in Settings.", "zh": "不知道的留空，以后可以在「设置」里填。", "fr": "Laissez vide ce que vous ne savez pas ; vous pourrez l’ajouter plus tard dans Réglages."},
    "w_rent_eg": {"en": "For example rent, or insurance your job pays today", "zh": "比如房租，或现在由工作支付的保险", "fr": "Par exemple, un loyer ou une assurance que votre employeur paie aujourd’hui"},
    # 7 build
    "w_build_h": {"en": "Build your page", "zh": "生成你的页面", "fr": "Générer votre page"},
    "w_build_q": {"en": "Check these, then build. Your files are read and your page is made.", "zh": "核对一下，然后生成。程序会读你的文件，做出你的页面。", "fr": "Vérifiez ces renseignements, puis lancez la génération. Vos fichiers seront lus et votre page sera créée."},
    "w_born_is": {"en": ", born {y}", "zh": "，{y} 年生", "fr": ", année de naissance : {y}"},
    "w_sum_acc_one": {"en": "{n} account from the files", "zh": "文件里的 {n} 个账户", "fr": "{n} compte tiré des fichiers"},
    "w_sum_acc_many": {"en": "{n} accounts from the files", "zh": "文件里的 {n} 个账户", "fr": "{n} comptes tirés des fichiers"}, "w_sum_added": {"en": " + {n} added", "zh": " + 手加 {n} 个", "fr": " + ajouts manuels : {n}"},
    "w_not_set": {"en": "not set", "zh": "未设置", "fr": "non défini"},
    "w_skipped": {"en": "Not now", "zh": "先不用", "fr": "Pas maintenant"},
    "w_later": {"en": "You can add these later:", "zh": "这些可以以后再加：", "fr": "Vous pourrez ajouter ces éléments plus tard :"},
    "later_files": {"en": "Files that were not recognised.", "zh": "没认出来的文件。", "fr": "Les fichiers qui n’ont pas été reconnus."},
    "w_build_hint": {"en": "It takes about a minute.", "zh": "大约一分钟。", "fr": "Cela prend environ une minute."},
    "w_building": {"en": "Building your page…", "zh": "正在生成你的页面…", "fr": "Génération de votre page…"},
    "w_build_it": {"en": "Build it", "zh": "开始生成", "fr": "Générer"},
    # a refusal wizard.apply names (`refused`), said in the user's language: shown on the Build
    # screen before the button, and in the dialog if a run gets that far (2026-11-29)
    "w_refused_no_accounts": {"en": "No account yet. Go back to Files and accounts and add one by hand with today's balance, or add a bank or card statement (PDF or OFX) or a broker export (CSV) there.",
                              "zh": "尚未添加任何账户。请返回「文件和账户」手动添加账户及当前余额，或在那里添加银行或信用卡对账单（PDF 或 OFX）或券商导出文件（CSV）。", "fr": "Aucun compte pour l’instant. Revenez à « Fichiers et comptes » et ajoutez-en un à la main avec le solde d’aujourd’hui, ou ajoutez-y un relevé bancaire ou de carte de crédit (PDF ou OFX) ou une exportation de courtier (CSV)."},
    # — setup with no statement (2026-11-29): the accounts and today's balances are typed, and a
    # statement can be added whenever there is one
    "w_files_none_ok": {"en": "No statement yet? You can continue: type your accounts and today's balances, and add statements whenever you have them.",
                        "zh": "暂无对账单也可继续：手动填写账户及当前余额，对账单可随时补交。", "fr": "Pas encore de relevé ? Vous pouvez continuer : saisissez vos comptes et leurs soldes d’aujourd’hui, et ajoutez les relevés dès que vous les aurez."},
    "w_acc_typed_q": {"en": "One row per account: the bank or broker, what you call it, today's balance and its kind.",
                      "zh": "每个账户一行：机构名称、账户名称、当前余额及账户类型。", "fr": "Une ligne par compte : la banque ou le courtier, le nom que vous lui donnez, le solde d’aujourd’hui et le type de compte."},
    "w_bal_typed": {"en": "Today's balance. Leave it blank to fill in later.", "zh": "填写当前余额；暂不填写的，可于月度导入时补填。", "fr": "Le solde d’aujourd’hui. Laissez vide pour le remplir plus tard."},
    "w_typed_note": {"en": "A balance typed here is asked for again each month in the monthly import, until a statement for the account arrives. The statement's balance then replaces it.",
                     "zh": "手动填写的余额将在每月导入时再次询问，直至收到该账户的对账单；届时以对账单余额为准。", "fr": "Un solde saisi ici est redemandé chaque mois lors de l’importation mensuelle, jusqu’à l’arrivée d’un relevé pour ce compte. Le solde du relevé le remplace alors."},
    "w_money_typed_q": {"en": "This is your plan for a month. Type each amount; leave blank what you do not know. The dashboard shows what actually happens, from your statements.", "zh": "这些是你每月的计划。请填写各项每月金额，不确定的可留空。看板上显示的实际数，按你的流水算。", "fr": "Voici votre plan pour un mois. Saisissez chaque montant ; laissez vide ce que vous ne savez pas. Le tableau de bord montre ce qui se passe vraiment, d’après vos relevés."},
    "w_build_typed_q": {"en": "Check these, then build. Your page is made from the balances you typed.", "zh": "请核对以上信息后生成。页面将依据手动填写的余额生成。", "fr": "Vérifiez ces renseignements, puis lancez la génération. Votre page est créée à partir des soldes saisis."},
    "w_spend_typed": {"en": "Type what a usual month costs you", "zh": "请填写通常每月的日常支出", "fr": "Saisissez ce que vous coûte un mois habituel"},
    "w_invest_typed": {"en": "What you move to your broker a month, if any", "zh": "每月转入券商的金额（如有）", "fr": "Ce que vous versez à votre courtier chaque mois, s’il y a lieu"},
    "w_not_finished": {"en": "That did not finish.", "zh": "没有完成。", "fr": "Le traitement n’a pas abouti."},
    "w_built": {"en": "Your page is ready.", "zh": "你的页面好了。", "fr": "Votre page est prête."},
    "w_open_dash": {"en": "Open the dashboard", "zh": "打开看板", "fr": "Ouvrir le tableau de bord"}, "w_panel": {"en": "Monthly import", "zh": "月度导入", "fr": "Importation mensuelle"},
    "w_details": {"en": "Details", "zh": "详情", "fr": "Détails"},
    # the money screen: three amounts filled in, and what is left worked out (2026-11-12)
    # Pay as the files show it, one line a payer; {every} is where the page puts the choice of
    # how often, filled in from the days between deposits (pay.py). The amount box is the sum.
    "w_every_week": {"en": "every week", "zh": "每周一次", "fr": "chaque semaine"},
    "w_every_2weeks": {"en": "every two weeks", "zh": "每两周一次", "fr": "toutes les deux semaines"},
    "w_every_twice": {"en": "twice a month", "zh": "每月两次", "fr": "deux fois par mois"},
    "w_every_month": {"en": "once a month", "zh": "每月一次", "fr": "une fois par mois"},
    "w_pay_each": {"en": "Each time", "zh": "每次", "fr": "Chaque fois"},
    "w_pay_left_day": {"en": "Another deposit of {amt} on {day} is not counted", "zh": "{day}另有一笔 {amt}，没算进来", "fr": "Un autre dépôt de {amt} le {day} n’est pas compté"},
    "w_pay_left_n": {"en": "{n} other deposits ({amt}) are not counted", "zh": "另有 {n} 笔（{amt}）没算进来", "fr": "{n} autres dépôts ({amt}) ne sont pas comptés"},
    "w_to_broker": {"en": "To the broker", "zh": "转去券商", "fr": "Versé au courtier"},
    "w_pay_unsure": {"en": "Your files do not show clearly how often — please check", "zh": "从文件里看不准多久一次，请核对", "fr": "Vos fichiers ne montrent pas clairement la fréquence — vérifiez-la"},
    "w_take_typed": {"en": "Type your take-home pay a month", "zh": "请填写每月税后收入", "fr": "Saisissez votre salaire net par mois"},
    "w_take_nohint": {"en": "No pay found in your files", "zh": "文件里没找到工资", "fr": "Aucune paie trouvée dans vos fichiers"},
    "w_none_found": {"en": "None found in your files", "zh": "文件里没找到", "fr": "Aucun élément trouvé dans vos fichiers"},
    "w_from_files": {"en": "From your files", "zh": "从你的文件里算出", "fr": "D’après vos fichiers"},
    "w_spend": {"en": "Everyday spending", "zh": "日常支出", "fr": "Dépenses courantes"},
    "w_left_cards": {"en": "Your cards spent about {sug} a month", "zh": "你的卡每月大约花 {sug}", "fr": "Vos cartes ont servi à dépenser environ {sug} par mois"},
    "w_kept": {"en": "Kept each month", "zh": "每月留下", "fr": "Épargné chaque mois"},
    "w_kept_neg": {"en": "You spend more than your income", "zh": "花的比收入多", "fr": "Vous dépensez plus que vos revenus"},
    # the plan's rate: what the numbers typed here leave. The dashboard's Savings rate is measured
    # from what was really spent, so the two are named apart (2026-11-15)
    "w_rate": {"en": "Savings rate", "zh": "储蓄率", "fr": "Taux d’épargne"},
    "w_invest_over": {"en": "More than you keep", "zh": "比留下的多", "fr": "Plus que ce que vous épargnez"},
    "w_goal_means": {"en": "Reached when your investments can pay 4% a year of what you spend.", "zh": "投资每年取 4% 就够你花时，就算达到。", "fr": "Atteint quand un retrait annuel de 4 % de vos placements couvre vos dépenses."},
    "w_goal_more": {"en": "Two more, both optional", "zh": "另外两项，都可以不填", "fr": "Deux autres éléments, tous deux facultatifs"},
    "w_on_date": {"en": "on {d}", "zh": "（{d}）", "fr": "le {d}"},
    "w_err_copy": {"en": "Copy report", "zh": "复制报告", "fr": "Copier le rapport"}, "w_err_copied": {"en": "Copied", "zh": "已复制", "fr": "Copié"},
    "w_err_log": {"en": "Log", "zh": "日志", "fr": "Journal"},
    "w_err_code": {"en": "Error code", "zh": "错误代码", "fr": "Code d’erreur"}, "w_err_run": {"en": "Run", "zh": "运行编号", "fr": "N° d’exécution"},
    "w_err_safe": {"en": "Your files are still here.", "zh": "你的文件都还在。", "fr": "Vos fichiers sont toujours là."}, "w_err_stopped_h": {"en": "The program stopped here.", "zh": "程序在这里停下了。", "fr": "Le programme s’est arrêté ici."}, "w_err_try": {"en": "Try again", "zh": "再试一次", "fr": "Réessayer"}, "w_err_close": {"en": "Close", "zh": "关闭", "fr": "Fermer"}, "w_err_show": {"en": "Show log", "zh": "显示日志", "fr": "Afficher le journal"}, "w_err_details": {"en": "Details", "zh": "详情", "fr": "Détails"},
    "w_sum_name": {"en": "Name", "zh": "名字", "fr": "Nom"}, "w_sum_born": {"en": "Born", "zh": "出生年", "fr": "Année de naissance"},
    "w_sum_accounts": {"en": "Accounts", "zh": "账户", "fr": "Comptes"}, "w_sum_take": {"en": "Income a month", "zh": "每月收入", "fr": "Revenus mensuels"},
    "w_sum_invest": {"en": "To the broker a month", "zh": "每月投资", "fr": "Versé au courtier, par mois"}, "w_sum_every": {"en": "Everyday a month", "zh": "每月日常支出", "fr": "Dépenses courantes, par mois"}, "w_sum_fire": {"en": "Track when investments cover spending", "zh": "跟踪投资何时够花", "fr": "Suivre le moment où les placements couvriront les dépenses"},
    # the check on the last screen: each line goes back to where it was answered, and that screen's button comes back
    "w_change": {"en": "Change", "zh": "改", "fr": "Modifier"},
    "w_to_check": {"en": "Back to the check", "zh": "回到核对", "fr": "Retour à la vérification"},
    "w_over": {"en": "This plan asks for {ask} a month and income is {pay}. The {gap} gap would come from savings.",
               "zh": "这个计划每月要 {ask}，收入是 {pay}。差的 {gap} 要从存款里出。", "fr": "Ce plan demande {ask} par mois, et vos revenus sont de {pay}. L’écart de {gap} serait puisé dans votre épargne."},
    "w_sort_n": {"en": "{what} to categorize first.", "zh": "先归类：{what}。", "fr": "À classer d’abord : {what}."},
    "w_sort_go": {"en": "Categorize them", "zh": "去归类", "fr": "Les classer"},
    "w_n_merchant_one": {"en": "{n} merchant", "zh": "{n} 个商户", "fr": "{n} commerçant"},
    "w_n_merchant_many": {"en": "{n} merchants", "zh": "{n} 个商户", "fr": "{n} commerçants"}, "w_n_transfer_one": {"en": "{n} transfer", "zh": "{n} 笔转账", "fr": "{n} virement"},
    "w_n_transfer_many": {"en": "{n} transfers", "zh": "{n} 笔转账", "fr": "{n} virements"},
    "w_n_other_one": {"en": "{n} question", "zh": "{n} 个问题", "fr": "{n} question"},
    "w_n_other_many": {"en": "{n} questions", "zh": "{n} 个问题", "fr": "{n} questions"}, "w_and": {"en": " and ", "zh": "、", "fr": " et "},
    # the setup's Skip (1.3.0, 2026-12-02): the empty dashboard, Settings and the version, without setting up
    "w_skip": {"en": "Skip", "zh": "跳过", "fr": "Passer"},
    # beside a file on the first screen, when it is not an account's statement (2026-12-04)
    # files the first import kept in the inbox, each with its reason (1.4.0, R5)
    "w_held": {"en": "Not imported ({n}):", "zh": "以下文件未导入（{n} 个）：", "fr": "Non importés ({n}) :"},
    "w_held_item": {"en": "{file}: {why}", "zh": "{file}：{why}", "fr": "{file} : {why}"},
    "w_held_next": {"en": "Everything else is recorded. Fix each file, then add it again in the monthly import; it goes into its place.",
                    "zh": "其余文件均已记录。请逐一修正后在每月导入中重新上传，程序会按日期放回对应位置。", "fr": "Tout le reste est enregistré. Corrigez chaque fichier, puis ajoutez-le de nouveau dans l’importation mensuelle ; il ira à sa place."},
    "w_told_broker": {"en": "Broker export", "zh": "券商导出文件", "fr": "Exportation de courtier"},
    "w_told_shot": {"en": "Phone screenshot", "zh": "手机截图", "fr": "Capture d’écran de téléphone"},
    "w_told_no": {"en": "Not recognised", "zh": "未识别", "fr": "Non reconnu"},
}


def _page_table():
    """The dashboard's own words (templates/dashboards/strings.json of the running tool), for the
    few the panel and the setup screens say the same way, translated once."""
    import layout
    try:
        return json.load(open(layout.template("dashboards", "strings.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_PAGE = _page_table()
# What kind of account, as the bank calls it (Chequing, TFSA…): the dashboard's `acct.kind.*`, so
# the wizard, the panel and the page say a kind the same way (2026-12-11). The name stays the user's.
W.update({"kind_" + k[len("acct.kind."):]: v for k, v in _PAGE.items() if k.startswith("acct.kind.") and isinstance(v, dict)})
# The product's name on a screen: the dashboard's `shell.brand` — FIRE蛙 in Chinese, FIRE Toad in
# English and French. The panel and the setup used to type "FIRE Toad" in every language while
# the dashboard beside them said FIRE蛙 (2026-12-11, the maintainer: FIRE蛙 inside the app). The
# app's file, its folder and its logs keep the one name the system shows.
S["brand"] = _PAGE.get("shell.brand") or {"en": "FIRE Toad"}


def wizard_strings(lang):
    out = {k: languages.text(HOLD[k], lang) for k in HOLD}
    for k, row in W.items():
        out[k] = languages.text(row, lang) or k
    return out
