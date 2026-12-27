"""Black-box tests for the decision engine (pure Python, no database)."""

from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from unittest import TestCase

from engine import core

SETTINGS = core.EngineSettings(
    cost_per_mile=Decimal("2.00"),
    target_profit_per_mile=Decimal("0.50"),
    negotiate_band_pct=Decimal("15"),
    max_deadhead_pct=Decimal("20"),
    average_speed_mph=50,
    dock_hours=4,
)
PICKUP = datetime(2026, 11, 2, 8, 0)


def offer(rate, loaded, deadhead=0, hours=None, cycle=None):
    return core.LoadOffer(
        rate=Decimal(rate), loaded_miles=loaded, deadhead_miles=deadhead,
        pickup_at=PICKUP if hours else None,
        delivery_at=PICKUP + timedelta(hours=hours) if hours else None,
        driver_hours_available=cycle,
    )


class RateTests(TestCase):
    def test_real_rate_includes_empty_miles(self):
        result = core.evaluate(offer("2500", 900, 100, hours=48), SETTINGS)
        self.assertEqual(result.total_miles, 1000)
        self.assertEqual(result.posted_rate_per_mile, Decimal("2.78"))
        self.assertEqual(result.real_rate_per_mile, Decimal("2.50"))
        self.assertEqual(result.estimated_cost, Decimal("2000.00"))
        self.assertEqual(result.estimated_profit, Decimal("500.00"))
        self.assertEqual(result.deadhead_pct, Decimal("10.00"))

    def test_rejects_zero_miles(self):
        with self.assertRaises(ValueError):
            core.evaluate(offer("1000", 0), SETTINGS)


class RecommendationTests(TestCase):
    def test_accept_at_target(self):
        self.assertEqual(core.evaluate(offer("2500", 1000, hours=48), SETTINGS).recommendation, core.ACCEPT)

    def test_negotiate_within_band_with_counter_offer(self):
        result = core.evaluate(offer("2200", 1000, hours=48), SETTINGS)
        self.assertEqual(result.recommendation, core.NEGOTIATE)
        self.assertEqual(result.counter_offer, Decimal("2500"))

    def test_reject_far_below_target(self):
        result = core.evaluate(offer("1500", 1000, hours=48), SETTINGS)
        self.assertEqual(result.recommendation, core.REJECT)
        self.assertTrue(any("Below break-even" in w for w in result.warnings))

    def test_boundaries_of_target_and_negotiation_band(self):
        # Target $2,500 for 1,000 miles; the band's lower edge is 15% below it: $2,125.
        cases = {"2500": core.ACCEPT, "2499.99": core.NEGOTIATE,
                 "2125": core.NEGOTIATE, "2124.99": core.REJECT}
        for rate, expected in cases.items():
            with self.subTest(rate=rate):
                self.assertEqual(core.evaluate(offer(rate, 1000, hours=48), SETTINGS).recommendation, expected)

    def test_reason_just_below_target_shows_the_shortfall(self):
        # Both rates round to $2.50/mi, so the reason must say how much is missing.
        result = core.evaluate(offer("2499", 1000, hours=48), SETTINGS)
        self.assertIn("($1 short)", result.reasons[0])
        result = core.evaluate(offer("2499.99", 1000, hours=48), SETTINGS)
        self.assertIn("($0.01 short)", result.reasons[0])

    def test_empty_miles_turn_a_good_posted_rate_into_negotiate(self):
        # $2.90 posted per loaded mile, but 300 empty miles (23%) drop it to $2.23 real.
        result = core.evaluate(offer("2900", 1000, 300, hours=48), SETTINGS)
        self.assertEqual(result.recommendation, core.NEGOTIATE)
        self.assertTrue(any("Empty miles" in w for w in result.warnings))

    def test_counter_offer_rounds_up_to_25(self):
        result = core.evaluate(offer("1000", 410, hours=24), SETTINGS)  # target 1025
        self.assertEqual(result.target_rate, Decimal("1025"))


class HoursOfServiceTests(TestCase):
    def test_single_shift_transit(self):
        # 400 mi at 50 mph = 8 h driving, no break needed, + 4 h dock.
        self.assertEqual(core.minimum_transit_hours(8, 4), 12)

    def test_multi_shift_adds_breaks_and_rest(self):
        # 22 h driving = two 11 h shifts, two 30-min breaks, one 10 h rest.
        self.assertEqual(core.minimum_transit_hours(22, 0), 33)

    def test_window_too_short_rejects_even_a_great_rate(self):
        result = core.evaluate(offer("5000", 1100, hours=24), SETTINGS)  # needs 37 h
        self.assertEqual(result.hos.status, core.HOS_INFEASIBLE)
        self.assertEqual(result.recommendation, core.REJECT)

    def test_tight_window_warns(self):
        result = core.evaluate(offer("1500", 400, hours=13), SETTINGS)  # needs 12 h
        self.assertEqual(result.hos.status, core.HOS_TIGHT)
        self.assertEqual(result.recommendation, core.ACCEPT)

    def test_not_enough_cycle_hours_rejects(self):
        result = core.evaluate(offer("3000", 1000, hours=72, cycle=10), SETTINGS)
        self.assertFalse(result.hos.cycle_ok)
        self.assertEqual(result.recommendation, core.REJECT)

    def test_unknown_without_dates(self):
        result = core.evaluate(offer("2500", 1000), SETTINGS)
        self.assertEqual(result.hos.status, core.HOS_UNKNOWN)
        self.assertIn("not checked", result.warnings[0])

    def test_team_drives_without_the_long_rest(self):
        # 1,000 mi = 20 h driving + 4 h dock: 35 h for one driver, 24 h for two who take turns.
        self.assertEqual(core.minimum_transit_hours(20, 4), 35)
        self.assertEqual(core.minimum_transit_hours(20, 4, team=True), 24)
        load = offer("2500", 1000, hours=30)
        self.assertEqual(core.evaluate(load, SETTINGS).recommendation, core.REJECT)
        self.assertEqual(core.evaluate(replace(load, team=True), SETTINGS).recommendation, core.ACCEPT)


