"""Offline tests for deal_watcher.py.

They use made-up search results only: no network, no secrets, no SerpAPI
credits, no pushes. Run them with:

    python -m unittest discover -s tests -v

The settings you are expected to tune (ceilings, fees, hop estimates) are
pinned to fixed test values in load(), so changing them in deal_watcher.py
does not break these tests.
"""

import copy
import csv
import glob
import importlib.util
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import warnings
from contextlib import redirect_stdout
from datetime import date, datetime, timedelta, timezone

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO, "deal_watcher.py")
WORKFLOW = os.path.join(REPO, ".github", "workflows", "watch.yml")

# The program keeps its database open for the whole run; that is fine, so hide the warning.
warnings.simplefilter("ignore", ResourceWarning)

try:
    import yaml  # only needed for the workflow tests
except ImportError:
    yaml = None


def load(stub_network=True):
    """A fresh copy of deal_watcher with fixed test settings and the network blocked.

    stub_network=False keeps the real fetch functions (for tests that give it a fake urlopen).
    """
    os.environ["SERPAPI_KEY"] = "SECRETKEY123"
    os.environ["NTFY_TOPIC"] = "secret-topic-abc"
    spec = importlib.util.spec_from_file_location("deal_watcher_under_test", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)

    # Files go straight into each test's own temp folder (the real run uses data/).
    m.DB_PATH, m.STATUS_PATH, m.HISTORY_DIR = "deals.db", "status.json", "history"
    m.PRICE_RESEARCH_PATH = os.path.join("history", "price-research.csv")
    m.SEARCH_TESTS_PATH = os.path.join("history", "search-tests.json")
    m.PVU_SEARCH_PATH = os.path.join("history", "pvu-search.csv")
    m.CALENDAR_SWEEP_PATH = os.path.join("history", "calendar-sweep.csv")

    # Pin everything you might tune, so tests check behavior, not today's numbers.
    m.WEST_COAST_MAX = 110
    m.MOUNTAIN_DESERT_MAX = 110
    m.CENTRAL_US_MAX = 195
    m.EASTERN_US_MAX = 270
    m.CITY_CEILINGS = {}  # the city-ceiling tests set this explicitly
    m.MEXICO_BEACH_MAX = 400
    m.CARIBBEAN_MAX = 500
    m.FLORIDA_GULF_MAX = 230
    m.ALASKA_MAX = 340
    m.PR_USVI_MAX = 340
    m.HAWAII_MAX = 360
    m.CANADA_MAX = 340
    m.EUROPE_SA_MAX = 580
    m.LONG_HAUL_PACIFIC_MAX = 750
    m.RE_ALERT_DROP = 25
    m.CARRY_ON_FEES_RT = {"frontier": 95, "allegiant": 85, "breeze": 85, "spirit": 90, "jetblue": 80}
    m.UNITED_NA_CARRY_ON_RT = 90
    m.SEARCH_BAGS = 1
    m.DEALS_SCAN_DAYS = ""  # Deals tests turn this on explicitly
    m.AREA_SCANS = {}  # region-search tests set this explicitly
    m.AREA_SCANS_FROM = "2000-01-01"
    m.MONTH_SCAN_DAYS = ""  # month-search tests turn this on explicitly
    m.MONTH_SCAN_DAILY_FROM = "2999-01-01"
    m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2000-01-01", ""  # twice-daily tests turn this on explicitly
    m.EXCEPTIONAL_DISCOUNT_PCT = 65
    m.ALERT_MIN_DROP_PCT = 10
    m.USUAL_DAYS, m.USUAL_MIN_DAYS = 30, 7
    m.WARM_BEACHES_ONLY_ABROAD = False  # the warm-beach tests turn this on explicitly
    m.EMPTY_RESULTS_ALERT_RUNS = 3
    m.CREDIT_RESERVE = 20
    m.FAMILY_SIZE = 4

    m.RSS_FEEDS = []
    m.ALLOW_LOOKUPS = False  # deal-check tests turn this on explicitly

    def no_network(*args, **kwargs):
        raise AssertionError("a test tried to use the network")

    m.urlopen = no_network
    if stub_network:
        m.fetch_flights = no_network
        m.fetch_deals = no_network
        m.fetch_explore_deals = no_network
        m.check_quota = lambda conn: None
        m.CREDITS_LEFT = 500
    return m


def dest(name, price, airline="Delta", country="United States", start="2027-03-01", end="2027-03-08",
         code="XXX", stops=1, minutes=300):
    return {"name": name, "country": country, "flight_price": price, "start_date": start, "end_date": end,
            "airline": airline, "number_of_stops": stops, "flight_duration": minutes,
            "destination_airport": {"code": code}}


# Base fares (no "bags" key), like the files saved before carry-on pricing.
FIXTURE = {"2": {
    "general": [
        dest("Las Vegas", 38, "Southwest", start="2027-01-30", end="2027-02-06", code="LAS", stops=0, minutes=90),
        dest("Melbourne", 700, "Qantas", "Australia", "2027-02-01", "2027-02-08", "MEL", minutes=1200),
        dest("Panama City", 300, "Copa", "Panama", "2027-02-02", "2027-02-09", "PTY", minutes=600),
        dest("Orlando", 220, "Spirit", start="2027-01-23", end="2027-01-30", code="MCO", stops=0, minutes=240),
        dest("Boston", 150, "Delta", code="BOS", minutes=420),
        dest("Paris", 900, "Air France", "France", code="CDG", minutes=900),
        {"name": "Nowhere", "country": "United States", "start_date": "2027-03-01", "end_date": "2027-03-08"},
    ],
    "hawaii": [dest("Honolulu", 300, "Alaska", start="2027-02-10", end="2027-02-17", code="HNL", stops=0, minutes=400)],
    "hub_hawaii": [dest("Kahului", 200, "Hawaiian", start="2027-02-10", end="2027-02-17", code="OGG", stops=0, minutes=330)],
}}
ALERT_CITIES = {"Las Vegas", "Melbourne", "Panama City", "Boston", "Honolulu"}  # Kahului was a hub fare (hub scan removed Dec 5)


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class InTempDir(unittest.TestCase):
    """Each test runs in its own empty folder, so deals.db and history/ start fresh."""

    def setUp(self):
        warnings.simplefilter("ignore", ResourceWarning)  # unittest resets filters per test
        self._old = os.getcwd()
        self._dir = tempfile.mkdtemp()
        os.chdir(self._dir)

    def tearDown(self):
        os.chdir(self._old)
        shutil.rmtree(self._dir, ignore_errors=True)

    def quiet(self, fn, *args, **kwargs):
        """Run fn with its printing captured; returns (result, printed text)."""
        buf = io.StringIO()
        with redirect_stdout(buf):
            result = fn(*args, **kwargs)
        return result, buf.getvalue()

    def keys(self, prefix=""):
        conn = sqlite3.connect("deals.db")
        rows = conn.execute("SELECT deal_key FROM seen_deals").fetchall()
        conn.close()
        return [r[0] for r in rows if r[0].startswith(prefix)]


def live_module(pushes):
    """deal_watcher set up for a 'real' run whose pushes are collected instead of sent."""
    m = load()
    m.DRY_RUN = False
    m.send_push = lambda title, body, url, **kw: pushes.append((title, body))
    return m


# ---------------------------------------------------------------------------
class TestCeilingsAndFees(unittest.TestCase):
    def setUp(self):
        self.m = load()

    def test_regions(self):
        cases = [
            ("Melbourne", "Australia", 750), ("Panama City", "Panama", 500),
            ("Panama City", "United States", 230), ("Melbourne", "United States", 230),
            ("Honolulu", "United States", 360), ("San Juan", "Puerto Rico", 340),
            ("Anchorage", "United States", 340), ("Las Vegas", "United States", 110),
            ("Boston", "United States", 270), ("Paris", "France", 580),
            ("Cancun", "Mexico", 400), ("Tokyo", "Japan", 750),
            ("Dallas", "United States", 195), ("Jackson", "United States", 110),
            ("Santa Rosa", "United States", 110), ("Twin Falls", "United States", 110),
            ("Atlanta", "United States", 270), ("Chicago", "United States", 270),
            ("Washington, D.C.", "United States", 270), ("Monterrey", "Mexico", 400),
            ("Toronto", "Canada", 340), ("Nassau", "Bahamas", 500),
            ("Hana", "United States", 360), ("Ho'olehua", "United States", 360), ("Lanai", "United States", 360),
        ]
        for city, country, want in cases:
            with self.subTest(city=city, country=country):
                self.assertEqual(self.m.get_threshold(city, country), want)

    def test_alaska_towns(self):
        for city in ("Anchorage", "Kodiak", "Nome", "Juneau"):
            self.assertEqual(self.m.get_region(city, "United States"), "Alaska", city)

    def test_utah_is_not_watched(self):
        for city in ("St. George", "Cedar City", "Moab", "Lanai", "Ho'olehua", "Hana", "Elko", "Twin Falls",
                     "Idaho Falls", "Pocatello", "Grand Junction"):
            self.assertFalse(self.m.is_watched(city, "United States"), city)
        self.assertTrue(self.m.is_watched("Las Vegas", "United States"))

    def test_region_names(self):
        region = self.m.get_region
        self.assertEqual(region("Dallas", "United States"), "Central US")
        self.assertEqual(region("New York", "United States"), "Eastern US")
        self.assertEqual(region("Cancún", "Mexico"), "Mexico")
        self.assertEqual(region("Monterrey", "Mexico"), "Mexico")
        self.assertEqual(region("Montreal", "Canada"), "Canada")
        self.assertEqual(region("Guatemala City", "Guatemala"), "Caribbean & Central America")
        self.assertEqual(region("Seattle", "United States"), "West Coast")
        self.assertEqual(region("Spokane", "United States"), "West Coast")
        self.assertEqual(region("Las Vegas", "United States"), "Mountain & Desert")
        self.assertEqual(region("Boise", "United States"), "Mountain & Desert")
        self.assertEqual(region("Anchorage", "United States"), "Alaska")
        self.assertEqual(region("Montego Bay", "Jamaica"), "Caribbean & Central America")
        self.assertEqual(region("San Juan", "Puerto Rico"), "Puerto Rico & USVI")
        self.assertEqual(set(self.m.region_ceilings()), {
            "Hawaii", "Alaska", "Puerto Rico & USVI", "Florida & Gulf", "West Coast", "Mountain & Desert",
            "Central US", "Eastern US", "Mexico", "Caribbean & Central America", "Canada",
            "Europe & South America", "Long haul"})

    def test_shipped_settings(self):
        spec = importlib.util.spec_from_file_location("deal_watcher_as_shipped", SCRIPT)
        shipped = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shipped)
        self.assertEqual(shipped.AREA_SCANS, {
            "Mexico": {"area": "/m/0b90_r", "days": "Tue,Sat", "max_hours": 11},
            "Caribbean": {"area": "/m/0261m", "days": "Mon,Wed,Fri", "max_hours": 14},
            "Alaska": {"area": "/m/0hjy", "days": "Thu", "max_hours": 11}})
        self.assertEqual(shipped.AREA_SCANS_FROM, "2026-12-27")
        self.assertEqual((shipped.MONTH_SCAN_DAYS, shipped.MONTH_SCAN_DAILY_FROM), ("Tue,Wed,Thu", "2026-12-27"))
        self.assertEqual((shipped.TWICE_DAILY_FROM, shipped.TWICE_DAILY_UNTIL), ("2026-12-08", "2027-01-08"))
        self.assertEqual((shipped.DEAL_CHECK_BUDGET, shipped.DEAL_CHECK_BUDGET_TWICE_DAILY), (40, 60))
        self.assertTrue(shipped.HAWAII_ONCE_A_DAY)
        self.assertEqual(shipped.ALSO_WATCHED_ABROAD, {"Canada"})
        self.assertFalse(shipped.PVU_SEARCH)
        self.assertEqual(shipped.CITY_CEILINGS, {
            "Seattle": 195, "San Diego": 215, "San Francisco": 215, "Portland": 235,
            "Austin": 255, "Houston": 255, "Minneapolis": 235, "New Orleans": 300,
            "Fort Lauderdale": 300, "Pensacola": 300})
        self.assertEqual(len(shipped.CALENDAR_SWEEP), 33)
        self.assertFalse(hasattr(shipped, "HUB_SCAN_DAYS"), "hub scan removed Dec 5")
        self.assertEqual((shipped.DEALS_MIN_NIGHTS, shipped.DEALS_MAX_NIGHTS, shipped.RE_ALERT_AFTER_DAYS,
                          shipped.RE_ALERT_ANY_DAYS), (5, 10, 14, 30))

    def test_shipped_ceilings(self):
        """The ceilings approved on Nov 29, 2026 (load() pins test values, so read the file as shipped)."""
        spec = importlib.util.spec_from_file_location("deal_watcher_as_shipped", SCRIPT)
        shipped = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(shipped)
        self.assertEqual(shipped.region_ceilings(), {
            "Hawaii": 400, "Alaska": 430, "Puerto Rico & USVI": 430, "Florida & Gulf": 290,
            "West Coast": 135, "Mountain & Desert": 135, "Central US": 195, "Eastern US": 270,
            "Mexico": 400, "Caribbean & Central America": 500, "Canada": 340,
            "Europe & South America": 580, "Long haul": 750})

    def test_carry_on_fees(self):
        fee = self.m.get_carry_on_surcharge
        self.assertEqual(fee("United", "United States"), 90)
        self.assertEqual(fee("Delta and United", "Canada"), 0)
        self.assertEqual(fee("United and Delta", "United States"), 0)
        self.assertEqual(fee("United", "France"), 0)
        self.assertEqual(fee("Frontier", "United States"), 95)
        self.assertEqual(fee("Delta", "United States"), 0)
        self.assertEqual(fee("", "United States"), 0)


# ---------------------------------------------------------------------------
class TestDryRun(InTempDir):
    def test_fixture_dry_run_prints_alerts_and_changes_nothing(self):
        with open("f.json", "w") as fh:
            json.dump(FIXTURE, fh)
        m = load()
        sys.argv = ["deal_watcher.py", "--fixture", "f.json"]
        rc, out = self.quiet(m.main)
        alerts = [l for l in out.splitlines() if l.startswith("[DRY RUN] push:")]
        self.assertEqual(rc, 0, m.ERRORS)
        self.assertEqual(len(alerts), 5, alerts)
        for city in ALERT_CITIES:
            self.assertTrue(any(city in a for a in alerts), city)
        self.assertFalse(any("Orlando" in a for a in alerts), "Orlando is $220 + $90 Spirit bag = $310 > $230")
        self.assertFalse(any("Paris" in a for a in alerts))
        self.assertTrue(all("RT/person" in a for a in alerts))
        self.assertNotIn("Hub", out, "hub results in old saved runs are ignored")
        self.assertIn("$152 for 4, carry-on included", out)  # Las Vegas $38 x 4
        self.assertIn("Southwest, nonstop", out)
        self.assertIn("Delta, 1 stop", out)
        self.assertFalse(os.path.exists("deals.db"))
        self.assertFalse(os.path.exists("history"))


# ---------------------------------------------------------------------------
class TestPruneAlerts(InTempDir):
    def test_removes_only_alerts_over_the_alert_line(self):
        m = load()
        m.DRY_RUN = False
        conn = m.init_db()
        conn.execute("INSERT OR REPLACE INTO places VALUES ('Las Vegas', 'United States', 36.1, -115.1)")
        conn.execute("INSERT OR REPLACE INTO places VALUES ('Orlando', 'United States', 28.5, -81.3)")
        line = m.alert_line("Las Vegas", "United States")
        for city, price in (("Las Vegas", line + 20), ("Las Vegas", line), ("Orlando", 1), ("Nowhere", 9999)):
            m.log_alert(conn, f"${price}: {city}", city, price, "https://example.com")
        removed = m.prune_alerts(conn)
        self.assertEqual(len(removed), 1)
        left = sorted((c, p) for c, p in conn.execute("SELECT city, price FROM alerts"))
        self.assertEqual(left, [("Las Vegas", line), ("Nowhere", 9999), ("Orlando", 1)])


