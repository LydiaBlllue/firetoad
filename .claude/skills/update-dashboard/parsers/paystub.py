"""A pay stub (pay statement, talon de paie) from a payroll site — ADP, Ceridian Dayforce, Workday,
Payworks and the like — downloaded as a PDF. One reader for all of them: they differ in layout,
but each prints the same few labelled lines, the amount for this pay first and the year to date
after it:

    Pay Date: Aug 29, 2026
    Pay Period: Aug 16, 2026 - Aug 29, 2026
    Gross Pay 4,100.00 57,400.00
    Federal Income Tax 520.00 7,280.00
    Provincial Income Tax 260.00 3,640.00
    CPP 232.00 3,248.00
    EI 67.00 938.00
    Group RRSP 121.00 1,694.00
    Total Deductions 1,200.00 16,800.00
    Net Pay 2,900.00 40,600.00

What is read: the pay date, the period, gross, income tax (federal and provincial, or Quebec's),
CPP or QPP, EI, a pension or RRSP deduction, the rest of the deductions, and net. Nothing else:
not the social insurance number, the address, the employee number or the employer's name — the
payer is the bank's description of the deposit (pay.py), never the stub's.

Reconciled: gross less the deductions is net, to the cent. With a "Total deductions" line, what
it holds beyond the named ones is `other`; without one, the named ones must make up the whole
difference. A stub that does not close is refused, and the user types it instead (FINANCE.md §2).
"""
import datetime
import re

from ._pdf import AMOUNT, ParseError, long_date, money, result, text_lines

NAME = "paystub"
RULE = "gross less the deductions is net"
AMT = re.compile(r"\(?(" + AMOUNT + r")\)?")
NUMERIC_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})|(\d{1,2})/(\d{1,2})/(\d{4})")
LONG_DATE = r"[A-Za-zéû]{3,9}\.?\s+\d{1,2},?\s+\d{4}"
ANY_DATE = r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|" + LONG_DATE + r"|\d{1,2}\s+[A-Za-zéû]{3,9}\.?\s+\d{4})"

# What each line is, by its label. A line that names a base (insurable, pensionable, taxable
# earnings) or the employer's share is not a deduction from this pay and is skipped.
NOT_A_DEDUCTION = re.compile(r"insurable|pensionable|taxable|earnings\b(?!.*deduct)|employer|assurables|"
                             r"admissibles|imposable|cotisations? de l.employeur", re.I)
LABELS = (
    ("total", re.compile(r"^(total\s+deductions?|deductions?\s+total|total\s+des\s+(retenues|d[ée]ductions))\b", re.I)),
    ("gross", re.compile(r"^(gross(\s+(pay|earnings|amount))?|total\s+(gross|earnings)|salaire\s+brut|gains\s+bruts|r[ée]mun[ée]ration\s+brute|brut)\b", re.I)),
    ("net", re.compile(r"^(net(\s+(pay|amount|deposit))?|take[- ]home|salaire\s+net|paie\s+nette|montant\s+net|net\s+[àa]\s+payer)\b", re.I)),
    # the second additional contribution (CPP2, 2024) is a line of its own on some stubs: it is CPP too
    ("cpp", re.compile(r"^(((second|2nd)\s+)?additional\s+(cpp|qpp)(\s+contribution)?|cpp2?|qpp2?|canada\s+pension(\s+plan)?|rrq2?|"
                       r"r[ée]gime\s+de\s+(pensions?\s+du\s+canada|rentes\s+du\s+qu[ée]bec)|"
                       r"(deuxi[èe]me\s+)?cotisation\s+suppl[ée]mentaire\s+(au\s+|[àa]\s+la\s+)?(rpc|rrq))\b", re.I)),
    ("ei", re.compile(r"^(ei|employment\s+insurance|e\.i\.|assurance[- ]emploi|a\.-e\.)\b", re.I)),
    ("tax", re.compile(r"^((federal|provincial|fed\.?|prov\.?|quebec|qu[ée]bec)\s+(income\s+)?tax|income\s+tax|"
                       r"imp[ôo]t(\s+(f[ée]d[ée]ral|provincial|du\s+qu[ée]bec|sur\s+le\s+revenu))?)\b", re.I)),
    ("pension", re.compile(r"^((group\s+)?rrsp|(group\s+)?pension(\s+plan)?|rpp|dpsp|dcpp|db\s+pension|"
                           r"(reer|r[ée]gime\s+de\s+retraite|rver)(\s+collectif)?)\b", re.I)),
)
# pay.py's words for how often. Two weeks and twice a month first: "Bi-Weekly" also says weekly.
FREQ = (("2weeks", re.compile(r"bi-?weekly|every\s+(two|2)\s+weeks|aux\s+deux\s+semaines|bihebdo", re.I)),
        ("twice", re.compile(r"semi-?monthly|twice\s+a\s+month|bimensuel|deux\s+fois\s+par\s+mois", re.I)),
        ("week", re.compile(r"\bweekly\b|hebdomadaire", re.I)),
        ("month", re.compile(r"(?<!semi-)(?<!semi)\bmonthly\b|(?<!bi)mensuel", re.I)))


