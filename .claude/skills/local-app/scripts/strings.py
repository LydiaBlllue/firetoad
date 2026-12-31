"""strings.py — every word the panel says, in one place, in every language (languages.py).

The panel is instructions, and instructions are read in the user's language. So each string
lives here once per language, the page picks one at render time (`?lang=` on the panel,
remembered in .firetoad/settings.json; before a choice is made, the system's language —
`languages.choose`), and nothing in panel.py or the template carries a sentence of its own.
A count is two rows, `key_one` and `key_many`, and `t(..., n=)` picks by the language's rule. A string says what to DO, in plain words: never a file name where a bank's name will do,
never a tool's word (ledger, register, reconcile) where the user's will do.

    t("zh", "v_name_1")                → "取文件"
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
    "open_dash": {"en": "Open the dashboard", "zh": "打开看板", "fr": "Ouvrir le tableau de bord"},
    # — the steps
    "st_todo": {"en": "still missing", "zh": "待补", "fr": "manquant"},
    "st_inbox": {"en": "added ✓", "zh": "已添加 ✓", "fr": "fichier ajouté ✓"},
    "st_ok": {"en": "up to date", "zh": "已是最新", "fr": "à jour"},
    "st_optional": {"en": "only if it changed", "zh": "有变动时需要", "fr": "seulement en cas de changement"},
    "kind_statement": {"en": "bank statement (PDF)", "zh": "银行对账单（PDF）", "fr": "relevé bancaire (PDF)"},
    "kind_export": {"en": "export file (CSV or OFX)", "zh": "导出文件（CSV 或 OFX）", "fr": "fichier d’exportation (CSV ou OFX)"},
    "kind_typed": {"en": "a number you type", "zh": "手动填写金额", "fr": "un montant que vous saisissez"},
    "missing": {"en": "{doc}: {n} missing ({months})", "zh": "{doc}：缺少 {n} 份（{months}）", "fr": "{doc} : il en manque {n} ({months})"},
    "how_short": {"en": "How to download", "zh": "如何下载？", "fr": "Comment télécharger\u202f?"},
    "how_bank_generic": {"en": "Sign in to {bank} online banking → Statements → download last month's PDF, then drop it below. Any file name will do.",
                         "zh": "登录 {bank} 网上银行 → 对账单（Statements）→ 下载上月的 PDF，然后拖到下方。文件名不限。", "fr": "Connectez-vous aux services bancaires en ligne de {bank} → Statements → téléchargez le PDF du mois dernier, puis déposez-le ci-dessous. Le nom du fichier n’a pas d’importance."},
    "how_tail": {"en": "Then drop it below. Any file name will do.", "zh": "然后拖到下方。文件名不限。", "fr": "Puis déposez-le ci-dessous. Le nom du fichier n’a pas d’importance."},
    "other_balances": {"en": "Balances you type by hand ({n})", "zh": "手动填写的余额（{n} 个）", "fr": "Soldes saisis à la main ({n})"},
    "capture_where": {"en": "The balance is shown in: {where}", "zh": "余额查看位置：{where}", "fr": "Solde affiché dans : {where}"},
    "asof": {"en": "as of {date}", "zh": "截至 {date}", "fr": "au {date}"},
    "never": {"en": "never", "zh": "从未", "fr": "jamais"},
    "amount_ph": {"en": "the amount the app shows", "zh": "App 中显示的金额", "fr": "le montant affiché dans l’application"},
    "save": {"en": "Save", "zh": "保存", "fr": "Enregistrer"},
    # — step 2
    "drop": {"en": "Drop the files here", "zh": "拖入文件", "fr": "Déposez les fichiers ici"},
    "or_choose": {"en": "or choose files", "zh": "或选择文件", "fr": "ou choisissez des fichiers"},
    "none_waiting": {"en": "A PDF statement, or a CSV or OFX export.", "zh": "PDF 对账单，或 CSV、OFX 导出文件。", "fr": "Un relevé PDF, ou une exportation CSV ou OFX."},
    # — a file nothing names (identify.py, 1.5.0): why, and the user's answer, kept for that file
    "why_new_account": {"en": "A statement of an account not registered yet.", "zh": "尚未登记账户的对账单。", "fr": "Le relevé d’un compte qui n’est pas encore répertorié."},
    "why_new_export": {"en": "A broker's file for an account not registered yet.", "zh": "尚未登记的券商账户文件。", "fr": "Le fichier d’un courtier pour un compte qui n’est pas encore répertorié."},
    "why_ambiguous": {"en": "It could be more than one of your accounts.", "zh": "可能属于多个账户，无法自动判断。", "fr": "Il pourrait correspondre à plus d’un de vos comptes."},
    "why_unread": {"en": "No statement FIRE Toad can read is in this file.", "zh": "文件中没有可读取的对账单。", "fr": "Ce fichier ne contient aucun relevé que FIRE Toad peut lire."},
    "why_pypdf": {"en": "PDFs cannot be read on this computer yet.", "zh": "本机暂不支持读取 PDF。", "fr": "Les PDF ne peuvent pas encore être lus sur cet ordinateur."},
    "why_new_format": {"en": "{file} is {acct}’s; {acct} has come as {old}.", "zh": "{file} 属于 {acct}；{acct} 原为 {old}。", "fr": "{file} est un fichier de {acct}, qui arrivait en {old}."},
    "why_new_format_na": {"en": "{file} is {acct}’s, in a format not registered for {acct}.", "zh": "{file} 属于 {acct}，但格式与 {acct} 已登记的格式不同。", "fr": "{file} est un fichier de {acct}, dans un format non répertorié pour {acct}."},
    "why_no_ofx_doc": {"en": "Registered for {accts}: {kinds}, and no {new}; {file} is not imported.", "zh": "{accts} 已登记为 {kinds}，未登记 {new}，因此不导入 {file}。", "fr": "Répertoriés pour {accts} : {kinds}, et pas de {new} ; {file} n’est pas importé."},
    "why_no_ofx_doc_na": {"en": "No {new} are registered for {accts}; {file} is not imported.", "zh": "{accts} 未登记 {new}，因此不导入 {file}。", "fr": "Aucun {new} n’est répertorié pour {accts} ; {file} n’est pas importé."},
    "why_empty": {"en": "A download with no transactions: nothing to import.", "zh": "下载文件中没有交易，无需导入。", "fr": "Un téléchargement sans transactions : rien à importer."},
    "why_not_yet": {"en": "FIRE Toad does not read {bank} downloads yet.", "zh": "FIRE蛙 暂不支持读取 {bank} 的下载文件。", "fr": "FIRE Toad ne lit pas encore les téléchargements {bank}."},
    "reading": {"en": "Reading…", "zh": "正在识别…", "fr": "Lecture…"},
    "attach_q": {"en": "Which account does {file} belong to?", "zh": "{file} 属于哪个账户？", "fr": "À quel compte appartient {file} ?"},
    "ask_docs": {"en": "Your accounts", "zh": "已登记的账户", "fr": "Vos comptes"},
    "ask_typed": {"en": "Accounts you typed", "zh": "手动填写的账户", "fr": "Comptes saisis à la main"},
    "ask_saving": {"en": "Saving…", "zh": "正在保存…", "fr": "Enregistrement…"},
    "attach_new": {"en": "A new account", "zh": "新账户", "fr": "Un nouveau compte"},
    "attach_go": {"en": "Confirm", "zh": "确认", "fr": "Confirmer"},
    # Remove, beside every file the user added (2026-12-08): the file leaves the app, for the computer's
    # Trash (trash.py). The one way to take a file away; "not to be imported" and its list are gone.
    "file_remove": {"en": "Remove", "zh": "移除", "fr": "Retirer"},
    "file_removing": {"en": "Removing…", "zh": "正在移除…", "fr": "Retrait…"},
    "file_busy": {"en": "An import is running. Remove the file when it has finished.", "zh": "正在导入，请在导入结束后移除。", "fr": "Une importation est en cours. Retirez le fichier une fois qu’elle est terminée."},
    "file_not_removed": {"en": "{file} could not be removed.", "zh": "未能移除 {file}。", "fr": "{file} n’a pas pu être retiré."},
    "attach_running": {"en": "Importing {file} into {acct}…", "zh": "正在将 {file} 导入 {acct}…", "fr": "Importation de {file} dans {acct}…"},
    "attach_new_running": {"en": "Adding a new account from {file}…", "zh": "正在根据 {file} 添加新账户…", "fr": "Ajout d’un nouveau compte à partir de {file}…"},
    "fmt_running": {"en": "Switching {acct} to {new}…", "zh": "正在将 {acct} 改为 {new}…", "fr": "Passage de {acct} aux {new}…"},
    "attach_done": {"en": "{name}: the statement says {after} on {date}; you had typed {before}. Difference: {diff}. The statement's balance is kept.",
                    "zh": "{name}：对账单显示 {date} 余额为 {after}，手动填写为 {before}，差额 {diff}。以对账单余额为准。", "fr": "{name} : le relevé indique {after} au {date} ; vous aviez saisi {before}. Écart : {diff}. Le solde du relevé est conservé."},
    "attach_done_none": {"en": "{name}: the statement says {after} on {date}.",
                         "zh": "{name}：对账单显示 {date} 余额为 {after}。", "fr": "{name} : le relevé indique {after} au {date}."},
    "attach_later": {"en": "{name}: attached. It is imported in the next step, which asks for what the file does not say.",
                     "zh": "{name}：已关联。文件中缺少的信息，将在下一步导入时询问。",
                     "fr": "{name} : associé. Il sera importé à l’étape suivante, qui demandera ce que le fichier n’indique pas."},
    "export_new": {"en": "New account {name}: imported as a long-term investment. You can change what it is for on the Accounts page.",
                   "zh": "新账户 {name}：导入时计为长期投资，之后可在「账户」页更改用途。",
                   "fr": "Nouveau compte {name} : importé comme placement à long terme. Vous pouvez changer son usage dans la page Comptes."},
    # an account a broker's file lists that may be one typed by hand (panel.same_ask, 2026-12-27)
    "same_h": {"en": "Confirm the account", "zh": "请确认账户", "fr": "Confirmez le compte"},
    "same_q": {"en": "{doc} lists {name}. Is {name} the same account as {typed}, typed by hand?", "zh": "{doc}列有 {name}。是否为手动录入的 {typed}？", "fr": "{doc} contient {name}. {name} et {typed}, saisi à la main, sont-ils le même compte ?"},
    "same_q_of": {"en": "{doc} lists {name}. Is {name} one of the accounts typed by hand: {typed}?", "zh": "{doc}列有 {name}。是否为手动录入的 {typed} 中的一个？", "fr": "{doc} contient {name}. {name} est-il l’un des comptes saisis à la main : {typed} ?"},
    "same_q_worth": {"en": "{doc} lists {name}, worth {worth}. Is {name} the same account as {typed}, typed by hand?", "zh": "{doc}列有 {name}，市值 {worth}。是否为手动录入的 {typed}？", "fr": "{doc} contient {name}, d’une valeur de {worth}. {name} et {typed}, saisi à la main, sont-ils le même compte ?"},
    "same_q_of_worth": {"en": "{doc} lists {name}, worth {worth}. Is {name} one of the accounts typed by hand: {typed}?", "zh": "{doc}列有 {name}，市值 {worth}。是否为手动录入的 {typed} 中的一个？", "fr": "{doc} contient {name}, d’une valeur de {worth}. {name} est-il l’un des comptes saisis à la main : {typed} ?"},
    "same_acct": {"en": "{acct} ({amount})", "zh": "{acct}（{amount}）", "fr": "{acct} ({amount})"},
    "same_yes": {"en": "Yes, update {acct}", "zh": "是，更新 {acct}", "fr": "Oui, mettre à jour {acct}"},
    "same_no": {"en": "No, add a new account", "zh": "不是，添加新账户", "fr": "Non, ajouter un nouveau compte"},
    "same_set": {"en": "{name} will update {acct}, typed by hand: {before} → {after}.", "zh": "{name} 将更新手动录入的 {acct}：{before} → {after}。", "fr": "{name} mettra à jour {acct}, saisi à la main : {before} → {after}."},
    "same_set_na": {"en": "{name} will update {acct}, typed by hand.", "zh": "{name} 将更新手动录入的 {acct}。", "fr": "{name} mettra à jour {acct}, saisi à la main."},
    "same_inst": {"en": "The institution changes from {before} to {after}.", "zh": "机构由 {before} 改为 {after}。", "fr": "L’établissement passe de {before} à {after}."},
    "same_change": {"en": "Change", "zh": "更改", "fr": "Modifier"},
    "same_wait": {"en": "Waiting for the account {name} to be confirmed.", "zh": "确认 {name} 的账户后导入。", "fr": "En attente de la confirmation du compte {name}."},
    "attach_added": {"en": "Added {acct} as a new account. {acct} statements import as usual from now on.", "zh": "已添加新账户 {acct}，今后 {acct} 的对账单将照常导入。", "fr": "{acct} ajouté comme nouveau compte. Les relevés de {acct} s’importeront normalement dorénavant."},
    "attach_next": {"en": "Continue", "zh": "继续", "fr": "Continuer"},
    "saved": {"en": "saved", "zh": "已保存", "fr": "enregistré"},
    "already": {"en": "already here", "zh": "已存在", "fr": "déjà présent"},
    "refused": {"en": "refused", "zh": "未添加", "fr": "refusé"},
    # a file of a kind nothing reads, refused at the upload (identify.ACCEPTS, 2026-12-10)
    "refused_format": {"en": "FIRE Toad cannot read {type} files. FIRE Toad reads PDF, CSV and OFX files.", "zh": "无法读取 {type} 文件。仅支持 PDF、CSV 和 OFX 文件。", "fr": "FIRE Toad ne lit pas les fichiers {type}. FIRE Toad lit les fichiers PDF, CSV et OFX."},
    # (2026-12-26: these two were said in English on every page)
    "refused_same_name": {"en": "a different file named {file} is already added. Rename the new file and add it again.", "zh": "已有同名但内容不同的文件 {file}。请将新文件改名后重新添加。", "fr": "un autre fichier nommé {file} est déjà ajouté. Renommez le nouveau fichier, puis ajoutez-le de nouveau."},
    "refused_name": {"en": "the file name cannot be used. Rename the file and add it again.", "zh": "文件名无法使用。请将文件改名后重新添加。", "fr": "le nom du fichier ne peut pas être utilisé. Renommez le fichier, puis ajoutez-le de nouveau."},
    "refused_format_na": {"en": "FIRE Toad cannot read {file}. FIRE Toad reads PDF, CSV and OFX files.", "zh": "无法读取 {file}。仅支持 PDF、CSV 和 OFX 文件。", "fr": "FIRE Toad ne lit pas {file}. FIRE Toad lit les fichiers PDF, CSV et OFX."},
    # — step 3
    "dry": {"en": "See what would happen", "zh": "预览导入结果", "fr": "Aperçu de l’importation"},
    "go": {"en": "Import", "zh": "导入", "fr": "Importer"},
    "dry_hint": {"en": "Checking the files…", "zh": "正在检查文件…", "fr": "Vérification des fichiers…"},
    "dry_stop": {"en": "The import stops on the lines marked above. Nothing was changed.", "zh": "导入已在上方标出的位置停止，未做任何更改。", "fr": "L’importation s’arrête aux lignes signalées ci-dessus. Rien n’a été modifié."},
    "dry_plan": {"en": "Answer what the files cannot say, then import.", "zh": "请先回答文件中无法确定的问题，然后导入。", "fr": "Répondez d’abord à ce que les fichiers ne disent pas, puis importez."},
    "go_running": {"en": "importing…", "zh": "正在导入…", "fr": "importation en cours…"},
    "go_busy": {"en": "Importing…", "zh": "正在导入…", "fr": "Importation…"},
    "go_done": {"en": "The page is rebuilt.", "zh": "页面已重建。", "fr": "La page a été régénérée."},
    "go_failed": {"en": "the import failed and nothing was written; the lines say why", "zh": "导入失败，未写入任何内容；原因见上方", "fr": "l’importation a échoué et rien n’a été enregistré ; les lignes en indiquent la raison"},
    "failed_lines": {"en": "that failed; the lines say where", "zh": "操作失败；详情见上方", "fr": "échec ; les lignes indiquent où"},
    "running_busy": {"en": "Running: {verb}. The lines below follow it.", "zh": "正在进行：{verb}，进度见下方。", "fr": "En cours : {verb}. Les lignes ci-dessous suivent sa progression."},
    "busy_wait": {"en": "Still running: {verb}. Try again when it has finished.", "zh": "{verb}尚未完成，请在完成后重试。", "fr": "Toujours en cours : {verb}. Réessayez une fois terminé."},
    "verb_look": {"en": "checking the files", "zh": "文件检查", "fr": "vérification des fichiers"},
    "verb_import": {"en": "the import", "zh": "导入", "fr": "importation"},
    "verb_answers": {"en": "saving the answers", "zh": "回答保存", "fr": "enregistrement des réponses"},
    "verb_balance": {"en": "saving the balance", "zh": "余额保存", "fr": "enregistrement du solde"},
    "verb_account": {"en": "adding the account", "zh": "账户添加", "fr": "ajout du compte"},
    "verb_setup": {"en": "the setup", "zh": "建账", "fr": "configuration"},
    "verb_suggest": {"en": "AI suggestions", "zh": "AI 建议", "fr": "suggestions de l’IA"},
    "verb_sync": {"en": "updating the program", "zh": "程序更新", "fr": "mise à jour du programme"},
    "verb_rebuild": {"en": "rebuilding the dashboard", "zh": "看板重建", "fr": "reconstruction du tableau de bord"},
    "verb_other": {"en": "another task", "zh": "另一项操作", "fr": "une autre opération"},
    "held": {"en": "Running elsewhere: {verb} (since {since}). Wait for it to finish.", "zh": "另一处正在进行：{verb}（自 {since} 起），请等待完成。", "fr": "En cours ailleurs : {verb} (depuis {since}). Attendez la fin."},
    # — step 3's result card (drawn from the import's summary, never from its lines)
    "r_dry_h": {"en": "This will be added", "zh": "将要添加的内容", "fr": "Ce qui sera ajouté"},
    "r_done_h": {"en": "Done", "zh": "已完成", "fr": "Terminé"},
    "r_files": {"en": "Files", "zh": "文件", "fr": "Fichiers"},
    "r_none_read": {"en": "nothing to import", "zh": "没有可导入的文件", "fr": "rien à importer"},
    "r_counts": {"en": "In them", "zh": "包含", "fr": "Contenu"},
    "c_statements_one": {"en": "{n} statement", "zh": "{n} 份对账单", "fr": "{n} relevé"},
    "c_statements_many": {"en": "{n} statements", "zh": "{n} 份对账单", "fr": "{n} relevés"},
    "c_statements_again_one": {"en": "{n} statement imported before, nothing recorded twice", "zh": "{n} 份已导入过的对账单，不会重复记账", "fr": "{n} relevé déjà importé, rien d’inscrit deux fois"},
    "c_statements_again_many": {"en": "{n} statements imported before, nothing recorded twice", "zh": "{n} 份已导入过的对账单，不会重复记账", "fr": "{n} relevés déjà importés, rien d’inscrit deux fois"},
    "c_statements_copy_one": {"en": "{n} second copy of a statement, nothing recorded twice", "zh": "{n} 份重复的对账单，不会重复记账", "fr": "{n} copie d’un même relevé, rien d’inscrit deux fois"},
    "c_statements_copy_many": {"en": "{n} second copies of statements, nothing recorded twice", "zh": "{n} 份重复的对账单，不会重复记账", "fr": "{n} copies de mêmes relevés, rien d’inscrit deux fois"},
    "c_ledger rows": {"en": "{n} account rows", "zh": "{n} 行账户流水", "fr": "{n} lignes de compte"},
    "c_purchases": {"en": "{n} purchases", "zh": "{n} 笔消费", "fr": "{n} achats"},
    "c_refunds_one": {"en": "{n} refund", "zh": "{n} 笔退款", "fr": "{n} remboursement"},
    "c_refunds_many": {"en": "{n} refunds", "zh": "{n} 笔退款", "fr": "{n} remboursements"},
    "fmt_pdf": {"en": "PDF statements", "zh": "PDF 对账单", "fr": "relevés PDF"},
    "fmt_ofx": {"en": "OFX downloads", "zh": "OFX 下载", "fr": "téléchargements OFX"},
    "fmt_csv": {"en": "CSV downloads", "zh": "CSV 下载", "fr": "téléchargements CSV"},
    "fmt_is": {"en": "{acct}: {fmt}", "zh": "{acct}：{fmt}", "fr": "{acct} : {fmt}"},
    "fmt_ask": {"en": "Has come as {old}; from now on as {new}, checked with the other files.", "zh": "原为 {old}，今后改为 {new}，并与其他文件一同检查。", "fr": "Arrivait en {old} ; désormais en {new}, vérifié avec les autres fichiers."},
    "fmt_ask_new": {"en": "From now on as {new}, checked with the other files.", "zh": "今后改为 {new}，并与其他文件一同检查。", "fr": "Désormais en {new}, vérifié avec les autres fichiers."},
    "fmt_yes": {"en": "Switch to {new}", "zh": "改用 {new}", "fr": "Passer aux {new}"},
    "fmt_go": {"en": "Check it", "zh": "前往检查", "fr": "Vérifier"},
    "fmt_done": {"en": "{acct} comes as {new} from now on. The check reads {file} next.", "zh": "{acct} 今后改用 {new}。下一步将检查 {file}。", "fr": "Désormais {acct} arrive en {new}. La vérification lit {file} ensuite."},
    "r_later_one": {"en": "{n} file was added after the check and is left for the next one: check again to read it", "zh": "{n} 个文件在检查后添加，本次未导入；再次检查后即可读取", "fr": "{n} fichier a été ajouté après la vérification et attend la prochaine : vérifiez de nouveau pour le lire"},
    "r_later_many": {"en": "{n} files were added after the check and are left for the next one: check again to read them", "zh": "{n} 个文件在检查后添加，本次未导入；再次检查后即可读取", "fr": "{n} fichiers ont été ajoutés après la vérification et attendent la prochaine : vérifiez de nouveau pour les lire"},
    "r_by_hand_one": {"en": "{n} file no program can read: a person has to", "zh": "{n} 个文件无法自动读取，需要人工处理", "fr": "{n} fichier qu’aucun programme ne peut lire : une personne doit le faire"},
    "r_by_hand_many": {"en": "{n} files no program can read: a person has to", "zh": "{n} 个文件无法自动读取，需要人工处理", "fr": "{n} fichiers qu’aucun programme ne peut lire : une personne doit le faire"},
    "r_untyped_one": {"en": "{n} row nobody could type", "zh": "{n} 行无法识别类型", "fr": "{n} ligne que personne n’a pu classer"},
    "r_untyped_many": {"en": "{n} rows nobody could type", "zh": "{n} 行无法识别类型", "fr": "{n} lignes que personne n’a pu classer"},
    "r_unknown": {"en": "Not recognised ({n})", "zh": "未识别的文件（{n} 个）", "fr": "Non reconnus ({n})"},
    "r_unknown_ask": {"en": "Assign them in step 1", "zh": "在第 1 步指定所属账户", "fr": "Attribuez-les à l’étape 1"},
    "r_stopped": {"en": "Stopped", "zh": "已停止", "fr": "Arrêté"},
    "bal_ask": {"en": "{acct}: the balance your banking app shows now", "zh": "{acct}：银行 App 当前显示的余额", "fr": "{acct} : le solde qu’affiche votre application bancaire"},
    "bal_go": {"en": "Check again with {amount}", "zh": "按 {amount} 重新检查", "fr": "Vérifier de nouveau avec {amount}"},
    "bal_go0": {"en": "Check again with the balance entered", "zh": "按所填余额重新检查", "fr": "Vérifier de nouveau avec le solde saisi"},
    "bal_bad": {"en": "Enter an amount, like 1234.56", "zh": "请输入金额，例如 1234.56", "fr": "Entrez un montant, par exemple 1234.56"},
    # — a file kept in the inbox while everything else is written (1.4.0): the reason, in the
    # user's language, from the key and values the import recorded (update.py plan.hold)
    "gap_between": {"en": "between {from} and {to}", "zh": "{from}至{to}之间", "fr": "entre {from} et {to}"},
    "list_sep": {"en": "; ", "zh": "；"},
    "r_held": {"en": "Not imported ({n})", "zh": "未导入的文件（{n} 个）", "fr": "Non importés ({n})"},
    "r_gaps_one": {"en": "{n} missing statement period recorded; those months are left out of comparisons", "zh": "已记录 {n} 段缺失的对账单期间，相关月份不参与月度对比", "fr": "{n} période de relevé manquante enregistrée ; ces mois sont exclus des comparaisons"},
    "r_gaps_many": {"en": "{n} missing statement periods recorded; those months are left out of comparisons", "zh": "已记录 {n} 段缺失的对账单期间，相关月份不参与月度对比", "fr": "{n} périodes de relevé manquantes enregistrées ; ces mois sont exclus des comparaisons"},
    "r_nothing_written": {"en": "Nothing was written.", "zh": "未写入任何内容。", "fr": "Rien n’a été enregistré."},
    "r_raw": {"en": "Details", "zh": "详情", "fr": "Détails"},
    # — the questions, said from their facts
    "qs_credit_named": {"en": "{amount} came in by e-Transfer on {date} from {who}. What was it?", "zh": "{date}收到 {who} 的 e-Transfer {amount}，属于哪一类？", "fr": "{amount} reçu par virement Interac le {date} de {who}. De quoi s’agissait-il ?"},
    "qs_credit": {"en": "{amount} came in by e-Transfer on {date}, with no sender named. What was it?", "zh": "{date}收到一笔 e-Transfer {amount}，对账单未注明汇款人。属于哪一类？", "fr": "{amount} reçu par virement Interac le {date}, sans nom d’expéditeur. De quoi s’agissait-il ?"},
    "qs_sent": {"en": "{amount} left by e-Transfer on {date} to someone you have not named. What was it?", "zh": "{date}转出一笔 e-Transfer {amount}，收款人未登记。属于哪一类？", "fr": "{amount} envoyé par virement Interac le {date} à une personne que vous n’avez pas nommée. De quoi s’agissait-il ?"},
    "qs_account_to": {"en": "{amount} went to an account you haven't added, on {date} ({desc}).", "zh": "{date}有 {amount} 转入尚未添加的账户（{desc}）。", "fr": "{amount} a été versé le {date} dans un compte que vous n’avez pas ajouté ({desc})."},
    "qs_account_from": {"en": "{amount} came from an account you haven't added, on {date} ({desc}).", "zh": "{date}有 {amount} 从尚未添加的账户（{desc}）转入。", "fr": "{amount} est arrivé le {date} d’un compte que vous n’avez pas ajouté ({desc})."},
    "qs_merchant": {"en": "{merchant} — the first time it appears. Which category?", "zh": "{merchant}：首次出现，属于哪一类？", "fr": "{merchant} — première apparition. Quelle catégorie ?"},
    "qs_merchant_starter": {"en": "{merchant} — the first time it appears; a known chain, filed as {cat}.", "zh": "{merchant}：首次出现；为常见连锁商户，暂归为 {cat}。", "fr": "{merchant} — première apparition ; chaîne connue, classée dans {cat}."},
    "qs_statement": {"en": "{doc}: no statement from {from} to {to} ({diff} moved with no detail). Download it, or say it cannot be had.", "zh": "{doc}缺少 {from} 至 {to} 的对账单（期间净变动 {diff}，无交易明细）。请下载补齐，或确认无法取得。", "fr": "{doc} : aucun relevé entre {from} et {to} (variation de {diff} sans détail). Téléchargez-le, ou indiquez qu’il est impossible à obtenir."},
    "opt_Download": {"en": "I'll download it", "zh": "稍后下载", "fr": "Je vais le télécharger"}, "opt_Unavailable": {"en": "Can't get it", "zh": "无法获取", "fr": "Impossible de l’obtenir"},
    # pay held to the plan after the setup (pay.drift, 2026-12-10): asked only when it changed
    "qs_pay_changed": {"en": "Pay from {payer} went from {old} to {new}. Has it changed?",
                       "zh": "{payer} 的工资由 {old} 变为 {new}，工资是否已调整？",
                       "fr": "La paie de {payer} est passée de {old} à {new}. A-t-elle changé ?"},
    "qs_pay_new": {"en": "Another pay? {payer} paid {new} more than once.",
                   "zh": "是否新增一份工资？{payer} 有多笔入账，每笔 {new}。",
                   "fr": "Une autre paie ? {payer} a versé {new} plus d’une fois."},
    "qs_pay_stopped": {"en": "Has pay from {payer} stopped? Nothing has come in since {date}.",
                       "zh": "{payer} 的工资是否已停发？{date}之后没有入账。",
                       "fr": "La paie de {payer} s’est-elle arrêtée ? Rien n’est arrivé depuis le {date}."},
    "opt_Stub": {"en": "Add the new pay stub", "zh": "添加新工资单", "fr": "Ajouter le nouveau bulletin"},
    "opt_Typed": {"en": "Type it", "zh": "手动修改", "fr": "La saisir"},
    "opt_Once": {"en": "No, only this once", "zh": "否，仅本次", "fr": "Non, seulement cette fois"},
    "opt_NotPay": {"en": "It isn't pay", "zh": "不是工资", "fr": "Ce n’est pas une paie"},
    "opt_Stopped": {"en": "It stopped", "zh": "已停发", "fr": "Elle s’est arrêtée"},
    "opt_Still": {"en": "Still paid", "zh": "仍在发放", "fr": "Toujours versée"},
    "q_pay_stub_next": {"en": "Add the pay stub with next month's statements; the import reads it.",
                        "zh": "请将工资单与下月对账单一并添加，导入时会一起读取。",
                        "fr": "Ajoutez le bulletin avec les relevés du mois prochain ; l’importation le lira."},
    "qs_fire": {"en": "Is retiring early (FIRE) something you are working toward? The FIRE pages show only for yes.", "zh": "是否以提前退休（FIRE）为目标？选择「是」时才显示 FIRE 页面。", "fr": "Visez-vous une retraite anticipée (FIRE) ? Les pages FIRE ne s’affichent que si vous répondez oui."},
    "opt_Pay": {"en": "Pay", "zh": "工资", "fr": "Salaire"}, "opt_Family or gift": {"en": "Family or gift", "zh": "家人或礼物", "fr": "Famille ou cadeau"},
    "opt_Other income": {"en": "Other income", "zh": "其他收入", "fr": "Autre revenu"}, "opt_Own money": {"en": "Own money", "zh": "本人资金", "fr": "Mon propre argent"},
    "opt_Paid back": {"en": "Paid back", "zh": "还款", "fr": "Remboursement"}, "opt_Transfer": {"en": "Transfer", "zh": "转账", "fr": "Virement"}, "opt_Yes": {"en": "Yes", "zh": "是", "fr": "Oui"}, "opt_No": {"en": "No", "zh": "否", "fr": "Non"},
    # — step 4
    "tab_newer": {"en": "FIRE Toad was opened again in another tab. This one can be closed.", "zh": "FIRE蛙 已在另一个标签页中重新打开，可关闭当前标签页。", "fr": "FIRE Toad a été rouvert dans un autre onglet. Vous pouvez fermer celui-ci."},
    "tab_closed": {"en": "FIRE Toad is closed, so this tab no longer updates. Open FIRE Toad again to carry on.", "zh": "FIRE蛙 已关闭，当前标签页不再更新。重新打开 FIRE蛙 即可继续。", "fr": "FIRE Toad est fermé : cet onglet n’est plus mis à jour. Rouvrez FIRE Toad pour continuer."},
    "q_for_now": {"en": "Until you answer, it counts as {cat}.", "zh": "回答前暂记为「{cat}」。", "fr": "Tant que vous n’avez pas répondu, ce montant est compté dans « {cat} »."},
    "q_paid1": {"en": "{amount} paid on {day} with your {acct}.", "zh": "{day}通过 {acct} 支付 {amount}。", "fr": "{amount} payé le {day} avec votre {acct}."},
    "q_paid1_na": {"en": "{amount} paid on {day}.", "zh": "{day}支付 {amount}。", "fr": "{amount} payé le {day}."},
    "q_paidn_one": {"en": "{amount} in {n} purchase with your {acct}.", "zh": "通过 {acct} 支付 {n} 笔，共 {amount}。", "fr": "{amount} en {n} achat avec votre {acct}."},
    "q_paidn_many": {"en": "{amount} in {n} purchases with your {acct}.", "zh": "通过 {acct} 支付 {n} 笔，共 {amount}。", "fr": "{amount} en {n} achats avec votre {acct}."},
    "q_paidn_na_one": {"en": "{amount} in {n} purchase.", "zh": "{n} 笔，共 {amount}。", "fr": "{amount} en {n} achat."},
    "q_paidn_na_many": {"en": "{amount} in {n} purchases.", "zh": "{n} 笔，共 {amount}。", "fr": "{amount} en {n} achats."},
    "q_into": {"en": "Into your {acct}.", "zh": "转入 {acct}。", "fr": "Versé dans votre {acct}."},
    "q_out_of": {"en": "Out of your {acct}.", "zh": "从 {acct} 转出。", "fr": "Retiré de votre {acct}."},
    "q_ask_buy": {"en": "What did you buy here?", "zh": "购买的是什么？", "fr": "Qu’avez-vous acheté ici ?"},
    "q_ask_for": {"en": "What was it for?", "zh": "付款用途是什么？", "fr": "À quoi servait ce paiement ?"},
    "q_same_day1": {"en": "Also paid on {date}", "zh": "{date} 的其他付款", "fr": "Payé aussi le {date}"},
    "in_ledger": {"en": "answered in its ledger, not here", "zh": "需在账户流水中修改", "fr": "se traite dans son registre, pas ici"},
    "save_answers": {"en": "Save", "zh": "保存", "fr": "Enregistrer"},
    "q_skip": {"en": "Skip", "zh": "跳过", "fr": "Passer"},
    "q_left": {"en": "{n} left", "zh": "剩余 {n} 条", "fr": "Reste : {n}"},
    "q_cards_done": {"en": "That is all of them.", "zh": "已全部完成。", "fr": "C’est tout."},
    "q_paid_to": {"en": "Paid to (optional), e.g. Fido", "zh": "收款方（选填），例如 Fido", "fr": "Payé à (facultatif), p. ex. Fido"},
    "q_more": {"en": "More", "zh": "更多", "fr": "Plus"},
    "q_brand": {"en": "you filed other {brand} charges as {cat}", "zh": "你曾将其他 {brand} 归为 {cat}", "fr": "vous avez classé d’autres achats {brand} dans {cat}"},
    "q_undo_card": {"en": "Back", "zh": "上一条", "fr": "Retour"},
    # said only when one was skipped, with how many (2026-12-11: it showed with none skipped)
    "unanswered_keep_one": {"en": "You skipped {n}. It stays as it is and won't be asked again.", "zh": "已跳过 {n} 个，保持不变，今后不再询问。",
                            "fr": "Vous en avez passé {n}. Il reste tel quel et ne sera plus demandé."},
    "unanswered_keep_many": {"en": "You skipped {n}. They stay as they are and won't be asked again.", "zh": "已跳过 {n} 个，保持不变，今后不再询问。",
                             "fr": "Vous en avez passé {n}. Ils restent tels quels et ne seront plus demandés."},
    "saving": {"en": "saving answers…", "zh": "正在保存答案…", "fr": "enregistrement des réponses…"},
    "not_saved": {"en": "not saved; the lines under step 3 say which answer was refused", "zh": "未保存；被拒绝的条目见第 3 步下方", "fr": "non enregistré ; les lignes sous l’étape 3 indiquent quelle réponse a été refusée"},
    # — step 5
    "done_read": {"en": "Read", "zh": "已读取", "fr": "Lu"},
    "done_files_one": {"en": "{n} file", "zh": "{n} 份文件", "fr": "{n} fichier"},
    "done_files_many": {"en": "{n} files", "zh": "{n} 份文件", "fr": "{n} fichiers"},
    "done_reach": {"en": ", up to {date}", "zh": "，数据截至 {date}", "fr": ", jusqu’au {date}"},
    "done_nw": {"en": "Net worth", "zh": "净值", "fr": "Valeur nette"},
    "no_import": {"en": "No import yet.", "zh": "尚未导入。", "fr": "Aucune importation pour l’instant."},
    # — the folder's tool copy
    "tool_newer": {"en": "The folder “{folder}” was made by a newer FIRE Toad than {version}. Update the app first; nothing is changed until then.", "zh": "文件夹「{folder}」由高于 FIRE蛙 {version} 的版本建立。请先更新应用；更新前不会改动任何内容。", "fr": "Le dossier « {folder} » a été créé par une version de FIRE Toad plus récente que {version}. Mettez d’abord l’application à jour ; rien n’est modifié d’ici là."},
    "tool_migrate": {"en": "The folder “{folder}” was made by an older FIRE Toad and is converted for FIRE Toad {version} first. Your data is not changed.", "zh": "文件夹「{folder}」由旧版 FIRE蛙 建立，需要先转换为 FIRE蛙 {version} 的格式。你的数据不会改动。", "fr": "Le dossier « {folder} » a été créé par une version antérieure de FIRE Toad et est d’abord converti pour FIRE Toad {version}. Vos données restent intactes."},
    "tool_differs": {"en": "The folder “{folder}” was made by an older FIRE Toad and needs updating to FIRE Toad {version}. Your data is not changed.", "zh": "文件夹「{folder}」由旧版 FIRE蛙 建立，需要更新到 FIRE蛙 {version}。你的数据不会改动。", "fr": "Le dossier « {folder} » a été créé par une version antérieure de FIRE Toad et doit être mis à jour vers FIRE Toad {version}. Vos données restent intactes."},
    "refresh_copy": {"en": "Update", "zh": "更新", "fr": "Mettre à jour"},
    "refresh_running": {"en": "updating the folder “{folder}”…", "zh": "正在更新文件夹「{folder}」…", "fr": "mise à jour du dossier « {folder} »…"},
    "refresh_done": {"en": "Updated.", "zh": "已更新。", "fr": "Mis à jour."},
    "refresh_failed": {"en": "The update did not finish. The lines above say why.", "zh": "更新未完成，原因见上方。", "fr": "La mise à jour n’a pas abouti. Les lignes ci-dessus en indiquent la raison."},
    # — AI assist on the panel (DESIGN.md 6a, "AI assist"): the first-time question, and a suggestion on a card
    "ai_ask": {"en": "The app does not know {n} merchants. AI assist can suggest a category for each merchant.", "zh": "无法识别 {n} 个商户。AI 辅助可为每个商户建议类别。", "fr": "L’application ne connaît pas {n} commerçants. L’assistance IA peut suggérer une catégorie pour chaque commerçant."},
    "ai_ask1": {"en": "The app does not know {merchant}. AI assist can suggest a category.", "zh": "无法识别 {merchant}。AI 辅助可建议类别。", "fr": "L’application ne connaît pas {merchant}. L’assistance IA peut suggérer une catégorie."},
    "ai_turn_on": {"en": "Turn on AI assist", "zh": "开启 AI 辅助", "fr": "Activer l’assistance IA"},
    "ai_not_now": {"en": "Not now", "zh": "暂不使用", "fr": "Pas maintenant"},
    "ai_nothing_sent": {"en": "Turned on, only these merchant names go to the service you choose. No amounts, dates or accounts.",
                        "zh": "开启后，仅将以上商户名称发送给所选服务，不发送金额、日期和账户。", "fr": "Une fois l’assistance activée, seuls ces noms de commerçants sont envoyés au service que vous choisissez. Aucun montant, aucune date, aucun compte."},
    "ai_asking": {"en": "Asking AI assist…", "zh": "正在询问 AI 辅助…", "fr": "Interrogation de l’assistance IA…"},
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
    "bug_flag": {"en": "Something went wrong", "zh": "发生错误", "fr": "Un problème est survenu"},
    "bug_other": {"en": "Something went wrong in FIRE Toad.", "zh": "FIRE蛙 发生错误。", "fr": "Un problème est survenu dans FIRE Toad."},
    "bug_convert": {"en": "Your data could not be brought up to this version. Nothing was changed: it is as it was.",
                    "zh": "数据未能升级到当前版本。未做任何更改，数据保持原样。",
                    "fr": "Vos données n’ont pas pu être mises à niveau pour cette version. Rien n’a été modifié : elles sont intactes."},
    "bug_check": {"en": "The import finished, but the numbers do not add up.", "zh": "导入已完成，但账目未能核对一致。",
                  "fr": "L’importation est terminée, mais les montants ne concordent pas."},
    "bug_send": {"en": "Send to us", "zh": "发送报告", "fr": "Nous l’envoyer"},      # the toast's x, read aloud
    # while it downloads, and when the download did not go through (2026-12-01: what the app does is said)
    "upd_downloading": {"en": "FIRE Toad {latest} is being downloaded. It is installed the next time you open FIRE Toad.",
                        "zh": "正在下载 FIRE蛙 {latest}，下次打开 FIRE蛙 时自动更新。", "fr": "FIRE Toad {latest} est en cours de téléchargement. La mise à jour sera installée à la prochaine ouverture de FIRE Toad."},
    "upd_failed": {"en": "FIRE Toad {latest} is out, and it could not be downloaded automatically.",
                   "zh": "FIRE蛙 {latest} 已发布，自动下载未成功。", "fr": "FIRE Toad {latest} est sorti, mais il n’a pas pu être téléchargé automatiquement."},
    "ai_sug": {"en": "AI assist's suggestion: {cat}", "zh": "AI 辅助的建议：{cat}", "fr": "Suggestion de l’assistance IA : {cat}"},
    # why AI assist gave no suggestion, and the one thing to do about it (ai.py WHY says the same in the import's lines)
    "ai_fail_key": {"en": "{svc} did not accept the key. Put in a new one in Settings, under AI assist.",
                    "zh": "{svc} 拒绝了当前密钥。请在「设置」的「AI 辅助」中更换。", "fr": "{svc} n’a pas accepté la clé. Entrez-en une nouvelle dans les Réglages, sous « Assistance IA »."},
    "ai_fail_credit": {"en": "The {svc} account has no credit left. Add credit on its website.",
                       "zh": "{svc} 账户余额不足。请前往 {svc} 网站充值。", "fr": "Le compte {svc} n’a plus de crédit. Ajoutez du crédit sur son site Web."},
    "ai_fail_busy": {"en": "{svc} is busy right now. Try again in a few minutes.", "zh": "{svc} 当前繁忙，请几分钟后重试。", "fr": "{svc} est occupé en ce moment. Réessayez dans quelques minutes."},
    "ai_fail_network": {"en": "{svc} could not be reached. Check the internet connection.", "zh": "无法连接 {svc}，请检查网络。", "fr": "Impossible de joindre {svc}. Vérifiez la connexion Internet."},
    "ai_fail_closed": {"en": "{svc} is not open on this computer. Open it first.", "zh": "本机的 {svc} 未运行，请先启动 {svc}。", "fr": "{svc} n’est pas ouvert sur cet ordinateur. Ouvrez-le d’abord."},
    "ai_fail_error": {"en": "{svc} did not answer.", "zh": "{svc} 未响应。", "fr": "{svc} n’a pas répondu."},
    "ai_fail_cut": {"en": "{svc}'s answer reached its length limit before it got to every merchant. Ask again to send only the rest.",
                    "zh": "{svc} 的回答超出长度上限，部分商户尚无建议。点击「再问一次」，仅询问剩余商户。", "fr": "La réponse de {svc} a atteint sa limite de longueur avant de couvrir tous les commerçants. Cliquez sur « Redemander » pour n’envoyer que le reste."},
    # after the reason: putting it right comes first, choosing yourself is the way on (2026-11-20, the maintainer)
    "ai_fail_go_on": {"en": "Once it is put right, press Ask again. If you'd rather not wait, you can choose the categories yourself and carry on.",
                      "zh": "问题解决后，点击「再问一次」。也可以直接选择类别，继续下一步。", "fr": "Une fois le problème réglé, cliquez sur « Redemander ». Si vous préférez ne pas attendre, vous pouvez choisir les catégories vous-même et continuer."},
    "ai_fail_go_on_cut": {"en": "If you'd rather not wait, you can choose the categories yourself and carry on.",
                          "zh": "也可以直接选择类别，继续下一步。", "fr": "Si vous préférez ne pas attendre, vous pouvez choisir les catégories vous-même et continuer."},
    "ai_again": {"en": "Ask again", "zh": "再问一次", "fr": "Redemander"},
    "settings": {"en": "Settings", "zh": "设置", "fr": "Réglages"},
    # — the panel, one step at a time (2026-11-12): what each view is called and says
    "first_last": {"en": "Last step: what the files could not say", "zh": "最后一步：文件中无法确定的内容", "fr": "Dernière étape : ce que les fichiers n’indiquaient pas"},
    "v_step": {"en": "Step {i} of {n}: {name}", "zh": "第 {i} 步，共 {n} 步：{name}", "fr": "Étape {i} sur {n} : {name}"},
    # the three steps by name: the line above the card says which one this is (the bar has no words)
    "v_name_1": {"en": "Get the files", "zh": "获取文件", "fr": "Obtenir les fichiers"},
    "v_name_2": {"en": "Check and import", "zh": "检查并导入", "fr": "Vérifier et importer"},
    # step 1's button: it opens step 2, which looks at the files before anything is written
    "v1_h": {"en": "Get this month's files", "zh": "获取本月文件", "fr": "Obtenir les fichiers du mois"},
    "v1_s": {"en": "Download these from your bank, then drop them below.", "zh": "从银行下载以下文件，然后拖到下方。", "fr": "Téléchargez-les auprès de votre banque, puis déposez-les ci-dessous."},
    "v1_none_h": {"en": "Nothing to get this month", "zh": "本月无需获取文件", "fr": "Rien à obtenir ce mois-ci"},
    "v1_none_s": {"en": "Every account is up to date.", "zh": "所有账户均为最新。", "fr": "Tous les comptes sont à jour."},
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
    "v3_none_h": {"en": "Nothing to categorize", "zh": "无需归类", "fr": "Rien à classer"},
    "v3_h_n": {"en": "Categorize {what}", "zh": "归类 {what}", "fr": "Classer {what}"},
    "v4_h": {"en": "Done", "zh": "完成", "fr": "Terminé"},
    # Done after an import: said for the doing, and the run of months from the second on
    # (streak.py). Never a word about the numbers here (2026-12-02).
    "done_h": {"en": "{month}'s import is done.", "zh": "{month}的导入已完成。", "fr": "{month} : importation terminée."},
    # the import ran, but something step 1 lists is still to come: said first, not "done" (2026-12-11)
    "done_short_h_one": {"en": "Imported. {n} thing is still missing.", "zh": "导入已完成，尚缺 {n} 项。",
                         "fr": "Importation faite. Il manque encore {n} élément."},
    "done_short_h_many": {"en": "Imported. {n} things are still missing.", "zh": "导入已完成，尚缺 {n} 项。",
                          "fr": "Importation faite. Il manque encore {n} éléments."},
    "back_step1": {"en": "Back to step 1", "zh": "返回第 1 步", "fr": "Retour à l’étape 1"},
    "done_run": {"en": "You have kept it up to date {n} months in a row.", "zh": "已连续 {n} 个月按时更新。",
                 "fr": "Vous tenez vos comptes à jour depuis {n} mois consécutifs."},
    "month_names": {"en": "January,February,March,April,May,June,July,August,September,October,November,December",
                    "zh": "1月,2月,3月,4月,5月,6月,7月,8月,9月,10月,11月,12月",
                    "fr": "Janvier,Février,Mars,Avril,Mai,Juin,Juillet,Août,Septembre,Octobre,Novembre,Décembre"},
    "col_file": {"en": "File", "zh": "文件", "fr": "Fichier"}, "col_is": {"en": "Read as", "zh": "识别为", "fr": "Reconnu comme"},
    "no_longer": {"en": "An account you no longer use?", "zh": "有账户不再使用？", "fr": "Un compte que vous n’utilisez plus\u202f?"},
    "no_longer_go": {"en": "Close it on the dashboard’s Accounts page, and it is not asked for again.",
                     "zh": "在看板的「账户」页关闭不再使用的账户后，将不再提醒。",
                     "fr": "Fermez-le dans la page Comptes du tableau de bord\u202f: il ne sera plus demandé."},
    "held_reopen": {"en": "Reopen {acct}", "zh": "重新启用 {acct}", "fr": "Rouvrir {acct}"},
    "up_to_date": {"en": "Up to date", "zh": "已是最新", "fr": "À jour"}, "in_folder": {"en": "Added", "zh": "已添加", "fr": "Fichier ajouté"},
    "need_newer": {"en": "Needs a newer one", "zh": "需要最新一份", "fr": "Un fichier plus récent est requis"},
    "need_balance": {"en": "Needs today’s balance", "zh": "需要当日余额", "fr": "Le solde d’aujourd’hui est requis"},
    "need_missing": {"en": "Missing {what}", "zh": "缺少 {what}", "fr": "Manquant\u202f: {what}"},
    "file_asks": {"en": "Which account?", "zh": "请选择账户", "fr": "Quel compte\u202f?"},
    "file_never": {"en": "Will not be imported", "zh": "不会导入", "fr": "Ne sera pas importé"},
    "file_already": {"en": "Imported before (statement to {date}); nothing is recorded twice.", "zh": "已导入过（截至 {date}的对账单），不会重复记账。", "fr": "Déjà importé (relevé jusqu’au {date}) ; rien n’est inscrit deux fois."},
    "file_never_bin": {"en": "It goes to the Trash after the import.", "zh": "导入后将移到废纸篓。", "fr": "Il ira à la corbeille après l’import."},
    "file_later": {"en": "Cannot be read yet", "zh": "暂时无法读取", "fr": "Illisible pour l’instant"},
    "done_binned": {"en": "Moved to the Trash, as they cannot be imported: {files}.",
                    "zh": "以下文件无法导入，已移到废纸篓：{files}。",
                    "fr": "Placés dans la corbeille, car ils ne peuvent pas être importés\u202f: {files}."},
    "next_to": {"en": "Next: {what} \u2192", "zh": "下一步：{what} \u2192", "fr": "Suivant\u202f: {what} \u2192"},
    # what helps a person remember (recall.py), "not sure" as an answer, and the line that says enough
    "q_sorted": {"en": "Sorted {pct}% of your spending", "zh": "已归类 {pct}% 的支出", "fr": "{pct} % de vos dépenses classées"},
    "q_line": {"en": "enough", "zh": "已足够", "fr": "suffisant"},
    "q_to_line": {"en": "{n} more, then that is enough", "zh": "再回答 {n} 个即可", "fr": "Encore {n}, et ce sera suffisant"},
    "q_lookup": {"en": "Look it up", "zh": "网上搜索", "fr": "Rechercher"},
    "q_lookup_tip": {"en": "Searches the web for these words. Nothing else is sent.", "zh": "仅以商户名称在网上搜索，不发送其他信息。", "fr": "Recherche ces mots sur le Web. Rien d’autre n’est envoyé."},
    "q_when": {"en": "Each purchase", "zh": "每一笔", "fr": "Chaque achat"},
    "q_each": {"en": "Each one", "zh": "每一笔", "fr": "Chaque opération"},
    "q_more_n": {"en": "…and {n} more", "zh": "另有 {n} 笔", "fr": "… et {n} autres"},
    "q_same_days": {"en": "Also paid on {dates}", "zh": "{dates} 的其他付款", "fr": "Payé aussi les {dates}"},
    "q_same_day_acct": {"en": "Also in {acct} on {date}", "zh": "{date} {acct} 的其他收支", "fr": "Aussi dans {acct} le {date}"},
    "q_same_day_acct_na": {"en": "Also in the same account on {date}", "zh": "{date} 同一账户的其他收支", "fr": "Aussi dans le même compte le {date}"},
    "q_nothing_else": {"en": "Nothing else moved.", "zh": "无其他收支。", "fr": "Aucun autre mouvement."},
    "q_match": {"en": "Looks like the other end: {name}, {date}", "zh": "可能对应：{name}，{date}", "fr": "Contrepartie probable : {name}, {date}"},
    "q_every_week": {"en": "every week", "zh": "每周", "fr": "toutes les semaines"},
    "q_every_2weeks": {"en": "every other week", "zh": "每两周", "fr": "toutes les deux semaines"},
    "q_every_month": {"en": "every month", "zh": "每月", "fr": "tous les mois"},
    "q_on_weekday": {"en": "on a {day}", "zh": "均在{day}", "fr": "le {day}"},
    "q_same_amount": {"en": "the same amount each time", "zh": "每次金额相同", "fr": "le même montant chaque fois"},
    "q_about": {"en": "about {amount} each time", "zh": "每次约 {amount}", "fr": "environ {amount} chaque fois"},
    "q_month_start": {"en": "at the start of the month", "zh": "月初", "fr": "en début de mois"},
    "q_month_end": {"en": "at the end of the month", "zh": "月底", "fr": "en fin de mois"},
    "q_weekdays": {"en": "Mon,Tue,Wed,Thu,Fri,Sat,Sun", "zh": "周一,周二,周三,周四,周五,周六,周日", "fr": "lun.,mar.,mer.,jeu.,ven.,sam.,dim."},
    "q_unsure": {"en": "Not sure", "zh": "不确定", "fr": "Je ne sais pas"},
    "q_one_answer": {"en": "One answer covers all {n}.", "zh": "回答一次即适用于全部 {n} 笔。", "fr": "Une seule réponse vaut pour les {n}."},
    "q_group_out": {"en": "{amount} left the account {n} times, to someone with no name on it. What was it?", "zh": "{amount} 共转出 {n} 次，未注明收款人。属于哪一类？", "fr": "{amount} est sorti du compte {n} fois, vers un destinataire sans nom. De quoi s’agissait-il ?"},
    "q_group_in": {"en": "{amount} came in {n} times, with no name on it. What was it?", "zh": "{amount} 共转入 {n} 次，未注明汇款人。属于哪一类？", "fr": "{amount} est entré {n} fois, sans nom. De quoi s’agissait-il ?"},
    "q_enough_h": {"en": "That is enough", "zh": "已足够", "fr": "C’est suffisant"},
    "q_enough_p": {"en": "{pct}% of your spending is sorted. The rest can wait.", "zh": "已归类 {pct}% 的支出，其余可稍后处理。", "fr": "{pct} % de vos dépenses sont classées. Le reste peut attendre."},
    "q_left_small_one": {"en": "Left as Other: {n} small merchant, {amount}", "zh": "保留为「其他」：{n} 个小商户，共 {amount}", "fr": "Laissé dans Autre : {n} petit commerçant, {amount}"},
    "q_left_small_many": {"en": "Left as Other: {n} small merchants, {amount}", "zh": "保留为「其他」：{n} 个小商户，共 {amount}", "fr": "Laissés dans Autre : {n} petits commerçants, {amount}"},
    "q_left_unsure": {"en": "Not sure: {n}, {amount}", "zh": "不确定：{n} 个，共 {amount}", "fr": "Réponses « Je ne sais pas » : {n}, {amount}"},
    "q_left_money": {"en": "Money in, and small amounts out, with no name: {n} to answer", "zh": "未注明对方的入账和小额转出：{n} 个待回答", "fr": "Entrées d’argent et petites sorties sans nom : {n} à traiter"},
    "q_do_money": {"en": "Answer {n} questions", "zh": "回答 {n} 个问题", "fr": "Répondre aux {n} questions"},
    "q_do_money_one": {"en": "Answer {n} question", "zh": "回答 {n} 个问题", "fr": "Répondre à {n} question"},
    "q_do_small": {"en": "Sort the small ones too", "zh": "同时归类小额商户", "fr": "Classer aussi les petits commerçants"},
    "q_finish": {"en": "Done", "zh": "完成", "fr": "Terminé"},
    "q_of": {"en": "{i} of {n}", "zh": "第 {i} 个，共 {n} 个", "fr": "{i} sur {n}"},
    # a transfer out to an account not listed: whose it is first, a category only if it was spent
    "own_account": {"en": "My own account", "zh": "本人账户", "fr": "Mon propre compte"},
    "spent_it": {"en": "I spent it", "zh": "消费", "fr": "C’est une dépense"},
    "lent_it": {"en": "I lent it", "zh": "借出", "fr": "Je l’ai prêté"},
    "lent_to": {"en": "Who did you lend it to?", "zh": "借款人", "fr": "À qui l’avez-vous prêté ?"},
    "lent_ph": {"en": "A name or what you call them", "zh": "姓名或称呼", "fr": "Un nom ou un surnom"},
    "lent_save": {"en": "Save", "zh": "保存", "fr": "Enregistrer"},
    "lent_need": {"en": "Enter who you lent it to", "zh": "请填写借款人", "fr": "Indiquez à qui vous l’avez prêté"},
    "spent_on": {"en": "On what?", "zh": "消费类别", "fr": "Dans quelle catégorie ?"},
    "q_next": {"en": "Next", "zh": "下一个", "fr": "Suivant"},
    "q_done_n": {"en": "{n} answered", "zh": "已回答 {n} 个", "fr": "Réponses : {n}"},
    "more_h": {"en": "More", "zh": "更多", "fr": "Autres options"},
    # — a run that stopped: a code, one line, the text to copy (applog.report), where the log is
    "err_copy": {"en": "Copy report", "zh": "复制报告", "fr": "Copier le rapport"}, "err_copied": {"en": "Copied", "zh": "已复制", "fr": "Copié"},
    "err_log": {"en": "Log", "zh": "日志", "fr": "Journal"},
    "err_code": {"en": "Error code", "zh": "错误代码", "fr": "Code d’erreur"}, "err_run": {"en": "Run", "zh": "运行编号", "fr": "N° d’exécution"},
    "err_safe": {"en": "Your files are still here.", "zh": "你的文件均未受影响。", "fr": "Vos fichiers sont toujours là."}, "err_stopped_h": {"en": "The program stopped here.", "zh": "程序在以下位置停止。", "fr": "Le programme s’est arrêté ici."}, "err_try": {"en": "Try again", "zh": "重试", "fr": "Réessayer"}, "err_close": {"en": "Close", "zh": "关闭", "fr": "Fermer"}, "err_show": {"en": "Show log", "zh": "显示日志", "fr": "Afficher le journal"}, "err_details": {"en": "Details", "zh": "详情", "fr": "Détails"},
    "err_start": {"en": "FIRE Toad could not start.\n\n{code}\n{message}", "zh": "FIRE蛙 未能启动。\n\n{code}\n{message}", "fr": "FIRE Toad n’a pas pu démarrer.\n\n{code}\n{message}"},
    # — the app's first launch (app.py), before there is a folder: the system's language, one at a time
    "welcome": {"en": "Welcome to FIRE Toad. Everything FIRE Toad keeps is in one folder on this computer.", "zh": "欢迎使用 FIRE蛙。FIRE蛙 的所有数据都保存在本机的一个文件夹中。", "fr": "Bienvenue dans FIRE Toad. Tout ce que FIRE Toad conserve se trouve dans un seul dossier sur cet ordinateur."},
    "create_folder": {"en": "Create my folder", "zh": "新建文件夹", "fr": "Créer mon dossier"},
    "open_folder": {"en": "Open my folder", "zh": "打开文件夹", "fr": "Ouvrir mon dossier"},
    "choose_again": {"en": "Choose again", "zh": "重新选择", "fr": "Choisir de nouveau"},
    "quit": {"en": "Quit", "zh": "退出", "fr": "Quitter"},
    "choose_prompt": {"en": "Choose your FIRE Toad folder", "zh": "选择你的 FIRE蛙 文件夹", "fr": "Choisissez votre dossier FIRE Toad"},
    "not_a_folder": {"en": "This is not a FIRE Toad folder: {path}", "zh": "不是 FIRE蛙 文件夹：{path}", "fr": "Ce n’est pas un dossier FIRE Toad : {path}"},
    "your_folder": {"en": "Your folder: {path}", "zh": "你的文件夹：{path}", "fr": "Votre dossier : {path}"},
    # — the packaged app's own window (appwindow.py, 2026-12-06): its title in the page's language,
    # and the question when it is closed while something is being written
    "win_title": {"en": "FIRE Toad", "zh": "FIRE蛙", "fr": "FIRE Toad"},
    "quit_busy_import": {"en": "An import is still running. Quitting now would stop it before it finishes.",
                         "zh": "导入正在进行，现在退出将中断导入。", "fr": "Une importation est encore en cours. Quitter maintenant l’interromprait avant la fin."},
    "quit_busy_setup": {"en": "The setup is still running. Quitting now would stop it before it finishes.",
                        "zh": "建账正在进行，现在退出将中断建账。", "fr": "La configuration est encore en cours. Quitter maintenant l’interromprait avant la fin."},
    "quit_busy_save": {"en": "Your changes are still being saved. Quitting now would stop the save before it finishes.",
                       "zh": "正在保存更改，现在退出将中断保存。", "fr": "Vos modifications sont encore en cours d’enregistrement. Quitter maintenant interromprait l’enregistrement avant la fin."},
    "quit_when_done": {"en": "Quit when it finishes", "zh": "完成后退出", "fr": "Quitter une fois terminé"},
    "quit_keep": {"en": "Keep using FIRE Toad", "zh": "继续使用", "fr": "Continuer à utiliser FIRE Toad"},
    "win_ok": {"en": "OK", "zh": "确定", "fr": "OK"}, "win_cancel": {"en": "Cancel", "zh": "取消", "fr": "Annuler"},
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
    # one statement, counted once (update.py in_books, hold_conflicts, plan_checked)
    "h_conflict": {"en": "{file} and {others} are both the {doc} statement to {upto}, but their entries differ. Remove the wrong file, then import again.",
                   "zh": "{file} 与 {others} 均为 {doc} 截至{upto}的对账单，但交易明细不一致。请移除有误的文件后重新导入。",
                   "fr": "{file} et {others} sont tous deux le relevé {doc} au {upto}, mais leurs opérations diffèrent. Retirez le mauvais fichier, puis relancez l’importation."},
    "h_differs": {"en": "The {doc} statement to {upto} is already recorded, and {file} does not match the recorded entries. The recorded entries are unchanged. To keep them, remove {file}.",
                  "zh": "{doc} 截至{upto}的对账单已入账，{file} 与已入账的明细不一致。已入账的明细未作更改；如需保留，请移除 {file}。",
                  "fr": "Le relevé {doc} au {upto} est déjà comptabilisé, et {file} ne correspond pas aux opérations inscrites. Les opérations inscrites sont inchangées. Pour les conserver, retirez {file}."},
    "h_total": {"en": "The {doc} statement to {upto} has {n} entries adding up to {total}, but {m} adding up to {got} would be recorded. {file} was not imported.",
                "zh": "{doc} 截至{upto}的对账单共 {n} 笔、合计 {total}，待入账为 {m} 笔、合计 {got}，两者不符。{file} 未导入。",
                "fr": "Le relevé {doc} au {upto} compte {n} opérations totalisant {total}, mais {m} totalisant {got} seraient inscrites. {file} n’a pas été importé."},
    "h_hand_sum": {"en": "{doc}: the transcription does not add up to the statement's totals. Check it, then add it again.",
                   "zh": "{doc}：转录内容与对账单合计不符。请核对后重新上传。", "fr": "{doc} : la transcription ne correspond pas aux totaux du relevé. Vérifiez-la, puis ajoutez-la de nouveau."},
    "h_hand_shape": {"en": "The transcription of this file is not in a form the import can read.", "zh": "转录格式无法读取。", "fr": "La transcription de ce fichier n’est pas dans un format lisible par l’importation."},
    "h_hand_doc": {"en": "The transcription names a document that is not registered ({doc}).", "zh": "转录内容指向未登记的文件类型（{doc}）。", "fr": "La transcription désigne un document qui n’est pas répertorié ({doc})."},
    # a statement that runs past the day its account was closed (live.py): the panel puts the two
    # ways on beside it, held_reopen and file_remove
    "h_closed": {"en": "{acct} is closed, but a statement for {acct} was dropped in.", "zh": "{acct} 已停用，但收到了 {acct} 的对账单。", "fr": "{acct} est fermé, mais un relevé de {acct} a été déposé."},
    # a broker's file that lists an account that may be one typed by hand: said in step 1, beside it
    "h_same_account": {"en": "{file} lists {acct}. Confirm in step 1 whether {acct} is an account typed by hand.", "zh": "{file} 列有 {acct}，请在第 1 步确认 {acct} 是否为手动录入的账户。", "fr": "{file} contient {acct}. Confirmez à l’étape 1 si {acct} est un compte saisi à la main."},
    "s_needs_balance": {"en": "The {doc} download has no running balance for {acct}. Enter the balance your banking app shows.",
                        "zh": "{doc}下载文件没有{acct}的余额。请填写网上银行显示的当前余额。", "fr": "Le téléchargement {doc} ne contient pas de solde progressif pour {acct}. Entrez le solde qu’affiche votre application bancaire."},
    "s_export_accounts_one": {"en": "{file} contains {n} account the import could not add ({ids}).",
                          "zh": "{file} 包含 {n} 个导入未能添加的账户（{ids}）。", "fr": "{file} contient {n} compte que l’importation n’a pas pu ajouter ({ids})."},
    "s_export_accounts_many": {"en": "{file} contains {n} accounts the import could not add ({ids}).",
                          "zh": "{file} 包含 {n} 个导入未能添加的账户（{ids}）。", "fr": "{file} contient {n} comptes que l’importation n’a pas pu ajouter ({ids})."},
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
    "src_to": {"en": "{acct} statement to {date}", "zh": "{acct} 对账单（截至 {date}）", "fr": "Relevé {acct} jusqu’au {date}"},
    "src_to2": {"en": "{acct} statement to {date}, {date2}", "zh": "{acct} 对账单（截至 {date}），{date2}",
                "fr": "Relevé {acct} jusqu’au {date}, {date2}"},
    "src_again": {"en": " (filed before)", "zh": "（曾提交过）", "fr": " (déjà déposé)"},
    "src_to_again": {"en": "{acct} statement to {date} (filed before)", "zh": "{acct} 对账单（截至 {date}，曾提交过）", "fr": "Relevé {acct} jusqu’au {date} (déjà déposé)"},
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
    """Three or more months in a row as one span, the rest one by one: 'Oct–Dec', 「10–12月」,
    「9月、11月」 (2026-12-15: three months spelled out were the longest thing on step 1's rows)."""
    def nxt(m):
        y, mo = int(m[:4]), int(m[5:7])
        return f"{y + mo // 12}-{mo % 12 + 1:02d}"
    runs = []
    for m in sorted(set(ms or [])):
        if runs and len(m) == 7 and nxt(runs[-1][-1]) == m:
            runs[-1].append(m)
        else:
            runs.append([m])
    said = []
    for r in runs:
        if len(r) < 3:
            said += [month(lang, m) for m in r]; continue
        a, b = month(lang, r[0]), month(lang, r[-1])
        if r[0][:4] == r[-1][:4] and a.endswith("月") and b.endswith("月"):
            a = a[:-1]                                   # 10–12月, not 10月–12月
        said.append(a + "\u2013" + b)
    return t(lang, "list_sep").join(said)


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
JS_KEYS = ("open_dash", "r_dry_h", "r_done_h", "r_files", "r_none_read", "r_counts", "c_statements", "c_ledger rows", "c_purchases", "c_refunds",
        "r_by_hand", "r_later", "fmt_done", "fmt_go", "r_untyped", "r_unknown", "r_unknown_ask", "r_stopped", "r_nothing_written", "bal_ask", "bal_go", "bal_bad",
        "r_held", "r_gaps", *HOLD, "held_reopen", "file_remove", "file_removing", "file_busy", "file_not_removed",
        "r_raw",
        "q_paid_to", "q_skip", "q_left", "q_cards_done", "q_more", "q_brand", "q_of", "q_next", "q_done_n", "unanswered_keep", "own_account", "spent_it", "lent_it", "lent_to", "lent_ph", "lent_save", "lent_need", "spent_on", "save_answers", "go", "dry_hint",
        "q_undo_card", "back_step1",
        "q_sorted", "q_line", "q_to_line", "q_lookup", "q_lookup_tip", "q_when", "q_each", "q_more_n", "q_same_days", "q_same_day_acct",
        "q_nothing_else", "q_match", "q_every_week", "q_every_2weeks", "q_every_month", "q_on_weekday", "q_same_amount", "q_about",
        "q_month_start", "q_month_end", "q_weekdays", "q_unsure", "q_one_answer", "q_group_out", "q_group_in", "q_enough_h", "q_enough_p",
        "q_left_small", "q_left_unsure", "q_left_money", "q_do_money", "q_do_small", "q_finish",
        "tab_newer", "tab_closed", "q_paid1", "q_paid1_na", "q_paidn", "q_paidn_na", "q_into", "q_out_of", "q_for_now", "q_ask_buy", "q_ask_for", "q_same_day1", "in_ledger",
        "dry_stop", "dry_plan", "v2_h", "v2_none_h", "v2_run", "v2_done", "go_running", "go_busy", "go_done", "go_failed",
        "failed_lines", "saving", "not_saved",
        "refresh_running", "refresh_done", "refresh_failed",
        "ai_ask", "ai_ask1", "ai_turn_on", "ai_not_now", "ai_nothing_sent", "ai_asking", "ai_sug",
        "ai_fail_key", "ai_fail_credit", "ai_fail_busy", "ai_fail_network", "ai_fail_closed", "ai_fail_error", "ai_fail_cut", "ai_fail_go_on", "ai_fail_go_on_cut", "ai_again",
        "err_copy", "err_copied", "err_log", "err_code", "err_run", "err_safe", "err_stopped_h",
        "err_try", "err_close", "err_show", "err_details",
        "attach_q", "attach_new", "attach_go", "ask_saving",
        "attach_running", "attach_done", "attach_done_none", "attach_later", "attach_added", "attach_next",
        "q_pay_stub_next", "save")
JS_KEYS += ("attach_new_running", "fmt_running", "bal_go0", "q_same_day_acct_na")
JS_KEYS += ("src_again", "src_to_again", "c_statements_again", "c_statements_copy")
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
    "w_why_goal": {"en": "Choose one first", "zh": "请先选择一项", "fr": "Choisissez d’abord une option"},
    "w_why_name": {"en": "Enter your name first", "zh": "请先填写姓名", "fr": "Entrez d’abord votre nom"},
    "w_why_born": {"en": "Enter the year of birth as four digits, for example 1993", "zh": "出生年份请填写四位数字，例如 1993", "fr": "Entrez l’année de naissance en quatre chiffres, par exemple 1993"},
    "w_why_added": {"en": "Enter this account's bank and name first", "zh": "请先填写账户的机构和名称", "fr": "Entrez d’abord la banque et le nom de ce compte"},
    # the example of a cost that starts later, for someone who already said they pay rent
    "w_back": {"en": "Back", "zh": "上一步", "fr": "Retour"}, "w_next": {"en": "Next", "zh": "下一步", "fr": "Suivant"},
    # the readiness check, shown on the files screen only when something is missing
    "w_need_h": {"en": "Before the statements can be read", "zh": "读取对账单前还需安装一个组件", "fr": "Avant de pouvoir lire les relevés"},
    "w_py_old": {"en": "Python {v} is too old — {min} or newer is needed (python.org)", "zh": "Python {v} 版本过旧，需要 {min} 或更高版本（python.org）", "fr": "Python {v} est trop ancien — la version {min} ou une version plus récente est requise (python.org)"},
    "w_pdf_missing": {"en": "the PDF reader is missing — statements cannot be read until it is installed. In a terminal:", "zh": "缺少 PDF 读取组件，安装前无法读取对账单。请在终端中运行：", "fr": "le lecteur PDF est manquant — les relevés ne peuvent pas être lus tant qu’il n’est pas installé. Dans un terminal :"},
    "w_need_then": {"en": "Then reload this page.", "zh": "安装完成后刷新页面。", "fr": "Rechargez ensuite cette page."},
    # 2 files
    "w_files_h": {"en": "Bring your last 1–3 months", "zh": "准备最近 1–3 个月的文件", "fr": "Réunissez les fichiers de vos 1 à 3 derniers mois"},
    "w_how_long": {"en": "How long?", "zh": "需要多长时间？", "fr": "Combien de temps ?"},
    "w_files_q": {"en": "Any file names will do: each file is recognised by what it contains.", "zh": "文件名不限，程序按文件内容识别。", "fr": "Peu importe le nom des fichiers : chacun est reconnu d’après son contenu."},
    "w_files_1": {"en": "Bank and card statements (PDF or OFX)", "zh": "银行和信用卡对账单（PDF 或 OFX）", "fr": "Relevés bancaires et de carte de crédit (PDF ou OFX)"},
    "w_files_2": {"en": "Broker exports (CSV)", "zh": "券商导出（CSV）", "fr": "Exportations de courtier (CSV)"},
    "w_long_1": {"en": "Download from each bank", "zh": "从每家银行下载", "fr": "Téléchargement auprès de chaque banque"}, "w_long_1v": {"en": "5–10 min", "zh": "5–10 分钟", "fr": "5 à 10 min"},
    "w_long_2": {"en": "These {n} screens", "zh": "完成建账的 {n} 个页面", "fr": "Ces {n} écrans"}, "w_long_2v": {"en": "5–8 min", "zh": "5–8 分钟", "fr": "5 à 8 min"},
    "w_long_3": {"en": "Categorize what is left", "zh": "为其余交易归类", "fr": "Classer ce qui reste"}, "w_long_3v": {"en": "5–10 min", "zh": "5–10 分钟", "fr": "5 à 10 min"},
    "w_long_sum": {"en": "One bank and a broker", "zh": "一家银行加一家券商", "fr": "Une banque et un courtier"}, "w_long_sumv": {"en": "20–30 min", "zh": "20–30 分钟", "fr": "20 à 30 min"},
    "w_refused_format": {"en": "{name}: FIRE Toad cannot read {type} files. FIRE Toad reads PDF, CSV and OFX files.", "zh": "{name}：无法读取 {type} 文件。仅支持 PDF、CSV 和 OFX 文件。", "fr": "{name} : FIRE Toad ne lit pas les fichiers {type}. FIRE Toad lit les fichiers PDF, CSV et OFX."},
    "w_refused_format_na": {"en": "{name}: FIRE Toad cannot read the file. FIRE Toad reads PDF, CSV and OFX files.", "zh": "{name}：无法读取。仅支持 PDF、CSV 和 OFX 文件。", "fr": "{name} : FIRE Toad ne lit pas le fichier. FIRE Toad lit les fichiers PDF, CSV et OFX."},
    "w_drop": {"en": "Drop files here", "zh": "拖入文件", "fr": "Déposez les fichiers ici"}, "w_or_choose": {"en": "or choose files", "zh": "或选择文件", "fr": "ou choisissez des fichiers"},
    "w_none_yet": {"en": "nothing yet", "zh": "尚无文件", "fr": "rien pour l’instant"},
    # Remove, beside a file on the setup's screen: the panel's words (file_remove and the three after it)
    "w_file_remove": S["file_remove"], "w_file_removing": S["file_removing"],
    "w_file_busy": S["file_busy"], "w_file_not_removed": S["file_not_removed"],
    "w_saving": {"en": "saving …", "zh": "正在保存…", "fr": "enregistrement…"}, "w_reading": {"en": "saved — reading the files …", "zh": "已保存，正在读取文件…", "fr": "enregistré — lecture des fichiers…"},
    "w_drafted_one": {"en": "✓ {n} account drafted from these files", "zh": "✓ 已根据文件草拟 {n} 个账户", "fr": "✓ {n} compte préparé à partir de ces fichiers"},
    "w_drafted_many": {"en": "✓ {n} accounts drafted from these files", "zh": "✓ 已根据文件草拟 {n} 个账户", "fr": "✓ {n} comptes préparés à partir de ces fichiers"},
    # 3 accounts
    "w_name_l": {"en": "Your name", "zh": "你的名字", "fr": "Votre nom"},
    "w_name_says": {"en": " (the statements say {who})", "zh": "（对账单显示为 {who}）", "fr": " (les relevés indiquent {who})"},
    "w_name_ph": {"en": "your name", "zh": "你的名字", "fr": "votre nom"},
    "w_born_l": {"en": "Year of birth (optional)", "zh": "出生年份（选填）", "fr": "Année de naissance (facultatif)"},
    "w_born_ph": {"en": "e.g. 1993", "zh": "例如 1993", "fr": "p. ex. 1993"},
    "w_acc_q": {"en": "Each account is filled in for you. Change only what is wrong.", "zh": "各账户信息已预先填写，请只修改有误之处。", "fr": "Chaque compte est déjà rempli pour vous. Modifiez seulement ce qui est inexact."},
    "w_no_balance": {"en": "no balance in the files", "zh": "文件中没有余额", "fr": "aucun solde dans les fichiers"},
    "w_cur_CAD": {"en": "Canadian dollars", "zh": "加元", "fr": "Dollars canadiens"},
    "w_cur_USD": {"en": "US dollars", "zh": "美元", "fr": "Dollars américains"},
    "w_cur_csv": {"en": "the download does not say the currency", "zh": "下载文件未注明币种", "fr": "le téléchargement n’indique pas la devise"},
    "w_call_it": {"en": "what you call it", "zh": "账户名称", "fr": "le nom que vous lui donnez"},
    "w_bal_ph": {"en": "the balance the app shows", "zh": "App 中显示的余额", "fr": "le solde affiché dans l’application"},
    "w_debt": {"en": "Debt", "zh": "负债", "fr": "Dette"},
    "w_missing": {"en": "Is an account missing?", "zh": "是否有遗漏的账户？", "fr": "Il manque un compte ?"},
    "w_missing_tail": {"en": "Add it with today's balance.", "zh": "请添加并填写当日余额。", "fr": "Ajoutez-le avec le solde d’aujourd’hui."},
    "w_add_acc": {"en": "+ add an account", "zh": "+ 添加账户", "fr": "+ ajouter un compte"},
    "w_ofx_q": {"en": "{file} is a bank download with account numbers and no bank name. Which bank is {file} from?", "zh": "{file} 是银行下载文件，仅含账号，不含银行名称。{file} 来自哪家银行？", "fr": "{file} est un téléchargement bancaire qui désigne les comptes par numéro, sans nommer la banque. De quelle banque provient {file} ?"},
    "w_ofx_ph": {"en": "the bank's name, e.g. RBC", "zh": "银行名称，例如 RBC", "fr": "le nom de la banque, p. ex. RBC"},
    "w_inst_ph": {"en": "bank or broker", "zh": "银行或券商", "fr": "banque ou courtier"}, "w_balance_ph": {"en": "balance", "zh": "余额", "fr": "solde"},
    "w_col_acc": {"en": "Account", "zh": "账户", "fr": "Compte"}, "w_col_bal": {"en": "Balance", "zh": "余额", "fr": "Solde"}, "w_col_for": {"en": "Used for", "zh": "用途", "fr": "Utilisation"},
    "w_roles_h": {"en": "What do these mean?", "zh": "用途说明", "fr": "Que signifient ces choix ?"},
    "role_not-mine": {"en": "Not mine", "zh": "非本人账户", "fr": "Ne m’appartient pas"}, "role_not-mine_why": {"en": "someone else's money: left out of every figure", "zh": "他人资金：不计入任何数字", "fr": "l’argent de quelqu’un d’autre : exclu de tous les chiffres"},
    "role_debt_why": {"en": "subtracted from what you own", "zh": "从资产中扣除", "fr": "soustraite de ce que vous possédez"},
    "role_buffer": {"en": "Cash on hand", "zh": "日常资金", "fr": "Liquidités disponibles"}, "role_buffer_why": {"en": "cash I spend from or keep on hand", "zh": "用于日常收支的银行账户和现金", "fr": "l’argent que je dépense au quotidien ou que je garde sous la main"},
    "role_grow": {"en": "Long-term investments", "zh": "长期投资", "fr": "Placements à long terme"}, "role_grow_why": {"en": "invested for the long run — the portfolio", "zh": "为长期增值持有，计入投资组合", "fr": "investi pour le long terme — le portefeuille"},
    "role_set-aside": {"en": "Set aside", "zh": "专款专用", "fr": "Mis de côté"}, "role_set-aside_why": {"en": "already has a purpose: a first home, an emergency fund", "zh": "已有指定用途：如首付、应急金", "fr": "déjà affecté à un but : une première maison, un fonds d’urgence"},
    "role_none": {"en": "Non-financial assets", "zh": "非金融资产", "fr": "Actifs non financiers"}, "role_none_why": {"en": "a home, a car — counted, neither growing nor spent", "zh": "房产、汽车等，计入净值，不计入投资或日常资金", "fr": "une maison, une voiture — comptées dans la valeur nette, sans être ni placées ni dépensées"},
    # 4 money
    # income and spending, two screens (2026-12-10); income is a card a pay, with its pay stub
    "w_s_income": {"en": "Income", "zh": "每月收入", "fr": "Revenus"},
    "w_s_spend": {"en": "Spending", "zh": "每月支出", "fr": "Dépenses"},
    "w_income_h": {"en": "Check your income each month", "zh": "核对每月收入", "fr": "Vérifiez vos revenus du mois"},
    "w_income_q": {"en": "One card for each pay. Add a pay stub and you see the gross pay and the deductions.",
                   "zh": "每份工资一行。如有工资单，请一并添加，可读取税前金额和扣款。",
                   "fr": "Une carte par paie. Ajoutez un talon de paie pour voir le salaire brut et les retenues."},
    "w_spend_h": {"en": "Check your spending each month", "zh": "核对每月支出", "fr": "Vérifiez vos dépenses du mois"},
    "w_income_prev": {"en": "Income a month (previous step)", "zh": "每月收入（上一步）", "fr": "Revenus mensuels (étape précédente)"},
    "w_per_time": {"en": "{amt} a pay", "zh": "每次 {amt}", "fr": "{amt} par paie"},
    "w_from_stub": {"en": "from your pay stub of {day}", "zh": "来自 {day}的工资单", "fr": "selon votre talon de paie du {day}"},
    "w_from_bank": {"en": "read from your bank deposits", "zh": "根据银行入账得出", "fr": "lu dans vos dépôts bancaires"},
    "w_stub_payer": {"en": "Pay on your pay stub", "zh": "工资单所列工资", "fr": "Paie du talon de paie"},
    "w_stub_put": {"en": "Add a pay stub", "zh": "添加工资单", "fr": "Ajouter un talon de paie"},
    "w_stub_type": {"en": "Type it", "zh": "手动填写", "fr": "Le saisir"},
    "w_stub_why": {"en": "Add your latest pay stub: the gross pay, the deductions and how often you are paid are read in one go.",
                   "zh": "添加最近一张工资单，可准确读取税前金额、扣款和发薪频率",
                   "fr": "Ajoutez votre dernier talon de paie : le brut, les retenues et la fréquence de paie sont lus d’un coup."},
    "w_stub_how": {"en": "How do I get a pay stub?", "zh": "如何获取工资单", "fr": "Comment obtenir un talon de paie ?"},
    "w_stub_how_a": {"en": "On your employer's payroll site (ADP, Ceridian Dayforce, Workday and the like), open Pay statements and download the latest one as a PDF.",
                     "zh": "在公司的发薪网站（如 ADP、Ceridian Dayforce、Workday）打开“Pay statements”或“工资单”，下载最近一张 PDF。",
                     "fr": "Sur le site de paie de votre employeur (ADP, Ceridian Dayforce, Workday, etc.), ouvrez les relevés de paie et téléchargez le dernier en PDF."},
    "w_stub_pdf_only": {"en": "Only a PDF pay stub downloaded from the payroll site. For a photo or a scan, choose Type it.",
                        "zh": "仅支持从发薪网站下载的 PDF 工资单；照片或扫描件请选择「手动填写」",
                        "fr": "Seulement un talon de paie PDF téléchargé du site de paie. Pour une photo ou un scan, choisissez « Le saisir »."},
    "w_stub_unread": {"en": "This pay stub could not be read. Please type it.", "zh": "无法读取工资单，请手动填写",
                      "fr": "Ce talon de paie n’a pas pu être lu. Veuillez le saisir."},
    "w_stub_off": {"en": "Gross less the deductions is {net}, not the {per} you are paid. Please check.",
                   "zh": "税前减扣款为 {net}，与实发 {per} 不符，请核对",
                   "fr": "Le brut moins les retenues donne {net}, et non les {per} reçus. Veuillez vérifier."},
    "w_stub_gross": {"en": "Gross", "zh": "税前", "fr": "Brut"},
    "w_stub_tax": {"en": "Income tax", "zh": "所得税", "fr": "Impôt sur le revenu"},
    "w_stub_cpp": {"en": "CPP", "zh": "CPP", "fr": "RPC"},
    "w_stub_ei": {"en": "EI", "zh": "EI", "fr": "AE"},
    "w_stub_pension": {"en": "Pension or RRSP", "zh": "养老金或 RRSP", "fr": "Régime de retraite ou REER"},
    "w_stub_other": {"en": "Other deductions", "zh": "其他扣款", "fr": "Autres retenues"},
    "w_stub_net": {"en": "Net", "zh": "实发", "fr": "Net"},
    "w_files_stub": {"en": "A pay stub too, if you have one: then the next steps need nothing more",
                     "zh": "如有工资单，请一并添加，下一步无需重复添加",
                     "fr": "Un talon de paie aussi, si vous en avez un : les étapes suivantes n’en demanderont pas d’autre"},
    "w_told_stub": {"en": "Pay stub", "zh": "工资单", "fr": "Talon de paie"},
    "w_money_q": {"en": "This is your plan for a month, worked out from your files. Change what is wrong. The dashboard shows what actually happens, from your statements.", "zh": "以下为根据文件算出的每月计划，请只修改有误之处。看板上的实际数按账户流水计算。", "fr": "Voici votre plan pour un mois, calculé à partir de vos fichiers. Modifiez ce qui est faux. Le tableau de bord montre ce qui se passe vraiment, d’après vos relevés."},
    "w_take": {"en": "Income a month", "zh": "每月收入", "fr": "Revenus mensuels"},
    "w_amonth": {"en": "a month", "zh": "每月", "fr": "par mois"},
    "w_rent": {"en": "Monthly costs that start once you stop working", "zh": "停止工作后每月新增的开销", "fr": "Frais mensuels qui commencent quand vous cessez de travailler"},
    # 5 goal
    # the heading names what is tracked ("track this" did not), and neither answer is chosen
    # for the user; under it, what reaching it means (2026-12-02)
    "w_goal_h": {"en": "See when your investments could pay for your spending", "zh": "投资何时足以支付开支", "fr": "Voyez quand vos placements pourraient couvrir vos dépenses"},
    "w_goal_show": {"en": "Show me", "zh": "显示", "fr": "Afficher"},
    # rent is asked, not looked for: the files seldom show it in a form a program can name
    "w_yes": {"en": "Yes", "zh": "是", "fr": "Oui"}, "w_no": {"en": "No", "zh": "否", "fr": "Non"}, "w_goal_skip": {"en": "Not now", "zh": "暂不设置", "fr": "Pas maintenant"},
    "w_goal_hint": {"en": "You can turn it on later.", "zh": "之后可随时开启。", "fr": "Vous pourrez l’activer plus tard."},
    "w_pens_q": {"en": "Government pensions after you retire", "zh": "退休后的政府养老金", "fr": "Pensions de l’État après la retraite"},
    "w_pens_sub": {"en": "Not what you hold today: what the government will pay you each month after you retire.",
                   "zh": "并非目前的储蓄，而是退休后政府每月发放的金额。",
                   "fr": "Pas ce que vous détenez aujourd’hui : ce que l’État vous versera chaque mois après la retraite."},
    "w_pens_how": {"en": "How do I fill this in?", "zh": "如何填写？", "fr": "Comment remplir ?"},
    "w_pens_how_effect": {"en": "What it changes: only the drawdown. From the age each starts, it pays part of your spending, so less is taken from your investments. Left blank, the FIRE target is the same and the plan is only more cautious.",
                          "zh": "影响：仅用于「提取期」。自开始领取的年龄起承担部分支出，从投资中少取。不填写不影响 FIRE 目标，计划会略偏保守。",
                          "fr": "Ce que cela change : le décaissement seulement. Dès l’âge où chacune commence, elle paie une partie de vos dépenses, et l’on puise moins dans vos placements. Laissé vide, la cible FIRE ne change pas ; le plan est seulement plus prudent."},
    "w_pens_how_cpp": {"en": "CPP: the estimate in your My Service Canada account.",
                       "zh": "CPP：My Service Canada 账户中的估算金额。",
                       "fr": "RPC : l’estimation de votre compte en ligne de Service Canada."},
    "w_pens_how_oas": {"en": "OAS: the full amount × your years in Canada after age 18 ÷ 40, counting at most 40. The full amount is the one canada.ca gives for the current quarter.",
                       "zh": "OAS：全额 × 18 岁后在加拿大居住的年数 ÷ 40，最多计 40 年。全额以 canada.ca 当季公布为准。",
                       "fr": "SV : le montant complet × vos années au Canada après 18 ans ÷ 40, au plus 40. Le montant complet est celui que canada.ca donne pour le trimestre."},
    "w_pens_how_age": {"en": "The age each starts: CPP between 60 and 70, OAS between 65 and 70, and the two may differ. The later it starts, the more it pays a month. If unsure, put 65.",
                       "zh": "开始领取年龄：CPP 为 60–70 岁，OAS 为 65–70 岁，两者可以不同，越晚领取每月越多。不确定时填 65。",
                       "fr": "L’âge du début : le RPC entre 60 et 70 ans, la SV entre 65 et 70 ans, et les deux peuvent différer. Plus elle commence tard, plus elle verse chaque mois. En cas de doute, indiquez 65."},
    "w_pens_amount": {"en": "a month from then", "zh": "届时每月金额", "fr": "par mois dès lors"},
    "w_from_age": {"en": "starts at age", "zh": "开始领取年龄", "fr": "âge du début"},
    "w_goal_blank": {"en": "Leave blank what you do not know; you can add it later in Settings.", "zh": "不确定的可留空，之后可在「设置」中填写。", "fr": "Laissez vide ce que vous ne savez pas ; vous pourrez l’ajouter plus tard dans Réglages."},
    "w_rent_eg": {"en": "For example rent, or insurance your job pays today", "zh": "例如房租，或目前由雇主支付的保险", "fr": "Par exemple, un loyer ou une assurance que votre employeur paie aujourd’hui"},
    # 7 build
    "w_build_h": {"en": "Build your page", "zh": "生成你的页面", "fr": "Générer votre page"},
    "w_build_q": {"en": "Check these, then build. Your files are read and your page is made.", "zh": "请核对后生成。程序将读取文件并生成你的页面。", "fr": "Vérifiez ces renseignements, puis lancez la génération. Vos fichiers seront lus et votre page sera créée."},
    "w_not_set": {"en": "not set", "zh": "未设置", "fr": "non défini"},
    "w_skipped": {"en": "Not now", "zh": "暂不设置", "fr": "Pas maintenant"},
    "w_later": {"en": "You can add these later:", "zh": "以下可以稍后添加：", "fr": "Vous pourrez ajouter ces éléments plus tard :"},
    "later_files": {"en": "Files that were not recognised.", "zh": "未识别的文件。", "fr": "Les fichiers qui n’ont pas été reconnus."},
    "w_build_hint": {"en": "It takes about a minute.", "zh": "约需一分钟。", "fr": "Cela prend environ une minute."},
    "w_building": {"en": "Building your page…", "zh": "正在生成你的页面…", "fr": "Génération de votre page…"},
    "w_build_it": {"en": "Build it", "zh": "开始生成", "fr": "Générer"},
    # a refusal wizard.apply names (`refused`), said in the user's language: shown on the Build
    # screen before the button, and in the dialog if a run gets that far (2026-11-29)
    "w_refused_no_accounts": {"en": "No account yet. Go back to Files and accounts and add one by hand with today's balance, or add a bank or card statement (PDF or OFX) or a broker export (CSV) there.",
                              "zh": "尚未添加任何账户。请返回「文件和账户」手动添加账户及当前余额，或在「文件和账户」中添加银行或信用卡对账单（PDF 或 OFX）或券商导出文件（CSV）。", "fr": "Aucun compte pour l’instant. Revenez à « Fichiers et comptes » et ajoutez-en un à la main avec le solde d’aujourd’hui, ou ajoutez-y un relevé bancaire ou de carte de crédit (PDF ou OFX) ou une exportation de courtier (CSV)."},
    # — setup with no statement (2026-11-29): the accounts and today's balances are typed, and a
    # statement can be added whenever there is one
    "w_files_none_ok": {"en": "No statement yet? You can continue: type your accounts and today's balances, and add statements whenever you have them.",
                        "zh": "暂无对账单也可继续：手动填写账户及当前余额，对账单可随时补交。", "fr": "Pas encore de relevé ? Vous pouvez continuer : saisissez vos comptes et leurs soldes d’aujourd’hui, et ajoutez les relevés dès que vous les aurez."},
    "w_acc_typed_q": {"en": "One row per account: the bank or broker, what you call it, today's balance and its kind.",
                      "zh": "每个账户一行：机构名称、账户名称、当前余额及账户类型。", "fr": "Une ligne par compte : la banque ou le courtier, le nom que vous lui donnez, le solde d’aujourd’hui et le type de compte."},
    "w_bal_typed": {"en": "Today's balance. Leave it blank to fill in later.", "zh": "填写当前余额；暂不填写的，可于月度导入时补填。", "fr": "Le solde d’aujourd’hui. Laissez vide pour le remplir plus tard."},
    "w_typed_note": {"en": "A balance typed here is asked for again each month in the monthly import, until a statement for the account arrives. The statement's balance then replaces it.",
                     "zh": "手动填写的余额将在每月导入时再次询问，直至收到对应账户的对账单；届时以对账单余额为准。", "fr": "Un solde saisi ici est redemandé chaque mois lors de l’importation mensuelle, jusqu’à l’arrivée d’un relevé pour ce compte. Le solde du relevé le remplace alors."},
    "w_money_typed_q": {"en": "This is your plan for a month. Type each amount; leave blank what you do not know. The dashboard shows what actually happens, from your statements.", "zh": "以下为每月计划。请填写各项每月金额，不确定的可留空。看板上的实际数按账户流水计算。", "fr": "Voici votre plan pour un mois. Saisissez chaque montant ; laissez vide ce que vous ne savez pas. Le tableau de bord montre ce qui se passe vraiment, d’après vos relevés."},
    "w_build_typed_q": {"en": "Check these, then build. Your page is made from the balances you typed.", "zh": "请核对以上信息后生成。页面将依据手动填写的余额生成。", "fr": "Vérifiez ces renseignements, puis lancez la génération. Votre page est créée à partir des soldes saisis."},
    "w_spend_typed": {"en": "Type what a usual month costs you", "zh": "请填写通常每月的日常支出", "fr": "Saisissez ce que vous coûte un mois habituel"},
    "w_invest_typed": {"en": "What you move to your broker a month, if any", "zh": "每月转入券商的金额（如有）", "fr": "Ce que vous versez à votre courtier chaque mois, s’il y a lieu"},
    "w_not_finished": {"en": "That did not finish.", "zh": "未完成。", "fr": "Le traitement n’a pas abouti."},
    "w_built": {"en": "Your page is ready.", "zh": "页面已生成。", "fr": "Votre page est prête."},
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
    "w_pay_left_day": {"en": "Another deposit of {amt} on {day} is not counted", "zh": "{day}另有一笔 {amt}，未计入", "fr": "Un autre dépôt de {amt} le {day} n’est pas compté"},
    "w_pay_left_n": {"en": "{n} other deposits ({amt}) are not counted", "zh": "另有 {n} 笔（{amt}）未计入", "fr": "{n} autres dépôts ({amt}) ne sont pas comptés"},
    "w_to_broker": {"en": "To the broker", "zh": "转入券商", "fr": "Versé au courtier"},
    "w_pay_unsure": {"en": "Your files do not show clearly how often — please check", "zh": "无法从文件确定发薪频率，请核对", "fr": "Vos fichiers ne montrent pas clairement la fréquence — vérifiez-la"},
    "w_take_typed": {"en": "Type your take-home pay a month", "zh": "请填写每月税后收入", "fr": "Saisissez votre salaire net par mois"},
    "w_take_nohint": {"en": "No pay found in your files", "zh": "文件中未找到工资", "fr": "Aucune paie trouvée dans vos fichiers"},
    "w_none_found": {"en": "None found in your files", "zh": "文件中未找到", "fr": "Aucun élément trouvé dans vos fichiers"},
    "w_from_files": {"en": "From your files", "zh": "根据文件计算", "fr": "D’après vos fichiers"},
    "w_spend": {"en": "Everyday spending", "zh": "日常支出", "fr": "Dépenses courantes"},
    "w_left_cards": {"en": "Your cards spent about {sug} a month", "zh": "信用卡每月约支出 {sug}", "fr": "Vos cartes ont servi à dépenser environ {sug} par mois"},
    "w_kept": {"en": "Kept each month", "zh": "每月结余", "fr": "Épargné chaque mois"},
    "w_kept_neg": {"en": "You spend more than your income", "zh": "支出高于收入", "fr": "Vous dépensez plus que vos revenus"},
    # the plan's rate: what the numbers typed here leave. The dashboard's Savings rate is measured
    # from what was really spent, so the two are named apart (2026-11-15)
    "w_rate": {"en": "Savings rate", "zh": "储蓄率", "fr": "Taux d’épargne"},
    "w_invest_over": {"en": "More than you keep", "zh": "高于结余", "fr": "Plus que ce que vous épargnez"},
    "w_goal_means": {"en": "Reached when your investments can pay 4% a year of what you spend.", "zh": "投资每年提取 4% 即足以支付开支时，即为达成。", "fr": "Atteint quand un retrait annuel de 4 % de vos placements couvre vos dépenses."},
    "w_goal_more": {"en": "Two more, both optional", "zh": "另外两项均为选填", "fr": "Deux autres éléments, tous deux facultatifs"},
    "w_err_copy": {"en": "Copy report", "zh": "复制报告", "fr": "Copier le rapport"}, "w_err_copied": {"en": "Copied", "zh": "已复制", "fr": "Copié"},
    "w_err_log": {"en": "Log", "zh": "日志", "fr": "Journal"},
    "w_err_code": {"en": "Error code", "zh": "错误代码", "fr": "Code d’erreur"}, "w_err_run": {"en": "Run", "zh": "运行编号", "fr": "N° d’exécution"},
    "w_err_safe": {"en": "Your files are still here.", "zh": "你的文件均未受影响。", "fr": "Vos fichiers sont toujours là."}, "w_err_stopped_h": {"en": "The program stopped here.", "zh": "程序在以下位置停止。", "fr": "Le programme s’est arrêté ici."}, "w_err_try": {"en": "Try again", "zh": "重试", "fr": "Réessayer"}, "w_err_close": {"en": "Close", "zh": "关闭", "fr": "Fermer"}, "w_err_show": {"en": "Show log", "zh": "显示日志", "fr": "Afficher le journal"}, "w_err_details": {"en": "Details", "zh": "详情", "fr": "Détails"},
    "w_sum_name": {"en": "Name", "zh": "名字", "fr": "Nom"}, "w_sum_born": {"en": "Born", "zh": "出生年份", "fr": "Année de naissance"},
    "w_sum_accounts": {"en": "Accounts", "zh": "账户", "fr": "Comptes"}, "w_sum_take": {"en": "Income a month", "zh": "每月收入", "fr": "Revenus mensuels"},
    "w_sum_invest": {"en": "To the broker a month", "zh": "每月投资", "fr": "Versé au courtier, par mois"}, "w_sum_every": {"en": "Everyday a month", "zh": "每月日常支出", "fr": "Dépenses courantes, par mois"}, "w_sum_fire": {"en": "Track when investments cover spending", "zh": "跟踪投资何时足以支付开支", "fr": "Suivre le moment où les placements couvriront les dépenses"},
    # the check on the last screen: each line goes back to where it was answered, and that screen's button comes back
    "w_change": {"en": "Change", "zh": "修改", "fr": "Modifier"},
    "w_to_check": {"en": "Back to the check", "zh": "返回核对", "fr": "Retour à la vérification"},
    "w_over": {"en": "This plan asks for {ask} a month and income is {pay}. The {gap} gap would come from savings.",
               "zh": "计划每月需要 {ask}，收入为 {pay}，差额 {gap} 需从存款中支出。", "fr": "Ce plan demande {ask} par mois, et vos revenus sont de {pay}. L’écart de {gap} serait puisé dans votre épargne."},
    "w_sort_n": {"en": "{what} to categorize first.", "zh": "请先归类：{what}。", "fr": "À classer d’abord : {what}."},
    "w_sort_go": {"en": "Categorize them", "zh": "前往归类", "fr": "Les classer"},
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