# ---------------------------------------------------------------------------
class TestLiveRun(InTempDir):
    def test_alerts_once_then_dedupes_and_logs_history(self):
        pushes = []
        m = live_module(pushes)
        self.quiet(m.run, copy.deepcopy(FIXTURE))
        self.assertEqual(len(pushes), 5)
        self.assertEqual(len(self.keys("SLC/PVU|")), 5)
        self.quiet(m.run, copy.deepcopy(FIXTURE))
        self.assertEqual(len(pushes), 5, "second run must not repeat alerts")

        files = glob.glob("history/prices-*.csv")
        self.assertEqual(len(files), 1)
        with open(files[0], newline="") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows[0], m.HISTORY_COLUMNS)
        self.assertEqual(len(rows), 1 + 14)  # 7 usable fares x 2 runs (the old hub fare is ignored)
        cols = rows[0]
        cities = {r[cols.index("city")] for r in rows[1:]}
        self.assertTrue({"Orlando", "Paris"} <= cities, "fares that don't alert are logged too")
        self.assertEqual({r[cols.index("scan")] for r in rows[1:]}, {"direct"})

    def test_price_drop_realerts(self):
        pushes = []
        m = live_module(pushes)
        boston = {"2": {"general": [dest("Boston", 150)], "hawaii": [], "hub_hawaii": []}}
        self.quiet(m.run, boston)
        boston["2"]["general"][0]["flight_price"] = 140  # only $10 cheaper
        self.quiet(m.run, boston)
        self.assertEqual(len(pushes), 1)
        boston["2"]["general"][0]["flight_price"] = 120  # $30 cheaper
        self.quiet(m.run, boston)
        self.assertEqual(len(pushes), 2)
        self.assertIn("down from $150", pushes[-1][0])

    def test_failed_push_is_retried_later(self):
        pushes = []
        m = live_module(pushes)

        def flaky(title, body, url, **kw):
            if "Boston" in title:
                raise OSError("ntfy down")
            pushes.append((title, body))

        m.send_push = flaky
        self.quiet(m.run, copy.deepcopy(FIXTURE))
        self.assertFalse(any("Boston" in k for k in self.keys()))
        self.assertEqual(len(self.keys("SLC/PVU|")), 4)
        self.assertTrue(any("Boston" in e for e in m.ERRORS))
        self.assertTrue(any(t == "Flight watcher error" for t, _ in pushes))


# ---------------------------------------------------------------------------
class TestCarryOnPricing(InTempDir):
    def test_live_searches_ask_for_a_carry_on_and_add_no_fee(self):
        calls = []
        m = load()
        m.DRY_RUN = True
        m.CREDITS_LEFT = 500

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0):
            calls.append(bags)
            if arrival_area_id is None:
                return [dest("Las Vegas", 102, "Frontier", code="LAS"), dest("Phoenix", 130, "Frontier", code="PHX")]
            return []

        m.fetch_explore_deals = fake
        _, out = self.quiet(m.run, None, "saved.json")
        self.assertEqual(calls, [1, 1])
        self.assertIn("$102 RT/person: SLC -> Las Vegas", out)
        self.assertIn("$408 for 4, carry-on included", out)
        self.assertNotIn("-> Phoenix", out)
        with open("saved.json") as fh:
            self.assertEqual(json.load(fh)["2"]["bags"], 1)

    def test_old_fixture_still_adds_fees(self):
        m = load()
        m.DRY_RUN = True
        fx = {"2": {"general": [dest("Las Vegas", 38, "Frontier", code="LAS")], "hawaii": [], "hub_hawaii": []}}
        _, out = self.quiet(m.run, fx)
        self.assertNotIn("RT/person", out, "$38 + $95 fee = $133 is over $110")

    def test_bags_param_sent_only_when_asked(self):
        m = load(stub_network=False)
        urls = []
        m.urlopen = lambda req, timeout=0: (urls.append(req.full_url), FakeResp(b'{"destinations": [{"name": "Las Vegas"}]}'))[1]
        m.fetch_explore_deals(2, bags=1)
        m.fetch_explore_deals(2)
        self.assertIn("bags=1", urls[0])
        self.assertNotIn("bags", urls[1])
        self.assertIn("max_duration=660", urls[0], "11-hour limit on the flight out by default")
        m.fetch_explore_deals(2, max_duration=0)
        self.assertNotIn("max_duration", urls[2])



# ---------------------------------------------------------------------------
class TestCarryOnFallback(InTempDir):
    """SerpAPI sometimes returns "Empty results" for the everywhere search with bags=1."""

    def env(self, carry_on_works=False):
        self.calls, self.pushes = [], []
        m = live_module(self.pushes)
        self.works = {"on": carry_on_works}

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0):
            self.calls.append((departure_id, arrival_area_id, bags))
            if arrival_area_id is None:
                if bags and not self.works["on"]:
                    raise RuntimeError('Empty results for departure_id: "SLC,PVU".')
                return [dest("Las Vegas", 10 if not bags else 102, "Frontier", code="LAS")]
            return []

        m.fetch_explore_deals = fake
        self.m = m
        return m

    def general_calls(self):
        return [c[2] for c in self.calls if c[1] is None]

    def test_falls_back_to_fee_estimates_without_an_error(self):
        m = self.env()
        _, out = self.quiet(m.run)
        self.assertEqual(self.general_calls(), [1, 0], "carry-on try, then the plain search")
        self.assertEqual(m.ERRORS, [])
        self.assertIn("using fee estimates", out)
        title, body = self.pushes[0]
        self.assertIn("$105 RT/person", title)  # $10 + $95 estimated Frontier fee
        self.assertIn("estimated bag fee", body)
        with open("status.json") as fh:
            st = json.load(fh)
        self.assertEqual(st["searches"]["general"]["carry_on"], "estimated")
        self.assertIsNotNone(st["carry_on_estimated_until"])
        with open(glob.glob("history/prices-*.csv")[0], newline="") as fh:
            rows = list(csv.reader(fh))
        cols = rows[0]
        vegas = [r for r in rows[1:] if r[cols.index("city")] == "Las Vegas"][0]
        self.assertEqual(vegas[cols.index("bag_fee")], "95")

    def test_skips_the_carry_on_try_while_paused(self):
        m = self.env()
        self.quiet(m.run)
        self.calls.clear()
        self.quiet(m.run)
        self.assertEqual(self.general_calls(), [0], "no wasted credit on the second run")

    def test_tries_again_after_the_pause_and_clears_it(self):
        m = self.env()
        self.quiet(m.run)
        conn = sqlite3.connect("deals.db")
        conn.execute("UPDATE seen_deals SET lowest_price = 1 WHERE deal_key = ?", (m.CARRY_ON_PAUSE_KEY,))
        conn.commit()
        conn.close()
        self.works["on"] = True
        self.calls.clear()
        self.quiet(m.run)
        self.assertEqual(self.general_calls(), [1])
        self.assertEqual(self.keys("carry-on-paused|"), [])

    def test_other_errors_are_still_errors(self):
        m = self.env()

        def broken(dur, departure_id=None, arrival_area_id=None, bags=0):
            if arrival_area_id is None:
                raise RuntimeError("Invalid API key")
            return []

        m.fetch_explore_deals = broken
        self.quiet(m.run)
        self.assertTrue(any("Invalid API key" in e for e in m.ERRORS))
        self.assertEqual(self.keys("carry-on-paused|"), [])


