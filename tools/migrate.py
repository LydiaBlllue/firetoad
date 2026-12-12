#!/usr/bin/env python3
"""migrate.py — bring a workspace's findata/ up to the schema this tool builds, one step at a time.

    python3 tools/migrate.py <workspace>

Reads the workspace's schema from profile.json (a file with none is schema 2), reads the tool's
from rebuild.py, and runs tools/migrate_<n>to<n+1>.py for every step in between, stopping at the
first one that fails. A workspace already current is left alone. Each step is its own script so
it can still be read, and run, on its own; from here each is run in this process (its main()),
since the packaged and the native app have no second Python to start (2026-12-12).
"""
import importlib.util
import json
import os
import re
import sys

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tool_schema():
    rb = open(os.path.join(TOOL, ".claude", "skills", "update-dashboard", "scripts", "rebuild.py"),
              encoding="utf-8").read()
    m = re.search(r"^SCHEMA = (\d+)", rb, re.M)
    return int(m.group(1)) if m else None


def workspace_schema(ws):
    for p in (os.path.join(ws, "findata", "register", "profile.json"),
              os.path.join(ws, "findata", "profile.json")):
        if os.path.exists(p):
            return int(json.load(open(p, encoding="utf-8")).get("schema", 2))
    return None


def step(n, ws):
    """tools/migrate_<n>to<n+1>.py's main(), in this process; its exit code."""
    path = os.path.join(TOOL, "tools", f"migrate_{n}to{n + 1}.py")
    spec = importlib.util.spec_from_file_location(f"migrate_{n}to{n + 1}", path)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        rc = mod.main([path, ws])
    except SystemExit as e:
        rc = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    return rc or 0


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    ws = os.path.abspath(argv[1])
    have, want = workspace_schema(ws), tool_schema()
    if have is None:
        print(f"no findata/profile.json under {ws}"); return 2
    if want is None:
        print("the tool's rebuild.py names no SCHEMA"); return 2
    if have >= want:
        print(f"findata/ is schema {have}; the tool builds {want}. Nothing to do."); return 0
    print(f"=== migrate {ws}: schema {have} → {want}")
    for n in range(have, want):
        if not os.path.exists(os.path.join(TOOL, "tools", f"migrate_{n}to{n + 1}.py")):
            print(f"  ✗ no tools/migrate_{n}to{n + 1}.py — the tool cannot move a schema-{n} workspace")
            return 1
        print(f"--- {n} → {n + 1}")
        rc = step(n, ws)
        if rc:
            print(f"  ✗ step {n} → {n + 1} failed (exit {rc}); stopped here")
            return rc
    print(f"=== findata/ is schema {want}. Now sync the tool in, or rebuild.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
