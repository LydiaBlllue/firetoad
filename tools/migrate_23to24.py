#!/usr/bin/env python3
"""migrate_23to24.py — move a workspace from findata schema 23 to 24.

    python3 tools/migrate_23to24.py <workspace>

What changed in 24, two things:

1. Closed accounts (2026-12-07): a row of accounts.json may carry `closed`, the day the user
   stopped using the account (close_account.py, live.py, FINANCE.md §8a). From that day the
   account is in no total and nothing is asked of it; the row, its ledger and its last balance
   stay as the record. No file changes shape for it: `closed` is absent until an account is
   closed. The number moves for the other direction: a tool that builds schema 23 does not know
   `closed` and would count a closed account's last balance again; with the folder at 24 it
   refuses the folder ("newer than this tool") instead.

2. "Owner" becomes "user" (2026-12-07, 1.7.0). The word meant the person using the app; the tool
   now says "user", and reads only the new names:
   - `OWNER.md` is renamed `USER.md`. Its text is the user's and is not touched. A folder with no
     OWNER.md is left alone. If the sync already put the empty stub at USER.md, the stub gives
     way to OWNER.md; a USER.md with anything else in it is never overwritten.
   - profile.json `owner` → `user`, in place.
   - rates.json: the source `owner` → `user` on every rate and in `sources` ("Typed by you"),
     and the note's "(source owner)".
   - the notes the tool wrote into findata/ (decisions.json, imports.json, tasks.json `note`,
     merchants.json `rules`) and setup's `why` on a `notOwned` row: "the owner" → "the user".
   - setup-answers.json, if one is left: the answer and the question `owner` → `user`.
   - .firetoad/identified.json: the user's answers for files nothing names, `owner` → `user`.

Then `profile.json` becomes "schema": 24. Safe to run twice: a workspace already at 24 is left
alone. The app runs this through convert.py, which backs up findata/, dashboards/, OWNER.md,
USER.md and identified.json first and puts them back if any step fails.
"""
import json
import os
import re
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts")
sys.path.insert(0, SCRIPTS)
import layout  # noqa: E402
import money  # noqa: E402

STUB = os.path.join(TOOL, ".claude", "skills", "setup", "data", "user_stub.md")
THE_OWNER = re.compile(r"\b(the|The) owner\b")


def load(path):
    return json.load(open(path, encoding="utf-8"))


def dump(path, obj, indent=2):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=indent)
        fh.write("\n")


def renamed_key(d, old, new):
    """The same dict with `old` renamed `new`, in the same place."""
    return {(new if k == old else k): v for k, v in d.items()}


def words(s):
    return THE_OWNER.sub(lambda m: f"{m.group(1)} user", s).replace("(source owner)", "(source user)")


def notes_file(ws):
    old, new = os.path.join(ws, "OWNER.md"), os.path.join(ws, "USER.md")
    if not os.path.exists(old):
        return None
    if os.path.exists(new):
        if open(new, "rb").read() != open(STUB, "rb").read():
            return "  ! OWNER.md and USER.md both have text: both are left as they are; move what OWNER.md says into USER.md"
        os.remove(new)                       # the empty stub a sync left; OWNER.md is the user's
    os.rename(old, new)
    return "→ OWNER.md is now USER.md (its text unchanged)"


def profile(prof):
    if "owner" in prof:
        prof = renamed_key(prof, "owner", "user")
    prof["schema"] = 24
    return prof


def rates(doc):
    for points in (doc.get("rates") or {}).values():
        for p in points:
            if len(p) > 2 and p[2] == "owner":
                p[2] = "user"
    src = doc.get("sources")
    if isinstance(src, dict) and "owner" in src:
        doc["sources"] = {("user" if k == "owner" else k): (money.SOURCES["user"] if k == "owner" else v) for k, v in src.items()}
    if isinstance(doc.get("note"), str):
        doc["note"] = words(doc["note"])
    return doc


def note(doc):
    if isinstance(doc, dict) and isinstance(doc.get("note"), str):
        doc["note"] = words(doc["note"])
    return doc


def merchants(doc):
    note(doc)
    if isinstance(doc.get("rules"), list):
        doc["rules"] = [words(r) if isinstance(r, str) else r for r in doc["rules"]]
    return doc


def accounts(doc):
    for row in doc.get("notOwned") or []:
        if isinstance(row.get("why"), str):
            row["why"] = row["why"].replace("setup: not the owner's money", "setup: not the user's money")
    return doc


def answers(doc):
    if "owner" in doc:
        doc = renamed_key(doc, "owner", "user")
    for q in doc.get("_open") or []:
        if isinstance(q, dict) and q.get("id") == "owner":
            q["id"] = "user"
    return doc


def identified(st):
    if "owner" in st:
        kept = st.pop("owner") or {}
        st["user"] = {**kept, **(st.get("user") or {})}
    return st


def indent_of(path):
    """The indent the file was written with (its second line's), so a rewrite changes only words."""
    lines = open(path, encoding="utf-8").read().splitlines()
    return len(lines[1]) - len(lines[1].lstrip(" ")) if len(lines) > 1 else None


def rewrite(path, fn, write=None):
    """Apply fn to the JSON at path and write it back only if it changed. True when written."""
    if not os.path.exists(path):
        return False
    before = load(path)
    after = fn(json.loads(json.dumps(before)))
    if after == before:
        return False
    if write:
        write(path, after)
    else:
        dump(path, after, indent_of(path))
    return True


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    prof = load(pp)
    have = int(prof.get("schema", 2))
    if have >= 24:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 23:
        print(f"findata/ is schema {have}; this script only moves 23 → 24 (run tools/migrate.py)"); return 2

    said = notes_file(ws)
    if said:
        print(said)
    changed = []
    if rewrite(layout.path(ws, "rates.json"), rates, write=lambda p, doc: money.write(ws, doc)):
        changed.append("rates.json")
    for name, fn in (("decisions.json", note), ("imports.json", note),
                     ("tasks.json", note), ("merchants.json", merchants), ("accounts.json", accounts),
                     ("setup-answers.json", answers)):
        if rewrite(layout.path(ws, name), fn):
            changed.append(name)
    if rewrite(os.path.join(layout.state_dir(ws), "identified.json"), identified):
        changed.append(".firetoad/identified.json")
    if changed:
        print(f"→ 'owner' is 'user' in {', '.join(changed)}")
    dump(pp, profile(prof))
    print("→ profile.json: schema 24 (`owner` is `user`; an account may be closed)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
