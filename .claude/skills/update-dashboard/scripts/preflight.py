#!/usr/bin/env python3
"""Step 0 of "update the dashboard": say what is in inbox/ before a single file is parsed.

Two jobs, both of them lessons rather than conveniences.

1. NAME every file, and stop on anything nothing can name. Mis-filing a statement is worse than
   missing one. Every file is named by what it says (identify.py, 1.5.0): the account a
   statement prints, a broker export's columns, an OFX file's account ids — never its name
   alone, which a bank, a browser, an archive or a person may have changed.

2. CATCH WHAT MOVES UNDER YOU. Two different failures, one mechanism:

   inbox/   — a file ARRIVES mid-run. On 2026-09-06 nine bank statements finished syncing from
              iCloud after the inbox had been read, and were noticed only once the holdings work
              was finished.
   findata/ — a file you already READ changes while you are still reasoning about it. On
              2026-09-08 foreign.json changed its total and named a bank that had been
              "unconfirmed" while a two-hour piece of work was being built on the old figures.
              Nothing was overwritten and no write failed — the WRITES were fine. What went
              stale was the picture the conclusions were drawn from, and nothing said so.

   That second one cannot be grepped for: the file is correct, the write is correct, and only
   the timestamp of the copy in your head is wrong. So it has to be checked, not remembered.

Usage:
    preflight.py [root]             # step 0 — full report, records a fingerprint
    preflight.py [root] --verify    # before any write — one line if nothing moved
    preflight.py [root] --reseed    # after a write YOU intended — re-point the fingerprint
    preflight.py [root] --session   # SessionStart hook: seed silently, say the user's language,
                                    #   and speak otherwise only if it matters

The --session mode is why the fingerprint is reliable at all. Step 0 only helps if somebody runs
it, and on 2026-09-08 nobody did: the session read inbox/ once at the start, three account
screenshots arrived at 20:50, and they were found hours later by accident. Wired to SessionStart
it seeds every session without being remembered, and stays silent unless something is waiting.

The one line it always prints is the user's language (2026-12-13): the app keeps it in
.firetoad/settings.json `lang` and reads it with languages.choose, and the chat goes by that same
rule rather than a line of its own in USER.md, so the two cannot disagree.
"""
import sys, os, re, json, csv, hashlib, tempfile
from datetime import date, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout  # where each findata file lives (schema 6)
import identify  # which document each file is, by what it says
import live  # is an account, or a document, still expected (closed, until)
import languages  # the one rule for which language the user reads

IGNORE = identify.IGNORE


def csv_drift(root, path, doc):
    """How a CSV export's columns differ from the newest one of the same document in archive/ —
    the broker changes its export now and then without a word (2026-10: Wealthsimple dropped
    'underlying symbol'). Said here, before the import, rather than discovered halfway through
    it. Nothing is stored: the last file filed is the reference."""
    if not path.lower().endswith(".csv") or not doc:
        return None
    arc = os.path.join(root, "archive")
    if not os.path.isdir(arc):
        return None
    mine = set(doc.get("tags") or [])
    tags = sorted({t for y in identify.load_register(root).get("documents", []) for t in (y.get("tags") or [])},
                  key=len, reverse=True)
    prev = None
    for f in sorted(os.listdir(arc)):
        m = re.match(r"\d{8}_(.+)$", f)
        if m and f.lower().endswith(".csv"):
            t = next((t for t in tags if m.group(1).startswith(t + "_")), None)
            if t in mine and os.path.getsize(os.path.join(arc, f)):
                prev = f
    if not prev:
        return None
    head = lambda p: next(csv.reader(open(p, encoding="utf-8-sig", newline="")), None) or []
    old, new = head(os.path.join(arc, prev)), head(path)
    gone, added = [c for c in old if c not in new], [c for c in new if c not in old]
    if not (gone or added):
        return None
    out = f"⚠ its columns are not the ones the last {doc['key']} export had (filed {prev[:8]}):"
    if gone:
        out += f" gone {', '.join(repr(c) for c in gone)} (left blank on import);"
    if added:
        out += f" new {', '.join(repr(c) for c in added)} (the import stops until the ledger has a place for it);"
    return out.rstrip(";")


def scan(area):
    out = []
    for dirpath, _, files in os.walk(area):
        for f in sorted(files):
            if f in IGNORE or f.startswith("."):
                continue
            p = os.path.join(dirpath, f)
            st = os.stat(p)
            out.append({"name": os.path.relpath(p, area), "path": p,
                        "size": st.st_size, "mtime": int(st.st_mtime)})
    return out


# Content hash, not mtime. iCloud rewrites mtimes without changing a byte, and a fingerprint that
# cries wolf gets ignored, which is the same as not having one.
def fingerprint(root):
    fp = {}
    for area in ("inbox", "findata"):
        d = os.path.join(root, area)
        if not os.path.isdir(d):
            continue
        for f in scan(d):
            fp[f"{area}/{f['name']}"] = sha(f["path"])
    return fp


