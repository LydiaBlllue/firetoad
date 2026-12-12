"""Every text file is opened as UTF-8, by name.

Python opens a text file in the system's own encoding when none is named: UTF-8 on a Mac, but
cp1252 on most Windows computers, where a merchant's "é", a "·" in an account's name or any
Chinese would be read wrong or refuse to be written (2026-12-12, before the Windows app). So
every `open()` of text in the tool and its tests names its encoding, and so does every program
started whose output is read as text — Windows writes and reads a pipe in its own code page too,
and the selftest, reading a checker's ✗ that way, heard nothing from 82 planted faults
(2026-12-12). This test holds both, found by the syntax tree, so a call spread over several
lines is read whole.
"""
import ast
import os
import unittest

import _paths

SKIP = {"work", "dist", "__pycache__", "node_modules"}


def sources():
    for base in (os.path.join(_paths.ROOT, ".claude", "skills"), os.path.join(_paths.ROOT, "tools"),
                 os.path.join(_paths.ROOT, "build"), os.path.join(_paths.ROOT, "tests")):
        for d, ds, fs in os.walk(base):
            ds[:] = [x for x in ds if x not in SKIP]
            for f in sorted(fs):
                if f.endswith(".py"):
                    yield os.path.join(d, f)
    yield os.path.join(_paths.ROOT, "app.py")


def unnamed(src):
    """Line numbers of `open(...)` calls that read or write text without naming an encoding."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open"):
            continue
        kw = {k.arg: k.value for k in n.keywords}
        if "encoding" in kw or None in kw:          # named, or passed on with **kw
            continue
        mode = n.args[1] if len(n.args) > 1 else kw.get("mode")
        if isinstance(mode, ast.Constant) and "b" in str(mode.value):
            continue                                 # bytes have no encoding
        out.append(n.lineno)
    return out


RUNNERS = {"run", "Popen", "check_output", "check_call", "call"}


def unnamed_pipes(src):
    """Line numbers of a program started — subprocess.run(...), or a `run` passed in — whose output
    is read as text (text=True) without naming an encoding."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        started = ((isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "subprocess")
                   or (isinstance(f, ast.Name) and f.id in RUNNERS))
        kw = {k.arg for k in n.keywords}
        if started and kw & {"text", "universal_newlines"} and "encoding" not in kw:
            out.append(n.lineno)
    return out


class EveryTextOpenNamesItsEncoding(unittest.TestCase):
    def test_none_is_left_to_the_system(self):
        found = []
        for p in sources():
            with open(p, encoding="utf-8") as fh:
                for ln in unnamed(fh.read()):
                    found.append(f"{os.path.relpath(p, _paths.ROOT)}:{ln}")
        self.assertEqual(found, [], "add encoding=\"utf-8\" to each")

    def test_no_program_is_read_in_the_system_encoding(self):
        found = []
        for p in sources():
            with open(p, encoding="utf-8") as fh:
                for ln in unnamed_pipes(fh.read()):
                    found.append(f"{os.path.relpath(p, _paths.ROOT)}:{ln}")
        self.assertEqual(found, [], "read it with encoding=\"utf-8\" in place of text=True")

    def test_the_guard_sees_a_call_over_several_lines_and_lets_bytes_pass(self):
        self.assertEqual(unnamed('open(p, "w").write(x)\n'), [1])
        self.assertEqual(unnamed('json.load(open(\n    p,\n))\n'), [1])
        self.assertEqual(unnamed('open(p, "rb")\nopen(p, mode="wb")\nopen(p, encoding="utf-8")\n'), [])

    def test_the_guard_sees_a_program_read_as_text_and_lets_data_pass(self):
        self.assertEqual(unnamed_pipes('subprocess.run(a, capture_output=True, text=True)\n'), [1])
        self.assertEqual(unnamed_pipes('r = run(["codesign"],\n  text=True)\n'), [1])
        self.assertEqual(unnamed_pipes('subprocess.run(a, encoding="utf-8")\ndict(text="a sentence")\n'), [])


if __name__ == "__main__":
    unittest.main()
