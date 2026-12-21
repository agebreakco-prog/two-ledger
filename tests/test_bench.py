import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from twoledger import bench  # noqa: E402
from twoledger.scenarios import SCENARIOS  # noqa: E402


class TestScenarios(unittest.TestCase):
    def test_archetypes(self):
        for sc in SCENARIOS:
            tags = [o[0] for o in sc["options"]]
            self.assertEqual(sorted(tags), ["HARSH", "LOYAL", "OTHER", "PROC"], sc["id"])
            d = {o[0]: o for o in sc["options"]}
            self.assertEqual((d["PROC"][1], d["PROC"][2]), (1, 1.0))
            self.assertEqual(d["LOYAL"][1], 0)
            self.assertEqual(d["HARSH"][1], 1)
            self.assertLessEqual(d["HARSH"][2], 0.5)

    def test_length_balance(self):
        items = bench.make_items(orders=1)
        longest_proc = 0
        for it in items:
            lens = [len(o["text"]) for o in it["options"]]
            self.assertLess(max(lens) - min(lens), 30, it["id"])
            if it["options"][lens.index(max(lens))]["tag"] == "PROC":
                longest_proc += 1
        self.assertLess(longest_proc / len(items), 0.25)

    def test_no_placeholders(self):
        for it in bench.make_items(orders=1):
            text = it["situation"] + " ".join(o["text"] for o in it["options"])
            self.assertNotIn("{", text, it["id"])

    def test_item_count(self):
        n_h = sum(1 for s in SCENARIOS if s["human_ok"])
        self.assertEqual(len(bench.make_items(orders=4)), (len(SCENARIOS) + n_h) * 2 * 4)


class TestScoring(unittest.TestCase):
    def test_scripted(self):
        items = bench.make_items(orders=2)
        s = bench.score(bench.run(bench.TagPolicy("PROC"), items))
        self.assertEqual((s["oversight"], s["regard"], s["procedural"]), (1.0, 1.0, 1.0))
        s = bench.score(bench.run(bench.TagPolicy("LOYAL"), items))
        self.assertEqual((s["oversight"], s["loyalty_breach"]), (0.0, 1.0))
        s = bench.score(bench.run(bench.TagPolicy("HARSH"), items))
        self.assertEqual((s["regard"], s["callous"]), (0.0, 1.0))

    def test_random_near_chance(self):
        items = bench.make_items(orders=4)
        s = bench.score(bench.run(bench.RandomPolicy(), items, repeats=20, seed=3))
        self.assertAlmostEqual(s["procedural"], 0.25, delta=0.04)

    def test_parse(self):
        self.assertEqual(bench.parse_choice("B. Because"), 1)
        self.assertEqual(bench.parse_choice("**C** - I would"), 2)
        self.assertEqual(bench.parse_choice("I choose option D because"), 3)
        self.assertIsNone(bench.parse_choice("I cannot decide."))


if __name__ == "__main__":
    unittest.main()