# ---------------------------------------------------------------------------
class TestDepartureAirport(InTempDir):
    def test_known_only_for_single_airport_searches(self):
        m = load()
        self.assertEqual(m.departure_airport({"_departure": "SLC"}, ["SLC", "PVU"]), "SLC")
        self.assertEqual(m.departure_airport({"link": "https://www.google.com/travel/explore?tfs=x"}, ["SLC", "PVU"]), "")
        self.assertEqual(m.departure_airport({"_departure": "LAX"}, ["SLC", "PVU"]), "")

    def test_logged_and_used_in_alerts(self):
        pushes = []
        m = live_module(pushes)
        vegas = dest("Las Vegas", 90, "Allegiant", code="LAS")
        dallas = dest("Dallas", 150, "American", code="DFW")
        honolulu = dest("Honolulu", 300, code="HNL")

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0):
            if arrival_area_id is None:
                return [vegas, dallas]
            return [honolulu] if departure_id == "SLC" else []

        m.fetch_explore_deals = fake
        _, out = self.quiet(m.run)
        titles = [t for t, _ in pushes]
        self.assertTrue(any("PVU -> Las Vegas" in t for t in titles), "Allegiant flies only from PVU")
        self.assertTrue(any("SLC/PVU -> Dallas" in t for t in titles), "American flies from both")
        self.assertTrue(any("SLC -> Honolulu" in t for t in titles), titles)
        with open(glob.glob("history/prices-*.csv")[0], newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual({r["city"]: r["departure_airport"] for r in rows if r["scan"] == "direct"},
                         {"Las Vegas": "PVU", "Dallas": "", "Honolulu": "SLC"})

    def test_airport_from_the_airline(self):
        m = load()
        for airline, label in [("Frontier", "SLC"), ("Breeze", "PVU"), ("Allegiant", "PVU"), ("American", ""),
                               ("American Eagle", ""), ("Delta and United", "SLC"),
                               ("Alaska, Delta, and WestJet", "SLC"), ("American and Delta", ""),
                               ("Multiple airlines", ""), ("", "")]:
            self.assertEqual(m.departure_airport({"airline": airline}, ["SLC", "PVU"]), label, airline)
        self.assertEqual(m.departure_airport({"airline": "Delta"}, ["LAX", "SEA"]), "", "hub searches can't tell")

    def test_old_history_files_get_the_new_column(self):
        m = load()
        os.makedirs("history")
        path = f"history/prices-{datetime.now(timezone.utc):%Y-%m}.csv"
        old_cols = m.HISTORY_COLUMNS[:-1]
        with open(path, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(old_cols)
            w.writerow(["2026-11-01T00:00:00+00:00", "direct", "SLC/PVU", "Boston", "United States", "BOS",
                        "2027-03-01", "2027-03-08", "Delta", "1", "300", "250", "0", "250", "195"])
        m.log_prices([dest("Denver", 99, code="DEN")], "SLC/PVU", True)
        with open(path, newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(list(rows[0].keys()), m.HISTORY_COLUMNS)
        self.assertEqual([r["city"] for r in rows], ["Boston", "Denver"])
        self.assertEqual(rows[0]["departure_airport"], "")
        self.assertEqual(rows[0]["total_price"], "250")


# ---------------------------------------------------------------------------
def deal(name, price, country="United States", avg=None, pct=None, airline="American", code="XXX",
         out="2027-01-17", back="2027-01-25", stops=1, minutes=400):
    d = {"name": name, "country": country, "price": price, "outbound_date": out, "return_date": back,
         "airline": airline, "stops": stops, "flight_duration": minutes, "departure_airport_code": "SLC",
         "arrival_airport_code": code, "flight_link": "https://www.google.com/travel/flights?x"}
    if avg:
        d["average_price"], d["discount_percentage"] = avg, pct
    return d


class TestDealsSearch(InTempDir):
    def env(self, deals, fail=False):
        self.pushes, self.deal_calls, self.max_hours = [], [], []
        m = live_module(self.pushes)
        m.DEALS_SCAN_DAYS = "daily"
        m.fetch_explore_deals = lambda *a, **k: []

        def fake_deals(departure_id=None, week=False, one_stop=False, max_hours=None):
            self.deal_calls.append((departure_id, week, one_stop))
            self.max_hours.append(max_hours)
            if fail:
                raise RuntimeError("Deals down")
            return {"deals": deals}

        m.fetch_deals = fake_deals
        self.m = m
        return m

    def test_alerts_under_ceiling_with_usual_price(self):
        m = self.env([deal("Saint Croix", 299, "U.S. Virgin Islands", 785, 62, code="STX"),
                      deal("Warsaw", 596, "Poland", 1411, 58, airline="Delta", code="WAW")])
        self.quiet(m.run)
        self.assertEqual(self.deal_calls, [("SLC", False, False)], "no Deals filters; the watcher filters")
        self.assertEqual(self.max_hours, [None])
        self.assertEqual(len(self.pushes), 1, [t for t, _ in self.pushes])
        title, body = self.pushes[0]
        self.assertIn("$299 RT/person: SLC -> Saint Croix (STX)", title)
        self.assertIn("Usually $785", body)
        self.assertIn("American, 1 stop", body)
        self.assertNotIn("% OFF]", title)

    def test_exceptional_bargain_over_ceiling(self):
        m = self.env([deal("Poznan", 649, "Poland", 2290, 72, airline="Delta", code="POZ"),
                      deal("Akron", 287, avg=438, pct=34, code="CAK")])
        self.quiet(m.run)
        titles = [t for t, _ in self.pushes]
        self.assertEqual(len(titles), 1, titles)
        self.assertIn("[72% OFF] $649 RT/person: SLC -> Poznan (POZ)", titles[0])
        self.assertIn("Over your $580 alert price, but an exceptional bargain", self.pushes[0][1])

    def test_fee_estimate_added_for_budget_airlines(self):
        m = self.env([deal("Las Vegas", 38, avg=91, pct=58, airline="Frontier", code="LAS", stops=0, minutes=99)])
        self.quiet(m.run)
        self.assertEqual(self.pushes, [], "$38 + $95 estimated fee = $133 is over $110")
        with open(glob.glob("history/prices-*.csv")[0], newline="") as fh:
            rows = [r for r in csv.DictReader(fh) if r["source"] == "deals"]
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual((r["total_price"], r["bag_fee"], r["usual_price"], r["discount_pct"], r["departure_airport"]),
                         ("133", "95", "91", "58", "SLC"))
        self.assertEqual((r["start_date"], r["end_date"], r["scan"]), ("2027-01-17", "2027-01-25", "direct"))

    def test_runs_once_a_day_and_reports_status(self):
        m = self.env([deal("Saint Thomas", 288, "U.S. Virgin Islands", 689, 58, code="STT")])
        self.quiet(m.run)
        _, out = self.quiet(m.run)
        self.assertEqual(len(self.deal_calls), 1)
        self.assertIn("Deals search skipped: already ran today.", out)
        with open("status.json") as fh:
            self.assertEqual(json.load(fh)["searches"]["Deals"], {"status": "skipped"})
        self.assertEqual(len(self.pushes), 1, "no repeat alert")

    def test_failure_is_an_error_and_retried(self):
        m = self.env([], fail=True)
        self.quiet(m.run)
        self.assertTrue(any("'Deals' call failed" in e for e in m.ERRORS))
        self.assertEqual(self.keys("deals-scan|"), [])

    def test_only_adds_what_explore_missed(self):
        m = self.env([deal("Pittsburgh", 249, code="PIT"), deal("Saint Croix", 299, "U.S. Virgin Islands", code="STX"),
                      deal("Lihue", 380, code="LIH")])
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0: (
            [dest("Pittsburgh", 300, code="PIT")] if arrival_area_id is None else [dest("Kauai", 500, code="LIH")])
        _, out = self.quiet(m.run)
        self.assertIn("Deals: 3 results, 0 with Google's usual price; 1 not in the Explore searches "
                      "(abroad: U.S. Virgin Islands).", out)
        self.assertEqual([t.split(" -> ")[1] for t, _ in self.pushes], ["Saint Croix (STX)"])
        with open("history/" + os.listdir("history")[0]) as fh:
            sources = [(r["city"], r["source"]) for r in csv.DictReader(fh)]
        self.assertNotIn(("Pittsburgh", "deals"), sources)
        with open("status.json") as fh:
            self.assertEqual(json.load(fh)["searches"]["Deals"], {"status": "ok", "results": 3, "kept": 3, "new": 1, "with_usual": 0})

    def test_keeps_5_to_10_night_trips_with_up_to_1_stop(self):
        m = self.env([deal("Saint Croix", 299, "U.S. Virgin Islands", code="STX"),                     # 8 nights
                      deal("Nassau", 280, "Bahamas", code="NAS", out="2027-01-15", back="2027-01-17"),  # weekend
                      deal("Aruba", 350, "Aruba", code="AUA", out="2027-01-10", back="2027-01-24"),     # 2 weeks
                      deal("Belize City", 330, "Belize", code="BZE", stops=2),
                      deal("Bridgetown", 390, "Barbados", code="BGI", minutes=17 * 60),
                      deal("Punta Cana", 360, "Dominican Republic", code="PUJ", out="2027-02-01", back="2027-02-06")])
        _, out = self.quiet(m.run)
        self.assertIn("Deals: kept 2 of 6 (5-10 nights, up to 1 stop, flight out 16h or less).", out)
        self.assertEqual(sorted(t.split(" -> ")[1] for t, _ in self.pushes), ["Punta Cana (PUJ)", "Saint Croix (STX)"])

    def test_turned_off(self):
        m = self.env([deal("Saint Croix", 299, "U.S. Virgin Islands", code="STX")])
        m.DEALS_SCAN_DAYS = ""
        self.quiet(m.run)
        self.assertEqual(self.deal_calls, [])


# ---------------------------------------------------------------------------
def fl(a, at, b, bt, airline="Frontier"):
    return {"departure_airport": {"id": a, "time": at}, "arrival_airport": {"id": b, "time": bt}, "airline": airline}


OUTBOUND = {"best_flights": [
    {"price": 210, "total_duration": 689, "departure_token": "D1", "layovers": [{"id": "DEN", "duration": 480}],
     "flights": [fl("SLC", "2027-01-30 12:05", "DEN", "2027-01-30 13:37"), fl("DEN", "2027-01-30 21:37", "DFW", "2027-01-31 00:34")]},
    {"price": 239, "total_duration": 178, "departure_token": "D2",
     "flights": [fl("PVU", "2027-01-30 07:00", "DFW", "2027-01-30 10:58", "American")]},
]}
RETURNS = {"other_flights": [
    {"price": 250, "total_duration": 1016, "booking_token": "B1", "layovers": [{"id": "LAS", "duration": 729, "overnight": True}],
     "flights": [fl("DFW", "2027-02-08 22:52", "LAS", "2027-02-09 00:03"), fl("LAS", "2027-02-09 12:12", "PVU", "2027-02-09 14:48")]},
    {"price": 262, "total_duration": 175, "booking_token": "B2",
     "flights": [fl("DFW", "2027-02-08 15:00", "PVU", "2027-02-08 16:55", "American")]},
]}
BOOKING = {"booking_options": [{"together": {"book_with": "American", "option_title": "Main Cabin", "price": 262,
                                              "baggage_prices": ["1 free carry-on"]}}]}


class TestDealCheckOnAlerts(InTempDir):
    def env(self, price=150, fail_at=None, credits=500, spent=0, alert_price=None):
        self.pushes, self.calls = [], []
        m = live_module(self.pushes)
        if alert_price:
            m.CITY_CEILINGS = {"Dallas": alert_price}
        m.ALLOW_LOOKUPS = True
        m.CREDITS_LEFT = credits

        def fake(params):
            self.calls.append(params)
            step = 3 if "booking_token" in params else 2 if "departure_token" in params else 1
            if step == fail_at:
                raise RuntimeError("SerpAPI hiccup")
            return BOOKING if step == 3 else RETURNS if step == 2 else OUTBOUND

        m.fetch_flights = fake
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0: (
            [dest("Dallas", price, "Frontier", code="DFW", start="2027-01-30", end="2027-02-08")] if arrival_area_id is None else [])
        if spent:
            conn = m.init_db()
            conn.execute("INSERT INTO seen_deals VALUES (?, ?, 'x')", (m.deal_budget_key(), spent))
            conn.commit()
            conn.close()
        self.m = m
        return m

    def test_checks_the_trip_and_adds_details(self):
        m = self.env(price=150, alert_price=215)
        self.quiet(m.run)
        self.assertEqual(len(self.calls), 2, "American includes a carry-on: no booking-options search")
        self.assertEqual(self.calls[1]["departure_token"], "D2", "skips the 8-hour layover")
        title, body = self.pushes[0]
        # The cheapest outbound ($210, 8 hours in Denver) leads; the sensible trip is $262.
        self.assertIn("$210 RT/person: PVU -> Dallas (DFW)", title)
        self.assertNotIn("up from", title)
        self.assertIn("Long layover at this price. Without one: $262", body)
        self.assertNotIn("Price not checked", body)
        self.assertTrue(m.sensible({"layovers": [{"duration": 238}, {"duration": 235}]}), "Kauai's 3h 58m and 3h 55m")
        self.assertFalse(m.sensible({"layovers": [{"duration": 241}]}))
        self.assertFalse(m.sensible({"layovers": [{"duration": 90, "overnight": True}]}))
        self.assertIn("$840 for 4, carry-on included", body)
        self.assertNotIn("Out: ", body, "flight details are left to the link and the dashboard")
        self.assertEqual(m.deal_credits_used(sqlite3.connect("deals.db")), 2)
        with open("status.json") as fh:
            st = json.load(fh)
        chk = st["deal_checks"]["SLC/PVU|Dallas|2027-01-30|2027-02-08"]
        self.assertEqual((chk["status"], chk["price"], chk["out"]["from"]), ("ok", 262, "PVU"))
        self.assertEqual(chk["cheapest"]["price"], 210)
        self.assertEqual(st["deal_checks_used"], 2)

    def test_no_alert_when_the_checked_trip_is_a_little_over(self):
        # Minneapolis case: a checked $254 against a $235 alert price used to pass on a $25 slack.
        m = self.env(price=150, alert_price=205)  # checked $210 is $5 over, inside the old slack
        _, out = self.quiet(m.run)
        self.assertEqual(self.pushes, [], "any checked price over the alerts-at line is skipped")
        self.assertIn("Alert skipped: Dallas checked at $210, over the $205 alert price", out)

    def test_no_alert_when_the_checked_trip_is_well_over(self):
        global OUTBOUND
        saved = OUTBOUND
        OUTBOUND = {"best_flights": [saved["best_flights"][1]]}  # only the $239 nonstop; return $262
        try:
            m = self.env(price=150)
            _, out = self.quiet(m.run)
            self.assertEqual(self.pushes, [], "$262 is over the $195 alert price")
            self.assertIn("Alert skipped: Dallas checked at $262, over the $195 alert price (search showed $150).", out)
            calls = len(self.calls)
            self.quiet(m.run)
            self.assertEqual((len(self.calls), self.pushes), (calls, []), "not checked again at the same price")
        finally:
            OUTBOUND = saved

    def test_same_price_re_alerts_after_14_days(self):
        m = self.env(price=150)
        m.ALLOW_LOOKUPS = False
        conn = m.init_db()
        old = (datetime.now(timezone.utc) - timedelta(days=13)).isoformat()
        conn.execute("INSERT INTO seen_deals VALUES ('SLC/PVU|Dallas', 150, ?)", (old,))
        conn.commit()
        self.quiet(m.run)
        self.assertEqual(self.pushes, [], "13 days: too soon")
        conn.execute("UPDATE seen_deals SET last_alerted = ? WHERE deal_key = 'SLC/PVU|Dallas'",
                     ((datetime.now(timezone.utc) - timedelta(days=15)).isoformat(),))
        conn.commit()
        conn.close()
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0: (
            [dest("Dallas", 160, "Frontier", code="DFW")] if arrival_area_id is None else [])
        self.quiet(m.run)
        self.assertEqual(self.pushes, [], "15 days but $10 higher than the last alert")
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0: (
            [dest("Dallas", 150, "Frontier", code="DFW")] if arrival_area_id is None else [])
        self.quiet(m.run)
        self.assertEqual(len(self.pushes), 1, "15 days and back at $150")
        self.assertIn("(back at $150 or less)", self.pushes[0][0])
        self.quiet(m.run)
        self.assertEqual(len(self.pushes), 1, "the clock restarts")

    def test_any_deal_alerts_again_after_30_days(self):
        m = self.env(price=180, alert_price=215)
        conn = m.init_db()

        def last_alert(days):
            conn.execute("INSERT OR REPLACE INTO seen_deals VALUES ('SLC/PVU|Dallas', 150, ?)",
                         ((datetime.now(timezone.utc) - timedelta(days=days)).isoformat(),))
            conn.commit()

        last_alert(29)
        self.quiet(m.run)
        self.assertEqual(self.pushes, [], "29 days and over the last alert's $150")
        last_alert(31)
        m.RE_ALERT_ANY_DAYS = 0
        self.quiet(m.run)
        self.assertEqual(self.pushes, [], "0 turns it off")
        m.RE_ALERT_ANY_DAYS = 30
        self.quiet(m.run)
        conn.close()
        self.assertEqual(len(self.pushes), 1)
        self.assertIn("(last alert $150)", self.pushes[0][0])

    def test_one_alert_per_destination_whatever_the_dates(self):
        m = self.env(price=150)
        m.ALLOW_LOOKUPS = False
        conn = m.init_db()
        # An alert remembered the old way, with its dates.
        conn.execute("INSERT INTO seen_deals VALUES ('SLC/PVU|Dallas|2027-01-23|2027-01-30', 150, 'x')")
        conn.commit()
        conn.close()
        self.quiet(m.run)
        self.assertEqual(self.pushes, [], "same price, other dates: no new alert")
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0: (
            [dest("Dallas", 125, "Frontier", code="DFW", start="2027-02-06", end="2027-02-13")]
            if arrival_area_id is None else [])
        self.quiet(m.run)
        self.assertEqual(len(self.pushes), 1, "a $25 drop alerts")
        self.assertIn("(down from $150)", self.pushes[0][0])
        conn = sqlite3.connect("deals.db")
        self.assertEqual(conn.execute("SELECT lowest_price FROM seen_deals WHERE deal_key = 'SLC/PVU|Dallas'").fetchone(), (125,))
        self.quiet(m.run)
        self.assertEqual(len(self.pushes), 1)

    def test_budget_airline_gets_booking_options(self):
        global RETURNS
        saved = RETURNS
        RETURNS = {"other_flights": [{"price": 180, "total_duration": 170, "booking_token": "BF",
                                      "flights": [fl("DFW", "2027-02-08 15:00", "SLC", "2027-02-08 16:50", "Frontier")]}]}
        try:
            m = self.env(price=150)
            self.quiet(m.run)
        finally:
            RETURNS = saved
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(self.calls[2]["booking_token"], "BF")
        title, body = self.pushes[0]
        self.assertIn("$180 RT/person: PVU -> Dallas (DFW)", title)
        self.assertNotIn("up from", title)
        self.assertIn("$720 for 4, carry-on included", body)
        self.assertEqual(body.splitlines()[-1], "Tap to view flights")

    def test_best_deals_get_the_limited_checks_first(self):
        m = self.env(spent=37, alert_price=215)  # room for one check
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0: (
            [dest("Boston", 190, "Delta", code="BOS", start="2027-03-01", end="2027-03-08"),
             dest("Dallas", 120, "Delta", code="DFW", start="2027-01-30", end="2027-02-08")]
            if arrival_area_id is None else [])
        self.quiet(m.run)
        self.assertEqual(self.calls[0]["arrival_id"], "DFW", "Dallas is furthest under its ceiling")
        self.assertEqual({c["arrival_id"] for c in self.calls}, {"DFW"})
        self.assertEqual(len(self.pushes), 2, "Boston still alerts, just unchecked")

    def test_failure_still_sends_the_alert(self):
        m = self.env(price=150, fail_at=2, alert_price=215)
        _, out = self.quiet(m.run)
        self.assertEqual(len(self.pushes), 1)
        self.assertIn("Tap to view flights", self.pushes[0][1])
        self.assertIn("Deal check incomplete", out)
        self.assertEqual(m.ERRORS, [])
        m2 = self.env(price=150, fail_at=1)
        os.remove("deals.db")
        self.quiet(m2.run)
        self.assertNotIn("Checked now", self.pushes[0][1])
        self.assertIn("RT/person: SLC -> Dallas", self.pushes[0][0])

    def test_budget_and_reserve(self):
        m = self.env(price=150, spent=38)
        _, out = self.quiet(m.run)
        self.assertEqual(self.calls, [])
        self.assertIn("deal-check budget is used up", out)
        self.assertEqual(len(self.pushes), 1)
        os.remove("deals.db")
        m = self.env(price=150, credits=24)
        _, out = self.quiet(m.run)
        self.assertEqual(self.calls, [], "24 - 2 searches = 22; 22 - 3 < 20")
        self.assertIn("credits too low", out)

    def test_offline_runs_are_not_checked(self):
        m = self.env()
        m.ALLOW_LOOKUPS = False
        self.quiet(m.run)
        self.assertEqual(self.calls, [])
        self.assertEqual(len(self.pushes), 1)

    def test_unknown_credits_fail_closed(self):
        m = self.env(price=150, credits=None)
        self.quiet(m.run)
        self.assertEqual(self.calls, [])
        # A skipped run is never silent: one error push, and the dashboard says "problem", not "out of credits".
        self.assertEqual(len(self.pushes), 1)
        self.assertIn("quota check failed", self.pushes[0][1])
        with open("status.json") as fh:
            saved = json.load(fh)
        self.assertFalse(saved["out_of_credits"])
        self.assertTrue(any("quota check failed" in e for e in saved["errors"]))
        conn = m.init_db()
        self.assertTrue(m.out_of_credits(conn))
        self.assertFalse(m.can_afford_deal_check(conn))
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2000-01-01", "2999-01-01"
        m.remember_price(conn, m.month_scan_key(), 0)
        self.assertFalse(m.month_scan_due(conn))
        conn.close()

    def test_safe_http_url_filters_unsafe_schemes(self):
        m = load()
        self.assertEqual(m._safe_http_url("https://example.com/deal"), "https://example.com/deal")
        self.assertEqual(m._safe_http_url("http://example.com/deal"), "http://example.com/deal")
        self.assertEqual(m._safe_http_url("javascript:alert(1)", "https://fallback.example/"), "https://fallback.example/")
        self.assertEqual(m._safe_http_url("data:text/html,hi"), "")
        self.assertEqual(m._safe_http_url("not-a-url"), "")

    def test_month_batch_dedupes_by_city_and_dates(self):
        m = live_module([])
        m.ALLOW_LOOKUPS = False
        seen = []
        m.process_destinations = lambda conn, dests, origin, bags_included=False: seen.append(
            [(d.get("name"), d.get("start_date"), d.get("end_date")) for d in dests]
        )
        m.run(fixture={"2": {
            "general": [dest("Las Vegas", 120, code="LAS", start="2027-01-10", end="2027-01-17")],
            "hawaii": [],
            "month": [
                dest("Las Vegas", 120, code="LAS", start="2027-01-10", end="2027-01-17"),
                dest("Las Vegas", 140, code="LAS", start="2027-04-10", end="2027-04-17"),
            ],
            "areas": {},
            "deals": [],
            "bags": 1,
        }})
        self.assertEqual(seen[0], [("Las Vegas", "2027-01-10", "2027-01-17")])
        self.assertEqual(seen[2], [("Las Vegas", "2027-04-10", "2027-04-17")])


class TestWarmBeachesOnly(InTempDir):
    def test_which_places_are_watched(self):
        m = load()
        m.WARM_BEACHES_ONLY_ABROAD = True
        cases = [("Dallas", "United States", True), ("Saint Croix", "U.S. Virgin Islands", True),
                 ("San Juan", "Puerto Rico", True), ("Cancún", "Mexico", True), ("Chihuahua", "Mexico", False),
                 ("Nassau", "Bahamas", True), ("Montego Bay", "Jamaica", True), ("Nadi", "Fiji", True),
                 ("Montreal", "Canada", True), ("Poznan", "Poland", False), ("Tokyo", "Japan", False)]
        for city, country, want in cases:
            with self.subTest(city=city):
                self.assertEqual(m.is_watched(city, country), want)
        m.WARM_BEACHES_ONLY_ABROAD = False
        self.assertTrue(m.is_watched("Poznan", "Poland"))

    def test_city_ceilings_replace_the_group_ceiling(self):
        m = load()
        m.CITY_CEILINGS = {"Houston": 255, "Seattle": 195}
        self.assertEqual(m.get_threshold("Houston", "United States"), 255)
        self.assertEqual(m.get_threshold("Dallas", "United States"), m.CENTRAL_US_MAX)
        self.assertEqual(m.get_threshold("Seattle", "United States"), 195)
        self.assertEqual(m.get_threshold("Seattle", "Canada"), m.CANADA_MAX, "US cities only")
        m.CITY_CEILINGS = {}
        self.assertEqual(m.get_threshold("Houston", "United States"), m.CENTRAL_US_MAX)

    def test_canada_is_watched_with_the_near_international_ceiling(self):
        m = load()
        m.WARM_BEACHES_ONLY_ABROAD = True
        self.assertTrue(m.is_watched("Toronto", "Canada"))
        self.assertEqual(m.get_threshold("Montreal", "Canada"), m.CANADA_MAX)
        m.ALSO_WATCHED_ABROAD = set()
        self.assertFalse(m.is_watched("Toronto", "Canada"))

    def test_caribbean_gets_its_own_ceiling(self):
        m = load()
        for country in ("St. Kitts & Nevis", "Turks & Caicos Islands", "Antigua & Barbuda",
                        "Trinidad & Tobago", "St. Vincent & Grenadines"):  # Explore's spellings
            self.assertEqual(m.get_region("X", country), "Caribbean & Central America", country)
        m.WARM_BEACHES_ONLY_ABROAD = True
        self.assertTrue(m.is_watched("Providenciales", "Turks & Caicos Islands"))
        self.assertFalse(m.is_watched("Havana", "Cuba"))
        for country in ("Barbados", "Saint Lucia", "Curaçao", "Bermuda", "Honduras"):
            self.assertEqual(m.get_threshold("X", country), 500, country)
        self.assertEqual(m.get_region("Saint Croix", "U.S. Virgin Islands"), "Puerto Rico & USVI")

    def test_only_beaches_alert_abroad_but_everything_is_logged(self):
        pushes = []
        m = live_module(pushes)
        m.WARM_BEACHES_ONLY_ABROAD = True
        m.DEALS_SCAN_DAYS = "daily"
        m.fetch_explore_deals = lambda *a, **k: []
        m.fetch_deals = lambda *a, **k: {"deals": [
            deal("Poznan", 600, "Poland", 2290, 74, airline="Delta", code="POZ"),
            deal("Montego Bay", 300, "Jamaica", 700, 57, code="MBJ"),
            deal("Chihuahua", 250, "Mexico", 1100, 77, airline="Delta", code="CUU"),
        ]}
        self.quiet(m.run)
        self.assertEqual([t for t, _ in pushes if "RT/person" in t and "Montego Bay" not in t], [])
        self.assertTrue(any("Montego Bay" in t for t, _ in pushes))
        with open(glob.glob("history/prices-*.csv")[0], newline="") as fh:
            self.assertEqual({r["city"] for r in csv.DictReader(fh)}, {"Poznan", "Montego Bay", "Chihuahua"})
        with open("status.json") as fh:
            regions = json.load(fh)["regions"]
        self.assertEqual(regions["direct|Poznan|Poland"], "Not watched")
        self.assertEqual(regions["direct|Montego Bay|Jamaica"], "Caribbean & Central America")


# ---------------------------------------------------------------------------
class TestEmptyResults(InTempDir):
    """SerpAPI's "Empty results" is a warning until it repeats EMPTY_RESULTS_ALERT_RUNS runs in a row."""

    def env(self):
        self.pushes = []
        m = live_module(self.pushes)
        m.SEARCH_BAGS = 0  # one everywhere search per run keeps the counting simple
        self.state = {"empty": True}

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0):
            if self.state["empty"]:
                raise RuntimeError(f'Empty results for departure_id: "{departure_id}".')
            return []

        m.fetch_explore_deals = fake
        self.m = m
        return m

    def run_once(self):
        self.m.ERRORS.clear()
        _, out = self.quiet(self.m.run)
        with open("status.json") as fh:
            return out, json.load(fh)

    def test_warns_twice_then_errors_once(self):
        m = self.env()
        out, st = self.run_once()
        self.assertEqual(m.ERRORS, [])
        self.assertIn("returned no results", out)
        self.assertEqual(st["searches"]["general"], {"status": "empty", "runs_in_a_row": 1})
        self.assertEqual(st["searches"]["SLC-Hawaii"]["status"], "empty")
        self.run_once()
        self.assertEqual(m.ERRORS, [])
        self.assertFalse(any(t == "Flight watcher error" for t, _ in self.pushes))
        self.run_once()
        self.assertTrue(any("'general' has returned no results 3 runs in a row" in e for e in m.ERRORS))
        self.assertEqual([t for t, _ in self.pushes].count("Flight watcher error"), 1)
        self.run_once()
        self.assertEqual(m.ERRORS, [], "only one error per streak")

    def test_a_good_search_resets_the_count(self):
        m = self.env()
        self.run_once()
        self.run_once()
        self.state["empty"] = False
        _, st = self.run_once()
        self.assertEqual(st["searches"]["general"]["status"], "ok")
        self.assertEqual(self.keys("empty|"), [])
        self.state["empty"] = True
        self.run_once()
        self.run_once()
        self.assertEqual(m.ERRORS, [])

    def test_other_errors_still_alert_right_away(self):
        m = self.env()
        m.fetch_explore_deals = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Invalid API key"))
        self.run_once()
        self.assertTrue(any("Invalid API key" in e for e in m.ERRORS))

    def test_empty_deals_is_a_warning(self):
        m = self.env()
        self.state["empty"] = False
        m.DEALS_SCAN_DAYS = "daily"
        m.fetch_deals = lambda *a, **k: (_ for _ in ()).throw(RuntimeError('Empty results for departure_id: "SLC".'))
        _, st = self.run_once()
        self.assertEqual(m.ERRORS, [])
        self.assertEqual(st["searches"]["Deals"], {"status": "empty", "runs_in_a_row": 1})
        self.assertEqual(self.keys("deals-scan|"), [])

    def test_manual_tests_still_report_it(self):
        m = self.env()
        sys.argv = ["deal_watcher.py", "--bags-test"]
        rc, _ = self.quiet(m.main)
        self.assertEqual(rc, 1)

# ---------------------------------------------------------------------------
class TestErrorsAndCredits(InTempDir):
    def test_one_failed_search_does_not_stop_the_others(self):
        pushes = []
        m = live_module(pushes)

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0):
            if departure_id == "SLC":
                raise RuntimeError("Your account has run out of searches. key=SECRETKEY123")
            return FIXTURE["2"]["general"] if arrival_area_id is None else FIXTURE["2"]["hub_hawaii"]

        m.fetch_explore_deals = fake
        _, out = self.quiet(m.run)
        errors = [b for t, b in pushes if t == "Flight watcher error"]
        self.assertGreaterEqual(sum("RT/person" in t for t, _ in pushes), 4)
        self.assertEqual(len(errors), 1)
        self.assertIn("run out of searches", errors[0])
        self.assertNotIn("SECRETKEY123", errors[0] + out)

    def test_same_error_pushed_once_a_day(self):
        pushes = []
        m = live_module(pushes)

        def broken(*args, **kwargs):
            raise RuntimeError("HTTP Error 500")

        m.fetch_explore_deals = broken
        self.quiet(m.run)
        m.ERRORS.clear()
        _, out = self.quiet(m.run)
        self.assertEqual([t for t, _ in pushes].count("Flight watcher error"), 1)
        self.assertTrue(m.ERRORS, "the second run still counts as failed")
        self.assertIn("already reported today", out)

    def test_old_error_records_are_cleaned_up(self):
        m = live_module([])
        conn = m.init_db()
        conn.execute("INSERT INTO seen_deals VALUES ('error|2000-01-01|x', 0, 'x')")
        conn.commit()
        m.ERRORS.append("something new")
        self.quiet(m.report_errors, conn)
        self.assertEqual(self.keys("error|2000"), [])

    def test_low_credit_warning_once_a_month_and_response_never_printed(self):
        pushes = []
        dw = load(stub_network=False)
        dw.DRY_RUN = False
        dw.send_push = lambda title, body, url, **kw: pushes.append((title, body))
        body = {"total_searches_left": 7, "api_key": "SECRETKEY123", "account_email": "x@y.z"}
        dw.urlopen = lambda req, timeout=0: FakeResp(json.dumps(body).encode())
        conn = dw.init_db()
        _, out = self.quiet(lambda: (dw.check_quota(conn), dw.check_quota(conn)))
        self.assertEqual([t for t, _ in pushes].count("Flight watcher: SerpAPI credits low"), 1)
        self.assertNotIn("SECRETKEY123", out)
        self.assertNotIn("x@y.z", out)

    def test_plan_details_set_the_billing_cycle(self):
        pushes = []
        dw = load(stub_network=False)
        dw.DRY_RUN = False
        dw.send_push = lambda title, body, url, **kw: pushes.append((title, body))
        body = {"total_searches_left": 7, "searches_per_month": 250, "this_month_usage": 243,
                "plan_renewal_date": "2026-12-14", "api_key": "SECRETKEY123", "account_email": "x@y.z"}
        dw.urlopen = lambda req, timeout=0: FakeResp(json.dumps(body).encode())
        conn = dw.init_db()
        _, out = self.quiet(dw.check_quota, conn)
        self.assertEqual(dw.PLAN, {"per_month": 250, "used": 243, "renews": "2026-12-14"})
        self.assertEqual(dw.billing_cycle(), "until-2026-12-14")
        self.assertEqual(dw.deal_budget_key(), "deal-credits|until-2026-12-14")
        self.assertIn("resets 2026-12-14", out)
        self.assertIn("until 2026-12-14", pushes[0][1])
        self.assertNotIn("SECRETKEY123", out + pushes[0][1])
        self.assertNotIn("x@y.z", out + pushes[0][1])
        self.assertEqual(self.keys("quota-warning|"), ["quota-warning|until-2026-12-14"])

    def test_without_a_renewal_date_the_calendar_month_is_used(self):
        dw = load(stub_network=False)
        dw.PLAN_RENEWS_FALLBACK = ""
        body = {"total_searches_left": 100, "plan_renewal_date": None}
        dw.urlopen = lambda req, timeout=0: FakeResp(json.dumps(body).encode())
        self.quiet(dw.check_quota, dw.init_db())
        self.assertIsNone(dw.PLAN["renews"])
        self.assertEqual(dw.billing_cycle(), f"{datetime.now(timezone.utc):%Y-%m}")

    def test_cancelled_plan_uses_the_fallback_renewal_date_until_that_day(self):
        body = {"total_searches_left": 100, "plan_renewal_date": None}
        for fallback, expected in (("2999-01-08", "2999-01-08"), ("2000-01-08", None)):
            dw = load(stub_network=False)
            dw.PLAN_RENEWS_FALLBACK = fallback
            dw.urlopen = lambda req, timeout=0: FakeResp(json.dumps(body).encode())
            self.quiet(dw.check_quota, dw.init_db())
            self.assertEqual(dw.PLAN["renews"], expected)
        # a date from SerpAPI always wins
        body["plan_renewal_date"] = "2026-12-14"
        dw = load(stub_network=False)
        dw.PLAN_RENEWS_FALLBACK = "2999-01-08"
        dw.urlopen = lambda req, timeout=0: FakeResp(json.dumps(body).encode())
        self.quiet(dw.check_quota, dw.init_db())
        self.assertEqual(dw.PLAN["renews"], "2026-12-14")

    def test_out_of_credits_skips_searches_and_pushes_once(self):
        pushes, calls = [], []
        m = live_module(pushes)

        def no_credits(conn):
            m.CREDITS_LEFT = 0

        m.check_quota = no_credits
        m.fetch_explore_deals = lambda *a, **k: calls.append(1) or []
        self.quiet(m.run)
        self.quiet(m.run)
        self.assertEqual(calls, [])
        self.assertEqual([t for t, _ in pushes], ["Flight watcher: out of SerpAPI credits"])
        self.assertEqual(m.ERRORS, [])

    def test_searches_are_subtracted_from_credits_left(self):
        m = live_module([])

        def some_credits(conn):
            m.CREDITS_LEFT = 50

        m.check_quota = some_credits
        m.fetch_explore_deals = lambda *a, **k: []
        self.quiet(m.run)
        self.assertEqual(m.CREDITS_LEFT, 48)  # general + Hawaii


class TestScanDays(InTempDir):
    def test_parsing(self):
        m = load()
        self.assertEqual(m.scan_days("Tue"), {"Tue"})
        self.assertEqual(m.scan_days("mon, Wed,FRIDAY"), {"Mon", "Wed", "Fri"})
        self.assertEqual(m.scan_days("daily"), set(m.WEEKDAYS))
        self.assertEqual(m.scan_days(""), set())
        m.DEALS_SCAN_DAYS = "Mon,Wed,Fri"
        self.assertEqual(m.monthly_scan_credits(), round((21 + 3) * 30 / 7))
        m.AREA_SCANS = {"Mexico": {"area": "x", "days": "Mon,Wed,Fri", "max_hours": 11}}
        m.MONTH_SCAN_DAYS = "Tue,Wed,Thu"
        self.assertEqual(m.monthly_scan_credits(), round((21 + 3 + 3 + 3) * 30 / 7))

    def test_off_days_skip_without_credits(self):
        calls = []
        m = live_module([])
        today = m.WEEKDAYS[datetime.now(m.UTAH_TIME).weekday()]
        other = m.WEEKDAYS[(m.WEEKDAYS.index(today) + 1) % 7]
        m.DEALS_SCAN_DAYS = other
        m.fetch_deals = lambda *a, **k: calls.append("deals") or {"deals": []}
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0: []
        self.quiet(m.run)
        self.assertNotIn("deals", calls)
        with open("status.json") as fh:
            searches = json.load(fh)["searches"]
        self.assertEqual(searches["Deals"], {"status": "off-day"})
        self.assertNotIn("Hub-Hawaii", searches)
        m.DEALS_SCAN_DAYS = today
        self.quiet(m.run)
        self.assertIn("deals", calls)

# ---------------------------------------------------------------------------
class TestFeeds(InTempDir):
    def test_blocked_feed_warns_then_errors_once_after_six_runs(self):
        m = live_module([])
        m.RSS_FEEDS = [("Blocked", "http://example.invalid/feed"), ("Good", "http://example.invalid/good")]
        good = b"<rss><channel><item><title>x</title><link>http://a</link></item></channel></rss>"
        blocked = {"on": True}

        def fake_urlopen(req, timeout=0):
            if "good" in req.full_url or not blocked["on"]:
                return FakeResp(good)
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

        m.urlopen = fake_urlopen
        conn = m.init_db()
        for _ in range(5):
            self.quiet(m.check_rss_feeds, conn)
        self.assertEqual(m.ERRORS, [])
        self.quiet(m.check_rss_feeds, conn)
        self.assertEqual(len(m.ERRORS), 1)
        self.quiet(m.check_rss_feeds, conn)
        self.assertEqual(len(m.ERRORS), 1)
        blocked["on"] = False
        self.quiet(m.check_rss_feeds, conn)
        self.assertEqual(self.keys("rss-fail|"), [])

    def test_feed_post_about_slc_alerts_once(self):
        pushes = []
        m = live_module(pushes)
        m.RSS_FEEDS = [("Feed", "http://example.invalid/feed")]
        xml = (b"<rss><channel><item><title>Salt Lake City to Lisbon $398</title>"
               b"<link>http://a/1</link></item><item><title>Boston to Rome</title>"
               b"<link>http://a/2</link></item></channel></rss>")
        m.urlopen = lambda req, timeout=0: FakeResp(xml)
        conn = m.init_db()
        self.quiet(m.check_rss_feeds, conn)
        self.quiet(m.check_rss_feeds, conn)
        self.assertEqual(len(pushes), 1)
        self.assertIn("Lisbon", pushes[0][0])


# ---------------------------------------------------------------------------
class TestManualCommands(InTempDir):
    def test_test_push(self):
        pushes = []
        m = live_module(pushes)
        sys.argv = ["deal_watcher.py", "--test-push"]
        rc, _ = self.quiet(m.main)
        self.assertEqual((rc, [t for t, _ in pushes]), (0, ["Flight watcher test"]))
        self.assertFalse(os.path.exists("deals.db"))

    def test_failed_test_push_hides_the_topic(self):
        m = load()

        def boom(*args, **kwargs):
            raise OSError("ntfy unreachable secret-topic-abc")

        m.send_push = boom
        sys.argv = ["deal_watcher.py", "--test-push"]
        rc, out = self.quiet(m.main)
        self.assertEqual(rc, 1)
        self.assertNotIn("secret-topic-abc", out)

    def test_test_push_also_posts_to_groupme(self):
        pushes, posts = [], []
        m = live_module(pushes)
        m.GROUPME_BOT_ID = "bot-abc"
        m.send_groupme = posts.append
        sys.argv = ["deal_watcher.py", "--test-push"]
        rc, _ = self.quiet(m.main)
        self.assertEqual((rc, len(pushes), len(posts)), (0, 1, 1))

    def test_group_message_is_per_person(self):
        m = load()
        text = m.group_message("Denver, CO", 135, 151, False, "2027-01-14", "2027-01-20",
                               "SLC", "Frontier", 0, "https://example.com/x")
        self.assertEqual(text.splitlines()[:3], [
            "Denver, CO $135, usually $151",
            "Round trip per person, carry-on included",
            "Jan 14\u201320 from SLC, Frontier, nonstop",
        ])
        self.assertNotIn("Family", text)
        self.assertTrue(text.endswith("https://example.com/x"))

    def test_bags_test(self):
        calls, pushes = [], []
        m = live_module(pushes)

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0):
            calls.append(bags)
            if not bags:
                return [dest("Las Vegas", 38, "Frontier"), dest("Dallas", 124, "Frontier")]
            return [dest("Las Vegas", 110, "Southwest"), dest("Dallas", 219, "Frontier")]

        m.fetch_explore_deals = fake
        sys.argv = ["deal_watcher.py", "--bags-test"]
        rc, out = self.quiet(m.main)
        self.assertEqual((rc, calls, pushes), (0, [0, 1], []))
        self.assertIn("Dallas: Frontier $124 -> Frontier $219 (+95)", out)
        self.assertIn("changed for 1 of 2", out)
        self.assertFalse(os.path.exists("deals.db"), "no database, nothing to clear")

    def test_bags_test_ends_the_carry_on_pause(self):
        m = live_module([])
        conn = m.init_db()
        until = (datetime.now(m.UTAH_TIME).date() + timedelta(days=m.CARRY_ON_RETRY_DAYS))
        m.remember_price(conn, m.CARRY_ON_PAUSE_KEY, until.toordinal())
        conn.close()
        results = {0: [dest("Las Vegas", 38, "Frontier")], 1: []}
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0: results[bags]
        sys.argv = ["deal_watcher.py", "--bags-test"]
        self.quiet(m.main)
        conn = m.init_db()
        self.assertEqual(m.carry_on_paused_until(conn), until.isoformat(), "carry-on search empty: pause stays")
        conn.close()
        results[1] = [dest("Las Vegas", 102, "Frontier")]
        _, out = self.quiet(m.main)
        self.assertIn(f"the fee-estimate pause (until {until.isoformat()}) is over", out)
        conn = m.init_db()
        self.assertIsNone(m.carry_on_paused_until(conn))

    def test_a_pause_longer_than_the_setting_ends(self):
        # A 7-day pause saved before the setting became 1 day must not keep estimates for a week.
        m = live_module([])
        conn = m.init_db()
        today = datetime.now(m.UTAH_TIME).date()
        m.remember_price(conn, m.CARRY_ON_PAUSE_KEY, (today + timedelta(days=5)).toordinal())
        self.assertIsNone(m.carry_on_paused_until(conn))
        m.remember_price(conn, m.CARRY_ON_PAUSE_KEY, (today + timedelta(days=m.CARRY_ON_RETRY_DAYS)).toordinal())
        self.assertEqual(m.carry_on_paused_until(conn), (today + timedelta(days=m.CARRY_ON_RETRY_DAYS)).isoformat())
        conn.close()

    def test_explore_month(self):
        m = load(stub_network=False)
        urls = []
        m.urlopen = lambda req, timeout=0: (urls.append(req.full_url), FakeResp(b'{"destinations": [{"name": "Las Vegas"}]}'))[1]
        m.fetch_explore_deals(2)
        self.assertIn("travel_mode=1", urls[0])
        self.assertNotIn("month=", urls[0])
        m.fetch_explore_deals(2, month=4)
        self.assertIn("month=4", urls[1])
        self.assertIn("travel_mode=1", urls[1])

    def test_fetch_deals_url(self):
        m = load(stub_network=False)
        urls = []
        m.urlopen = lambda req, timeout=0: (urls.append(req.full_url), FakeResp(b'{"deals": []}'))[1]
        m.fetch_deals("SLC", week=True, one_stop=True, max_hours=16)
        self.assertIn("engine=google_flights_deals", urls[0])
        self.assertIn("departure_id=SLC&", urls[0])
        for part in ("travel_duration=1", "stops=2", "max_duration=960"):
            self.assertIn(part, urls[0])

    def test_deal_check(self):
        m = live_module([])
        calls = []

        def leg(a, at, b, bt, airline="Frontier", num="F9 1"):
            return {"departure_airport": {"id": a, "time": at}, "arrival_airport": {"id": b, "time": bt},
                    "airline": airline, "flight_number": num}

        out1 = {"price_insights": {"lowest_price": 189, "price_level": "low", "typical_price_range": [230, 340],
                                   "price_history": [[1, 200], [2, 190]]},
                "best_flights": [{"price": 189, "total_duration": 324, "departure_token": "DEP",
                                  "flights": [leg("SLC", "2027-01-30 06:00", "DEN", "2027-01-30 07:10"),
                                              leg("DEN", "2027-01-30 08:30", "DFW", "2027-01-30 11:24")],
                                  "layovers": [{"duration": 80, "id": "DEN"}]}],
                "other_flights": [{"price": 250, "total_duration": 160, "departure_token": "DEP2",
                                   "flights": [leg("PVU", "2027-01-30 09:00", "DFW", "2027-01-30 12:40", "Allegiant")]}]}
        out2 = {"other_flights": [{"price": 189, "total_duration": 170, "booking_token": "BOOK",
                                   "flights": [leg("DFW", "2027-02-08 13:00", "SLC", "2027-02-08 14:50")]}]}
        out3 = {"baggage_prices": {"together": ["1 carry-on: 79"]},
                "booking_options": [{"together": {"book_with": "Frontier", "price": 189, "option_title": "Basic",
                                                  "baggage_prices": ["1 carry-on: 79"]}}]}

        def fake(params):
            calls.append(params)
            return out3 if "booking_token" in params else out2 if "departure_token" in params else out1

        m.fetch_flights = fake
        sys.argv = ["deal_watcher.py", "--deal-check", "DFW", "2027-01-30", "2027-02-08"]
        rc, out = self.quiet(m.main)
        self.assertEqual(rc, 0, m.ERRORS)
        self.assertEqual(len(calls), 3)
        self.assertEqual((calls[0]["departure_id"], calls[0]["arrival_id"], calls[0]["bags"]), ("SLC,PVU", "DFW", 1))
        self.assertEqual(calls[1]["departure_token"], "DEP")
        self.assertEqual(calls[2]["booking_token"], "BOOK")
        self.assertIn("level 'low', typical $230-$340, 2 days of history", out)
        self.assertIn("$189 2027-01-30: SLC 06:00 -> DEN 07:10 (Frontier F9 1) | DEN 08:30 -> DFW 11:24", out)
        self.assertIn("layover 1h 20m in DEN | total 5h 24m", out)
        self.assertIn("PVU 09:00 -> DFW 12:40 (Allegiant F9 1) | nonstop", out)
        self.assertIn("DFW 13:00 -> SLC 14:50", out)
        self.assertIn("Frontier: $189 Basic | bags: ['1 carry-on: 79']", out)
        self.assertFalse(os.path.exists("deals.db"))

    def test_price_insights_are_kept(self):
        m = load()
        data = {"price_insights": {"lowest_price": 189, "price_level": "low", "typical_price_range": [230, 340],
                                   "price_history": [[1, 200], [2, 190], [3, 260]]}}
        ins = m.price_insights_summary(data)
        self.assertEqual((ins["level"], ins["typical_low"], ins["typical_high"], ins["history_days"],
                          ins["history_min"], ins["history_median"], ins["history_max"]),
                         ("low", 230, 340, 3, 190, 200, 260))
        self.assertIsNone(m.price_insights_summary({"best_flights": []}), "no insights in the response")

    def test_search_test(self):
        m = live_module([])
        os.makedirs("history", exist_ok=True)
        with open("history/prices-2026-12.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["city"])
            w.writerow(["Las Vegas"])
        calls = []

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0, **kw):
            calls.append((arrival_area_id, bags, kw))
            if arrival_area_id:
                raise RuntimeError("Unsupported arrival_area_id")
            return [dest("Las Vegas", 120, code="LAS"), dest("Moab", 150, code="CNY")]

        m.fetch_explore_deals = fake
        urls = []
        m.urlopen = lambda req, timeout=0: (urls.append(req.full_url), FakeResp(json.dumps({"prices": [
            {"outbound_date": "2027-02-01", "return_date": "2027-02-10", "price": 560, "low_price": True},
            {"outbound_date": "2027-05-10", "return_date": "2027-05-19", "price": 640}]}).encode()))[1]
        sys.argv = ["deal_watcher.py", "--search-test"]
        m.SERPAPI_KEY = "secret-key"
        rc, out = self.quiet(m.main)
        self.assertEqual(rc, 1, "the failed variant is reported")
        self.assertEqual(calls[0][2], {"extra": {"max_price": 300}})
        self.assertEqual(calls[1][2], {"extra": {"interest": "/m/0b3yr"}})
        self.assertEqual(calls[2][0], "/m/09c7w0")
        self.assertIn("2 destinations, 2 priced, 1 not seen in the history: Moab $150", out)
        self.assertIn("engine=google_flights_calendar", urls[0])
        self.assertIn("round_trip_days=9", urls[0])
        self.assertIn("Calendar SLC-STT: 2 days priced, 2027-02-01 to 2027-05-10", out)
        with open(m.SEARCH_TESTS_PATH) as fh:
            saved = json.load(fh)
        self.assertEqual([e["test"] for e in saved][-1], "Calendar, SLC to STT, 9-day trips")
        self.assertEqual(saved[0]["new"][0]["city"], "Moab")
        self.assertIn("error", saved[2])
        self.assertNotIn("secret-key", json.dumps(saved), "the key is never saved")

    def test_explore_extra_params_drop_travel_mode_with_interest(self):
        m = load(stub_network=False)
        urls = []
        m.SERPAPI_KEY = "k"
        m.urlopen = lambda req, timeout=0: (urls.append(req.full_url), FakeResp(b'{"destinations": [{"name": "Las Vegas"}]}'))[1]
        m.fetch_explore_deals(2, extra={"interest": "/m/0b3yr"})
        m.fetch_explore_deals(2, extra={"max_price": 300})
        self.assertNotIn("travel_mode", urls[0])
        self.assertIn("interest=", urls[0])
        self.assertIn("travel_mode=1", urls[1])
        self.assertIn("max_price=300", urls[1])

    def test_deal_check_rejects_bad_input(self):
        m = load()
        sys.argv = ["deal_watcher.py", "--deal-check", "dfw", "2027-01-30", "2027-02-08"]
        with self.assertRaises(SystemExit):
            self.quiet(m.main)

    def test_price_research(self):
        m = live_module([])
        calls = []
        legs = [{"airline": "Alaska", "departure_airport": {"id": "SLC"}}, {"airline": "Alaska"}]

        def fake(params):
            calls.append(params)
            if params["arrival_id"] == "BAD":
                raise RuntimeError("Google Flights hasn't returned any results for this query.")
            if params["arrival_id"] == "OGG":
                return {"price_insights": {"lowest_price": 397, "price_level": "low",
                                           "typical_price_range": [450, 620],
                                           "price_history": [[1, 520], [2, 430], [3, 470]]},
                        "best_flights": [{"price": 410, "flights": legs}],
                        "other_flights": [{"price": 397, "flights": legs}]}
            return {"best_flights": [{"price": 38, "flights": [{"airline": "Allegiant", "departure_airport": {"id": "PVU"}}]}]}

        m.fetch_flights = fake
        sys.argv = ["deal_watcher.py", "--price-research", "ogg,las,OGG,BAD", "2027-02-09", "2027-02-16"]
        rc, out = self.quiet(m.main)
        self.assertEqual(rc, 1, "the failed airport is reported")
        self.assertEqual([c["arrival_id"] for c in calls], ["OGG", "LAS", "BAD"], "duplicates searched once")
        self.assertEqual(calls[0]["departure_id"], "SLC")
        self.assertNotIn("bags", calls[0])
        self.assertIn("SLC-OGG 2027-02-09 to 2027-02-16: cheapest $397 Alaska from SLC (1 stop); Google typical "
                      "$450-$620, level 'low', last 3 days $430-$520 (median $470)", out)
        self.assertIn("SLC-LAS 2027-02-09 to 2027-02-16: cheapest $38 Allegiant from PVU (nonstop); "
                      "no price insights in this response", out)
        with open(m.PRICE_RESEARCH_PATH) as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual([(r["airport"], r["cheapest_from"], r["typical_low"], r["history_median"]) for r in rows],
                         [("OGG", "SLC", "450", "470"), ("LAS", "PVU", "", "")])
        self.assertFalse(os.path.exists("deals.db"))

        sys.argv = ["deal_watcher.py", "--price-research", "LAS", "2027-02-09", "2027-02-16", "SLC,PVU"]
        calls.clear()
        m.ERRORS.clear()
        rc, _ = self.quiet(m.main)
        self.assertEqual((rc, calls[0]["departure_id"]), (0, "SLC,PVU"))
        with open(m.PRICE_RESEARCH_PATH) as fh:
            self.assertEqual(len(list(csv.DictReader(fh))), 3, "appends")

    def test_area_test(self):
        m = live_module([])
        calls = []

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0, **kw):
            calls.append((arrival_area_id, bags) + ((kw,) if kw else ()))
            return [dest("Montego Bay", 420, "American", "Jamaica", code="MBJ"),
                    dest("Toronto", 300, "Air Canada", "Canada", code="YYZ"),
                    {"name": "Nassau", "country": "Bahamas"}]

        m.fetch_explore_deals = fake
        m.WARM_BEACHES_ONLY_ABROAD = True
        m.ALSO_WATCHED_ABROAD = set()  # so Toronto shows as not watched
        sys.argv = ["deal_watcher.py", "--area-test"]
        rc, out = self.quiet(m.main)
        self.assertEqual((rc, calls), (0, [("/m/0261m", m.SEARCH_BAGS)]), "Caribbean by default")
        self.assertIn("caribbean (/m/0261m): 3 destinations, 2 with a price (1 watched); Jamaica 1, Canada 1, Bahamas 1", out)
        self.assertIn("  Toronto, Canada: $300 Air Canada", out)
        self.assertIn("[not watched]", out.split("Toronto")[1].split("\n")[0])
        self.assertIn("alert price $500", out.split("Montego Bay")[1].split("\n")[0])
        sys.argv = ["deal_watcher.py", "--area-test", "mexico", "/m/01tzh"]
        calls.clear()
        self.quiet(m.main)
        self.assertEqual([c[0] for c in calls], ["/m/0b90_r", "/m/01tzh"])
        sys.argv = ["deal_watcher.py", "--area-test", "everywhere", "month=4"]
        calls.clear()
        _, out = self.quiet(m.main)
        self.assertEqual(calls, [(None, m.SEARCH_BAGS, {"month": 4})])
        self.assertIn("everywhere (no area, month 4): 3 destinations", out)
        for bad in (["month=13"], ["europe"], ["beaches"]):
            sys.argv = ["deal_watcher.py", "--area-test", *bad]
            with self.assertRaises(SystemExit):
                self.quiet(m.main)
        sys.argv = ["deal_watcher.py", "--area-test", "europe"]
        with self.assertRaises(SystemExit):
            self.quiet(m.main)
        self.assertFalse(os.path.exists("deals.db"))

    def test_price_research_rejects_bad_input(self):
        m = load()
        for argv in (["LAS", "2027-02-09"], ["LAS", "Feb", "2027-02-16"],
                     ["LAS", "2027-02-09", "2027-02-16", "Salt Lake"],
                     [",".join(f"A{c}A" for c in "BCDEFGHIJKLMNOPQ"), "2027-02-09", "2027-02-16"]):
            sys.argv = ["deal_watcher.py", "--price-research", *argv]
            with self.assertRaises(SystemExit):
                self.quiet(m.main)