def day(s):
    """'2026-08-29', '08/29/2026', 'Aug 29, 2026', '29 août 2026' -> date."""
    s = s.strip()
    m = NUMERIC_DATE.search(s)
    if m and m.group(1):
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if m:
        a, b, y = int(m.group(4)), int(m.group(5)), int(m.group(6))
        # Month first unless that cannot be a date (a payroll site's US habit vs. the day-first one).
        return datetime.date(y, a, b) if a <= 12 else datetime.date(y, b, a)
    fr = re.search(r"(\d{1,2})\s+([A-Za-zéû]{3,9})\.?\s+(\d{4})", s)
    if fr:
        return long_date(f"{FR_MONTH.get(fr.group(2).lower()[:4], fr.group(2))} {fr.group(1)}, {fr.group(3)}")
    return long_date(s)


FR_MONTH = {"janv": "Jan", "févr": "Feb", "fevr": "Feb", "mars": "Mar", "avri": "Apr", "mai": "May",
            "juin": "Jun", "juil": "Jul", "août": "Aug", "aout": "Aug", "sept": "Sep", "octo": "Oct",
            "nove": "Nov", "déce": "Dec", "dece": "Dec"}


def every_of(start, end, text):
    """How often this pay comes: said outright when the stub prints it, else from the period's
    length — 7 days a week, 14 two weeks, 15 or 16 (or a February half) twice a month, 28 to 31 a
    month. None when the period says nothing."""
    for k, rx in FREQ:
        if rx.search(text):
            return k
    if not (start and end):
        return None
    n = (end - start).days + 1
    return {7: "week", 14: "2weeks"}.get(n) or ("twice" if 13 <= n <= 16 else "month" if 28 <= n <= 31 else None)


def french_amounts(line):
    """'3 000,00' -> '3000.00': a French stub's thousands space and decimal comma. A comma
    followed by three digits stays a thousands comma, and 'Aug 29, 2026' is left alone."""
    line = re.sub(r"(\d)[ \u202f\xa0](?=\d{3}(?:[ \u202f\xa0]\d{3})*,\d{2}(?!\d))", r"\1", line)
    return re.sub(r"(\d),(\d{2})(?!\d)", r"\1.\2", line)


def parse(path):
    lines = [french_amounts(l) for l in text_lines(path)]
    text = "\n".join(lines)
    found = {}
    # income tax is federal and provincial, CPP is CPP and CPP2: each the sum of its lines, a line
    # printed twice (a summary and the detail) counted once
    many = {"tax": [], "cpp": []}
    for l in lines:
        raw = re.split(r"\s*\(?" + AMOUNT, l, maxsplit=1)[0]
        label = raw.strip(" :($")
        if not label or NOT_A_DEDUCTION.search(label):
            continue
        amt = AMT.search(l, len(raw))
        if not amt:
            continue
        v = abs(money(amt.group(1)))
        for key, rx in LABELS:
            if rx.search(label):
                if key in many:
                    if (label.lower(), v) not in many[key]:
                        many[key].append((label.lower(), v))
                elif key not in found:
                    found[key] = v
                break
    if "gross" not in found or "net" not in found:
        raise ParseError("no gross pay and net pay lines; not a pay stub")
    tax = round(sum(v for _, v in many["tax"]), 2)
    if many["cpp"]:
        found["cpp"] = round(sum(v for _, v in many["cpp"]), 2)
    named = round(tax + found.get("cpp", 0) + found.get("ei", 0) + found.get("pension", 0), 2)
    gross, net = found["gross"], found["net"]
    if "total" in found:
        other = round(found["total"] - named, 2)
        ok = other > -0.005 and abs(gross - found["total"] - net) <= 0.01
        detail = f"gross {gross:,.2f} − deductions {found['total']:,.2f} = net {net:,.2f}"
    else:
        other = 0.0
        ok = abs(gross - named - net) <= 0.01
        detail = f"gross {gross:,.2f} − tax, CPP, EI and pension {named:,.2f} = net {net:,.2f}"
    if not ok:
        raise ParseError(f"does not close: {detail} is off by {gross - (found.get('total', named)) - net:,.2f}")

    pm = re.search(r"(?:pay\s*period|period|p[ée]riode(\s+de\s+paie)?)\s*:?\s*(?:from\s+|du\s+)?(" + ANY_DATE + r")\s*(?:-|–|to|au|à)\s*(" + ANY_DATE + r")", text, re.I)
    start, end = (day(pm.group(2)), day(pm.group(3))) if pm else (None, None)
    dm = re.search(r"(?:pay\s*date|cheque\s*date|deposit\s*date|payment\s*date|date\s+de\s+(paie|paiement|d[ée]p[ôo]t))\s*:?\s*(" + ANY_DATE + r")", text, re.I)
    paid = day(dm.group(2)) if dm else end
    if not paid:
        raise ParseError("no pay date and no pay period")
    stub = {"date": paid.isoformat(), "every": every_of(start, end, text),
            "gross": gross, "tax": tax, "cpp": found.get("cpp", 0.0), "ei": found.get("ei", 0.0),
            "pension": found.get("pension", 0.0), "other": max(other, 0.0), "net": net}
    out = result(NAME, path, None, start or paid, end or paid, [], {"gross": gross, "net": net},
                 RULE, True, detail, kind="Pay stub")
    out["stub"] = stub
    return out
