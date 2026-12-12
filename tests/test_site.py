"""docs/site/make.py — the website builds whole: both front pages, both Privacy & Terms pages
(隐私与条款, 2026-11-29), each listed in the sitemap and linked from its footer.

checks.py --level release did not build the site, so a top bar that read a word the privacy
page's table lacked stopped the build after the English page (2026-11-29). This builds it into a
temporary folder. A workspace without the site's code (a user's folder) skips it.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse

import _paths  # noqa: F401

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAKE = os.path.join(REPO, "docs", "site", "make.py")


@unittest.skipUnless(os.path.exists(MAKE), "no docs/site in this folder")
class SiteBuilds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.mkdtemp(prefix="ft_site_")
        cls.run_ = subprocess.run([sys.executable, MAKE, cls.out, "--base", "https://firetoad.app"],
                                  capture_output=True, encoding="utf-8", errors="replace", cwd=REPO)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.out, ignore_errors=True)

    def read(self, rel):
        with open(os.path.join(self.out, rel), encoding="utf-8") as fh:
            return fh.read()

    def test_the_build_finishes(self):
        self.assertEqual(self.run_.returncode, 0, self.run_.stderr[-2000:])

    def test_privacy_pages_in_both_languages(self):
        en, zh = self.read("privacy/index.html"), self.read("zh/privacy/index.html")
        self.assertIn("<h1>Privacy &amp; Terms</h1>", en)
        self.assertIn("<h1>隐私与条款</h1>", zh)

    def test_the_language_link_under_the_date_reaches_the_other_page(self):
        # the date line's link is written as the other file (PRIVACY.zh.md / PRIVACY.md) and
        # becomes the other page; resolved from where each page lives, it must land there
        # (it once pointed /zh/privacy/ back at itself, 2026-11-29)
        for lang, here, there in (("en", "privacy/", "zh/privacy/"), ("zh", "zh/privacy/", "privacy/")):
            page = self.read(here + "index.html")
            m = re.search(r'<p class="when">.*?<a href="([^"]+)"', page, re.S)
            self.assertTrue(m, f"{lang}: no link on the date line")
            got = urllib.parse.urljoin("https://firetoad.app/" + here, m.group(1))
            self.assertEqual(got, "https://firetoad.app/" + there, lang)

    def test_sitemap_and_footers(self):
        sm = self.read("sitemap.xml")
        for url in ("https://firetoad.app/privacy/", "https://firetoad.app/zh/privacy/"):
            self.assertIn(f"<loc>{url}</loc>", sm)
        self.assertIn('<a href="privacy/">Privacy &amp; Terms</a>', self.read("index.html"))
        self.assertIn('<a href="privacy/">隐私与条款</a>', self.read("zh/index.html"))

    def test_every_download_block_can_say_your_mac(self):
        # "Your Mac" (2026-12-06): each pair of download buttons names its chip and carries the
        # tag, hidden until the page's script knows the chip; Apple silicon is dark as built, so a
        # browser that cannot tell (Safari) shows the page as it always was. The question pages
        # take the buttons from make.py, so the script has to arrive with them.
        for rel, tag in (("index.html", "Your Mac"), ("zh/index.html", "你的 Mac"), ("path/index.html", "Your Mac")):
            page = self.read(rel)
            blocks = re.findall(r'<div class="dl">.*?</div>', page, re.S)
            self.assertTrue(blocks, rel)
            for b in blocks:
                arm = re.search(r'<a class="btn (\w+)"[^>]*data-chip="arm".*?</a>', b, re.S)
                x86 = re.search(r'<a class="btn (\w+)"[^>]*data-chip="x86".*?</a>', b, re.S)
                self.assertTrue(arm and x86, rel)
                self.assertEqual((arm.group(1), x86.group(1)), ("primary", "secondary"), rel)
                for m in (arm, x86):
                    self.assertIn(f'<i class="mine" hidden>{tag}</i>', m.group(0), rel)
            self.assertIn("getHighEntropyValues(['architecture'])", page, rel)


if __name__ == "__main__":
    unittest.main()