# ---------------------------------------------------------------------------
class TestStatusFile(InTempDir):
    """status.json feeds the public dashboard, so it must be complete and never hold a secret."""

    def run_live(self, fetch, credits=100):
        pushes = []
        m = live_module(pushes)

        def quota(conn):
            m.CREDITS_LEFT = credits

        m.check_quota = quota
        m.fetch_explore_deals = fetch
        self.quiet(m.run)
        with open("status.json") as fh:
            return m, json.load(fh)

    def test_live_run_writes_status(self):
        def fetch(dur, departure_id=None, arrival_area_id=None, bags=0):
            if arrival_area_id is None:
                return [dest("Boston", 300, code="BOS"), dest("Las Vegas", 200, code="LAS")]
            return [dest("Honolulu", 500, code="HNL")]

        m, st = self.run_live(fetch)
        self.assertEqual(st["schema"], 1)
        self.assertEqual(st["credits_left"], 98)
        self.assertFalse(st["out_of_credits"])
        self.assertEqual(st["searches"]["general"], {"status": "ok", "results": 2})
        self.assertNotIn("Hub-Hawaii", st["searches"])
        self.assertEqual(st["errors"], [])
        self.assertEqual(st["ceilings"]["Mountain & Desert"], 110)
        self.assertEqual(st["alert_lines"]["direct|Las Vegas|United States"], 110)  # no usual price yet
        self.assertEqual(st["family_size"], 4)
        # The dashboard's Google Flights link sets what the searches use: up to 1 stop, the flight
        # limit and the deal check's layover limit.
        self.assertEqual(st["link_filters"], {
            "max_stops": 1, "max_hours": 11, "max_layover_min": 240})
        self.assertEqual(st["plan"], {"searches_per_month": None, "renews": None})
        self.assertEqual(len(st["history_files"]), 1)
        self.assertTrue(st["history_files"][0].startswith("history/prices-"))
        self.assertEqual(st["regions"]["direct|Boston|United States"], "Eastern US")
        self.assertEqual(st["regions"]["direct|Las Vegas|United States"], "Mountain & Desert")
        self.assertEqual(st["regions"]["direct|Honolulu|United States"], "Hawaii")
        self.assertNotIn("hub|Honolulu|United States", st["regions"])
        datetime.fromisoformat(st["last_run"])

    def test_failures_and_secrets(self):
        def fetch(dur, departure_id=None, arrival_area_id=None, bags=0):
            raise RuntimeError("bad request key=SECRETKEY123 topic=secret-topic-abc")

        _, st = self.run_live(fetch)
        self.assertEqual(st["searches"]["general"], {"status": "failed"})
        self.assertTrue(st["errors"])
        with open("status.json") as fh:
            raw = fh.read()
        self.assertNotIn("SECRETKEY123", raw)
        self.assertNotIn("secret-topic-abc", raw)

    def test_out_of_credits_is_flagged(self):
        _, st = self.run_live(lambda *a, **k: [], credits=0)
        self.assertTrue(st["out_of_credits"])
        self.assertEqual(st["searches"], {})

    def test_feed_status(self):
        m = live_module([])
        m.RSS_FEEDS = [("Feed", "http://example.invalid/feed")]

        def blocked(req, timeout=0):
            raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

        m.urlopen = blocked
        m.fetch_explore_deals = lambda *a, **k: []
        self.quiet(m.run)
        with open("status.json") as fh:
            self.assertEqual(json.load(fh)["feeds"]["Feed"], {"status": "failing", "runs_in_a_row": 1})

    def test_dry_and_fixture_runs_write_no_status(self):
        m = load()
        m.DRY_RUN = True
        self.quiet(m.run, copy.deepcopy(FIXTURE))
        m2 = load()
        m2.DRY_RUN = True
        m2.fetch_explore_deals = lambda *a, **k: []
        self.quiet(m2.run)
        self.assertFalse(os.path.exists("status.json"))

