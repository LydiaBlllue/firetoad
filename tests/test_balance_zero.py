"""balance.py: a card paid off is written 0.0, not -0.0 (2026-12-06).

A card's balance is stored negative (owed), so the amount typed is flipped; flipping 0 gave -0.0,
which reads "-$0.00". This runs the verb without --write on the demo's own card.
"""
import math
import os
import sys
import unittest

import _paths  # noqa: F401
sys.path.insert(0, os.path.join(_paths.SKILLS, "update-dashboard", "scripts"))
import balance  # noqa: E402


class PaidOff(unittest.TestCase):
    def test_a_card_at_zero_is_plain_zero(self):
        res = balance.run(_paths.ROOT, "bmo-mc-5518", "0", asof="2026-12-06", write=False, say=lambda *a: None)
        v = res["after"]["balance"]
        self.assertEqual(v, 0.0)
        self.assertEqual(math.copysign(1, v), 1.0)

    def test_an_amount_owed_is_still_negative(self):
        res = balance.run(_paths.ROOT, "bmo-mc-5518", "12.50", asof="2026-12-06", write=False, say=lambda *a: None)
        self.assertEqual(res["after"]["balance"], -12.5)


if __name__ == "__main__":
    unittest.main()
