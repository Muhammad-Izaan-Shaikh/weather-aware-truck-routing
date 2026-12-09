from django.test import SimpleTestCase

from routing.services import risk
from routing.services.risk import HIGH, LOW, MODERATE, NO_TRAVEL, SEVERE, assess, rain_level, snow_level, wind_level


class WindRules(SimpleTestCase):
    def test_bands(self):
        cases = [(0, LOW), (24.9, LOW), (25, MODERATE), (34.9, MODERATE), (35, HIGH), (44.9, HIGH), (45, SEVERE), (54.9, SEVERE), (55, NO_TRAVEL)]
        for mph, want in cases:
            self.assertEqual(wind_level(mph, 10_000), want, mph)

    def test_load_rules(self):
        self.assertEqual(wind_level(60, 1_000), NO_TRAVEL)  # >=55 is No Travel for any load
        self.assertEqual(wind_level(50, 30_000), SEVERE)  # the rule is > 30,000 lb
        self.assertEqual(wind_level(50, 30_001), NO_TRAVEL)
        self.assertEqual(wind_level(40, 40_000), HIGH)  # the rule is > 40,000 lb
        self.assertEqual(wind_level(40, 40_001), SEVERE)
        self.assertEqual(wind_level(30, 80_000), MODERATE)  # load rules start at 35 mph


class PrecipRules(SimpleTestCase):
    def test_rain(self):
        for v, want in [(0.09, LOW), (0.10, MODERATE), (0.25, HIGH), (0.50, SEVERE), (1.00, SEVERE), (1.01, NO_TRAVEL)]:
            self.assertEqual(rain_level(v), want, v)

    def test_snow(self):
        for v, want in [(0.4, LOW), (0.5, MODERATE), (1.0, HIGH), (2.0, SEVERE), (3.0, SEVERE), (3.1, NO_TRAVEL)]:
            self.assertEqual(snow_level(v), want, v)


class Combined(SimpleTestCase):
    def test_worst_condition_wins_and_is_named(self):
        a = assess(wind_mph=30, rain_in=0.3, snow_in=0, load_lb=20_000)
        self.assertEqual(a.level, HIGH)
        self.assertEqual(a.causes, ["rain"])

    def test_heat_index_never_below_level(self):
        # 40 mph with a heavy load is Severe by the load rule even though 40 is mid-High.
        self.assertGreaterEqual(risk.risk_index(40, 0, 0, 45_000), SEVERE)
        self.assertLess(risk.risk_index(40, 0, 0, 10_000), SEVERE)