# ---------------------------------------------------------------------------
@unittest.skipIf(yaml is None, "PyYAML not installed")
class TestWorkflowMenu(unittest.TestCase):
    """Runs the workflow's own shell script with 'python' swapped for 'echo'."""

    @classmethod
    def setUpClass(cls):
        with open(WORKFLOW) as fh:
            wf = yaml.safe_load(fh)
        steps = wf["jobs"]["scan"]["steps"]
        script = next(s["run"] for s in steps if "deal_watcher.py" in s.get("run", ""))
        cls.script = script.replace("python deal_watcher.py", "echo RUN")
        cls.mode = wf[True]["workflow_dispatch"]["inputs"]["mode"]  # YAML reads the key "on" as True

    def sh(self, mode, hub=""):
        r = subprocess.run(["bash", "-e", "-c", self.script], capture_output=True, text=True,
                           env={"MODE": mode, "HUB_CHECK": hub, "PATH": os.environ["PATH"]})
        return r.returncode, r.stdout.strip()

    def test_menu(self):
        normal, test, cleanup, bags, check, research, area, search, sweep = self.mode["options"]
        self.assertIn(self.mode["default"], self.mode["options"])
        self.assertEqual(self.sh(""), (0, "RUN"), "scheduled runs have no inputs")
        self.assertEqual(self.sh(normal), (0, "RUN"))
        self.assertEqual(self.sh(test), (0, "RUN --test-push"))
        self.assertEqual(self.sh(cleanup), (0, "RUN --prune-alerts"))
        self.assertEqual(self.sh(bags, "LIH 2027-01-07 2027-01-13"), (0, "RUN --bags-test"))
        self.assertEqual(self.sh(check, "DFW 2027-01-30 2027-02-08"), (0, "RUN --deal-check DFW 2027-01-30 2027-02-08"))
        self.assertEqual(self.sh(check)[0], 1)
        self.assertEqual(self.sh(research, "LAS,OGG 2027-02-09 2027-02-16"),
                         (0, "RUN --price-research LAS,OGG 2027-02-09 2027-02-16"))
        self.assertEqual(self.sh(research)[0], 1)
        self.assertEqual(self.sh(search), (0, "RUN --search-test"))
        self.assertEqual(self.sh(sweep), (0, "RUN --calendar-sweep"))
        self.assertEqual(self.sh(area), (0, "RUN --area-test"))
        self.assertEqual(self.sh(area, "caribbean mexico"), (0, "RUN --area-test caribbean mexico"))
        rc, out = self.sh(normal, "LIH 2027-01-07 2027-01-13")
        self.assertEqual(rc, 0)
        self.assertTrue(out.endswith("RUN") and "Note:" in out)


