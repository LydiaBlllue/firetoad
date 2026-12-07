"""languages.py — the languages FIRE Toad speaks, in one place.

Every list of languages reads this table: the dashboard (rebuild.py bakes it in as `LANGS`), the
panel and the setup screens (strings.py), the server's `/api/lang`, the window's title and menus
(appwindow.py), the Mac bundle's `CFBundleLocalizations` (build/build.py) and the checks
(check_design S11, check_render R10). A language is added here and in the string tables, and
nowhere else: no code asks which language it is (S11 fails a comparison with a language's
code), only what the language's row and its strings say.

Each row:
    name     the language in its own words, as the language list shows it
    tag      the BCP 47 tag the page's <html lang> carries
    locale   how numbers are grouped (Number.toLocaleString): 1,234 or 1 234
    money    where the amount sits beside the currency's symbol: "{sym}{n}" or "{n} {sym}"
    percent  where the number sits beside the percent sign: "{n}%" or "{n} %"
    collate  how a list of words is put in order (the Glossary)
    letters  whether a sorted list is headed by its first letters (an alphabet has them)
    one      the counts said in the singular (a TN() key's `_one`); every other count is `_many`
    mac      the name macOS gives the language (CFBundleLocalizations, AppleLanguages)
    site     where the website keeps this language's pages, or None while it has none (English
             is shown instead)
    status   "full": every string is there and has been read; it is in the language list and
             can be chosen by the system's language. "draft": strings may be missing (each falls
             back to English) and it is only reached by ?lang=; the checks still draw every page
             in it, so a draft is never broken, only unfinished.

The one rule for which language a screen speaks is `choose()`: the owner's choice, else the
system's (the first of its preferred languages that is a full one here), else English.
"""
import re

BASE = "en"

LANGS = {
    "en": {"name": "English", "tag": "en", "locale": "en-CA", "money": "{sym}{n}", "percent": "{n}%", "collate": "en",
           "letters": True, "one": [1], "mac": "en", "site": "", "status": "full"},
    "zh": {"name": "中文", "tag": "zh-CN", "locale": "en-CA", "money": "{sym}{n}", "percent": "{n}%", "collate": "zh-Hans-u-co-pinyin",
           "letters": False, "one": [1], "mac": "zh-Hans", "site": "zh/", "status": "full"},
    "fr": {"name": "Français", "tag": "fr-CA", "locale": "fr-CA", "money": "{n}\u00a0{sym}", "percent": "{n}\u00a0%", "collate": "fr",
           "letters": True, "one": [0, 1], "mac": "fr", "site": None, "status": "draft"},
}
CODES = tuple(LANGS)


def full():
    """The languages in the language list, in the table's order."""
    return [c for c, r in LANGS.items() if r["status"] == "full"]


def known(code):
    """A language this tool has strings for, full or draft: what ?lang= and /api/lang accept."""
    return code in LANGS


def match(tag):
    """A system language tag ('zh-Hans-CA', 'fr_CA.UTF-8', 'en') → the full language it names,
    or None."""
    m = re.match(r"[A-Za-z]{2,3}", str(tag or ""))
    code = m.group(0).lower() if m else ""
    return code if code in LANGS and LANGS[code]["status"] == "full" else None


def of_tag(tag):
    """A page's <html lang> ('zh-CN', 'fr-CA', 'en') → the language it is, full or draft, or
    English."""
    m = re.match(r"[A-Za-z]{2,3}", str(tag or ""))
    code = m.group(0).lower() if m else ""
    return code if code in LANGS else BASE


def system_tags():
    """The system's preferred languages, most preferred first. macOS keeps them in
    AppleLanguages; elsewhere the locale's environment."""
    import os
    import subprocess
    import sys
    tags = []
    if sys.platform == "darwin":
        try:
            out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True, text=True).stdout
            tags = re.findall(r"[A-Za-z]{2,3}(?:[-_][\w-]+)?", out)   # ("zh-Hans-CA", "en-CA")
        except OSError:
            pass
    if not tags:
        import locale
        tags = [os.environ.get("LC_ALL") or os.environ.get("LANG") or (locale.getlocale()[0] or "")]
    return tags


def system():
    """The first of the system's preferred languages this tool speaks in full, or English."""
    return next((c for c in map(match, system_tags()) if c), BASE)


def choose(chosen=None):
    """The one rule: the owner's choice when it is a language here, else the system's."""
    return chosen if known(chosen) else system()


def page_table():
    """What the page is handed (the LANGS constant): each language's row, without what only the
    tool reads."""
    keep = ("name", "tag", "locale", "money", "percent", "collate", "letters", "one", "site", "status")
    return {c: {k: r[k] for k in keep} for c, r in LANGS.items()}


# How a number locale groups thousands and marks decimals, as Number.toLocaleString writes it.
SEPARATORS = {"en-CA": (",", "."), "fr-CA": ("\u00a0", ",")}


def number(lang, n, dp=0):
    """n as the language writes it: 1,234.50 or 1 234,50."""
    group, point = SEPARATORS.get((LANGS.get(lang) or LANGS[BASE])["locale"], (",", "."))
    whole, _, frac = format(abs(float(n)), f",.{dp}f").partition(".")
    return ("-" if float(n) < 0 else "") + whole.replace(",", group) + (point + frac if frac else "")


def cash(lang, n, dp=2, sym="$"):
    """An amount as the language writes it beside its symbol: −$48.15 or −48,15 $ (a minus sign,
    never a hyphen, and never $-48.15: DESIGN.md 5b′)."""
    f = float(n)
    pattern = (LANGS.get(lang) or LANGS[BASE])["money"]
    return ("\u2212" if f < 0 else "") + pattern.replace("{sym}", sym).replace("{n}", number(lang, abs(f), dp))


def plural(lang, n):
    """'one' or 'many': which form of a count the language uses for n."""
    try:
        return "one" if float(n) in (LANGS.get(lang) or LANGS[BASE])["one"] else "many"
    except (TypeError, ValueError):
        return "many"


def editor_only(field):
    """A field the page never reads: `note`, or reasoning in a language, `<code>_…` (zh_why)."""
    return field == "note" or any(field.startswith(c + "_") for c in LANGS)


def own(record, field, lang):
    """A field the owner typed, in `lang` when the record carries it in its `translations`
    ({"name": "Bonds", "translations": {"zh": {"name": "债券"}}}), else as typed."""
    t = ((record or {}).get("translations") or {}).get(lang) or {}
    v = t.get(field) if isinstance(t, dict) else None
    return v if v not in (None, "") else (record or {}).get(field)


def missing(row, lang):
    """True when a string-table row has nothing in `lang`. An empty string is a value: a
    language with no space between two sentences says so with ""."""
    return not isinstance(row, dict) or row.get(lang) is None


def placeholders(s):
    return set(re.findall(r"\{(\w+)\}", s or ""))


def same_placeholders(key, en, other):
    """A translation fills the English row's placeholders, no more and no fewer: a missing one
    drops a number. A singular row (`…_one`) may say its count where the English does not
    ("1 account" / 「{n} compte」, French says 0 in the singular too)."""
    a, b = placeholders(en), placeholders(other)
    return a == b or (key.endswith(("_one", ".one")) and a - {"n"} == b - {"n"})


def gaps(table, lang):
    """The keys of a string table with nothing in `lang`."""
    return [k for k, row in table.items() if missing(row, lang)]


def text(row, lang):
    """A string-table row in `lang`, else in English."""
    if not isinstance(row, dict):
        return None
    v = row.get(lang)
    return v if v is not None else row.get(BASE)
