#!/usr/bin/env python3
"""migrate_22to23.py — move a workspace from findata schema 22 to 23.

    python3 tools/migrate_22to23.py <workspace>

What changed in 23 (the interface holds any number of languages, 2026-12-06): a label the owner
typed carried its Chinese in a `zh` object beside it — {"name": "Bonds", "zh": {"name": "债券"}},
and in a map such as plan.json `skipMonths` a `zh` key keyed like the map. A second language
would have needed a second such key, and every reader a second branch. Each `zh` object now sits
under `translations`, keyed by language: {"name": "Bonds", "translations": {"zh": {"name": "债券"}}}.
French or any language in languages.py goes beside it, and the page's own() reads the page's.

Every JSON file in findata/register/ is walked; a `zh` whose value is an object moves, anything
else is left as it is. A record that already has `translations` keeps it, and its zh is added
unless it already says one. `profile.json` becomes "schema": 23. Safe to run twice: a workspace
already at 23 is left alone.
"""
import glob
import json
import os
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts"))
import layout  # noqa: E402


def dump(path, obj):
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    open(path, "a", encoding="utf-8").write("\n")


def move(node, path, moved):
    """Every {…, "zh": {…}} under node, in place: its zh under translations. Keeps key order, with
    `translations` where `zh` was."""
    if isinstance(node, list):
        for i, v in enumerate(node):
            move(v, f"{path}[{i}]", moved)
        return
    if not isinstance(node, dict):
        return
    for k in list(node):
        move(node[k], f"{path}.{k}", moved)
    if isinstance(node.get("zh"), dict):
        tr = dict(node.get("translations") or {})
        tr.setdefault("zh", node["zh"])
        items = [(("translations", tr) if k == "zh" else (k, v)) for k, v in node.items() if k != "translations"]
        node.clear()
        node.update(items)
        moved.append(path or ".")


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    pp = layout.path(ws, "profile.json")
    if not os.path.exists(pp):
        print(f"no profile.json under {ws}"); return 2
    prof = json.load(open(pp, encoding="utf-8"))
    have = int(prof.get("schema", 2))
    if have >= 23:
        print(f"findata/ is already schema {have}; nothing to do"); return 0
    if have != 22:
        print(f"findata/ is schema {have}; this script only moves 22 → 23 (run tools/migrate.py)"); return 2

    reg = os.path.dirname(pp)
    for p in sorted(glob.glob(os.path.join(reg, "*.json"))):
        if os.path.basename(p) == "profile.json":
            continue
        try:
            data = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        moved = []
        move(data, "", moved)
        if moved:
            dump(p, data)
            print(f"→ {os.path.basename(p)}: {len(moved)} label(s) with their Chinese under translations")
    prof = json.load(open(pp, encoding="utf-8"))
    moved = []
    move(prof, "", moved)
    prof["schema"] = 23
    dump(pp, prof)
    print("→ profile.json: schema 23")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
