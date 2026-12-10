"""settings.py — the numbers that are the user's to choose, as one table (FINANCE.md §8e).

What a month is planned to cost, what goes to the broker, the day the statements are all out: none of these is a fact a statement carries. They are declarations, and until
1.0.5 each one lived its own way — some asked once by the setup and editable only by hand, some
dragged on the page and kept in the browser, some written into the page code. This is the one
list of them. The Settings page, the setup's questions, the check on a stored value (D31) and
the verb that changes one (setting.py) all read TABLE, so a number becomes adjustable by adding
a row here and nowhere else.

The table points at where each value already lives — it moves no data:

    importDay   profile.json `importDay`
    planBase    plan.json `planBase`
    growth      plan.json `growth`                     percent a year after inflation
    takeHome    funds.json plan.flows, the income flow paid today
    invest      funds.json plan.flows, the saving flow to the broker
    everyday    funds.json plan.flows, the everyday flow

and the day a value was last changed is beside it in plan.json `changed` {key: date}.

Pure: every function takes the three files as dicts (`files`: plan.json, funds.json,
profile.json by name) and reads or edits them; nothing here touches the disk.
"""
import flows
import languages

STAGES = ("start", "goal", "track", "after")

TABLE = [
    {"key": "importDay", "kind": "day", "stage": "start", "default": 1, "min": 1, "max": 28,
     "name": {"en": "Import day", "zh": "导入日", "fr": "Jour d’importation"},
     "why": {"en": "The day of the month your statements are all out.",
             "zh": "每个月对账单都出齐的那一天。",
             "fr": "Le jour du mois où tous vos relevés sont disponibles."}},
    {"key": "planBase", "kind": "money", "stage": "goal", "default": None, "min": 0, "max": 1_000_000,
     "name": {"en": "Planning spend a month", "zh": "每月规划支出", "fr": "Dépenses prévues par mois"},
     "why": {"en": "What a month costs, for the FIRE target.",
             "zh": "计算 FIRE 目标时采用的每月支出。",
             "fr": "Ce que coûte un mois, pour la cible FIRE."}},
    # 5% unless the user says otherwise: about a 60/40 portfolio's century after inflation
    # (returns.json: 5.2%); drawn 1 point either side, and a setting so an all-stocks user can
    # say 7 (2026-11-15)
    {"key": "growth", "kind": "percent", "stage": "goal", "default": 5, "min": 1, "max": 10,
     "name": {"en": "Return after inflation", "zh": "扣通胀后的年回报", "fr": "Rendement après inflation"},
     "why": {"en": "What your investments grow a year after inflation, in the years-to-go figures.",
             "zh": "算还要几年时，投资每年扣掉通胀后长多少。",
             "fr": "Croissance annuelle de vos placements après inflation, utilisée pour estimer les années restantes."}},
    {"key": "takeHome", "kind": "money", "stage": "track", "default": None, "min": 0, "max": 1_000_000,
     "name": {"en": "Take-home pay a month", "zh": "每月税后收入", "fr": "Salaire net par mois"},
     "why": {"en": "What reaches your account after tax.",
             "zh": "扣完税实际到账的钱。",
             "fr": "Ce qui est versé dans votre compte après impôt."}},
    {"key": "invest", "kind": "money", "stage": "track", "default": None, "min": 0, "max": 1_000_000,
     "name": {"en": "To the broker a month", "zh": "每月投资", "fr": "Versé au courtier par mois"},
     "why": {"en": "What you invest every month.",
             "zh": "每个月转去投资的钱。",
             "fr": "Ce que vous investissez chaque mois."}},
    {"key": "everyday", "kind": "money", "stage": "track", "default": None, "min": 0, "max": 1_000_000,
     "name": {"en": "Everyday a month", "zh": "每月日常支出", "fr": "Dépenses courantes par mois"},
     "why": {"en": "The guilt-free amount, no categories.",
             "zh": "随便花、不分类别的额度。",
             "fr": "Le montant à dépenser librement, sans catégories."}},
]
BY_KEY = {r["key"]: r for r in TABLE}

# The flow each plan figure is: which rows of plan.flows carry it, and the row a first value makes.
_FLOW = {
    "takeHome": (lambda f: f.get("kind") == "income" and flows.active(f),
                 {"key": "pay", "kind": "income", "name": "Take-home pay"}),
    "invest": (lambda f: f.get("kind") == "saving" and flows.active(f) and (f.get("to") or "broker") == "broker",
               {"key": "invest", "kind": "saving", "name": "Invest", "to": "broker"}),
    "everyday": (lambda f: f.get("kind") == "everyday" and flows.active(f),
                 {"key": "everyday", "kind": "everyday", "name": "Everyday"}),
}


def _num(x):
    x = float(x)
    return int(x) if x == int(x) else round(x, 2)


def _plan(files):
    return files.get("plan.json") or {}


