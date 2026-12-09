from django.test import SimpleTestCase

from routing.services.planner import checkpoint_miles, coverage, explain, rank_key


def route(id, nt=0, sev=0, high=0, avg=0.0, hours=10.0):
    return {"id": id, "avg_risk": avg, "duration_h": hours,
            "miles_by_level": {"Low": 0, "Moderate": 0, "High": high, "Severe": sev, "No Travel": nt}}


class Checkpoints(SimpleTestCase):
    def test_spacing_includes_both_ends(self):
        self.assertEqual(checkpoint_miles(60, 25), [0, 25, 50, 60])
        self.assertEqual(checkpoint_miles(50, 25), [0, 25, 50])

    def test_coverage_sums_to_route_length(self):
        miles = checkpoint_miles(137.4, 10)
        self.assertAlmostEqual(sum(coverage(miles, 137.4)), 137.4)


class Ranking(SimpleTestCase):
    def test_brief_order(self):
        fast_but_severe = route("A", sev=20, hours=8)
        slow_and_calm = route("B", high=100, hours=12)
        self.assertLess(rank_key(slow_and_calm), rank_key(fast_but_severe))  # severe miles first
        more_high = route("C", high=30, avg=0.1)
        less_high = route("D", high=10, avg=0.9)
        self.assertLess(rank_key(less_high), rank_key(more_high))  # then high miles
        calmer = route("E", avg=0.2, hours=12)
        quicker = route("F", avg=0.5, hours=9)
        self.assertLess(rank_key(calmer), rank_key(quicker))  # then average risk
        self.assertLess(rank_key(route("G", hours=9)), rank_key(route("H", hours=10)))  # then time

    def test_no_travel_outranks_severe(self):
        self.assertLess(rank_key(route("A", sev=200)), rank_key(route("B", nt=5)))

    def test_explanation_names_the_deciding_rule(self):
        self.assertIn("fewer Severe miles", explain(route("A"), route("B", sev=40)))
        self.assertIn("faster", explain(route("A", hours=9), route("B", hours=10)))
