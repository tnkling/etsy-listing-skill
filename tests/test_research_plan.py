import unittest

from scripts.research_plan import plan
from scripts.seo import shortlist


class ResearchPlan(unittest.TestCase):
    def test_one_search_even_with_many_results(self):
        for mode in ("standard", "refresh"):
            self.assertEqual(plan(mode, remaining=3)["action"], "search")
            self.assertEqual(plan(mode, remaining=2, used=1)["action"], "continue")

    def test_reuse_offline_disconnected(self):
        for mode in ("covered", "offline", "unavailable"):
            self.assertEqual(plan(mode, remaining=4, cap=8)["action"], "continue")

    def test_unknown_and_zero(self):
        for remainder in (None, 0):
            self.assertEqual(plan("deep", remaining=remainder, allow_last=True)["action"], "continue")

    def test_last_search_needs_specific_permission(self):
        self.assertEqual(plan(remaining=1, cap=4)["action"], "ask")
        self.assertEqual(plan(remaining=1, allow_last=True)["action"], "search")
        self.assertEqual(plan(remaining=1, used=1)["action"], "continue")
        self.assertEqual(plan("deep", remaining=1, used=1)["action"], "ask")

    def test_deep_and_overrides(self):
        self.assertEqual(plan("deep", unlimited=True, used=2)["action"], "search")
        self.assertEqual(plan("deep", unlimited=True, used=3)["action"], "continue")
        self.assertEqual(plan("deep", remaining=8, cap=0)["action"], "continue")
        self.assertEqual(plan(remaining=4, cap=2, used=1)["action"], "search")
        self.assertEqual(plan("deep", remaining=4, cap=1, used=1)["action"], "continue")

    def test_invalid(self):
        for args in ({"remaining":-1}, {"used":-1}, {"cap":1.2}, {"unlimited":True,"remaining":0}):
            with self.assertRaises(ValueError):
                plan(**args)

    def test_no_account_no_claimed_metrics(self):
        candidates = [{"tag":tag, "basis":basis, "intent":intent} for tag, basis, intent in (
            ("custom pet portrait","inferred","product"),
            ("portrait from photo","observed","process"),
            ("instant download","observed","delivery"))]
        result = shortlist({"language":"en","candidates":candidates,"avoid":["instant download"]})
        self.assertEqual(result["proposed"], ["portrait from photo", "custom pet portrait"])
        self.assertTrue(all("evidence" not in row for row in result["selected"]))