def _flow_rows(files, key):
    pred = _FLOW[key][0]
    return [f for f in ((files.get("funds.json") or {}).get("plan") or {}).get("flows") or [] if pred(f)]


def locked(key, files):
    """Why this number cannot be changed as one number, or None. A plan figure made of several
    flows (two paycheques, two transfers to the broker) is a sum: which line a new total would
    change is the user's to say, line by line."""
    if key in _FLOW and len(_flow_rows(files, key)) > 1:
        return "several"
    return None


def stored(key, files):
    """The value the files carry, or None when the user never gave one."""
    if key == "importDay":
        return (files.get("profile.json") or {}).get("importDay")
    if key in ("planBase", "growth"):
        return _plan(files).get(key)
    rows = _flow_rows(files, key)
    if not rows or any(f.get("amount") is None for f in rows):
        return None
    return _num(sum(float(f["amount"]) for f in rows))


def value(key, files):
    """What every consumer reads: the stored value, else the table's default (which may be None:
    a plan figure has no default, it is Not set until the user gives it)."""
    v = stored(key, files)
    return BY_KEY[key]["default"] if v is None else v


def check(key, raw):
    """(value, None) when `raw` is a legal value for this row, else (None, why). `raw` is what a
    form or a command line hands over: a number or a string."""
    row = BY_KEY.get(key)
    if row is None:
        return None, f"no setting called {key!r}"
    lo, hi = row["min"], row["max"]

    def one(x):
        if isinstance(x, bool) or x is None:
            raise ValueError
        if isinstance(x, str):
            x = x.strip().replace("$", "").replace(",", "")
        x = float(x)
        if x != x or x in (float("inf"), float("-inf")):
            raise ValueError
        return _num(x)

    try:
        v = one(raw)
    except (TypeError, ValueError):
        return None, f"{row['name']['en']}: {raw!r} is not a number"
    if row["kind"] == "day" and v != int(v):
        return None, f"{row['name']['en']}: a whole day of the month"
    if not lo <= v <= hi:
        return None, f"{row['name']['en']}: between {lo:,} and {hi:,}"
    return v, None


def write(key, v, files, today):
    """Put a checked value where it lives and date the change. Returns the names of the files
    edited. Raises ValueError for a number that is locked (see locked())."""
    why = locked(key, files)
    if why:
        raise ValueError(f"{BY_KEY[key]['name']['en']} is the sum of several lines of the plan; change the line in funds.json")
    plan = files.setdefault("plan.json", {})
    touched = {"plan.json"}
    if key == "importDay":
        files.setdefault("profile.json", {})["importDay"] = int(v)
        touched.add("profile.json")
    elif key in ("planBase", "growth"):
        plan[key] = v
    else:
        fl = files.setdefault("funds.json", {}).setdefault("plan", {}).setdefault("flows", [])
        rows = _flow_rows(files, key)
        if rows:
            # Take-home with each payer's pay under it (schema 25, pay.py) is their sum: a new
            # total no longer is, so the breakdown and the note that said it go. The stubs stay
            # in archive/. One figure, one truth (2026-12-10).
            if key == "takeHome" and rows[0].get("pay") and rows[0].get("amount") != v:
                rows[0].pop("pay")
                rows[0].pop("note", None)
            rows[0]["amount"] = v
        else:
            fl.append(dict(_FLOW[key][1], amount=v))
        touched.add("funds.json")
    plan.setdefault("changed", {})[key] = today
    return sorted(touched)


def reset(key, files, today):
    """Back to the table's default. Only a row with a default can go back; returns the files edited."""
    row = BY_KEY[key]
    if row["default"] is None:
        raise ValueError(f"{row['name']['en']} has no default to go back to")
    return write(key, row["default"], files, today)


def rows(files):
    """What the page is handed (the SETTINGS constant): every row of the table with its value now."""
    changed = _plan(files).get("changed") or {}
    out = []
    for r in TABLE:
        v, s = value(r["key"], files), stored(r["key"], files)
        tr = {l: {"n": r["name"][l], "why": r["why"][l]} for l in languages.CODES
              if l != languages.BASE and r["name"].get(l) and r["why"].get(l)}
        out.append({"key": r["key"], "kind": r["kind"], "stage": r["stage"], "n": r["name"]["en"], "why": r["why"]["en"],
                    **({"translations": tr} if tr else {}),
                    "v": v, "def": r["default"], "min": r["min"], "max": r["max"],
                    "isDef": r["default"] is not None and (s is None or s == r["default"]),
                    "changed": changed.get(r["key"]), "locked": locked(r["key"], files),
                    # take-home made of each payer's pay (schema 25): a new figure clears that
                    **({"detail": True} if r["key"] == "takeHome" and any(f.get("pay") for f in _flow_rows(files, "takeHome")) else {})})
    return out

