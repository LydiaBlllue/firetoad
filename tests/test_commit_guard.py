"""The pre-commit guard tools/sync.py installs: a deny-list word in a staged file stops the commit,
and a binary file's bytes are not read as one (2026-12-07: a retaken video was refused because its
invalid bytes were dropped and the letters around them joined into a word on the list).

The test runs the guard's own Python, taken out of sync.GUARD, in a throwaway repository with a
made-up deny list; setup's data guard, the hook's first line, is tested on its own."""
import os
import re
import subprocess
import sys
import tempfile
import unittest

TOOL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOOL, "tools"))
import sync  # noqa: E402

WORD = "ZQXW"   # made up: not on anybody's list


def deny_check():
    """The Python the hook runs on the deny list, as the hook has it."""
    m = re.search(r"<<'PY'\n(.*?)\nPY\n", sync.GUARD, re.S)
    return m.group(1)


class CommitGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmp.name, "repo")
        os.makedirs(self.repo)
        self.git("init", "-q")
        self.deny = os.path.join(self.tmp.name, "deny.txt")
        with open(self.deny, "w", encoding="utf-8") as f:
            f.write("# a made-up list\n" + WORD + "\n")
        self.script = os.path.join(self.tmp.name, "check.py")
        with open(self.script, "w", encoding="utf-8") as f:
            f.write(deny_check())

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, capture_output=True, check=True)

    def stage(self, name, data):
        with open(os.path.join(self.repo, name), "wb") as f:
            f.write(data)
        self.git("add", name)

    def check(self):
        return subprocess.run([sys.executable, self.script, self.deny], cwd=self.repo,
                              capture_output=True, encoding="utf-8", errors="replace")

    def test_a_word_on_the_list_in_text_stops_the_commit(self):
        self.stage("note.md", ("一行中文，然后 " + WORD + " 在这里\n").encode("utf-8"))
        r = self.check()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("note.md", r.stdout)

    def test_letters_apart_in_a_binary_file_are_not_a_word(self):
        a, b, c, d = (ch.encode() for ch in WORD)
        self.stage("clip.mp4", b"\x00\x00\x00\x18ftyp" + a + b"\x9b" + b + b"\x88" + c + d + b"\xff\xfe\x00")
        r = self.check()
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_the_word_whole_in_a_binary_file_still_stops_it(self):
        self.stage("clip.bin", b"\x00\x9b\xff" + WORD.encode() + b"\x88\x00")
        r = self.check()
        self.assertEqual(r.returncode, 1, r.stdout)


if __name__ == "__main__":
    unittest.main()
