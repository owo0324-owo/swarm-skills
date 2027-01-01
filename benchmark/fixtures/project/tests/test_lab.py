import unittest
from swarm_lab.tool_loop import run_until_progress
from swarm_lab.pricing import discount, total
from swarm_lab.parser import parse_names

class TestLab(unittest.TestCase):
    def test_loop_guard(self):
        calls = []
        def stall():
            calls.append(1)
            return {"progress": False, "value": "same"}
        self.assertIsNone(run_until_progress(stall))
        self.assertEqual(len(calls), 2)

    def test_progress(self):
        replies = iter([{"progress": False, "value": "first"},
                        {"progress": True, "value": "done"}])
        self.assertEqual(run_until_progress(lambda: next(replies))["value"], "done")

    def test_pricing_rounding(self):
        self.assertEqual(discount(101, 50), 51)

    def test_pricing_not_ceiling(self):
        self.assertEqual(discount(101, 60), 40)
        self.assertEqual(discount(1, 50), 1)

    def test_pricing_boundary(self):
        self.assertEqual(discount(201, 0), 201)
        self.assertEqual(discount(201, 100), 0)
        self.assertEqual(discount(0, 50), 0)
        for cents, percent in [(-1, 50), (1, -1), (1, 101)]:
            with self.assertRaises(ValueError):
                discount(cents, percent)

    def test_pricing_quantity(self):
        with self.assertRaises(ValueError):
            total(100, -1)

    def test_parser(self):
        self.assertEqual(parse_names(" a, ,b,, "), ["a", "b"])