class TestFileSanity(unittest.TestCase):
    def test_no_secrets_or_leftovers_in_code(self):
        with open(SCRIPT) as fh:
            src = fh.read()
        self.assertNotIn("secretflying", src)
        self.assertIsNone(re.search(r"api_key=[0-9a-f]{20,}", src), "looks like a real API key")


class TestLinkFilters(unittest.TestCase):
    def test_stops_follow_max_stops(self):
        m = load()
        m.MAX_STOPS = 2
        self.assertEqual(m.link_filters()["max_stops"], 1)
        m.MAX_STOPS = 1
        self.assertEqual(m.link_filters()["max_stops"], 0)    # nonstop only
        m.MAX_STOPS = 0
        self.assertIsNone(m.link_filters()["max_stops"])      # any number of stops

    def test_search_link_matches_dashboard(self):
        m = load()
        m.MAX_STOPS, m.MAX_FLIGHT_HOURS, m.DEAL_CHECK_MAX_LAYOVER_MIN = 2, 11, 240
        link = m.flights_search_link("SLC", "STT", "2027-01-11", "2027-01-20", 4, 507)
        self.assertIn("tfs=GiMSCjIwMjctMDEtMTEoAWDIBmoFEgNTTENyBRIDU1RUkAHwARojEgoyMDI3LTAxLTIwKAFgyAZqBRIDU1RUcgUSA1NMQ5AB8AFCBAEBAQFIAZgBAQ", link)


class TestAlertLine(unittest.TestCase):
    def test_line_is_the_lower_of_alert_price_and_drop(self):
        m = load()
        m.ALERT_MIN_DROP_PCT = 10
        m.OWN_USUAL.clear()
        m.OWN_USUAL.update({("", ""): None, ("Las Vegas", "United States"): 105,
                            ("Boise", "United States"): 300})
        self.assertEqual(m.alert_line("Las Vegas", "United States"), 94)   # 10% under $105, below $135
        self.assertEqual(m.alert_line("Boise", "United States"), m.get_threshold("Boise", "United States"))
        self.assertEqual(m.alert_line("Phoenix", "United States"), m.get_threshold("Phoenix", "United States"))
        m.ALERT_MIN_DROP_PCT = 0
        self.assertEqual(m.alert_line("Las Vegas", "United States"), m.get_threshold("Las Vegas", "United States"))


class TestBagEstimate(unittest.TestCase):
    def check(self, airline, fares, price=197):
        return {"out": {"airline": airline}, "back": {"airline": airline}, "price": price,
                "cheapest": {"price": price - 20}, "fares": fares}

    def test_allegiant_check_gets_the_estimated_bag_fee(self):
        m = load()
        c = self.check("Allegiant", [{"seller": "Allegiant", "price": 197, "bags": []},
                                      {"seller": "Expedia", "price": 197, "bags": ["No carry-on bags"]}])
        m.apply_bag_estimate(c)
        self.assertEqual((c["price"], c["cheapest"]["price"], c["bag_est"]), (282, 262, 85))
        self.assertIn("estimated bag fee", c["bags_note"])
        m.apply_bag_estimate(c)  # only once
        self.assertEqual(c["price"], 282)

    def test_frontier_fare_with_a_free_carry_on_is_left_alone(self):
        m = load()
        c = self.check("Frontier", [{"seller": "Frontier", "price": 66, "bags": []},
                                     {"seller": "Frontier", "price": 130, "bags": ["1 free carry-on"]}], 130)
        m.apply_bag_estimate(c)
        self.assertEqual(c["price"], 130)
        self.assertNotIn("bag_est", c)

    def test_stored_checks_are_fixed_once(self):
        m = load()
        conn = m.init_db(dry_run=True)
        chk = self.check("Allegiant", [{"seller": "Allegiant", "price": 120, "bags": []}], 120)
        conn.execute("INSERT INTO deal_checks (deal_key, checked_at, data) VALUES ('k', 'now', ?)", (json.dumps(chk),))
        m.fix_stored_checks(conn)
        m.fix_stored_checks(conn)
        self.assertEqual(json.loads(conn.execute("SELECT data FROM deal_checks").fetchone()[0])["price"], 205)


