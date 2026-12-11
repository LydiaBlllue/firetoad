"""How an account and a document are named to the user: one rule, every page and the panel.

An account is the name the user gave it, as typed (never translated: it is theirs), then " ·" and
the last four digits of its number when the number is a bank's number: "Primary Chequing ·4471".
A broker's id with letters in it ("HQ7TF4A21CAD") adds nothing; its last four characters would
not say which account it is. A document that covers exactly one account is named as that account;
one that covers several, or none (a holdings export, a pay stub), keeps the tool's own name for
it, in the page's language.

Until 2026-12-11 one chequing account was named four ways on four screens — "Primary Chequing",
"BMO 4471", "BMO chq" and "Chequing 4471" — because the register held a name in `name`,
`stmtLabel` and the document's `key`, and the build made a fourth from the bank and the number.
`stmtLabel` is gone (schema 27); a document's `key` is an internal join and is never shown for a
one-account document.
"""
import re

import languages

SEP = " ·"          # " ·": the name, a thin dot, the digits


def digits(acct_id):
    """The last four digits of a bank's account number, or "" when the id is not one."""
    s = re.sub(r"[\s.…*xX#-]", "", acct_id or "")
    return s[-4:] if s.isdigit() else ""


def account(acc):
    """What an account is called on every screen: its name, then its last four digits."""
    name = (acc or {}).get("name") or (acc or {}).get("key") or ""
    d = digits((acc or {}).get("id"))
    return name + SEP + d if d else name


def document(doc, accounts, lang="en"):
    """A document covering one account is that account; any other keeps its own name."""
    covers = (doc or {}).get("covers") or []
    if len(covers) == 1:
        acc = next((a for a in accounts or [] if a.get("key") == covers[0]), None)
        if acc:
            return account(acc)
    return languages.own(doc, "key", lang) or ""