def snap_path(root):
    key = hashlib.sha1(os.path.abspath(root).encode()).hexdigest()[:12]
    return os.path.join(tempfile.gettempdir(), f"ly_preflight_{key}.json")


def sha(p, cap=8 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while True:
            b = fh.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


# --- how old is everything we already have ---------------------------------
def freshness(root):
    fd = lambda n: layout.path(root, n)
    rows, today = [], date.today()
    def add(label, d):
        if not d:
            rows.append((label, "—", None)); return
        age = (today - datetime.strptime(d, "%Y-%m-%d").date()).days
        rows.append((label, d, age))
    # an account the user closed, or one whose statements have ended, is not a source that has
    # gone stale (live.py): it is left out
    try:
        reg = json.load(open(fd("accounts.json"), encoding="utf-8"))
        by_key = {a.get("key"): a for a in reg.get("accounts", [])}
        shut = {(a.get("inst"), a.get("name")) for a in reg.get("accounts", [])
                if not live.acct_asked(a, reg.get("documents", []), by_key, today.isoformat())}
    except Exception:
        shut = set()
    try:
        bj = json.load(open(fd("banks.json"), encoding="utf-8"))
        for a in bj["assets"] + bj["debts"]:
            if a.get("asof") and (a.get("inst"), a.get("account")) not in shut:
                add(f"{a['inst']} {a['account']}", a["asof"])
    except Exception:
        pass
    for name, key in (("foreign.json", "asof"), ("rates.json", "asof")):
        try:
            add(name, json.load(open(fd(name), encoding="utf-8"))[key])
        except Exception:
            pass
    for name, col in (("holdings_latest.csv", None), ("broker_activities.csv", "effective_date"),
                      ("spending.csv", "date"), ("chequing.csv", "date"),
                      ("rbc_chequing.csv", "date"), ("bmo_savings.csv", "date")):
        try:
            if col:
                with open(fd(name), encoding="utf-8") as fh:
                    ds = [r[col] for r in csv.DictReader(fh) if r.get(col)]
                add(name + " (latest row)", max(ds) if ds else None)
        except Exception:
            pass
    return rows


def reseed(root):
    """Re-point the fingerprint at inbox/ and findata/ as they are now — what follows every write
    of the tool's own (afterwrite.py), so the next --verify does not take it for a change behind
    its back. Returns how many files it covers."""
    fp = fingerprint(root)
    json.dump(fp, open(snap_path(root), "w", encoding="utf-8"))
    return len(fp)


def user_language(root):
    """The language the app speaks to this user, by the app's own rule: `lang` in
    .firetoad/settings.json, else the system's (languages.choose). Its name, as Settings shows it."""
    try:
        chosen = json.load(open(os.path.join(layout.state_dir(root), "settings.json"),
                                encoding="utf-8")).get("lang")
    except (OSError, ValueError, AttributeError):
        chosen = None
    return languages.LANGS[languages.choose(chosen)]["name"]


def not_set_up(root):
    """A folder that still holds the demo's data, or none: a new user's first files would be filed
    into the demo's books (issue 233)."""
    try:
        p = layout.read_json(layout.path(root, "profile.json"), {})
    except (OSError, ValueError):
        return False                            # somebody's, and broken: the import says how
    return bool(not p or p.get("demo") or p.get("blank"))


def main(argv):
    root = os.path.abspath(argv[1]) if len(argv) > 1 and not argv[1].startswith("--") else os.getcwd()
    verify = "--verify" in argv
    session = "--session" in argv
    inbox = os.path.join(root, "inbox")
    if not os.path.isdir(inbox):
        print(f"no inbox/ under {root}"); return 2

    files = scan(inbox)
    fp, sp = fingerprint(root), snap_path(root)

    if session:
        # Always seed. Say the language, which every session needs; otherwise speak only when there
        # is something to act on -- a line of noise at the top of every unrelated session is a line
        # that stops being read.
        json.dump(fp, open(sp, "w", encoding="utf-8"))
        print(f"Language: {user_language(root)} (Settings › Language)")
        say = []
        if files:
            say.append(f"{len(files)} file(s) waiting in inbox/: "
                       + ", ".join(os.path.basename(f["name"]) for f in files[:6])
                       + ("…" if len(files) > 6 else "")
                       + (" — this folder is not set up yet, so they are for the setup: use the setup skill."
                          if not_set_up(root) else " — this is an import, use the update-dashboard skill."))
        old = [(l, a) for l, d_, a in freshness(root) if a is not None and a > 30]
        if old:
            worst = max(old, key=lambda x: x[1])
            say.append(f"{len(old)} data source(s) over 30 days old, oldest {worst[0]} at {worst[1]}d.")
        try:
            aj = json.load(open(layout.path(root, "accounts.json"), encoding="utf-8"))
            bad = [g for g in aj.get("gaps", []) if g.get("sev") == "bad"]
            if bad:
                say.append(f"{len(bad)} gap(s) affecting net worth: "
                           + "; ".join(g["what"] for g in bad))
        except Exception:
            pass
        if say:
            print("FIRE Toad workspace:")
            for x in say:
                print("  · " + x)
        return 0

    if "--reseed" in argv:
        print(f"  ✓ fingerprint re-pointed at the current inbox/ and findata/ "
              f"({reseed(root)} files). Your own writes are now the baseline.")
        return 0

    if verify:
        try:
            before = json.load(open(sp, encoding="utf-8"))
        except Exception:
            print("=== preflight --verify ===")
            print("  ✗ no earlier fingerprint. Run preflight without --verify first.")
            return 2
        added   = sorted(set(fp) - set(before))
        removed = sorted(set(before) - set(fp))
        changed = sorted(k for k in set(fp) & set(before) if fp[k] != before[k])
        if not (added or removed or changed):
            print(f"  ✓ inbox/ and findata/ unchanged since the fingerprint ({len(fp)} files). "
                  f"Safe to write.")
            return 0

        print("=== preflight --verify ===")
        IN, FD = "inbox/", "findata/"
        inb = lambda ks: [k for k in ks if k.startswith(IN)]
        fnd = lambda ks: [k for k in ks if k.startswith(FD)]
        cut = lambda k, pre: k[len(pre):]

        if inb(added) or inb(removed) or inb(changed):
            print("\n  inbox/ moved:")
            for k in inb(added):   print(f"    ✗ arrived: {cut(k, IN)}")
            for k in inb(changed): print(f"    ✗ changed: {cut(k, IN)}")
            for k in inb(removed): print(f"    · gone:    {cut(k, IN)}")
            print("    → iCloud is still syncing. Fold the new files in before writing anything.")

        if fnd(added) or fnd(removed) or fnd(changed):
            print("\n  findata/ moved — SOMETHING YOU ALREADY READ IS NOW DIFFERENT:")
            for k in fnd(changed): print(f"    ✗ changed: {cut(k, FD)}")
            for k in fnd(added):   print(f"    ✗ new:     {cut(k, FD)}")
            for k in fnd(removed): print(f"    · gone:    {cut(k, FD)}")
            print("    → Nothing is lost and no write has failed. The risk is that conclusions")
            print("      already drawn from these files are stale. Re-read them before writing,")
            print("      and re-check any number you have quoted from them.")
            print("    → If YOU made these changes on purpose, run --reseed and carry on.")
        return 1

    print(f"=== preflight — {len(files)} file(s) in inbox/ ===\n")
    named = identify.inbox(root)
    plan = [r for r in named if r["doc"]]
    unknown = [r for r in named if not r["doc"]]
    if plan:
        w = max(len(r["name"]) for r in plan)
        for r in plan:
            acct = next((a for a in identify.load_register(root).get("accounts", [])
                         if a["key"] in (r["doc"].get("covers") or [])), {})
            print(f"  {r['name']:<{w}}  →  {r['label']}" + ("  (by its name)" if r["by"] == "name" else ""))
            print(f"  {'':<{w}}     {acct.get('id') or 'all covered accounts'}, feeds {r['doc'].get('into')}")
            drift = csv_drift(root, r["path"], r["doc"])
            if drift:
                print(f"  {'':<{w}}     {drift}")
            print(f"  {'':<{w}}     {identify.note(r['doc'])}\n")

    # Byte-identical files are the same bytes, so the same document: keep one.
    by_hash = {}
    for r in named:
        by_hash.setdefault(r["sha"], []).append(r["name"])
    dups = [v for v in by_hash.values() if len(v) > 1]
    if dups:
        print("  --- byte-identical files ---")
        for v in dups:
            print(f"  · {' == '.join(v)}   → true duplicate, keep one and delete the rest")
        print()

    if unknown:
        print("  --- STOP ---")
        for r in unknown:
            print(f"  ✗ {r['name']}\n      {r['why']}")
        print("\n  Ask the user which account each is (identify.choose; the panel asks the same), or "
              "whether it should not be here, and take that one out (trash.py). Do not guess: a guessed merchant became a "
              "subscription on 2026-09-06 and had to be walked back.\n")

    rows = freshness(root)
    if rows:
        print("  --- what findata/ already has ---")
        w = max(len(r[0]) for r in rows)
        for label, d, age in rows:
            flag = " ⚠ over 30 days" if age is not None and age > 30 else ""
            print(f"  {label:<{w}}  {d}  {'' if age is None else str(age) + 'd'}{flag}")
        print()

    json.dump(fp, open(sp, "w", encoding="utf-8"))
    here = os.path.join(*os.path.abspath(__file__).split(os.sep)[-5:])
    n_in = sum(1 for k in fp if k.startswith("inbox/"))
    print(f"  fingerprint saved over {len(fp)} files ({n_in} in inbox/, {len(fp)-n_in} in findata/).")
    print(f"  Before each write:   python3 {here} . --verify")
    print(f"  After a write of your own:  python3 {here} . --reseed")
    return 1 if unknown else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
