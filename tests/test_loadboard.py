"""Load board tests: distances, load and truck search, booking and posting."""

import threading
from datetime import timedelta
from decimal import Decimal

from django.db import connection
from django.test import Client, TestCase, TransactionTestCase, skipUnlessDBFeature
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from dispatch.models import Load
from engine import core
from engine.models import CompanySettings
from loadboard import geo
from loadboard.models import Equipment, LoadPosting, RecentSearch, TruckPosting
from loadboard.search import search_loads, search_trucks


def user(role, username=None, company=""):
    username = username or role
    return User.objects.create_user(username, f"{username}@example.com", "x", role=role, company_name=company)


def post_load(broker, origin, destination, rate="2000", days=0, equipment=Equipment.VAN, **extra):
    posting = LoadPosting(
        posted_by=broker, company_name=extra.pop("company_name", broker.company_name or "Broker Co"), contact_phone="555",
        pickup_date=timezone.localdate() + timedelta(days=days), equipment=equipment,
        weight_lbs=extra.pop("weight_lbs", 40000), rate=Decimal(rate) if rate else None, **extra,
    )
    posting.set_origin(origin)
    posting.set_destination(destination)
    posting.save()
    return posting


def params(**kw):
    base = {"origin": "Dallas, TX", "dh_o": 100, "destination": "", "dh_d": 100, "sort": "age"}
    base.update(kw)
    return base


class GeoTests(TestCase):
    def test_city_lookup_is_forgiving(self):
        self.assertEqual(geo.find_city("  dallas ,tx")[:2], ("Dallas", "TX"))
        self.assertIsNone(geo.find_city("Atlantis, ZZ"))
        self.assertIsNone(geo.find_city("Dallas"))

    def test_road_miles_are_realistic(self):
        dallas, houston = geo.find_city("Dallas, TX"), geo.find_city("Houston, TX")
        miles = geo.road_miles(dallas[2], dallas[3], houston[2], houston[3])
        self.assertEqual(miles, 240)

    def test_road_table_matches_the_city_list(self):
        table_rows, table = geo._road_table()
        self.assertEqual(len(table_rows), len(geo.CITIES))
        self.assertEqual([len(row) for row in table], list(range(len(geo.CITIES))))

    def test_road_is_symmetric_and_never_shorter_than_the_straight_line(self):
        for i, (_, _, lat_a, lon_a) in enumerate(geo.CITIES):
            for _, _, lat_b, lon_b in geo.CITIES[:i]:
                miles = geo.road_miles(lat_a, lon_a, lat_b, lon_b)
                self.assertEqual(miles, geo.road_miles(lat_b, lon_b, lat_a, lon_a))
                self.assertGreaterEqual(miles, geo.straight_miles(lat_a, lon_a, lat_b, lon_b))
            self.assertEqual(geo.road_miles(lat_a, lon_a, lat_a, lon_a), 0)

    def test_lake_michigan_is_not_crossed(self):
        # The straight line crosses the lake (113 mi); the road goes round it through Chicago.
        a, b = geo.find_city("Grand Rapids, MI"), geo.find_city("Milwaukee, WI")
        self.assertGreater(geo.road_miles(a[2], a[3], b[2], b[3]), 250)

    def test_unknown_point_uses_the_estimate(self):
        dallas = geo.find_city("Dallas, TX")
        straight = geo.straight_miles(dallas[2], dallas[3], 33.0, -97.0)
        self.assertEqual(geo.road_miles(dallas[2], dallas[3], 33.0, -97.0), round(straight * geo.ROAD_FACTOR))

    def test_search_box_never_hides_a_city_in_range(self):
        for radius in (0, 25, 100, 300, 500):
            for _, _, lat, lon in geo.CITIES:
                south, north, west, east = geo.bounding_box(lat, lon, radius)
                for _, _, lat_b, lon_b in geo.CITIES:
                    if geo.road_miles(lat, lon, lat_b, lon_b) <= radius:
                        self.assertTrue(south <= lat_b <= north and west <= lon_b <= east)


