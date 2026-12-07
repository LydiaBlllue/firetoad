#!/usr/bin/env python3
"""migrate_20to21.py — move a workspace from findata schema 20 to 21.

    python3 tools/migrate_20to21.py <workspace>

What changed in 21 (1.5.0, a file is named by what it says): `documents[].file` no longer names
anything. The import, the panel and fetch.py name each file by its contents
(update-dashboard/scripts/identify.py); the pattern is only what the panel's "how do I get it"
says the bank calls the file. A setup that read files an archive had already renamed recorded
the archive's name as the pattern — `<date>_BMO_CHQ123_<Month D, YYYY>.pdf` — and the panel then
recognised none of them. A file's name proved unreliable (browsers, archives and people rename
files), so a file is named by its contents. Each such pattern loses
the archive's part, the filing day and the tag: `<Month D, YYYY>.pdf`.

Nothing else moves. `profile.json` becomes "schema": 21. Safe to run twice: a workspace already
at 21 is left alone.
"""
import json
import os
import re
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402

ARCHIVED = re.compile(r"^<date>_((?:[A-Za-z0-9]+_)*)(.+)$")


def bank_part(pattern):
    """'<date>_BMO_CHQ123_<Month D, YYYY>.pdf' -> '<Month D, YYYY>.pdf'; any other pattern as it is."""
    m = ARCHIVED.match(pattern or "")
    return m.group(2) if m and m.group(1) else pattern


def dump(path, obj):
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(path, "a", encoding="utf-8").write("\n")


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    prof = json.load(open(pp, encoding="utf-8"))
    have = int(prof.get("schema", 2))
    if have >= 21:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 20:
        print(f"findata/ is schema {have}; this script only moves 20 → 21 (run tools/migrate.py)"); return 2

    ap = layout.path(ws, "accounts.json")
    if os.path.exists(ap):
        reg = json.load(open(ap, encoding="utf-8"))
        moved = []
        for d in reg.get("documents", []):
            new = bank_part(d.get("file"))
            if new != d.get("file"):
                moved.append(f"{d.get('key')}: {d['file']} → {new}")
                d["file"] = new
        if moved:
            dump(ap, reg)
        print(f"→ accounts.json: {len(moved)} document pattern(s) without an archive's name")
        for m in moved:
            print(f"    {m}")
    prof["schema"] = 21
    dump(pp, prof)
    print("→ profile.json: schema 21")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
