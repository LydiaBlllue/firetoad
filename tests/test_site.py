"""docs/site/make.py — the website builds whole: both front pages, both Privacy & Terms pages
(隐私与条款, 2026-11-29), each listed in the sitemap and linked from its footer.

checks.py --level release did not build the site, so a top bar that read a word the privacy
page's table lacked stopped the build after the English page (2026-11-29). This builds it into a
temporary folder. A workspace without the site's code (an owner's folder) skips it.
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
                                  capture_output=True, text=True, cwd=REPO)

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


if __name__ == "__main__":
    unittest.main()