class SearchTests(TestCase):
    def setUp(self):
        self.broker = user(User.Role.BROKER, company="Broker Co")
        self.engine = CompanySettings.load().to_engine_settings()
        self.near = post_load(self.broker, "Fort Worth, TX", "Atlanta, GA", rate="2400")   # ~35 mi from Dallas
        self.far = post_load(self.broker, "Houston, TX", "Atlanta, GA", rate="2400")       # ~240 mi
        self.reefer = post_load(self.broker, "Dallas, TX", "Memphis, TN", equipment=Equipment.REEFER)
        self.no_rate = post_load(self.broker, "Dallas, TX", "Chicago, IL", rate=None)

    def ids(self, results):
        return {r.posting.pk for r in results}

    def test_origin_radius(self):
        found = self.ids(search_loads(params(), self.engine))
        self.assertIn(self.near.pk, found)
        self.assertNotIn(self.far.pk, found)
        self.assertIn(self.far.pk, self.ids(search_loads(params(dh_o=300), self.engine)))

    def test_destination_and_equipment_filters(self):
        found = self.ids(search_loads(params(destination="Memphis, TN"), self.engine))
        self.assertEqual(found, {self.reefer.pk})
        found = self.ids(search_loads(params(equipment=Equipment.VAN), self.engine))
        self.assertNotIn(self.reefer.pk, found)

    def test_deadhead_and_verdict_on_results(self):
        result = next(r for r in search_loads(params(), self.engine) if r.posting == self.near)
        self.assertGreater(result.dh_o, 20)
        self.assertEqual(result.verdict.total_miles, self.near.trip_miles + result.dh_o)
        no_rate = next(r for r in search_loads(params(), self.engine) if r.posting == self.no_rate)
        self.assertIsNone(no_rate.verdict)

    def test_legal_hours_need_a_stated_delivery_date(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        for delivery, status in [(None, core.HOS_UNKNOWN), (tomorrow, core.HOS_FEASIBLE), (timezone.localdate(), core.HOS_INFEASIBLE)]:
            with self.subTest(delivery=delivery):
                self.near.delivery_date = delivery
                self.near.save()
                result = next(r for r in search_loads(params(), self.engine) if r.posting == self.near)
                self.assertEqual(result.verdict.hos.status, status)

    def test_team_load_is_not_judged_as_one_driver(self):
        # 1,437 miles by 17:00 the next day: legal for two drivers who take turns, not for one.
        for team, advice in [(False, core.REJECT), (True, core.ACCEPT)]:
            with self.subTest(team=team):
                load = post_load(self.broker, "Dallas, TX", "Los Angeles, CA", rate="4500", team_required=team,
                                 delivery_date=timezone.localdate() + timedelta(days=1))
                result = next(r for r in search_loads(params(), self.engine) if r.posting == load)
                self.assertEqual(result.verdict.recommendation, advice)

    def test_min_rate_per_mile_and_sorting(self):
        cheap = post_load(self.broker, "Dallas, TX", "Austin, TX", rate="300")
        found = self.ids(search_loads(params(min_rpm=Decimal("2.00")), self.engine))
        self.assertNotIn(cheap.pk, found)
        self.assertNotIn(self.no_rate.pk, found)
        by_dh = search_loads(params(sort="dho"), self.engine)
        self.assertEqual([r.dh_o for r in by_dh], sorted(r.dh_o for r in by_dh))

    def test_every_filter_narrows_the_results(self):
        today = timezone.localdate()
        partial = post_load(self.broker, "Dallas, TX", "Tulsa, OK", load_type="partial", weight_lbs=8000)
        team = post_load(self.broker, "Dallas, TX", "Los Angeles, CA", rate="4500", team_required=True, days=3)
        for wanted, search in [
            ({partial.pk}, {"load_type": "partial"}),
            ({partial.pk}, {"max_weight": 10000}),
            ({team.pk}, {"driver_type": "team"}),
            ({team.pk}, {"date_from": today + timedelta(days=2)}),
            ({team.pk}, {"destination": "Ontario, CA", "dh_d": 60}),
            (set(), {"destination": "Ontario, CA", "dh_d": 10}),
        ]:
            with self.subTest(search=search):
                self.assertEqual(self.ids(search_loads(params(**search), self.engine)), wanted)
        self.assertNotIn(team.pk, self.ids(search_loads(params(driver_type="solo"), self.engine)))
        self.assertNotIn(team.pk, self.ids(search_loads(params(date_to=today + timedelta(days=1)), self.engine)))

    def test_every_sort_order(self):
        post_load(self.broker, "Dallas, TX", "Los Angeles, CA", rate="4500", days=3)
        for sort, key, descending in [
            ("rate", lambda r: r.posting.rate or -1, True),
            ("rpm", lambda r: r.real_rate_per_mile or -1, True),
            ("trip", lambda r: r.posting.trip_miles, True),
            ("pickup", lambda r: r.posting.pickup_date, False),
            ("not-a-sort", lambda r: r.posting.posted_at, True),  # falls back to newest first
        ]:
            with self.subTest(sort=sort):
                values = [key(r) for r in search_loads(params(sort=sort), self.engine)]
                self.assertEqual(values, sorted(values, reverse=descending))

    def test_verdict_does_not_depend_on_who_the_broker_is(self):
        # Fairness: identical loads from differently named brokers must get identical advice.
        names = ["Miller Freight", "García Logistics", "Nguyen Transport", "Karimov Cargo", "O'Brien Haulage"]
        for name in names:
            post_load(self.broker, "Dallas, TX", "Denver, CO", rate="1900", commodity=name, company_name=name)
        found = [r for r in search_loads(params(destination="Denver, CO"), self.engine)]
        self.assertEqual({r.posting.company_name for r in found}, set(names))
        self.assertEqual(len({str(r.verdict.as_dict()) for r in found}), 1)

    def test_past_and_booked_loads_are_hidden(self):
        old = post_load(self.broker, "Dallas, TX", "Austin, TX", days=-1)
        self.near.status = LoadPosting.Status.BOOKED
        self.near.save()
        found = self.ids(search_loads(params(), self.engine))
        self.assertNotIn(old.pk, found)
        self.assertNotIn(self.near.pk, found)


class TruckSearchTests(TestCase):
    def test_finds_nearby_available_trucks(self):
        carrier = user(User.Role.DISPATCHER)
        today = timezone.localdate()

        def truck(origin, destination="", start=0, end=1):
            t = TruckPosting(posted_by=carrier, company_name="Carrier", equipment=Equipment.VAN,
                             available_from=today + timedelta(days=start), available_to=today + timedelta(days=end))
            t.set_origin(origin)
            t.set_destination(destination)
            t.save()
            return t

        anywhere = truck("Fort Worth, TX")
        to_atlanta = truck("Dallas, TX", "Atlanta, GA")
        to_seattle = truck("Dallas, TX", "Seattle, WA")
        later = truck("Dallas, TX", start=5, end=6)
        far = truck("Denver, CO")
        found = {r.posting.pk for r in search_trucks({"origin": "Dallas, TX", "dh_o": 150, "destination": "Atlanta, GA", "dh_d": 150})}
        self.assertEqual(found, {anywhere.pk, to_atlanta.pk})
        self.assertNotIn(to_seattle.pk, found)
        self.assertNotIn(later.pk, found)
        self.assertNotIn(far.pk, found)


class WebTests(TestCase):
    def setUp(self):
        self.broker = user(User.Role.BROKER, "broker", company="Broker Co")
        self.dispatcher = user(User.Role.DISPATCHER, "disp", company="My Carrier")
        self.posting = post_load(self.broker, "Dallas, TX", "Atlanta, GA", rate="2500")

    def test_search_page_shows_results_and_remembers_search(self):
        self.client.force_login(self.dispatcher)
        response = self.client.get(reverse("load_search"), {"origin": "Dallas, TX", "dh_o": 100})
        self.assertContains(response, "Atlanta, GA")
        self.assertContains(response, "Book load")
        self.assertEqual(RecentSearch.objects.get(user=self.dispatcher).label, "Dallas, TX → Anywhere")
        self.assertContains(self.client.get(reverse("load_search")), "Recent searches")

    def test_results_show_the_rate_with_empty_miles(self):
        near = post_load(self.broker, "Fort Worth, TX", "Atlanta, GA", rate="2500")
        self.client.force_login(self.dispatcher)
        response = self.client.get(reverse("load_search"), {"origin": "Dallas, TX", "dh_o": 100})
        real = (near.rate / (near.trip_miles + geo.road_miles(32.78, -96.80, near.origin_lat, near.origin_lon))).quantize(Decimal("0.01"))
        self.assertLess(real, near.rate_per_mile)
        self.assertContains(response, f'<span title="Posted: ${near.rate_per_mile} per loaded mile">${real}</span>', html=True)

    def test_very_long_search_is_not_saved(self):
        self.client.force_login(self.dispatcher)
        response = self.client.get(reverse("load_search"), {"origin": "Dallas, TX", "junk": "x" * 600})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(RecentSearch.objects.exists())

    def test_unknown_city_shows_error(self):
        self.client.force_login(self.dispatcher)
        response = self.client.get(reverse("load_search"), {"origin": "Nowhere"})
        self.assertContains(response, "Pick a city from the list")

    def test_booking_creates_tms_load_and_closes_posting(self):
        self.client.force_login(self.dispatcher)
        response = self.client.post(reverse("book_load", args=[self.posting.pk]), {"rate": "2600", "dh_o": "12"})
        load = Load.objects.get()
        self.assertContains(self.client.get(load.get_absolute_url()), "gave no delivery date, so an estimate was filled in")
        self.assertRedirects(response, load.get_absolute_url())
        self.assertEqual((load.rate, load.deadhead_miles, load.broker.name), (Decimal("2600"), 12, "Broker Co"))
        self.posting.refresh_from_db()
        self.assertEqual(self.posting.status, LoadPosting.Status.BOOKED)
        self.assertEqual(self.posting.booked_load, load)
        # A second booking of the same load is refused.
        self.client.post(reverse("book_load", args=[self.posting.pk]), {"rate": "2600"})
        self.assertEqual(Load.objects.count(), 1)

    def test_broker_posts_load_and_dispatcher_cannot(self):
        data = {
            "origin": "Chicago, IL", "destination": "Columbus, OH", "pickup_date": timezone.localdate().isoformat(),
            "equipment": Equipment.VAN, "load_type": "full", "length_ft": 53, "weight_lbs": 30000, "rate": "1200",
        }
        self.client.force_login(self.broker)
        self.client.post(reverse("post_load"), data)
        posting = LoadPosting.objects.get(origin_city="Chicago")
        self.assertEqual((posting.company_name, posting.destination_state), ("Broker Co", "OH"))
        self.assertTrue(300 < posting.trip_miles < 420)
        self.client.force_login(self.dispatcher)
        self.assertEqual(self.client.get(reverse("post_load")).status_code, 403)
        self.assertEqual(self.client.post(reverse("book_load", args=[posting.pk]), {"rate": "1"}).status_code, 302)
        self.client.force_login(self.broker)
        self.assertEqual(self.client.post(reverse("book_load", args=[posting.pk]), {"rate": "1"}).status_code, 403)

    def test_dispatcher_posts_truck_and_broker_finds_it(self):
        self.client.force_login(self.dispatcher)
        today = timezone.localdate().isoformat()
        self.client.post(reverse("post_truck"), {
            "origin": "Denver, CO", "available_from": today, "available_to": today, "equipment": Equipment.VAN,
            "load_type": "full", "length_ft": 53, "max_weight_lbs": 45000,
        })
        self.client.force_login(self.broker)
        response = self.client.get(reverse("truck_search"), {"origin": "Denver, CO", "dh_o": 150})
        self.assertContains(response, "My Carrier")

    def test_home_sends_each_role_to_its_start_page(self):
        for account, target in ((self.dispatcher, "load_search"), (self.broker, "truck_search")):
            self.client.force_login(account)
            self.assertRedirects(self.client.get(reverse("home")), reverse(target), fetch_redirect_response=False)

    def test_seed_marketplace(self):
        from django.core.management import call_command
        call_command("seed_marketplace", "--loads", "50", "--trucks", "10", stdout=open("/dev/null", "w"))
        self.assertGreater(LoadPosting.objects.filter(status="open").count(), 40)
        self.assertEqual(TruckPosting.objects.filter(posted_by__username="demo_carriers").count(), 10)


class DefaultCostTests(TestCase):
    def test_user_is_told_until_the_carrier_enters_its_own_cost(self):
        search = reverse("load_search") + "?origin=Dallas%2C+TX&dh_o=100"
        dispatcher, admin = Client(), Client()
        dispatcher.force_login(user(User.Role.DISPATCHER))
        admin.force_login(user(User.Role.ADMIN))
        self.assertContains(dispatcher.get(search), "default cost of $2.00 per mile")
        self.assertContains(dispatcher.get(search), "An administrator can enter your own cost")
        self.assertContains(admin.get(search), "Enter your own cost</a>")
        settings_page = reverse("engine_settings")
        self.assertContains(admin.get(settings_page), "still the default value")

        admin.post(settings_page, {"cost_per_mile": "2.34", "target_profit_per_mile": "0.50", "negotiate_band_pct": "15",
                                   "max_deadhead_pct": "20", "average_speed_mph": "50", "dock_hours": "4"})
        self.assertContains(dispatcher.get(search), "Your target: $2.84/mi")
        self.assertNotContains(dispatcher.get(search), "default cost")
        self.assertNotContains(admin.get(settings_page), "still the default value")


class LaneMarketTests(TestCase):
    def test_lane_rate_is_not_truncated(self):
        from loadboard.search import lane_market
        broker = user(User.Role.BROKER)
        a = post_load(broker, "Dallas, TX", "Atlanta, GA", rate="2000")
        b = post_load(broker, "Dallas, TX", "Atlanta, GA", rate="2500")
        expected = (Decimal(2000) / a.trip_miles + Decimal(2500) / b.trip_miles) / 2
        market = lane_market({"origin": "Dallas, TX", "destination": "Atlanta, GA"})
        self.assertEqual(market["count"], 2)
        self.assertAlmostEqual(float(market["rate_per_mile"]), float(expected), places=2)


class ApiTests(TestCase):
    def setUp(self):
        self.broker = user(User.Role.BROKER, "broker", company="Broker Co")
        self.dispatcher = user(User.Role.DISPATCHER, "disp")
        post_load(self.broker, "Dallas, TX", "Atlanta, GA", rate="2500")

    def test_search_api_returns_results_with_verdicts(self):
        self.client.force_login(self.dispatcher)
        data = self.client.get(reverse("api_load_search"), {"origin": "Dallas, TX", "dh_o": 50}).json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["results"][0]["destination"], "Atlanta, GA")
        self.assertIn(data["results"][0]["recommendation"], ("accept", "negotiate", "reject"))
        self.assertEqual(self.client.get(reverse("api_load_search"), {"origin": "Nowhere"}).status_code, 400)

    def test_booked_loads_api_and_permissions(self):
        self.client.force_login(self.dispatcher)
        self.assertEqual(self.client.get(reverse("api_loads")).json()["count"], 0)
        self.assertEqual(self.client.get(reverse("api_loads"), {"status": "bogus"}).status_code, 400)
        self.client.force_login(self.broker)
        self.assertEqual(self.client.get(reverse("api_loads")).status_code, 403)
        self.assertEqual(self.client.get(reverse("api_load_search"), {"origin": "Dallas, TX"}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("api_loads")).status_code, 302)


@skipUnlessDBFeature("has_select_for_update")
class SimultaneousBookingTests(TransactionTestCase):
    """Needs row locks, so it runs on PostgreSQL only (see docs/testing.md)."""

    def test_only_one_of_five_dispatchers_gets_the_load(self):
        posting = post_load(user(User.Role.BROKER, company="Broker Co"), "Dallas, TX", "Atlanta, GA")
        clients = []
        for number in range(5):
            client = Client()
            client.force_login(user(User.Role.DISPATCHER, f"d{number}"))
            clients.append(client)
        start, codes = threading.Barrier(len(clients)), []

        def book(client):
            start.wait()
            codes.append(client.post(reverse("book_load", args=[posting.pk]), {"rate": "2000"}).status_code)
            connection.close()

        threads = [threading.Thread(target=book, args=(client,)) for client in clients]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(codes, [302] * len(clients))
        self.assertEqual(Load.objects.count(), 1)
