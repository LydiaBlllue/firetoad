"""Two launches at once, and a run with the internet switched off (issues 126, 168)."""
import json
import os
import sys
import tempfile
import threading
import unittest
from unittest import mock

import _paths  # noqa: F401
sys.path.insert(0, _paths.ROOT)
import app as launcher  # noqa: E402
import prices  # noqa: E402


class TwoLaunches(unittest.TestCase):
    def test_each_writes_the_settings_whole(self):
        with tempfile.TemporaryDirectory() as d, \
             mock.patch.object(launcher, "support_dir", return_value=d), \
             mock.patch.object(launcher, "settings_path", return_value=os.path.join(d, "settings.json")):
            broke = []

            def launch(n):
                try:
                    for _ in range(40):
                        launcher.save_settings({"workspace": f"/folder {n}"})
                except OSError as e:
                    broke.append(e)
            runs = [threading.Thread(target=launch, args=(n,)) for n in range(4)]
            for r in runs:
                r.start()
            for r in runs:
                r.join()
            self.assertEqual(broke, [])
            self.assertEqual(os.listdir(d), ["settings.json"])
            self.assertIn("/folder", json.load(open(os.path.join(d, "settings.json"), encoding="utf-8"))["workspace"])


class Offline(unittest.TestCase):
    def test_prices_ask_nobody(self):
        with mock.patch.dict(os.environ, {"FIRETOAD_OFFLINE": "1"}), \
             mock.patch.object(prices.urllib.request, "urlopen", side_effect=AssertionError("a request went out")):
            with self.assertRaises(prices.Offline):
                prices.get("https://example.com")


if __name__ == "__main__":
    unittest.main()