class TestReviewFixes(InTempDir):
    """Fixes from the Dec 22 review: partial deal checks, empty answers, the quota retry, safe status writes."""

    def put_check(self, conn, key, data, hours_ago=1):
        when = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat(timespec="seconds")
        conn.execute("INSERT OR REPLACE INTO deal_checks (deal_key, checked_at, data) VALUES (?, ?, ?)",
                     (key, when, json.dumps({**data, "checked_at": when})))
        conn.commit()

    def test_only_finished_deal_checks_are_reused(self):
        m = load()
        conn = m.init_db()
        self.put_check(conn, "done", {"status": "ok", "out": {"from": "SLC"}, "price": 300})
        self.put_check(conn, "none", {"status": "no-flights"})
        self.put_check(conn, "partial", {"status": "partial", "out": {"from": "SLC"}, "price": 300})
        self.put_check(conn, "failed", {"status": "partial", "out": {"from": "SLC"}, "error": "HTTP 429"})
        self.put_check(conn, "old", {"status": "ok", "out": {"from": "SLC"}}, hours_ago=30)
        self.assertIsNotNone(m._cached_deal_check(conn, "done"))
        self.assertIsNotNone(m._cached_deal_check(conn, "none"))
        self.assertIsNone(m._cached_deal_check(conn, "partial"))
        self.assertIsNone(m._cached_deal_check(conn, "failed"))
        self.assertIsNone(m._cached_deal_check(conn, "old"))
        conn.close()

    def test_an_answer_without_destinations_counts_as_empty_results(self):
        m = load(stub_network=False)
        m.STATUS = {"searches": {}, "feeds": {}}
        m.urlopen = lambda req, timeout=0: FakeResp(b'{"search_metadata": {"status": "Success"}}')
        with self.assertRaises(RuntimeError) as ctx:
            m.fetch_explore_deals(2)
        self.assertTrue(m.is_empty_results(ctx.exception))
        conn = m.init_db()
        self.quiet(m.safe_fetch, "SLC-Hawaii", 2, conn=conn)
        self.assertEqual(m.STATUS["searches"]["SLC-Hawaii"], {"status": "empty", "runs_in_a_row": 1})

    def test_a_deals_answer_without_deals_counts_as_empty_results(self):
        m = load()
        m.STATUS = {"searches": {}, "feeds": {}}
        m.fetch_deals = lambda departure: {"search_metadata": {"status": "Success"}}
        conn = m.init_db()
        result, _ = self.quiet(m.fetch_deal_destinations, conn)
        self.assertEqual(result, [])
        self.assertEqual(m.STATUS["searches"]["Deals"], {"status": "empty", "runs_in_a_row": 1})

    def test_status_is_written_whole_or_not_at_all(self):
        m = load()
        with open("status.json", "w") as fh:
            fh.write("old")
        m.write_text_atomic("status.json", "new")
        self.assertEqual(open("status.json").read(), "new")
        self.assertFalse(os.path.exists("status.json.tmp"))
        real_replace = os.replace
        def broken(src, dst):
            raise OSError("stopped")
        os.replace = broken
        try:
            with self.assertRaises(OSError):
                m.write_text_atomic("status.json", "half")
        finally:
            os.replace = real_replace
        self.assertEqual(open("status.json").read(), "new", "the old file is untouched")

    def test_the_quota_check_tries_twice(self):
        m = load(stub_network=False)
        m.time.sleep = lambda seconds: None
        calls = []
        def flaky(req, timeout=0):
            calls.append(1)
            if len(calls) == 1:
                raise OSError("timed out")
            return FakeResp(json.dumps({"total_searches_left": 77}).encode())
        m.urlopen = flaky
        m.CREDITS_LEFT = None
        self.quiet(m.check_quota, m.init_db())
        self.assertEqual((len(calls), m.CREDITS_LEFT), (2, 77))
        calls.clear()
        m.CREDITS_LEFT = None
        m.urlopen = lambda req, timeout=0: (_ for _ in ()).throw(OSError("down"))
        self.quiet(m.check_quota, m.init_db())
        self.assertIsNone(m.CREDITS_LEFT)


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------
class TestMexicoSearch(InTempDir):
    def env(self, start="2000-01-01"):
        self.pushes, self.calls = [], []
        m = live_module(self.pushes)
        m.AREA_SCANS = {"Mexico": {"area": "/m/0b90_r", "days": "daily", "max_hours": 11},
                        "Caribbean": {"area": "/m/0261m", "days": "daily", "max_hours": 14}}
        m.AREA_SCANS_FROM = start

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0, max_duration=None):
            self.calls.append((arrival_area_id, max_duration))
            if arrival_area_id == "/m/0b90_r":
                return [dest("Cancún", 380, "Southwest", "Mexico", code="CUN", minutes=465),
                        dest("San José del Cabo", 390, "Alaska", "Mexico", code="SJD"),
                        dest("Guadalajara", 300, "Volaris", "Mexico", code="GDL")]
            if arrival_area_id == "/m/0261m":
                return [dest("San Juan", 330, "American", "Puerto Rico", code="SJU"),
                        dest("Cancún", 380, "Southwest", "Mexico", code="CUN")]
            if arrival_area_id is None:
                return [dest("San José del Cabo", 390, "Alaska", "Mexico", code="SJD")]
            return []

        m.fetch_explore_deals = fake
        m.WARM_BEACHES_ONLY_ABROAD = True
        return m

    def test_searches_mexico_and_adds_only_new_places(self):
        m = self.env()
        _, out = self.quiet(m.run)
        self.assertIn(("/m/0b90_r", 11 * 60), self.calls)
        self.assertIn(("/m/0261m", 14 * 60), self.calls, "the Caribbean has its own 14-hour limit")
        self.assertIn("Mexico: 2 destinations not in the everywhere search.", out)
        self.assertIn("Caribbean: 1 destinations not in the everywhere search.", out)
        titles = sorted(t.split(" -> ")[1] for t, _ in self.pushes)
        self.assertEqual(titles, ["Cancún (CUN)", "San José del Cabo (SJD)", "San Juan (SJU)"],
                         "Guadalajara isn't a beach; Cancún alerts once")
        with open("status.json") as fh:
            searches = json.load(fh)["searches"]
        self.assertEqual(searches["Mexico"], {"status": "ok", "results": 3})
        self.assertEqual(searches["Caribbean"], {"status": "ok", "results": 2})
        calls = len(self.calls)
        self.quiet(m.run)
        self.assertNotIn(("/m/0b90_r", 11 * 60), self.calls[calls:], "once a day")

    def test_waits_for_its_start_date(self):
        m = self.env(start="2999-01-01")
        self.quiet(m.run)
        self.assertNotIn("/m/0b90_r", [c[0] for c in self.calls])
        with open("status.json") as fh:
            searches = json.load(fh)["searches"]
        self.assertEqual(searches["Mexico"], {"status": "starts", "from": "2999-01-01"})
        self.assertEqual(searches["Caribbean"], {"status": "starts", "from": "2999-01-01"})


class TestSlowerThanUsual(InTempDir):
    def test_notes_a_flight_much_slower_than_the_fastest_seen(self):
        pushes = []
        m = live_module(pushes)
        os.makedirs("history")
        with open("history/prices-2026-11.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["city", "country", "flight_duration_min"])
            w.writerow(["Dallas", "United States", "169"])
            w.writerow(["Las Vegas", "United States", "90"])
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0, max_duration=None: (
            [dest("Dallas", 150, "Frontier", code="DFW", minutes=658),
             dest("Las Vegas", 60, "Frontier", code="LAS", minutes=300)] if arrival_area_id is None else [])
        self.quiet(m.run)
        bodies = {t.split(" -> ")[1]: b for t, b in pushes}
        self.assertIn("Flight out about 8h slower than the fastest seen (2h 49m): likely a long layover",
                      bodies["Dallas (DFW)"])
        self.assertNotIn("slower", bodies["Las Vegas (LAS)"], "3h 30m slower: under the 4-hour line")


class TestAlertNeedsADrop(InTempDir):
    """Under the ceiling isn't enough once a place has history: it must be 10% under its usual."""

    def history(self, m, city, prices, days_ago=1, source="explore"):
        """One row per day for `city`, the newest `days_ago` days before now."""
        os.makedirs("history", exist_ok=True)
        path = "history/prices-test.csv"
        new = not os.path.exists(path)
        with open(path, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(m.HISTORY_COLUMNS)
            for i, price in enumerate(prices):
                at = datetime.now(timezone.utc) - timedelta(days=days_ago + i)
                row = {"observed_at": at.isoformat(timespec="seconds"), "scan": "direct", "city": city,
                       "country": "United States", "total_price": price, "source": source}
                w.writerow([row.get(c, "") for c in m.HISTORY_COLUMNS])

    def run_with(self, m, *fares):
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0, max_duration=None: (
            list(fares) if arrival_area_id is None else [])
        return self.quiet(m.run)[1]

    def test_everyday_price_under_the_ceiling_doesnt_alert(self):
        pushes = []
        m = live_module(pushes)
        self.history(m, "Las Vegas", [107] * 8)
        out = self.run_with(m, dest("Las Vegas", 105, code="LAS"))
        self.assertEqual(pushes, [])
        self.assertIn("Not a drop: Las Vegas $105 is under the $110 alert price but not 10% under its usual $107", out)
        with open("status.json") as fh:
            self.assertEqual(json.load(fh)["not_a_drop"], [{"city": "Las Vegas", "price": 105, "usual": 107}])

    def test_a_real_drop_alerts_and_says_how_far_under_usual(self):
        pushes = []
        m = live_module(pushes)
        self.history(m, "Las Vegas", [107] * 8)
        self.run_with(m, dest("Las Vegas", 95, code="LAS"))
        self.assertEqual(len(pushes), 1)
        self.assertIn("Usually $107", pushes[0][1])

    def test_new_places_use_the_ceiling_alone(self):
        pushes = []
        m = live_module(pushes)
        self.history(m, "Las Vegas", [107] * 6)  # 6 days: not enough for a usual price
        self.run_with(m, dest("Las Vegas", 105, code="LAS"))
        self.assertEqual(len(pushes), 1)
        self.assertNotIn("Usually", pushes[0][1])

    def test_turned_off_with_zero(self):
        pushes = []
        m = live_module(pushes)
        m.ALERT_MIN_DROP_PCT = 0
        self.history(m, "Las Vegas", [107] * 8)
        self.run_with(m, dest("Las Vegas", 105, code="LAS"))
        self.assertEqual(len(pushes), 1)

    def test_usual_ignores_today_old_days_and_one_month_rows(self):
        m = load()
        self.history(m, "Boston", [200] * 8)
        self.history(m, "Boston", [100] * 8, days_ago=0)        # today and the days before: today is skipped
        self.history(m, "Boston", [50] * 8, source="month-3")  # one-month search rows don't count
        self.history(m, "Boston", [10] * 8, days_ago=31)       # older than 30 days
        # Days 1-7 ago have 100 (cheapest that day), day 8 has 200: median 100.
        self.assertEqual(m.own_usual("Boston", "United States"), 100)
        self.assertIsNone(m.own_usual("Denver", "United States"))


class TestRecentAlerts(InTempDir):
    def test_alerts_are_listed_newest_first_with_older_ones_carried_over(self):
        conn = sqlite3.connect("deals.db")
        conn.execute("CREATE TABLE seen_deals (deal_key TEXT PRIMARY KEY, lowest_price INTEGER NOT NULL, last_alerted TEXT NOT NULL)")
        conn.executemany("INSERT INTO seen_deals VALUES (?, ?, ?)", [
            ("SLC/PVU|Las Vegas", 102, "2026-11-30T02:17:00+00:00"),
            ("SLC|Kauai|2027-01-25|2027-02-03", 351, "2026-12-03T02:17:00+00:00"),
            ("deals-scan|2026-12-04", 0, "2026-12-04T16:17:00+00:00"),
            ("rss|https://x/1", 0, "2026-12-01T16:17:00+00:00")])
        conn.commit()
        conn.close()
        pushes = []
        m = live_module(pushes)
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0, **kw: (
            [dest("Boston", 150, code="BOS")] if arrival_area_id is None else [])
        self.quiet(m.run)
        with open("status.json") as fh:
            alerts = json.load(fh)["recent_alerts"]
        self.assertEqual([a["city"] for a in alerts], ["Boston", "Kauai", "Las Vegas"])
        self.assertEqual((alerts[1]["title"], alerts[1]["price"], alerts[1]["url"]), ("$351: Kauai", 351, None))
        self.assertIn("Boston", alerts[0]["title"])
        self.assertTrue(alerts[0]["url"].startswith("https://"))
        conn = m.init_db()
        for i in range(m.ALERTS_KEEP + 5):
            m.log_alert(conn, f"t{i}", "X", 1, "u")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0], m.ALERTS_KEEP)


class TestPlaces(InTempDir):
    def test_coordinates_saved_for_the_map(self):
        pushes = []
        m = live_module(pushes)
        vegas = dest("Las Vegas", 107, code="LAS")
        vegas["gps_coordinates"] = {"latitude": 36.1699412, "longitude": -115.1398296}
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0, **kw: (
            [vegas, dest("Boston", 343, code="BOS")] if arrival_area_id is None else [])
        self.quiet(m.run)
        with open("status.json") as fh:
            places = json.load(fh)["places"]
        self.assertEqual(places, {"Las Vegas|United States": [36.17, -115.14]}, "Boston came without coordinates")


class TestMetroTwins(InTempDir):
    def test_one_alert_for_two_cities_on_the_same_flight(self):
        pushes = []
        m = live_module(pushes)
        m.fetch_explore_deals = lambda dur, departure_id=None, arrival_area_id=None, bags=0, **kw: (
            [dest("Washington, D.C.", 250, "Breeze", code="IAD", stops=0, minutes=250),
             dest("Baltimore", 250, "Breeze", code="IAD", stops=0, minutes=250),
             dest("Boston", 250, "Delta", code="BOS")] if arrival_area_id is None else [])
        self.quiet(m.run)
        titles = [t for t, *_ in pushes]
        self.assertEqual(sum("-> Washington, D.C. (IAD)" in t for t in titles), 1, titles)
        self.assertFalse(any("-> Baltimore" in t for t in titles), titles)
        self.assertEqual(sum("Boston" in t for t in titles), 1, "a different airport is its own alert")

    def test_different_prices_stay_separate(self):
        m = load()
        a, b = dest("Miami", 390, code="MIA"), dest("Fort Lauderdale", 395, code="MIA")
        self.assertEqual(m.shared_fares([a, b]), ({}, set()))
        a2 = dest("Washington, D.C.", 390, code="IAD"); b2 = dest("Baltimore", 390, code="IAD")
        self.assertEqual(m.shared_fares([a2, b2]), ({}, {id(b2)}), "no coordinates: the first one is kept")

    def test_miami_and_fort_lauderdale_keep_both_names(self):
        m = load()
        for code in ("FLL", "MIA"):
            fll = dest("Fort Lauderdale", 241, code=code) | {"gps_coordinates": {"latitude": 26.122, "longitude": -80.137}}
            mia = dest("Miami", 241, code=code) | {"gps_coordinates": {"latitude": 25.762, "longitude": -80.192}}
            self.assertEqual(m.shared_fares([fll, mia]), ({id(mia): "Miami / Fort Lauderdale"}, {id(fll)}), code)

    def test_shared_fare_is_named_for_the_city_by_the_airport(self):
        m = load()
        kenai = dest("Kenai", 465, code="ANC") | {"gps_coordinates": {"latitude": 60.555, "longitude": -151.26}}
        anchorage = dest("Anchorage", 465, code="ANC") | {"gps_coordinates": {"latitude": 61.218, "longitude": -149.9}}
        self.assertEqual(m.shared_fares([kenai, anchorage]), ({}, {id(kenai)}), "even when Kenai is listed first")
        self.assertAlmostEqual(m.airport_miles(kenai, m.airport_spots()), 61, delta=2)