class ExactLimitTests(TestCase):
    """Each rule at its exact limit and just past it.

    Added after mutation testing (scripts/mutation_test.py) showed that small mistakes in these
    limits, such as 12 driving hours instead of 11, were not noticed by the earlier tests.
    """

    def test_driving_limit_break_and_rest(self):
        for driving, elapsed in [
            (0, 0),
            (8, 8),            # no break needed yet
            (8.5, 9),          # over 8 h of driving: 30-minute break
            (11, 11.5),        # a full shift
            (11.5, 22),        # over 11 h: 10 h off duty, then the last half hour
            (22, 33),
        ]:
            with self.subTest(driving=driving):
                self.assertAlmostEqual(core.minimum_transit_hours(driving), elapsed)
        self.assertAlmostEqual(core.minimum_transit_hours(8, dock_hours=4), 12)

    def test_slack_limits(self):
        # 400 miles at 50 mph + 4 dock hours needs 12 h.
        for window, status, slack in [
            (11.9, core.HOS_INFEASIBLE, -0.1), (12, core.HOS_TIGHT, 0), (13.9, core.HOS_TIGHT, 1.9), (14, core.HOS_FEASIBLE, 2),
        ]:
            with self.subTest(window=window):
                hos = core.evaluate(offer("1500", 400, hours=window), SETTINGS).hos
                self.assertEqual(hos.status, status)
                self.assertAlmostEqual(hos.available_window_hours, window)
                self.assertAlmostEqual(hos.slack_hours, slack)

    def test_cycle_hours_limit(self):
        # 1,000 miles at 50 mph + 4 dock hours = 24 on-duty hours, counting empty miles too.
        enough = core.evaluate(offer("2600", 900, 100, hours=72, cycle=24), SETTINGS)
        self.assertEqual((enough.hos.on_duty_hours, enough.hos.cycle_ok, enough.recommendation), (24, True, core.ACCEPT))
        short = core.evaluate(offer("2600", 900, 100, hours=72, cycle=23.9), SETTINGS)
        self.assertEqual((short.hos.cycle_ok, short.recommendation), (False, core.REJECT))
        # The delivery window is fine, so the only reason given is the 70-hour cycle.
        self.assertEqual(len(short.reasons), 1)
        self.assertIn("23.9 left in the 70-hour cycle", short.reasons[0])
        no_slack_left = core.evaluate(offer("2600", 900, 100, hours=32.5, cycle=10), SETTINGS)
        self.assertEqual((no_slack_left.hos.slack_hours, len(no_slack_left.reasons)), (0, 1))
        no_dates = core.evaluate(offer("2600", 900, 100, cycle=10), SETTINGS)
        self.assertEqual((no_dates.recommendation, len(no_dates.reasons)), (core.REJECT, 1))

    def test_only_one_date_is_not_enough_to_check_hours(self):
        load = core.LoadOffer(rate=Decimal("2500"), loaded_miles=1000, pickup_at=PICKUP)
        self.assertEqual(core.evaluate(load, SETTINGS).hos.status, core.HOS_UNKNOWN)
        self.assertEqual(load.total_miles, 1000)  # no empty miles unless stated

    def test_warnings_start_only_past_the_limit(self):
        break_even = core.evaluate(offer("2000", 800, 200, hours=72), SETTINGS)  # profit 0, 20% empty
        self.assertEqual((break_even.estimated_profit, break_even.deadhead_pct), (0, 20))
        self.assertEqual(break_even.warnings, [])
        past = core.evaluate(offer("1999.50", 799, 201, hours=72), SETTINGS)
        self.assertEqual(past.warnings, ["Below break-even: estimated loss of $0.50.", "Empty miles are 20% of the trip (limit 20%)."])

    def test_profit_margin(self):
        self.assertEqual(core.evaluate(offer("2500", 1000), SETTINGS).profit_margin_pct, 20)  # $500 of $2,500
        self.assertEqual(core.evaluate(offer("0", 1000), SETTINGS).profit_margin_pct, -100)

    def test_smallest_and_impossible_values(self):
        self.assertEqual(core.evaluate(offer("3", 1), SETTINGS).total_miles, 1)
        self.assertEqual(core.evaluate(offer("0.50", 1), SETTINGS).recommendation, core.REJECT)
        for rate, loaded, deadhead in [("-0.01", 100, 0), ("100", 100, -1), ("100", 0, 0), ("100", -1, 0)]:
            with self.subTest(rate=rate, loaded=loaded, deadhead=deadhead), self.assertRaises(ValueError):
                core.evaluate(offer(rate, loaded, deadhead), SETTINGS)

    def test_dictionary_for_the_web_api(self):
        data = core.evaluate(offer("2300", 1000, 37, hours=48.26), SETTINGS).as_dict()
        self.assertEqual((data["recommendation"], data["counter_offer"]), ("negotiate", "2600"))
        self.assertEqual(data["hos"], {
            "status": "feasible", "driving_hours": 20.0, "required_transit_hours": 35.0, "available_window_hours": 48.3,
            "slack_hours": 13.3, "on_duty_hours": 24.7, "cycle_ok": None,
        })
        data = core.evaluate(offer("3000", 1007), SETTINGS).as_dict()
        self.assertIsNone(data["counter_offer"])
        self.assertEqual((data["hos"]["driving_hours"], data["hos"]["required_transit_hours"]), (20.1, 35.1))
        self.assertIsNone(data["hos"]["slack_hours"])
