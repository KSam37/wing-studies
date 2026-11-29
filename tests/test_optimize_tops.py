import unittest

from wingstudy import optimize_tops as OT


def case(key, f, T, Q, span=340.0):
    return {"key": key, "freq": f, "thrust_N": T, "torque_Nm": Q, "half_span_mm": span, "study": "t",
            "chords_mm": [200.0, 150, 120, 100, 80, 60, 40, 20]}


class PlanTest(unittest.TestCase):
    cases = [case("aaaa", 1.0, 3.0, 0.9), case("bbbb", 1.0, 2.9, 0.95), case("wide", 1.0, 5.0, 0.5, span=450.0)]

    def test_new_top_is_optimized(self):
        r, = OT.plan(self.cases, [], [1.0], [1.0], 3)
        self.assertEqual((r["state"], r["next"]["key"]), ("to optimize", "aaaa"))   # wide wing is not one sheet

    def test_done_when_top_optimized(self):
        runs = [{"key": "aaaa", "freq": 1.0, "budget": 1.0, "ok": True, "thrust": 3.1}]
        r, = OT.plan(self.cases, runs, [1.0], [1.0], 3)
        self.assertEqual(r["state"], "done")
        self.assertIsNone(r["next"])

    def test_failed_top_falls_back_to_next_best(self):
        runs = [{"key": "aaaa", "freq": 1.0, "budget": 1.0, "ok": False, "thrust": None}]
        r, = OT.plan(self.cases, runs, [1.0], [1.0], 3)
        self.assertEqual(r["next"]["key"], "bbbb")

    def test_gives_up_after_attempts(self):
        runs = [{"key": "aaaa", "freq": 1.0, "budget": 1.0, "ok": False, "thrust": None}]
        r, = OT.plan(self.cases, runs, [1.0], [1.0], 1)
        self.assertEqual(r["state"], "gave up")

    def test_seed_id(self):
        self.assertEqual(OT.seed_of(case("abcdef123", 1.5, 1, 1), 0.75)["id"], "F1.5-B0.75-sheet-abcdef12")


if __name__ == "__main__":
    unittest.main()