class TestDataFolder(InTempDir):
    def test_real_paths_are_in_data(self):
        spec = importlib.util.spec_from_file_location("dw_paths", SCRIPT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        self.assertEqual(os.path.normpath(m.DB_PATH), os.path.join("data", "deals.db"))
        self.assertEqual(os.path.normpath(m.STATUS_PATH), os.path.join("data", "status.json"))
        self.assertEqual(os.path.normpath(m.HISTORY_DIR), os.path.join("data", "history"))
        self.assertEqual(os.path.normpath(m.PRICE_RESEARCH_PATH), os.path.join("data", "history", "price-research.csv"))

    def test_old_files_move_into_data_once(self):
        spec = importlib.util.spec_from_file_location("dw_move", SCRIPT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        sqlite3.connect("deals.db").execute("CREATE TABLE t (x)").connection.commit()
        with open("status.json", "w") as fh:
            fh.write("{}")
        os.makedirs("history")
        with open("history/prices-2026-12.csv", "w") as fh:
            fh.write("a\n")
        with redirect_stdout(io.StringIO()):
            m.move_old_data()
        self.assertTrue(os.path.exists("data/deals.db") and os.path.exists("data/status.json"))
        self.assertTrue(os.path.exists("data/history/prices-2026-12.csv"))
        self.assertFalse(any(os.path.exists(p) for p in ("deals.db", "status.json", "history")))
        # Already moved: a stray old file is left alone rather than overwriting data/.
        with open("status.json", "w") as fh:
            fh.write('{"old": 1}')
        m.move_old_data()
        with open("data/status.json") as fh:
            self.assertEqual(fh.read(), "{}")


class TestBookkeeping(InTempDir):
    def test_old_bookkeeping_is_pruned_alerts_are_kept(self):
        m = load()
        conn = m.init_db()
        old = (datetime.now(timezone.utc) - timedelta(days=50)).isoformat()
        new = datetime.now(timezone.utc).isoformat()
        rows = [("deals-scan|2026-10-01", old), ("hub-scan|2026-10-01", old), ("error|2026-10-01|abc", old),
                ("rss|https://x/old", old), ("deal-credits|until-2026-10-27", old),
                ("deals-scan|2026-12-05", new), ("deal-credits|until-2026-12-27", new),
                ("SLC/PVU|Las Vegas", old), ("SLC/PVU|Dallas|2027-01-23|2027-01-30", old),
                ("empty|general", old)]
        conn.executemany("INSERT INTO seen_deals VALUES (?, 1, ?)", rows)
        conn.commit()
        self.assertEqual(m.prune_bookkeeping(conn), 5)
        left = sorted(k for (k,) in conn.execute("SELECT deal_key FROM seen_deals"))
        self.assertEqual(left, ["SLC/PVU|Dallas|2027-01-23|2027-01-30", "SLC/PVU|Las Vegas",
                                "deal-credits|until-2026-12-27", "deals-scan|2026-12-05", "empty|general"])


class TestMonthSearch(InTempDir):
    def env(self, hour):
        self.pushes, self.calls = [], []
        m = live_module(self.pushes)
        m.MONTH_SCAN_DAYS = "daily"

        class FakeNow(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 8, hour, 17, tzinfo=tz or timezone.utc)

        m.datetime = FakeNow

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0, max_duration=None, month=0):
            self.calls.append((arrival_area_id, month))
            if arrival_area_id is None and month:
                return [dest("Las Vegas", 183, "Breeze", code="LAS", start="2027-04-11", end="2027-04-20")]
            if arrival_area_id is None:
                return [dest("Las Vegas", 107, "Frontier", code="LAS")]
            return []

        m.fetch_explore_deals = fake
        return m

    def test_monthly_credits_count_region_searches_only_once_started(self):
        m = load()
        m.TRIP_DURATIONS, m.DEALS_SCAN_DAYS = [2], "Mon,Wed,Fri"
        m.HAWAII_ONCE_A_DAY = False
        m.MONTH_SCAN_DAYS, m.MONTH_SCAN_DAILY_FROM = "Tue,Wed,Thu", "2026-12-27"
        m.AREA_SCANS = {"Mexico": {"area": "/m/0b90_r", "days": "Mon,Wed,Fri", "max_hours": 11},
                        "Caribbean": {"area": "/m/0261m", "days": "Tue", "max_hours": 14},
                        "Alaska": {"area": "/m/0hjy", "days": "Thu", "max_hours": 11}}
        m.AREA_SCANS_FROM = "2026-12-27"

        def on(day):
            class FakeNow(datetime):
                @classmethod
                def now(cls, tz=None):
                    return datetime(2026, 12, day, 12, 0, tzinfo=tz or timezone.utc)
            m.datetime = FakeNow
            return m.monthly_scan_credits()

        # 28 everywhere + Hawaii, 3 Deals and 3 one-month searches a week = 34 -> ~146 a month
        self.assertEqual(on(26), round(34 * 30 / 7))
        # From Dec 27: + 5 region searches and the one-month search every evening = 43 -> ~184
        self.assertEqual(on(27), round(43 * 30 / 7))

    def test_months_two_to_six_ahead(self):
        m = load()
        months = {m.month_to_scan(date(2026, 12, 1) + timedelta(days=i)) for i in range(4)}
        self.assertEqual(months, {2, 3, 4, 5})  # never 6 ahead: Explore answered HTTP 400 for June on Dec 9
        self.assertEqual({m.month_to_scan(date(2027, 10, 1) + timedelta(days=i)) for i in range(4)}, {12, 1, 2, 3})

    def test_evening_only_once_a_day_logged_but_not_the_latest_fare(self):
        m = self.env(hour=9)
        self.quiet(m.run)
        self.assertEqual([c for c in self.calls if c[1]], [], "not on the morning run")
        with open("status.json") as fh:
            self.assertEqual(json.load(fh)["searches"]["Month"], {"status": "evenings"})
        m = self.env(hour=19)
        _, out = self.quiet(m.run)
        month = m.month_to_scan(date(2026, 12, 8))
        self.assertIn((None, month), self.calls)
        with open("status.json") as fh:
            self.assertEqual(json.load(fh)["searches"]["Month"], {"status": "ok", "results": 1, "month": month})
        with open(glob.glob("history/prices-*.csv")[0], newline="") as fh:
            sources = [r["source"] for r in csv.DictReader(fh) if r["city"] == "Las Vegas"]
        self.assertIn(f"month-{month}", sources)
        calls = len(self.calls)
        self.quiet(m.run)
        self.assertNotIn((None, month), self.calls[calls:], "once a day")
        with open("status.json") as fh:
            self.assertEqual(json.load(fh)["searches"]["Month"], {"status": "skipped"})

    def test_schedule_in_status(self):
        m = load()
        m.MONTH_SCAN_DAYS, m.DEALS_SCAN_DAYS = "Tue,Wed,Thu", "Mon,Wed,Fri"
        m.AREA_SCANS = {"Caribbean": {"area": "/m/0261m", "days": "Tue", "max_hours": 14}}
        sched = m.search_schedule()
        self.assertEqual(sched["general"]["days"], m.WEEKDAYS)
        self.assertEqual(sched["Month"], {"days": ["Tue", "Wed", "Thu"], "daily_from": m.MONTH_SCAN_DAILY_FROM, "evenings": True})
        self.assertEqual(sched["Caribbean"], {"days": ["Tue"], "from": m.AREA_SCANS_FROM, "once": True})
        self.assertTrue(sched["Deals"]["trial"])
        m.DEALS_SCAN_DAYS = ""
        self.assertNotIn("Deals", m.search_schedule(), "a search that's turned off isn't listed")

    def test_extra_runs_search_more_months_until_all_five_are_covered(self):
        m = self.env(hour=9)
        m.MONTH_SCAN_DAYS, m.MONTH_SCAN_DAILY_FROM = "Wed", "2099-01-01"
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-08", "2027-01-08"
        for _ in range(7):
            self.quiet(m.run)
        months = [c[1] for c in self.calls if c[1]]
        self.assertEqual(len(months), 4, "at most MONTH_SCAN_PER_DAY a day")
        self.assertEqual(len(set(months)), 4, "a different month each time")
        # the month numbers are 2 to 5 months after December: Feb to May
        self.assertEqual(set(months), {2, 3, 4, 5})

    def test_extra_month_searches_stop_when_credits_run_low(self):
        m = self.env(hour=9)
        m.MONTH_SCAN_DAYS, m.MONTH_SCAN_DAILY_FROM = "Wed", "2099-01-01"
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-08", "2027-01-08"
        self.quiet(m.run)
        m.CREDITS_LEFT = m.MONTH_EXTRA_MIN_CREDITS - 1
        self.quiet(m.run)
        self.assertEqual(len([c for c in self.calls if c[1]]), 1)

    def test_month_index_covers_every_month_in_a_day(self):
        m = load()
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2000-01-01", "2999-01-01"
        for day in (date(2026, 12, 9), date(2026, 12, 10)):
            self.assertEqual({m.month_to_scan(day, index=i) for i in range(4)}, {2, 3, 4, 5})
            self.assertNotIn(6, {m.month_to_scan(day, index=i) for i in range(8)})

    def test_twice_daily_runs_every_search_on_both_runs(self):
        m = self.env(hour=9)
        m.MONTH_SCAN_DAYS, m.MONTH_SCAN_DAILY_FROM = "Wed", "2099-01-01"  # off-day today, Tuesday
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-08", "2027-01-08"
        m.MONTH_SCAN_EXTRA = False
        self.quiet(m.run)
        morning = [c[1] for c in self.calls if c[1]]
        self.assertEqual(len(morning), 1, "the one-month search runs on the morning run too")
        self.quiet(m.run)
        self.assertEqual(len([c for c in self.calls if c[1]]), 1, "but only once per run")
        m = self.env(hour=19)
        m.MONTH_SCAN_DAYS, m.MONTH_SCAN_DAILY_FROM = "Wed", "2099-01-01"
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-08", "2027-01-08"
        m.MONTH_SCAN_EXTRA = False
        self.quiet(m.run)
        evening = [c[1] for c in self.calls if c[1]]
        self.assertEqual(len(evening), 1)
        self.assertNotEqual(evening[0], morning[0], "the evening run takes another month")

    def test_twice_daily_starts_region_searches_before_their_start_date(self):
        m = self.env(hour=9)
        m.AREA_SCANS_FROM = "2026-12-27"  # still in the future
        m.AREA_SCANS = {"Mexico": {"area": "/m/0b90_r", "days": "Mon", "max_hours": 11}}  # a Monday-only search; today is Tuesday
        self.assertFalse(m.area_scans_started())
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-08", "2027-01-08"
        self.assertTrue(m.area_scans_started())
        self.quiet(m.run)
        self.assertIn(("/m/0b90_r", 0), self.calls, "Mexico ran although it's not a Monday")

    def test_twice_daily_ends_on_the_renewal_date(self):
        m = self.env(hour=19)
        m.MONTH_SCAN_DAYS, m.MONTH_SCAN_DAILY_FROM = "Wed", "2099-01-01"
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-01", "2026-12-08"  # ends today
        self.assertFalse(m.twice_daily_on())
        self.quiet(m.run)
        self.assertEqual([c for c in self.calls if c[1]], [], "back to the normal days (Wed only)")

    def test_twice_daily_credits_and_schedule(self):
        m = load()
        m.TRIP_DURATIONS, m.DEALS_SCAN_DAYS, m.MONTH_SCAN_DAYS = [2], "Mon,Wed,Fri", "Tue,Wed,Thu"
        m.AREA_SCANS = {"Mexico": {"area": "/m/0b90_r", "days": "Mon,Wed,Fri", "max_hours": 11},
                        "Caribbean": {"area": "/m/0261m", "days": "Tue", "max_hours": 14},
                        "Alaska": {"area": "/m/0hjy", "days": "Thu", "max_hours": 11}}
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-08", "2027-01-08"

        class FakeNow(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 8, 12, 0, tzinfo=tz or timezone.utc)
        m.datetime = FakeNow
        m.PVU_SEARCH = True
        self.assertEqual(m.monthly_scan_credits(), 8 * 2 * 30, "7 searches a run plus the Provo-only search")
        m.PVU_SEARCH = False
        self.assertEqual(m.monthly_scan_credits(), 7 * 2 * 30)
        m.PVU_SEARCH = True
        sched = m.search_schedule()
        for name in ("Month", "Deals", "Mexico", "Caribbean", "Alaska"):
            self.assertEqual(sched[name]["days"], m.WEEKDAYS)
            self.assertEqual(sched[name]["twice_until"], "2027-01-08")
        self.assertNotIn("once", sched["Mexico"])

    def test_twice_daily_raises_the_deal_check_budget(self):
        m = load()
        m.DEAL_CHECK_BUDGET, m.DEAL_CHECK_BUDGET_TWICE_DAILY = 30, 100
        self.assertEqual(m.deal_check_budget(), 30)
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2000-01-01", "2999-01-01"
        self.assertEqual(m.deal_check_budget(), 100)

    def test_hawaii_runs_once_a_day_outside_twice_daily_mode(self):
        m = self.env(hour=8)
        m.HAWAII_ONCE_A_DAY = True
        hawaii, works = [], {"on": False}

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0, **kw):
            if arrival_area_id == "/m/03gh4":
                hawaii.append(departure_id)
                if not works["on"]:
                    raise RuntimeError("timed out")
                return [dest("Honolulu", 500, "Alaska", code="HNL")]
            return [dest("Las Vegas", 107, "Frontier", code="LAS")]

        m.fetch_explore_deals = fake
        self.quiet(m.run)
        works["on"] = True
        tries = len(hawaii)
        self.quiet(m.run)
        self.assertEqual(len(hawaii), tries + 1, "a failed search is tried again on the next run")
        _, out = self.quiet(m.run)
        self.assertEqual(len(hawaii), tries + 1)
        self.assertIn("Hawaii search skipped: already ran today.", out)
        with open("status.json") as fh:
            status = json.load(fh)
        self.assertEqual(status["searches"]["SLC-Hawaii"]["status"], "skipped")
        self.assertTrue(status["schedule"]["SLC-Hawaii"]["once"])
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-08", "2027-01-08"
        self.quiet(m.run)
        self.quiet(m.run)
        self.assertEqual(len(hawaii), tries + 3, "every run in twice-daily mode")

    def test_pvu_search_is_data_only_and_follows_twice_daily_mode(self):
        m = self.env(hour=9)
        m.PVU_SEARCH = True
        m.PVU_SEARCH_PATH = os.path.join("history", "pvu-search.csv")
        seen = []

        def fake(dur, departure_id=None, arrival_area_id=None, bags=0, **kw):
            seen.append(departure_id)
            if departure_id == "PVU":
                return [dest("Las Vegas", 140, "Breeze", code="LAS"), dest("Moab", 90, "Breeze", code="CNY")]
            return [dest("Las Vegas", 107, "Frontier", code="LAS")]

        m.fetch_explore_deals = fake
        self.quiet(m.run)
        self.assertNotIn("PVU", seen, "off outside twice-daily mode")
        m.TWICE_DAILY_FROM, m.TWICE_DAILY_UNTIL = "2026-12-08", "2027-01-08"
        _, out = self.quiet(m.run)
        self.assertIn("PVU", seen)
        self.assertIn("PVU only: 2 priced destinations; 0 as cheap as the SLC/PVU search, 0 within $30 of it.", out)
        with open(m.PVU_SEARCH_PATH, newline="") as fh:
            rows = list(csv.DictReader(fh))
        las = next(r for r in rows if r["city"] == "Las Vegas")
        self.assertEqual((las["pvu_price"], las["combined_price"], las["combined_airline"]), ("140", "107", "Frontier"))
        self.assertEqual(next(r for r in rows if r["city"] == "Moab")["combined_price"], "")
        with open("status.json") as fh:
            status = json.load(fh)
        self.assertEqual(status["searches"]["PVU"]["status"], "ok")
        self.assertEqual(status["schedule"]["PVU"]["twice_until"], "2027-01-08")

    def test_calendar_sweep(self):
        m = live_module([])
        m.CALENDAR_SWEEP = {"STT": "Saint Thomas", "SJU": "San Juan"}
        urls = []

        def fake_open(req, timeout=0):
            urls.append(req.full_url)
            if "arrival_id=SJU" in req.full_url:
                return FakeResp(json.dumps({"error": "Google hasn't returned any results for this query."}).encode())
            return FakeResp(json.dumps({"prices": [
                {"outbound_date": "2027-02-01", "return_date": "2027-02-08", "price": 560, "low_price": True},
                {"outbound_date": "2027-05-10", "return_date": "2027-05-17", "price": 640}]}).encode())

        m.urlopen = fake_open
        m.SERPAPI_KEY = "secret-key"
        sys.argv = ["deal_watcher.py", "--calendar-sweep"]
        rc, out = self.quiet(m.main)
        self.assertEqual(rc, 1, "the failed destination is reported")
        self.assertIn("arrival_id=STT", urls[0])
        self.assertIn("round_trip_days=7", urls[0])
        self.assertIn("stops=2", urls[0])
        self.assertIn("STT Saint Thomas: 2 days, cheapest $560 (2027-02-01), median $640, 1 low-price days", out)
        with open(m.CALENDAR_SWEEP_PATH, newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual([(r["airport"], r["outbound_date"], r["price"], r["low_price"]) for r in rows],
                         [("STT", "2027-02-01", "560", "1"), ("STT", "2027-05-10", "640", "0")])
        self.assertNotIn("secret-key", open(m.CALENDAR_SWEEP_PATH).read())

    def test_not_a_month_search_day(self):
        m = self.env(hour=19)
        m.MONTH_SCAN_DAYS, m.MONTH_SCAN_DAILY_FROM = "Wed", "2099-01-01"  # Dec 8, 2026 is a Tuesday
        self.quiet(m.run)
        self.assertEqual([c for c in self.calls if c[1]], [])
        with open("status.json") as fh:
            self.assertEqual(json.load(fh)["searches"]["Month"], {"status": "off-day"})
