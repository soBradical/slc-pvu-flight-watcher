import argparse
import base64
import csv
import collections
import glob
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

SERPAPI_KEY = os.environ.get("SERPAPI_KEY", "")
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "")
# Optional: a GroupMe bot that also posts each fare alert to a group. No ID, no posts.
GROUPME_BOT_ID = os.environ.get("GROUPME_BOT_ID", "").strip()

# Set by --dry-run / --fixture: alerts are printed instead of pushed and the
# database on disk is never modified.
DRY_RUN = False
# Problems found during this run; reported in one push at the end.
ERRORS: list[str] = []
# SerpAPI credits left, as last reported by the (free) Account API; None if unknown.
CREDITS_LEFT: int | None = None
# False when running from a fixture: no live lookups are made.
ALLOW_LOOKUPS = True
# From the free Account API: the plan's monthly allowance, usage and next reset date.
PLAN: dict = {}
# What happened this run, saved to status.json for the dashboard.
STATUS: dict = {"searches": {}, "feeds": {}}

# === 1. SEARCH SETTINGS ===
DEPARTURE_AIRPORTS = "SLC,PVU"
# Airlines that fly from Provo (checked Dec 5, 2026: Wikipedia's PVU table, SLC's airline list).
# Allegiant and Breeze fly only from PVU, American from both; every other airline only from SLC.
# Explore doesn't say which airport a SLC,PVU fare leaves from, so the airline decides the label.
# Update this if an airline starts or stops flying from Provo.
PVU_AIRLINES = {"allegiant": "PVU", "breeze": "PVU", "american": "SLC/PVU"}
ADULTS = 1                    # Searches and ceilings are per person
FAMILY_SIZE = 4               # Only used for the "family of N" estimate line in alerts
MAX_STOPS = 2                 # 1 = nonstop only, 2 = up to 1 stop, 0 = any stops
TRIP_DURATIONS = [2]          # 2 = 1 week (6-8 days)
MAX_FLIGHT_HOURS = 11         # Longest flight out (layovers included) the searches accept. Explore then returns the
                              # cheapest fare within it, not a 26-hour overnight layover that is $10 cheaper.
                              # It limits the flight out only; deal checks pick a sensible flight back.
DEALS_MAX_FLIGHT_HOURS = 16   # The same for the Deals search, which covers the Caribbean and the South Pacific
# Deals is searched without its one-week and stops filters (trial from Dec 4, 2026: with them
# it returned only US cities and no usual prices). The watcher keeps only these trips:
DEALS_MIN_NIGHTS = 5
DEALS_MAX_NIGHTS = 10
MAX_DOMESTIC_HOURS = MAX_FLIGHT_HOURS  # Backstop: never alert on a longer US flight

# === 2. REGIONAL ROUND-TRIP PRICE CEILINGS (USD, CARRY-ON INCLUDED) ===
# Set Nov 29, 2026 from Google's typical price range (Price research, Mar 2-9, 2027) plus the
# carry-on fee: about the cheapest 20% of fares. See CHANGELOG.md for the evidence.
WEST_COAST_MAX = 135          # California, Oregon and Washington (Seattle, Portland, San Francisco, Los Angeles...)
MOUNTAIN_DESERT_MAX = 135     # Las Vegas, Phoenix, Denver, Albuquerque, Boise, Montana, Wyoming...
CENTRAL_US_MAX = 195          # Rest of the mainland west of the Mississippi (Texas, Midwest, Plains)
EASTERN_US_MAX = 270          # East of the Mississippi, except Florida & Gulf (Atlanta, Chicago, New York...)
FLORIDA_GULF_MAX = 290        # Florida & Gulf Coast beach airports
ALASKA_MAX = 430              # Anchorage, Juneau and the other Alaska airports
PR_USVI_MAX = 430             # Puerto Rico and the US Virgin Islands
HAWAII_MAX = 400              # Direct SLC/PVU -> Hawaii ceiling
# Ceilings for single cities, which replace their group's ceiling (US cities only). Set Dec 8, 2026
# from Google's typical low price for each airport plus the carry-on fee (Price research, Mar 2-9,
# 2027; New Orleans, Fort Lauderdale and Pensacola set lower than that on purpose). The group
# ceilings above fit most of their cities, but these differ: Dallas's typical low plus carry-on
# is $190, Houston's $255. The list can grow as more cities are researched. {} turns it off.
CITY_CEILINGS = {
    "Seattle": 195, "San Diego": 215, "San Francisco": 215, "Portland": 235,   # West Coast: $135
    "Austin": 255, "Houston": 255, "Minneapolis": 235,                         # Central US: $195
    "New Orleans": 300,                                                        # Central US: $195
    "Fort Lauderdale": 300, "Pensacola": 300,                                  # Florida & Gulf: $290
}
SEARCH_BAGS = 1               # Carry-on bags priced into every search (SerpAPI `bags`). Prices then already
                              # include the carry-on fee and CARRY_ON_FEES_RT is not added. 0 = base fares +
                              # the estimated fees below.
CREDIT_RESERVE = 20           # Deal checks are skipped if they would leave fewer than this many credits
MEXICO_BEACH_MAX = 400        # Mexico (only the beach towns alert: Cancún, Los Cabos, Puerto Vallarta...)
CARIBBEAN_MAX = 500           # Caribbean islands and Central America
CANADA_MAX = 340              # Canada (watched through ALSO_WATCHED_ABROAD)
EUROPE_SA_MAX = 580           # Europe & South America
LONG_HAUL_PACIFIC_MAX = 750   # Asia, Australia, New Zealand, Middle East, Africa
RE_ALERT_DROP = 25            # Re-alert only if an already-seen fare drops $25+
# A fare under its ceiling alerts only if it's also this far under the destination's usual price
# (from our own price history), so places that are always about that cheap (Las Vegas ~$107,
# Philadelphia $249) don't alert at their everyday price. 0 turns this off. Destinations with
# less than USUAL_MIN_DAYS days of history use the ceiling alone. Same rule as the dashboard.
ALERT_MIN_DROP_PCT = 10
USUAL_DAYS = 30               # "Usual" = median of the cheapest fare per day over the 30 days before today
USUAL_MIN_DAYS = 7            # ...with at least this many days of data
RE_ALERT_AFTER_DAYS = 14      # ...or, after this many days, if it's back at (or under) the last alert's price
RE_ALERT_ANY_DAYS = 30        # ...or, after this many days, at any price that passes the alert rules, so one very low
                              # price doesn't keep a place quiet for months. 0 turns this off.
LOW_QUOTA_WARN = 20           # Push a warning (once a month) when SerpAPI credits left drop below this
CARRY_ON_RETRY_DAYS = 1       # If the everywhere search can't price a carry-on, use fee estimates this many days
# Which Utah weekdays the occasional searches run, on that day's first run (1 credit each).
# Use day names like "Tue" or "Mon,Wed,Fri", "daily" for every day, or "" to turn one off.
# There's no reliable "best day": airlines often launch sales early in the week, so Tuesday
# is a reasonable pick, but prices change every day.
# Region searches (1 credit each): Explore searched for one region, the way the Hawaii search
# works. The everywhere search rarely or never returns these places (Cancún, Puerto Vallarta,
# San Juan, St. Thomas, Anchorage). Each has its own days and flight-out limit; a search's
# results only add places the everywhere search didn't return. "" days turns one off.
AREA_SCANS = {
    "Mexico": {"area": "/m/0b90_r", "days": "Tue,Sat", "max_hours": 11},      # beach towns 5-9h with a stop
    "Caribbean": {"area": "/m/0261m", "days": "Mon,Wed,Fri", "max_hours": 14},  # islands 8-11h+ with a stop
    "Alaska": {"area": "/m/0hjy", "days": "Thu", "max_hours": 11},
}
HAWAII_ONCE_A_DAY = True          # Hawaii search on the day's first run only (30 credits a month instead of 60). Twice-daily
                                  # mode searches it on every run. False = every run.
AREA_SCANS_FROM = "2026-12-27"    # They start when SerpAPI credits renew (not enough to spare before then)
# Twice-daily mode, for a month on the paid plan (1,000 searches until it renews Jan 8, 2027): the
# region, one-month and Deals searches all run every day on both runs (morning and evening). On
# TWICE_DAILY_UNTIL the schedule falls back to the settings around it (the free plan's). "" turns it off.
TWICE_DAILY_FROM = "2026-12-08"
TWICE_DAILY_UNTIL = "2027-01-08"
PLAN_RENEWS_FALLBACK = "2027-01-08"   # The paid plan is cancelled, so SerpAPI no longer gives a renewal date; until this day the
                                      # watcher uses it for the billing period. "" turns it off.
MONTH_SCAN_DAYS = "Tue,Wed,Thu"   # Evening runs: one extra everywhere search for a single month (1 credit).
MONTH_SCAN_DAILY_FROM = "2026-12-27"  # ...every evening from when credits renew.
MONTH_SCAN_EXTRA = True           # Twice-daily mode: every extra run of the day (cron-job.org) also searches one more month ahead
                                  # (1 credit), up to MONTH_SCAN_PER_DAY a day, so all four months (2 to 5 ahead) get searched daily.
MONTH_SCAN_PER_DAY = 4
MONTH_AHEAD = (2, 5)              # Months ahead the one-month search takes turns over. Explore rejected 6 ahead (HTTP 400, Dec 9).
MONTH_EXTRA_MIN_CREDITS = 200     # ...and only while at least this many credits are left.
# The normal search picks each destination's cheapest dates in the next 6 months, which in the
# first week was January or February for 55 of 60 places; this one rotates through the months
# after that (2-5 months ahead), so later trips and shoulder seasons get prices too.
SLOW_EXTRA_MIN = 240              # A flight out this much slower than the fastest seen for that city is noted
                                  # as a likely long layover (Explore doesn't say how long layovers are)
DEALS_SCAN_DAYS = "Mon,Wed,Fri"  # Google Flights Deals search
LINK_SLACK_MIN = 180          # extra flight-length room for the flight back in Google Flights links
DEALS_DEPARTURE = "SLC"       # Deals finds nothing when given two airports, so it searches from SLC only
DEAL_CHECK_BUDGET = 40        # SerpAPI credits per billing period for checking alerted fares (3 per deal)
DEAL_CHECK_BUDGET_TWICE_DAILY = 60   # ...while twice-daily mode is on (was 100). Kept below the credits left to spare until Jan 8, so deal checks can't use up the scheduled scans' credits
DEAL_CHECK_MAX_LAYOVER_MIN = 240  # A deal check prefers flights with no layover longer than this (or overnight)
EXCEPTIONAL_DISCOUNT_PCT = 65 # A Deals fare this far below Google's usual price alerts even over its ceiling
EMPTY_RESULTS_ALERT_RUNS = 3  # SerpAPI "Empty results" is usually a passing hiccup: only a warning until a
                              # search has come back empty this many runs in a row (about 1.5 days)
RSS_FAIL_ALERT_RUNS = 6       # A feed that fails this many runs in a row (~3 days) triggers one error push

# === 3. ROUND-TRIP OVERHEAD CARRY-ON FEE SURCHARGES (USD) ===
# Used only when a search can't price the carry-on itself (SEARCH_BAGS = 0, or the fallback).
# Checked November 2026. Fees vary by route and date, so these are typical round-trip amounts.
CARRY_ON_FEES_RT = {
    "frontier": 80,           # Bags test: +$64 to +$80 round trip on 12 routes (median +$80)
    "breeze": 90,             # Bags test: +$90 round trip on 3 routes (Nice fare has no carry-on)
    "allegiant": 90,          # Allegiant lists $10-$75 per flight; about $45 each way when added at booking
}
# Spirit stopped flying in 2026, and JetBlue Blue Basic has included a carry-on since September 2024.
UNITED_NA_CARRY_ON_RT = 45    # United Basic Economy allows no carry-on in the US; this is the typical extra
                              # for a fare that includes one (bags test: +$4 and +$42)

# === 4. FREE MISTAKE-FARE RSS FEEDS (0 SERPAPI CREDITS) ===
RSS_FEEDS = [
    ("The Flight Deal", "https://www.theflightdeal.com/feed/"),
]
RSS_ORIGIN_PATTERN = re.compile(r"\b(SLC|Salt Lake|PVU|Provo)\b", re.IGNORECASE)

FLORIDA_GULF_CITIES = {
    "Orlando", "Sanford", "Tampa", "St. Petersburg", "Clearwater",
    "Miami", "Fort Lauderdale", "Fort Myers", "Sarasota", "Bradenton",
    "Pensacola", "Panama City", "Fort Walton Beach", "Destin", "Valparaiso",
    "West Palm Beach", "Key West", "Jacksonville", "Daytona Beach",
    "Melbourne", "Punta Gorda", "Vero Beach", "Gulfport", "Biloxi", "Mobile"
}

# All the western cities. WEST_COAST_CITIES (below) are split out of it; the rest are Mountain & Desert.
SHORT_HAUL_WEST_CITIES = {
    "Las Vegas", "Phoenix", "Denver", "Los Angeles", "San Diego",
    "Burbank", "Santa Ana", "Ontario", "Long Beach", "San Francisco",
    "Oakland", "San Jose", "Sacramento", "Seattle", "Portland",
    "Boise", "Reno", "Spokane", "Palm Springs", "Tucson", "Albuquerque",
    # Smaller western airports (added Nov 30, 2026: they were getting the Central US ceiling)
    "Santa Rosa", "Monterey", "Fresno", "Bakersfield", "Santa Barbara", "San Luis Obispo",
    "Redding", "Arcata", "Mammoth Lakes", "Eugene", "Medford", "Redmond", "Bend", "Bellingham",
    "Pasco", "Wenatchee", "Yakima", "Walla Walla", "Pullman", "Lewiston", "Idaho Falls",
    "Twin Falls", "Pocatello", "Sun Valley", "Hailey", "Missoula", "Bozeman", "Kalispell",
    "Helena", "Butte", "Great Falls", "Billings", "Jackson", "Cody", "Casper", "Sheridan",
    "Rock Springs", "Laramie", "Cheyenne", "Elko", "Grand Junction", "Aspen", "Vail", "Eagle",
    "Steamboat Springs", "Hayden", "Montrose", "Gunnison", "Durango", "Telluride",
    "Colorado Springs", "Flagstaff", "Prescott", "Yuma", "Mesa", "Sedona", "Santa Fe",
}

# Small airports you're not interested in (Dec 4, 2026): logged, never alert ("Not watched").
NOT_WATCHED_CITIES = {
    "Lanai", "Ho'olehua", "Hana",                                         # $800+ commuter flights
    "Elko", "Twin Falls", "Idaho Falls", "Pocatello", "Grand Junction",   # Regional hops
}

# Utah destinations are close enough to drive, so they never alert ("Not watched").
UTAH_CITIES = {
    "Salt Lake City", "Provo", "Ogden", "Logan", "St. George", "Saint George", "Cedar City",
    "Moab", "Vernal", "Canyonlands", "Kanab", "Bryce Canyon",
}

ALASKA_CITIES = {
    "Anchorage", "Fairbanks", "Juneau", "Ketchikan", "Sitka",
    # Smaller Alaska airports the Alaska search may return (Explore only says "United States")
    "Kodiak", "Homer", "Kenai", "Valdez", "Cordova", "Seward", "Talkeetna", "Denali", "Skagway",
    "Haines", "Gustavus", "Petersburg", "Wrangell", "Yakutat", "King Salmon", "Dillingham",
    "Bethel", "Nome", "Kotzebue", "Utqiagvik", "Barrow", "Deadhorse", "Prudhoe Bay",
    "Unalaska", "Dutch Harbor", "Aniak", "Galena", "McGrath",
}

PR_USVI_CITIES = {
    "San Juan", "Aguadilla", "Ponce", "Charlotte Amalie", "Christiansted",
    "Saint Croix", "St. Croix", "Saint Thomas", "St. Thomas", "Saint John", "St. John"
}

# California, Oregon and Washington. Cities in SHORT_HAUL_WEST_CITIES that aren't here are
# Mountain & Desert (Las Vegas, Phoenix, Denver, Boise, Reno, Montana, Wyoming, Colorado...).
WEST_COAST_CITIES = {
    "Los Angeles", "San Diego", "Burbank", "Santa Ana", "Ontario", "Long Beach", "San Francisco",
    "Oakland", "San Jose", "Sacramento", "Seattle", "Portland", "Spokane", "Santa Rosa", "Monterey",
    "Fresno", "Bakersfield", "Santa Barbara", "San Luis Obispo", "Redding", "Arcata", "Mammoth Lakes",
    "Eugene", "Medford", "Redmond", "Bend", "Bellingham", "Pasco", "Wenatchee", "Yakima",
    "Walla Walla", "Pullman",
}

# East of the Mississippi (Florida & Gulf cities have their own list). Ambiguous names
# like Jackson (usually Jackson Hole from Utah) or Columbia are left to Central US.
EASTERN_US_CITIES = {
    "Atlanta", "Savannah", "Augusta", "Columbus", "Macon", "Birmingham", "Huntsville", "Montgomery",
    "Nashville", "Memphis", "Knoxville", "Chattanooga", "Tri-Cities", "Louisville", "Lexington",
    "Charlotte", "Raleigh", "Asheville", "Greensboro", "Wilmington", "Charleston", "Greenville",
    "Myrtle Beach", "Hilton Head", "Richmond", "Norfolk", "Roanoke", "Washington, D.C.", "Washington",
    "Baltimore", "Philadelphia", "Pittsburgh", "Harrisburg", "Allentown", "New York", "Newark",
    "Albany", "Buffalo", "Rochester", "Syracuse", "Ithaca", "Boston", "Providence", "Hartford",
    "Burlington", "Manchester", "Bangor", "Chicago", "Milwaukee", "Madison",
    "Green Bay", "Detroit", "Grand Rapids", "Lansing", "Traverse City", "Indianapolis", "Cincinnati",
    "Cleveland", "Dayton", "Akron", "Toledo", "Fort Wayne", "South Bend", "Atlantic City",
}

HAWAII_CITIES = {
    "Honolulu", "Oahu", "Kahului", "Maui", "Kailua-Kona", "Kona",
    "Big Island", "Lihue", "Kauai", "Hilo", "Kapalua", "Waimea", "Lanai City",
    "Lanai", "Hana", "Ho'olehua", "Molokai", "Kaunakakai"
}

# Warm-beach places abroad (Caribbean, Central America, South Pacific). With
# WARM_BEACHES_ONLY_ABROAD, these and the Mexican beach towns below are the only
# international destinations that alert; everything abroad is still logged.
WARM_BEACHES_ONLY_ABROAD = True
ALSO_WATCHED_ABROAD = {"Canada"}  # Not beaches, but watched anyway (ceiling CANADA_MAX). Empty set = beaches only.
CARIBBEAN_CENTRAL_AMERICA = {
    "Bahamas", "The Bahamas", "Jamaica", "Dominican Republic", "Puerto Rico", "U.S. Virgin Islands",
    "British Virgin Islands", "Cayman Islands", "Turks and Caicos", "Turks and Caicos Islands",
    "Aruba", "Curaçao", "Curacao", "Bonaire", "Caribbean Netherlands", "Sint Maarten",
    "Saint Martin", "Anguilla", "Antigua and Barbuda", "Saint Kitts and Nevis", "St. Kitts and Nevis",
    "Montserrat", "Guadeloupe", "Martinique", "Dominica", "Saint Lucia", "St. Lucia",
    "Saint Vincent and the Grenadines", "St. Vincent and the Grenadines", "Grenada", "Barbados",
    "Trinidad and Tobago", "Bermuda", "Belize", "Costa Rica", "Honduras", "Panama", "Nicaragua",
    "El Salvador",
}
SOUTH_PACIFIC = {"Fiji", "French Polynesia", "Cook Islands", "Samoa", "Tonga", "Vanuatu", "Guam"}
WARM_BEACH_COUNTRIES = CARIBBEAN_CENTRAL_AMERICA | SOUTH_PACIFIC
MEXICO_BEACH_CITIES = {
    "Cancún", "Cancun", "San José del Cabo", "San Jose del Cabo", "Cabo San Lucas", "Los Cabos",
    "Puerto Vallarta", "Nuevo Vallarta", "Mazatlán", "Mazatlan", "Cozumel", "Huatulco",
    "Ixtapa", "Zihuatanejo", "Acapulco", "Loreto", "La Paz", "Manzanillo", "Tulum",
    "Puerto Escondido", "Playa del Carmen",
}

EUROPE_SA_COUNTRIES = {
    "United Kingdom", "France", "Germany", "Italy", "Spain", "Netherlands",
    "Ireland", "Portugal", "Switzerland", "Austria", "Belgium", "Denmark",
    "Sweden", "Norway", "Finland", "Iceland", "Greece", "Poland", "Czechia",
    "Hungary", "Croatia", "Scotland", "Colombia", "Peru", "Ecuador",
    "Brazil", "Argentina", "Chile"
}

US_TERRITORIES = {"Puerto Rico", "U.S. Virgin Islands"}

# Everything the watcher writes lives in data/ (the workflow commits it after each run).
DATA_DIR = "data"
DB_PATH = os.path.join(DATA_DIR, "deals.db")
UTAH_TIME = timezone(timedelta(hours=-7))  # Mountain Standard Time; close enough for picking "today"


def init_db(dry_run: bool = False):
    if dry_run:
        # Work on an in-memory copy so a dry run never touches deals.db.
        conn = sqlite3.connect(":memory:")
        if os.path.exists(DB_PATH):
            disk = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
            disk.backup(conn)
            disk.close()
    else:
        os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS seen_deals (
            deal_key TEXT PRIMARY KEY,
            lowest_price INTEGER NOT NULL,
            last_alerted TEXT NOT NULL
        )
    """)
    # Results of deal checks (JSON), shown on the dashboard.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS deal_checks (
            deal_key TEXT PRIMARY KEY,
            checked_at TEXT NOT NULL,
            data TEXT NOT NULL
        )
    """)
    # Every alert sent, for the dashboard's "Recent alerts".
    has_alerts = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'alerts'").fetchone()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            sent_at TEXT NOT NULL,
            title TEXT NOT NULL,
            city TEXT,
            price INTEGER,
            url TEXT
        )
    """)
    # Where each destination is (Explore returns its coordinates), for the dashboard's map.
    conn.execute("""
        CREATE TABLE IF NOT EXISTS places (
            city TEXT NOT NULL,
            country TEXT NOT NULL,
            lat REAL NOT NULL,
            lon REAL NOT NULL,
            PRIMARY KEY (city, country)
        )
    """)
    if not has_alerts:
        # Alerts sent before this table existed: only the destination, price and time are known.
        for key, price, sent_at in conn.execute(
                "SELECT deal_key, lowest_price, last_alerted FROM seen_deals").fetchall():
            parts = key.split("|")
            if parts[0] in ("SLC/PVU", "SLC", "PVU") and len(parts) >= 2:
                conn.execute("INSERT INTO alerts VALUES (?, ?, ?, ?, NULL)",
                             (sent_at, f"${price}: {parts[1]}", parts[1], price))
    conn.commit()
    fix_stored_checks(conn)
    return conn


ALERTS_KEEP = 200  # alerts kept for the dashboard


def remember_places(conn: sqlite3.Connection, destinations: list[dict]):
    """Save each destination's coordinates (Explore's gps_coordinates) for the dashboard's map."""
    if DRY_RUN:
        return
    for d in destinations:
        gps = d.get("gps_coordinates") or {}
        lat, lon, city = gps.get("latitude"), gps.get("longitude"), d.get("name")
        if city and isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            conn.execute("INSERT OR REPLACE INTO places VALUES (?, ?, ?, ?)",
                         (city, d.get("country", "United States"), round(lat, 3), round(lon, 3)))
    conn.commit()


def places_for(conn: sqlite3.Connection, keys) -> dict:
    """Coordinates by "city|country" for the destinations on the dashboard."""
    wanted = {tuple(k.split("|")[1:3]) for k in keys}
    return {f"{c}|{n}": [lat, lon] for c, n, lat, lon in conn.execute("SELECT city, country, lat, lon FROM places")
            if (c, n) in wanted}


def _safe_http_url(url, fallback: str = "") -> str:
    """Allow only http:// and https:// URLs with a host; otherwise return fallback."""
    if not isinstance(url, str):
        return fallback
    text = url.strip()
    if not text:
        return fallback
    try:
        parsed = urlparse(text)
    except ValueError:
        return fallback
    if parsed.scheme.lower() in ("http", "https") and parsed.netloc:
        return text
    return fallback


def log_alert(conn: sqlite3.Connection, title: str, city: str | None, price, url: str):
    """Remember a sent alert (the newest ALERTS_KEEP are kept)."""
    safe_url = _safe_http_url(url)
    conn.execute("INSERT INTO alerts VALUES (?, ?, ?, ?, ?)",
                 (datetime.now(timezone.utc).isoformat(), title, city,
                  price if isinstance(price, (int, float)) else None, safe_url))
    conn.execute("DELETE FROM alerts WHERE rowid NOT IN "
                 "(SELECT rowid FROM alerts ORDER BY sent_at DESC LIMIT ?)", (ALERTS_KEEP,))
    conn.commit()


def recent_alerts(conn: sqlite3.Connection, limit: int = 20) -> list[dict]:
    rows = conn.execute("SELECT sent_at, title, city, price, url FROM alerts ORDER BY sent_at DESC LIMIT ?",
                        (limit,)).fetchall()
    return [{"sent_at": a, "title": t, "city": c, "price": p, "url": u} for a, t, c, p, u in rows]


def prune_alerts(conn: sqlite3.Connection) -> list[str]:
    """One-off cleanup of the Recent alerts list: remove alerts whose price is over today's alert line
    ("alerts at") for that destination, such as alerts sent while the rules were still being set up.
    An alert whose destination isn't in the places table is kept. Returns the removed titles."""
    removed = []
    for rowid, title, city, price in conn.execute("SELECT rowid, title, city, price FROM alerts").fetchall():
        countries = [c for (c,) in conn.execute("SELECT country FROM places WHERE city = ?", (city,))]
        if not countries or not isinstance(price, (int, float)):
            continue  # not in the places table (Akron and Gulfport aren't, though they are tracked): keep
        if all(price > alert_line(city, c) for c in countries):
            why = f"over its alert line of ${min(alert_line(city, c) for c in countries)}"
        else:
            continue
        removed.append(f"{title} ({why})")
        if not DRY_RUN:
            conn.execute("DELETE FROM alerts WHERE rowid = ?", (rowid,))
    if not DRY_RUN:
        conn.commit()
    return removed


def write_text_atomic(path: str, text: str):
    """Write the whole file or none of it: a run stopped mid-write (the time limit, say) must not
    leave a half-written status.json for the dashboard to choke on."""
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def run_prune_alerts():
    """--prune-alerts: clean the alerts list in deals.db and in status.json (uses no credits)."""
    conn = init_db(DRY_RUN)
    removed = prune_alerts(conn)
    for line in removed:
        print(("Would remove: " if DRY_RUN else "Removed: ") + line)
    print(f"{'Would remove' if DRY_RUN else 'Removed'} {len(removed)} alert(s).")
    if removed and not DRY_RUN and os.path.exists(STATUS_PATH):
        with open(STATUS_PATH, encoding="utf-8") as fh:
            status = json.load(fh)
        status["recent_alerts"] = recent_alerts(conn)
        write_text_atomic(STATUS_PATH, json.dumps(status, indent=1, ensure_ascii=False) + "\n")
    conn.close()


def country_name(country: str) -> str:
    """Google writes some countries with "&" ("St. Kitts & Nevis", "Turks & Caicos Islands");
    the lists here use "and"."""
    country = (country or "").replace(" & ", " and ")
    return {"St. Vincent and Grenadines": "St. Vincent and the Grenadines"}.get(country, country)


def get_region(city: str, country: str) -> str:
    """The ceiling region a destination belongs to (also used by the dashboard)."""
    country = country_name(country)
    # The city lists below are US-only. Without the country check, "Melbourne,
    # Australia" or "Panama City, Panama" would match the Florida lists.
    in_us = country == "United States"
    if in_us and city in HAWAII_CITIES:
        return "Hawaii"
    if in_us and city in ALASKA_CITIES:
        return "Alaska"
    if (in_us or country in US_TERRITORIES) and city in PR_USVI_CITIES:
        return "Puerto Rico & USVI"
    if in_us and city in FLORIDA_GULF_CITIES:
        return "Florida & Gulf"
    if in_us and city in WEST_COAST_CITIES:
        return "West Coast"
    if in_us and city in SHORT_HAUL_WEST_CITIES:
        return "Mountain & Desert"
    if in_us and city in EASTERN_US_CITIES:
        return "Eastern US"
    if in_us:
        return "Central US"
    if country == "Mexico":
        return "Mexico"    # every Mexican city; only MEXICO_BEACH_CITIES are watched (is_watched)
    if country in CARIBBEAN_CENTRAL_AMERICA or country == "Guatemala":
        return "Caribbean & Central America"
    if country == "Canada":
        return "Canada"
    if country in EUROPE_SA_COUNTRIES:
        return "Europe & South America"
    return "Long haul"


def is_watched(city: str, country: str) -> bool:
    """Whether this destination can alert. Everything in the US (and its territories)
    can, except Utah (UTAH_CITIES: you'd drive); abroad, only warm beaches when
    WARM_BEACHES_ONLY_ABROAD is on."""
    country = country_name(country)
    if country in ("United States", "") and (city in UTAH_CITIES or city in NOT_WATCHED_CITIES):
        return False
    if country == "United States" or country in US_TERRITORIES or not WARM_BEACHES_ONLY_ABROAD:
        return True
    if country == "Mexico":
        return city in MEXICO_BEACH_CITIES
    return country in WARM_BEACH_COUNTRIES or country in ALSO_WATCHED_ABROAD


def region_ceilings() -> dict[str, int]:
    # Built on each call so edited (or test-pinned) settings are always used.
    return {
        "Hawaii": HAWAII_MAX,
        "Alaska": ALASKA_MAX,
        "Puerto Rico & USVI": PR_USVI_MAX,
        "Florida & Gulf": FLORIDA_GULF_MAX,
        "West Coast": WEST_COAST_MAX,
        "Mountain & Desert": MOUNTAIN_DESERT_MAX,
        "Central US": CENTRAL_US_MAX,
        "Eastern US": EASTERN_US_MAX,
        "Mexico": MEXICO_BEACH_MAX,
        "Caribbean & Central America": CARIBBEAN_MAX,
        "Canada": CANADA_MAX,
        "Europe & South America": EUROPE_SA_MAX,
        "Long haul": LONG_HAUL_PACIFIC_MAX,
    }


def get_threshold(city: str, country: str) -> int:
    if country_name(country) == "United States" and city in CITY_CEILINGS:
        return CITY_CEILINGS[city]
    return region_ceilings()[get_region(city, country)]


def get_carry_on_surcharge(airline: str, country: str) -> int:
    if not airline:
        return 0
    lower = airline.lower()
    surcharge = 0
    for carrier, fee in CARRY_ON_FEES_RT.items():
        if carrier in lower:
            surcharge = max(surcharge, fee)
    # United Basic excludes a carry-on, but an itinerary like "Delta and United"
    # is sold by another airline, so only charge when United is the only carrier.
    only_united = all("united" in part for part in re.split(r",| and ", lower) if part.strip())
    if only_united and country in {"United States", "Canada", "Mexico"}:
        surcharge = max(surcharge, UNITED_NA_CARRY_ON_RT)
    return surcharge


def _serpapi_get_json(url: str, timeout: int = 30) -> dict:
    """Fetch a SerpAPI JSON endpoint, surfacing redacted error bodies and distinguishing HTTP 429."""
    try:
        with urlopen(Request(url), timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        detail = ""
        try:
            raw = exc.read().decode("utf-8", errors="replace") if exc.fp is not None else ""
            parsed = json.loads(raw) if raw else None
            if isinstance(parsed, dict) and parsed.get("error"):
                detail = str(parsed["error"])
            else:
                detail = raw.strip()[:200]
        except Exception:
            detail = str(exc.reason or "")
        detail = redact(detail)
        if exc.code == 429:
            raise RuntimeError(f"SerpAPI rate limit (HTTP 429): {detail or 'Too Many Requests'}") from exc
        raise RuntimeError(f"SerpAPI HTTP {exc.code}: {detail or exc.reason}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("Unexpected non-object JSON response from SerpAPI")
    if "error" in data:
        raise RuntimeError(redact(str(data["error"])))
    return data


def _is_num(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def fetch_explore_deals(
    travel_duration: int,
    departure_id: str = DEPARTURE_AIRPORTS,
    arrival_area_id: str | None = None,
    bags: int = 0,
    max_duration: int | None = None,
    month: int = 0,
    extra: dict | None = None,
) -> list[dict]:
    """One Travel Explore search (1 credit). max_duration is in minutes for the flight
    out; None uses MAX_FLIGHT_HOURS, 0 means no limit. month 1-12 searches only that month
    (0: the next 6 months). extra adds or overrides request parameters (used by the search test)."""
    if max_duration is None:
        max_duration = MAX_FLIGHT_HOURS * 60
    params = {
        "engine": "google_travel_explore",
        "departure_id": departure_id,
        "adults": ADULTS,
        "stops": MAX_STOPS,
        "travel_duration": travel_duration,
        "travel_mode": 1,  # flights only; by default Explore also lists places reached by other ways of travel
        "currency": "USD",
        "gl": "us",
        "hl": "en",
        "api_key": SERPAPI_KEY,
    }
    if month:
        params["month"] = month
    if arrival_area_id:
        params["arrival_area_id"] = arrival_area_id
    if bags:
        params["bags"] = bags
    if max_duration:
        params["max_duration"] = max_duration  # minutes
    if extra:
        params.update(extra)
        if "interest" in params:
            params.pop("travel_mode", None)  # Explore doesn't allow travel_mode together with interest

    query = urlencode(params)
    data = _serpapi_get_json(f"https://serpapi.com/search?{query}", timeout=30)
    destinations = data.get("destinations")
    found = [d for d in destinations if isinstance(d, dict)] if isinstance(destinations, list) else []
    if not found:
        # An answer without destinations (a changed format, or nothing found) is counted like
        # SerpAPI's own "Empty results" error: a warning, then one error after a few runs in a row.
        raise RuntimeError("Empty results: SerpAPI's answer had no destinations")
    return found


def header_text(value: str) -> str:
    """HTTP headers can't carry characters like an en dash, so non-ASCII text is sent
    encoded (RFC 2047), which ntfy turns back into the original."""
    if value.isascii():
        return value
    return "=?UTF-8?B?" + base64.b64encode(value.encode("utf-8")).decode("ascii") + "?="


def send_push(
    title: str,
    body: str,
    click_url: str,
    priority: str = "high",
    tags: str = "airplane,money_with_wings",
):
    if DRY_RUN:
        print(f"[DRY RUN] push: {title}\n{body}\n(click: {click_url})\n")
        return
    headers = {
        "Title": header_text(title),
        "Priority": priority,
        "Tags": tags,
        "Click": click_url,
    }
    req = Request(
        f"https://ntfy.sh/{NTFY_TOPIC}",
        data=body.encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urlopen(req, timeout=15):
        pass


def send_groupme(text: str):
    """Post one message to the GroupMe group the bot belongs to (1,000 characters at most)."""
    if DRY_RUN:
        print(f"[DRY RUN] GroupMe:\n{text}\n")
        return
    req = Request(
        "https://api.groupme.com/v3/bots/post",
        data=json.dumps({"bot_id": GROUPME_BOT_ID, "text": text[:1000]}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(req, timeout=15):
        pass


def short_dates(start: str, end: str) -> str:
    """'Jan 14–20' or 'Jan 28 – Feb 4'; the dates as given if they can't be read."""
    try:
        a, b = datetime.strptime(start, "%Y-%m-%d"), datetime.strptime(end, "%Y-%m-%d")
    except ValueError:
        return f"{start} to {end}"
    if a.month == b.month:
        return f"{a:%b} {a.day}–{b.day}"
    return f"{a:%b} {a.day} – {b:%b} {b.day}"


def group_message(place, price, usual, estimated, start, end, origin, airline, stops, url) -> str:
    """The alert worded for friends: per person, with no family total or alert settings."""
    head = f"{place} ${price}"
    if _is_num(usual) and usual > price:
        head += f", usually ${usual}"
    stop_text = "nonstop" if stops == 0 else (f"{stops} stop" if stops else "1 stop or less")
    bag = "carry-on included (est. bag fee)" if estimated else "carry-on included"
    text = (
        f"{head}\n"
        f"Round trip per person, {bag}\n"
        f"{short_dates(start, end)} from {origin}, {airline}, {stop_text}\n"
        f"Check the price before you book.\n"
    )
    # A link cut in half is worse than none, so a very long one is swapped for the site.
    if len(text) + len(url) > 1000:
        url = "https://sobradical.github.io/slc-pvu-flight-watcher/dashboard/"
    return text + url


def redact(text: str) -> str:
    # Logs on a public repo and ntfy are both public, so never let a secret through.
    for secret in (SERPAPI_KEY, NTFY_TOPIC, GROUPME_BOT_ID):
        if secret:
            text = text.replace(secret, "***")
    return text


def record_error(message: str):
    message = redact(message)
    print(f"ERROR: {message}")
    ERRORS.append(message)


def guarded(label: str, fn, *args, **kwargs):
    """Run one stage; a failure is recorded and the remaining stages still run."""
    try:
        return fn(*args, **kwargs)
    except Exception as exc:
        record_error(f"{label} failed: {exc}")


def new_errors_today(conn: sqlite3.Connection, errors: list[str]) -> list[str]:
    """Errors not already pushed today (Utah time). Each one is remembered for the rest of the day."""
    today = f"{datetime.now(UTAH_TIME):%Y-%m-%d}"
    conn.execute(
        "DELETE FROM seen_deals WHERE deal_key LIKE 'error|%' AND deal_key NOT LIKE ?",
        (f"error|{today}|%",),
    )
    fresh = []
    for message in errors:
        key = f"error|{today}|{hashlib.sha1(message.encode('utf-8')).hexdigest()[:16]}"
        if conn.execute("SELECT 1 FROM seen_deals WHERE deal_key = ?", (key,)).fetchone():
            continue
        fresh.append(message)
        conn.execute(
            "INSERT INTO seen_deals (deal_key, lowest_price, last_alerted) VALUES (?, 0, ?)",
            (key, datetime.now(timezone.utc).isoformat()),
        )
    conn.commit()
    return fresh


def report_errors(conn: sqlite3.Connection | None = None):
    """One push listing this run's errors. With conn, an error already pushed today is left out
    (it is still in the log, and the run is still marked failed)."""
    errors = ERRORS
    if conn is not None and errors:
        errors = new_errors_today(conn, errors)
        if not errors:
            print("Errors were already reported today; no new error push.")
    if not errors:
        return
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    repo = os.environ.get("GITHUB_REPOSITORY", "soBradical/slc-pvu-flight-watcher")
    lines = errors[:10]
    if len(errors) > len(lines):
        lines.append(f"...and {len(errors) - len(lines)} more (see the Actions log)")
    try:
        send_push(
            "Flight watcher error",
            "\n".join(lines),
            f"{server}/{repo}/actions",
            priority="high",
            tags="warning",
        )
    except Exception as exc:
        # The run still exits non-zero, so GitHub's own failure email covers this.
        print(f"Could not send error push: {redact(str(exc))}")


def billing_cycle() -> str:
    """Names the current SerpAPI billing period, for once-per-period counters.

    Uses the plan's next renewal date when the Account API gives one, so budgets
    reset when your credits do; otherwise the calendar month.
    """
    renews = PLAN.get("renews")
    return f"until-{renews}" if renews else f"{datetime.now(timezone.utc):%Y-%m}"


def check_quota(conn: sqlite3.Connection):
    """Read credits left, the monthly allowance and the reset date (the Account API is
    free), and warn once per billing period when credits run low."""
    global CREDITS_LEFT
    if not SERPAPI_KEY:
        return
    account = None
    for attempt in (1, 2):  # the account check is free, so one more try costs nothing
        try:
            req = Request(
                f"https://serpapi.com/account.json?{urlencode({'api_key': SERPAPI_KEY})}"
            )
            with urlopen(req, timeout=15) as resp:
                # Never print this response: it contains the API key and account email.
                account = json.loads(resp.read().decode("utf-8"))
            break
        except Exception as exc:
            print(f"Quota check failed (attempt {attempt}/2): {redact(str(exc))}")
            if attempt == 1:
                time.sleep(3)
    if not isinstance(account, dict):
        return
    left = account.get("total_searches_left")
    if not isinstance(left, int):
        return
    # Keep only the few numbers the watcher needs; nothing identifying.
    renewal = re.match(r"\d{4}-\d{2}-\d{2}", str(account.get("plan_renewal_date") or ""))
    PLAN.clear()
    PLAN.update({
        "per_month": account.get("searches_per_month") if isinstance(account.get("searches_per_month"), int) else None,
        "used": account.get("this_month_usage") if isinstance(account.get("this_month_usage"), int) else None,
        "renews": renewal.group(0) if renewal else None,
    })
    if (PLAN["renews"] is None and PLAN_RENEWS_FALLBACK
            and f"{datetime.now(UTAH_TIME):%Y-%m-%d}" < PLAN_RENEWS_FALLBACK):
        PLAN["renews"] = PLAN_RENEWS_FALLBACK
    renew_note = f", resets {PLAN['renews']}" if PLAN["renews"] else ""
    print(f"SerpAPI credits left: {left}{renew_note}")
    CREDITS_LEFT = left
    if left >= LOW_QUOTA_WARN:
        return

    warn_key = f"quota-warning|{billing_cycle()}"
    if conn.execute("SELECT 1 FROM seen_deals WHERE deal_key = ?", (warn_key,)).fetchone():
        return
    try:
        send_push(
            "Flight watcher: SerpAPI credits low",
            f"Only {left} SerpAPI credits left"
            f"{' until ' + PLAN['renews'] if PLAN.get('renews') else ' this month'}. "
            f"Each month uses about {monthly_scan_credits()}.",
            "https://serpapi.com/dashboard",
            priority="default",
            tags="warning",
        )
    except Exception as exc:
        record_error(f"Low-quota push failed: {exc}")
        return
    conn.execute(
        "INSERT INTO seen_deals (deal_key, lowest_price, last_alerted) VALUES (?, ?, ?)",
        (warn_key, left, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()


def out_of_credits(conn: sqlite3.Connection) -> bool:
    """True when the free credit check says 0 searches are left.

    Searches would only fail, so the run skips them and sends one push a month
    instead of an error push (and a failed run) twice a day until the reset.
    """
    if CREDITS_LEFT is None:
        # Shown on the dashboard and pushed once a day, so a skipped run is never silent.
        record_error("SerpAPI credits unknown (the quota check failed): this run skipped its flight searches.")
        return True
    if CREDITS_LEFT > 0:
        return False
    print("SerpAPI credits used up: skipping flight searches this run.")
    key = f"quota-empty|{billing_cycle()}"
    if conn.execute("SELECT 1 FROM seen_deals WHERE deal_key = ?", (key,)).fetchone():
        return True
    try:
        send_push(
            "Flight watcher: out of SerpAPI credits",
            "No credits left, so flight searches are paused until your SerpAPI plan resets"
            f"{' on ' + PLAN['renews'] if PLAN.get('renews') else ''}. "
            "The deal feed is still checked.",
            "https://serpapi.com/dashboard",
            priority="default",
            tags="warning",
        )
    except Exception as exc:
        record_error(f"Out-of-credits push failed: {exc}")
        return True
    if not DRY_RUN:
        remember_price(conn, key, 0)
    return True


WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def scan_days(setting: str) -> set[str]:
    """Weekday names from a setting like "Tue", "Mon,Wed,Fri", "daily" or ""."""
    text = (setting or "").strip().lower()
    if text in ("daily", "every day", "all"):
        return set(WEEKDAYS)
    return {d for d in WEEKDAYS if d.lower() in {p.strip()[:3] for p in text.split(",")}}


def scan_day_today(setting: str) -> bool:
    return WEEKDAYS[datetime.now(UTAH_TIME).weekday()] in scan_days(setting)


def twice_daily_on() -> bool:
    """True from TWICE_DAILY_FROM until (not including) TWICE_DAILY_UNTIL."""
    today = f"{datetime.now(UTAH_TIME):%Y-%m-%d}"
    return bool(TWICE_DAILY_UNTIL) and TWICE_DAILY_FROM <= today < TWICE_DAILY_UNTIL


def days_for(setting: str) -> str:
    """A search's days: every day in twice-daily mode (a search that's turned off stays off)."""
    return "daily" if setting and twice_daily_on() else setting


def run_slot() -> str:
    """"am" for the morning run, "pm" for the evening one (after 3 PM Utah time)."""
    return "am" if datetime.now(UTAH_TIME).hour < 15 else "pm"


def once_key(prefix: str) -> str:
    """The key that marks a search as done: once a day, or once per run in twice-daily mode."""
    return f"{prefix}|{datetime.now(UTAH_TIME):%Y-%m-%d}" + (f"|{run_slot()}" if twice_daily_on() else "")


def monthly_scan_credits() -> int:
    """Rough credits a month for the scheduled searches (not counting deal checks)."""
    if twice_daily_on():  # every search on both daily runs
        per_run = 2 * len(TRIP_DURATIONS) + (1 if DEALS_SCAN_DAYS else 0) + (1 if MONTH_SCAN_DAYS else 0)
        per_run += 1 if PVU_SEARCH else 0
        per_run += sum(1 for a in AREA_SCANS.values() if a["days"])
        return per_run * 2 * 30
    per_week = 7 * (2 + (1 if HAWAII_ONCE_A_DAY else 2)) * len(TRIP_DURATIONS)  # everywhere on 2 runs a day, plus Hawaii
    per_week += len(scan_days(DEALS_SCAN_DAYS))
    if area_scans_started():  # region searches only count once they've started (AREA_SCANS_FROM)
        per_week += sum(len(scan_days(a["days"])) for a in AREA_SCANS.values())
    per_week += 7 if f"{datetime.now(UTAH_TIME):%Y-%m-%d}" >= MONTH_SCAN_DAILY_FROM else len(scan_days(MONTH_SCAN_DAYS))
    return round(per_week * 30 / 7)


def hawaii_scan_due(conn: sqlite3.Connection) -> bool:
    """True unless Hawaii runs once a day (HAWAII_ONCE_A_DAY) and already ran today."""
    if not HAWAII_ONCE_A_DAY or twice_daily_on():
        return True
    return conn.execute("SELECT 1 FROM seen_deals WHERE deal_key = ?", (once_key("hawaii-scan"),)).fetchone() is None


def month_scan_key() -> str:
    return once_key("month-scan")


def month_scan_due(conn: sqlite3.Connection) -> bool:
    """True on an evening run (after 3 PM Utah time) of a month-search day, once a day.
    Daily from MONTH_SCAN_DAILY_FROM."""
    now = datetime.now(UTAH_TIME)
    days = "daily" if f"{now:%Y-%m-%d}" >= MONTH_SCAN_DAILY_FROM else MONTH_SCAN_DAYS
    days = days_for(days)
    if (now.hour < 15 and not twice_daily_on()) or not scan_day_today(days):
        return False
    if conn.execute("SELECT 1 FROM seen_deals WHERE deal_key = ?", (month_scan_key(),)).fetchone() is None:
        return True
    # This run's slot already had its month search: an extra run of the day adds another month.
    return (MONTH_SCAN_EXTRA and twice_daily_on() and month_scans_today(conn) < MONTH_SCAN_PER_DAY
            and CREDITS_LEFT is not None and CREDITS_LEFT >= MONTH_EXTRA_MIN_CREDITS)


def month_scans_today(conn: sqlite3.Connection) -> int:
    """How many one-month searches have run today (Utah time)."""
    day = f"{datetime.now(UTAH_TIME):%Y-%m-%d}"
    return conn.execute("SELECT COUNT(*) FROM seen_deals WHERE deal_key LIKE ?", (f"month-run|{day}|%",)).fetchone()[0]


def month_scan_state(conn: sqlite3.Connection) -> str:
    """Why the month search didn't run, for status.json: not a month-search day, a morning run,
    or it already ran today."""
    now = datetime.now(UTAH_TIME)
    days = days_for("daily" if f"{now:%Y-%m-%d}" >= MONTH_SCAN_DAILY_FROM else MONTH_SCAN_DAYS)
    if not scan_day_today(days):
        return "off-day"
    return "evenings" if now.hour < 15 and not twice_daily_on() else "skipped"


def month_to_scan(today: date | None = None, index: int | None = None) -> int:
    """The month (1-12) for today's month search: MONTH_AHEAD months ahead (2 to 5), taking turns by
    date. Explore only lets you pick a month within the next 6, and asking for 6 ahead returned
    HTTP 400 (Dec 9), so the range stops at 5."""
    today = today or datetime.now(UTAH_TIME).date()
    lo, hi = MONTH_AHEAD
    n = hi - lo + 1
    if index is not None and twice_daily_on():
        # The day's Nth month search takes the Nth month, so a day's searches cover every month.
        ahead = lo + (today.toordinal() * 2 + index) % n
    else:
        # Twice a day, the evening run takes the next month along so the two runs differ.
        ahead = lo + (today.toordinal() * (2 if twice_daily_on() else 1) + (run_slot() == "pm" if twice_daily_on() else 0)) % n
    return (today.month - 1 + ahead) % 12 + 1


def area_scan_key(name: str) -> str:
    return once_key(f"area-scan|{name}")


def area_scans_started() -> bool:
    """From AREA_SCANS_FROM, or at once in twice-daily mode."""
    return twice_daily_on() or f"{datetime.now(UTAH_TIME):%Y-%m-%d}" >= AREA_SCANS_FROM


def area_scan_due(conn: sqlite3.Connection, name: str) -> bool:
    """True if region searches have started, today is one of this one's days, and it hasn't run today."""
    if not (area_scans_started() and scan_day_today(days_for(AREA_SCANS[name]["days"]))):
        return False
    return conn.execute("SELECT 1 FROM seen_deals WHERE deal_key = ?", (area_scan_key(name),)).fetchone() is None


def run_area_scans(conn: sqlite3.Connection, dur: int) -> dict[str, list[dict]]:
    """The region searches due today (AREA_SCANS), by name."""
    batches: dict[str, list[dict]] = {}
    for name, cfg in AREA_SCANS.items():
        if not cfg.get("days"):
            continue
        if area_scan_due(conn, name):
            batches[name] = safe_fetch(name, dur, arrival_area_id=cfg["area"], bags=SEARCH_BAGS,
                                       max_duration=cfg["max_hours"] * 60, conn=conn)
            if STATUS["searches"].get(name, {}).get("status") == "ok" and not DRY_RUN:
                remember_price(conn, area_scan_key(name), 0)
        elif area_scans_started() and scan_day_today(days_for(cfg["days"])):
            print(f"{name} search skipped: already ran {'this run' if twice_daily_on() else 'today'}.")
            STATUS["searches"][name] = {"status": "skipped"}
        else:
            STATUS["searches"][name] = ({"status": "off-day"} if area_scans_started()
                                        else {"status": "starts", "from": AREA_SCANS_FROM})
    return batches


def deals_scan_key() -> str:
    return once_key("deals-scan")


def deals_scan_due(conn: sqlite3.Connection) -> bool:
    """True if today is a Deals day and its Deals search hasn't run yet."""
    if not scan_day_today(days_for(DEALS_SCAN_DAYS)):
        return False
    return conn.execute("SELECT 1 FROM seen_deals WHERE deal_key = ?", (deals_scan_key(),)).fetchone() is None


def deals_as_destinations(deals: list[dict]) -> list[dict]:
    """Reshape Google Flights Deals results to look like Travel Explore destinations,
    so they go through the same alert prices, fee estimates, alerts and price history."""
    out = []
    for d in deals:
        out.append({
            "name": d.get("name"),
            "country": d.get("country") or "",
            "flight_price": d.get("price"),
            "start_date": d.get("outbound_date") or d.get("start_date"),
            "end_date": d.get("return_date") or d.get("end_date"),
            "airline": d.get("airline") or "Multiple airlines",
            "number_of_stops": d.get("stops"),
            "flight_duration": d.get("flight_duration"),
            "destination_airport": {"code": d.get("arrival_airport_code", "")},
            "link": d.get("flight_link"),
            "_departure": d.get("departure_airport_code") or DEALS_DEPARTURE,
            "_source": "deals",
            "_usual": d.get("average_price") or "",
            "_discount": d.get("discount_percentage") or "",
        })
    return out


def fetch_deal_destinations(conn: sqlite3.Connection) -> list[dict]:
    """Today's Deals search (1 credit), counted against credits left. [] on failure."""
    global CREDITS_LEFT
    if CREDITS_LEFT is not None:
        CREDITS_LEFT -= 1
    try:
        data = fetch_deals(DEALS_DEPARTURE)
    except Exception as exc:
        if is_empty_results(exc):
            note_empty_results(conn, "Deals", exc)
        else:
            record_error(f"SerpAPI 'Deals' call failed: {exc}")
            STATUS["searches"]["Deals"] = {"status": "failed"}
        return []
    deals = data.get("deals")
    deals = [d for d in deals if isinstance(d, dict)] if isinstance(deals, list) else []
    if not deals:
        note_empty_results(conn, "Deals", RuntimeError("Empty results: SerpAPI's answer had no deals"))
        return []
    clear_empty_results(conn, "Deals")
    kept = [d for d in deals if deal_trip_fits(d)]
    print(f"Deals: kept {len(kept)} of {len(deals)} ({DEALS_MIN_NIGHTS}-{DEALS_MAX_NIGHTS} nights, "
          f"up to 1 stop, flight out {DEALS_MAX_FLIGHT_HOURS}h or less).")
    STATUS["searches"]["Deals"] = {"status": "ok", "results": len(deals), "kept": len(kept)}
    if not DRY_RUN:
        remember_price(conn, deals_scan_key(), 0)
    return deals_as_destinations(kept)


def deal_trip_fits(d: dict) -> bool:
    """A Deals result worth considering: DEALS_MIN_NIGHTS-DEALS_MAX_NIGHTS nights, up to 1
    stop and a flight out of DEALS_MAX_FLIGHT_HOURS or less (when the result says)."""
    try:
        nights = (date.fromisoformat(d.get("return_date") or "")
                  - date.fromisoformat(d.get("outbound_date") or "")).days
    except ValueError:
        return False
    if not DEALS_MIN_NIGHTS <= nights <= DEALS_MAX_NIGHTS:
        return False
    stops = d.get("stops")
    if isinstance(stops, int) and stops > 1:
        return False
    minutes = d.get("flight_duration")
    if isinstance(minutes, (int, float)) and minutes > DEALS_MAX_FLIGHT_HOURS * 60:
        return False
    return True


def counted_fetch(*args, **kwargs) -> list[dict]:
    """fetch_explore_deals, counted against the credits-left estimate. Raises on errors."""
    global CREDITS_LEFT
    # Keep the running count honest so the deal-check reserve check sees this run's searches too.
    if CREDITS_LEFT is not None:
        CREDITS_LEFT -= 1
    return fetch_explore_deals(*args, **kwargs)


def is_empty_results(exc: Exception) -> bool:
    return "empty results" in str(exc).lower()


def note_empty_results(conn: sqlite3.Connection | None, label: str, exc: Exception):
    """SerpAPI found nothing. Usually it clears by itself, so this is only a warning;
    one error is raised once the same search has been empty EMPTY_RESULTS_ALERT_RUNS
    runs in a row."""
    if conn is None:  # manual tests: just report it
        record_error(f"SerpAPI '{label}' call failed: {exc}")
        STATUS["searches"][label] = {"status": "failed"}
        return
    key = f"empty|{label}"
    row = conn.execute("SELECT lowest_price FROM seen_deals WHERE deal_key = ?", (key,)).fetchone()
    count = (row[0] if row else 0) + 1
    if not DRY_RUN:
        remember_price(conn, key, count)
    print(f"Warning: SerpAPI '{label}' returned no results ({redact(str(exc))}); {count} run(s) in a row.")
    STATUS["searches"][label] = {"status": "empty", "runs_in_a_row": count}
    if count == EMPTY_RESULTS_ALERT_RUNS:
        record_error(f"SerpAPI '{label}' has returned no results {count} runs in a row ({exc}).")


def clear_empty_results(conn: sqlite3.Connection | None, label: str):
    if conn is not None:
        conn.execute("DELETE FROM seen_deals WHERE deal_key = ?", (f"empty|{label}",))
        conn.commit()


def safe_fetch(label: str, *args, conn: sqlite3.Connection | None = None, **kwargs) -> list[dict]:
    """One Explore search; errors are recorded and [] returned. With conn, "Empty
    results" counts toward EMPTY_RESULTS_ALERT_RUNS instead of being an error."""
    try:
        results = counted_fetch(*args, **kwargs)
    except Exception as exc:
        if is_empty_results(exc):
            note_empty_results(conn, label, exc)
            return []
        record_error(f"SerpAPI '{label}' call failed: {exc}")
        STATUS["searches"][label] = {"status": "failed"}
        return []
    clear_empty_results(conn, label)
    STATUS["searches"][label] = {"status": "ok", "results": len(results)}
    return results


CARRY_ON_PAUSE_KEY = "carry-on-paused|general"


def carry_on_paused_until(conn: sqlite3.Connection) -> str | None:
    """The Utah date until which the everywhere search skips carry-on pricing, or None."""
    row = conn.execute("SELECT lowest_price FROM seen_deals WHERE deal_key = ?", (CARRY_ON_PAUSE_KEY,)).fetchone()
    if row is None:
        return None
    until = datetime.fromordinal(row[0]).date()
    today = datetime.now(UTAH_TIME).date()
    if (until - today).days > CARRY_ON_RETRY_DAYS:
        # A pause saved under a longer setting (7 days before Dec 11): end it now.
        conn.execute("DELETE FROM seen_deals WHERE deal_key = ?", (CARRY_ON_PAUSE_KEY,))
        conn.commit()
        return None
    return until.isoformat() if today < until else None


def fetch_general(conn: sqlite3.Connection, dur: int) -> tuple[list[dict], bool]:
    """The SLC/PVU -> everywhere search. Returns (results, carry_on_included).

    SerpAPI has returned "Empty results" for this search with a carry-on priced in,
    while the same search without one works. When that happens, search again
    without the carry-on (fee estimates are added instead) and skip carry-on
    pricing here for CARRY_ON_RETRY_DAYS, so a broken option costs about one
    extra credit a week rather than one a run.
    """
    if SEARCH_BAGS and carry_on_paused_until(conn) is None:
        try:
            results = counted_fetch(dur, bags=SEARCH_BAGS)
        except Exception as exc:
            if not is_empty_results(exc):
                record_error(f"SerpAPI 'general' call failed: {exc}")
                STATUS["searches"]["general"] = {"status": "failed"}
                return [], True
            until = datetime.now(UTAH_TIME).date() + timedelta(days=CARRY_ON_RETRY_DAYS)
            print(
                "Carry-on pricing unavailable for the everywhere search; using fee estimates "
                f"until {until.isoformat()}."
            )
            if not DRY_RUN:
                remember_price(conn, CARRY_ON_PAUSE_KEY, until.toordinal())
        else:
            conn.execute("DELETE FROM seen_deals WHERE deal_key = ?", (CARRY_ON_PAUSE_KEY,))
            conn.commit()
            clear_empty_results(conn, "general")
            STATUS["searches"]["general"] = {"status": "ok", "results": len(results)}
            return results, True
    results = safe_fetch("general", dur, conn=conn)
    if STATUS["searches"].get("general", {}).get("status") == "ok":
        STATUS["searches"]["general"]["carry_on"] = "estimated"
    return results, False


def note_feed_failure(conn: sqlite3.Connection, source_name: str, exc: Exception):
    """Feeds are a bonus and some sites block GitHub's servers, so one failure is
    only a warning. Raise a real error once, after RSS_FAIL_ALERT_RUNS in a row."""
    key = f"rss-fail|{source_name}"
    row = conn.execute("SELECT lowest_price FROM seen_deals WHERE deal_key = ?", (key,)).fetchone()
    count = (row[0] if row else 0) + 1
    conn.execute(
        """
        INSERT INTO seen_deals (deal_key, lowest_price, last_alerted) VALUES (?, ?, ?)
        ON CONFLICT(deal_key) DO UPDATE SET
            lowest_price = excluded.lowest_price, last_alerted = excluded.last_alerted
        """,
        (key, count, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    print(f"RSS warning ({source_name}): {redact(str(exc))} (failed {count} run(s) in a row)")
    STATUS["feeds"][source_name] = {"status": "failing", "runs_in_a_row": count}
    if count == RSS_FAIL_ALERT_RUNS:
        record_error(
            f"RSS feed '{source_name}' has failed {count} runs in a row ({exc}). "
            f"If it stays blocked, remove it from RSS_FEEDS."
        )


def check_rss_feeds(conn: sqlite3.Connection):
    for source_name, feed_url in RSS_FEEDS:
        try:
            req = Request(feed_url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=15) as resp:
                xml_bytes = resp.read()
            root = ET.fromstring(xml_bytes)
        except Exception as exc:
            note_feed_failure(conn, source_name, exc)
            continue
        # Feed is reachable again: reset its failure streak.
        conn.execute("DELETE FROM seen_deals WHERE deal_key = ?", (f"rss-fail|{source_name}",))
        conn.commit()
        STATUS["feeds"][source_name] = {"status": "ok"}

        for item in root.findall(".//item"):
            title_text = (item.findtext("title") or "").strip()
            link_text = (item.findtext("link") or "").strip()
            desc_text = (item.findtext("description") or "").strip()
            combined = f"{title_text} {desc_text}"

            if not title_text or not RSS_ORIGIN_PATTERN.search(combined):
                continue

            rss_key = f"rss|{link_text or title_text}"
            already_seen = conn.execute(
                "SELECT 1 FROM seen_deals WHERE deal_key = ?", (rss_key,)
            ).fetchone()
            if already_seen:
                continue

            push_title = f"[{source_name}] {title_text[:90]}"
            push_body = f"{title_text}\nTap to view deal details"
            safe_link = _safe_http_url(link_text)
            try:
                send_push(
                    push_title,
                    push_body,
                    safe_link or "https://www.google.com/travel/flights?hl=en&gl=us&curr=USD",
                )
            except Exception as exc:
                # Not saved as seen, so it is retried on the next run.
                record_error(f"RSS push failed ('{title_text[:60]}'): {exc}")
                continue
            print(f"RSS alert sent: {push_title}")
            log_alert(conn, push_title, None, None, safe_link)

            conn.execute(
                """
                INSERT INTO seen_deals (deal_key, lowest_price, last_alerted)
                VALUES (?, 0, ?)
                """,
                (rss_key, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()


HISTORY_DIR = os.path.join(DATA_DIR, "history")
HISTORY_COLUMNS = [
    "observed_at", "scan", "origin", "city", "country", "airport", "start_date",
    "end_date", "airline", "stops", "flight_duration_min", "base_price", "bag_fee",
    "total_price", "ceiling", "departure_airport", "source", "usual_price", "discount_pct",
]
def airline_names(text: str) -> list[str]:
    """ "Alaska, Delta, and WestJet" -> ["alaska", "delta", "westjet"]."""
    parts = re.split(r",\s*(?:and\s+)?|\s+and\s+", (text or "").strip().lower())
    return [p.strip() for p in parts if p.strip()]


def departure_airport(dest: dict, allowed: list[str]) -> str:
    """Which airport this fare leaves from, or "" when it can't be told.

    Travel Explore results don't name the departure airport, and their links point to
    the whole search. Searches from one airport mark it ("_departure"). For SLC,PVU the
    airline tells: Allegiant and Breeze fly only from PVU, most airlines only from SLC,
    American from both (PVU_AIRLINES).
    """
    code = dest.get("_departure", "")
    if code:
        return code if code in allowed else ""
    if sorted(allowed) != ["PVU", "SLC"]:
        return ""
    names = airline_names(dest.get("airline", ""))
    if not names or "multiple airlines" in names:
        return ""
    labels = set()
    for name in names:
        match = next((v for k, v in PVU_AIRLINES.items() if name.startswith(k)), "SLC")
        labels.add(match)
    return labels.pop() if len(labels) == 1 and "SLC/PVU" not in labels else ""


def upgrade_history_file(path: str):
    """Add any new columns to an existing monthly file (old rows get blanks)."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    if not rows or rows[0] == HISTORY_COLUMNS:
        return
    old = rows[0]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(HISTORY_COLUMNS)
        for row in rows[1:]:
            values = dict(zip(old, row))
            writer.writerow([values.get(col, "") for col in HISTORY_COLUMNS])


def log_prices(destinations: list[dict], origin_label: str, bags_included: bool = False):
    """Append every fare seen (not just alerts) to a monthly CSV.

    Used later to set the price ceilings from real data. total_price includes
    the carry-on fee; ceiling is the
    limit that applied to that fare at the time. When the search already priced
    in a carry-on (bags_included), base_price holds that price and bag_fee is 0.
    """
    if DRY_RUN:
        return
    now = datetime.now(timezone.utc)
    rows = []
    for dest in destinations:
        if not isinstance(dest, dict):
            continue
        base_price = dest.get("flight_price")
        city = dest.get("name")
        start_date = dest.get("start_date")
        end_date = dest.get("end_date")
        if (not _is_num(base_price) or base_price <= 0
                or not isinstance(city, str) or not city.strip()
                or not isinstance(start_date, str) or not start_date.strip()
                or not isinstance(end_date, str) or not end_date.strip()):
            continue
        country_raw = dest.get("country")
        country = country_raw if isinstance(country_raw, str) and country_raw.strip() else "United States"
        airline_raw = dest.get("airline")
        airline = airline_raw if isinstance(airline_raw, str) and airline_raw.strip() else "Multiple airlines"
        dest_airport = dest.get("destination_airport") if isinstance(dest.get("destination_airport"), dict) else {}
        stops = dest.get("number_of_stops")
        duration = dest.get("flight_duration")
        bag_fee = 0 if bags_included else get_carry_on_surcharge(airline, country)
        total_price = base_price + bag_fee
        rows.append([
            now.isoformat(timespec="seconds"),
            "direct",
            origin_label,
            city,
            country,
            dest_airport.get("code", "") if isinstance(dest_airport.get("code"), str) else "",
            start_date,
            end_date,
            airline,
            stops if stops is not None else "",
            duration if duration is not None else "",
            base_price,
            bag_fee,
            total_price,
            get_threshold(city, country),
            departure_airport(dest, DEPARTURE_AIRPORTS.split(",")),
            dest.get("_source") or "explore",
            dest.get("_usual") if dest.get("_usual") is not None else "",
            dest.get("_discount") if dest.get("_discount") is not None else "",
        ])
    if not rows:
        return
    path = os.path.join(HISTORY_DIR, f"prices-{now:%Y-%m}.csv")
    try:
        os.makedirs(HISTORY_DIR, exist_ok=True)
        is_new = not os.path.exists(path)
        if not is_new:
            upgrade_history_file(path)
        with open(path, "a", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            if is_new:
                writer.writerow(HISTORY_COLUMNS)
            writer.writerows(rows)
    except Exception as exc:
        # Logging is a nice-to-have; never let it break alerts.
        print(f"Price history not saved: {redact(str(exc))}")


def fetch_flights(params: dict) -> dict:
    """One SerpAPI Google Flights search (uses 1 credit). Raises on API errors."""
    query = urlencode({
        **params,
        "engine": "google_flights",
        "adults": ADULTS,
        "currency": "USD",
        "gl": "us",
        "hl": "en",
        "api_key": SERPAPI_KEY,
    })
    return _serpapi_get_json(f"https://serpapi.com/search?{query}", timeout=30)


def flight_options(data: dict) -> list[dict]:
    return (data.get("best_flights") or []) + (data.get("other_flights") or [])


def parse_flight_time(text) -> datetime | None:
    # Flight times are local to their airport, e.g. "2027-01-07 10:15".
    try:
        return datetime.strptime(text, "%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return None


def fmt_clock(moment: datetime) -> str:
    return moment.strftime("%I:%M %p").lstrip("0")


def fmt_gap(minutes: int) -> str:
    return f"{minutes // 60}h {minutes % 60:02d}m"


def remember_price(conn: sqlite3.Connection, key: str, price: int):
    conn.execute(
        """
        INSERT INTO seen_deals (deal_key, lowest_price, last_alerted) VALUES (?, ?, ?)
        ON CONFLICT(deal_key) DO UPDATE SET
            lowest_price = excluded.lowest_price, last_alerted = excluded.last_alerted
        """,
        (key, price, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()


# ---------- deal check: the exact trip, before an alert goes out (about 3 credits) ----------
def deal_budget_key() -> str:
    return f"deal-credits|{billing_cycle()}"


def deal_credits_used(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT lowest_price FROM seen_deals WHERE deal_key = ?", (deal_budget_key(),)).fetchone()
    return row[0] if row else 0


def spend_deal_credit(conn: sqlite3.Connection):
    """Count one deal-check search (before the call, so failures count too)."""
    global CREDITS_LEFT
    conn.execute(
        """
        INSERT INTO seen_deals (deal_key, lowest_price, last_alerted) VALUES (?, 1, ?)
        ON CONFLICT(deal_key) DO UPDATE SET
            lowest_price = lowest_price + 1, last_alerted = excluded.last_alerted
        """,
        (deal_budget_key(), datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    if CREDITS_LEFT is not None:
        CREDITS_LEFT -= 1


def deal_check_budget() -> int:
    """Credits a billing period for deal checks: bigger while twice-daily mode is on."""
    return DEAL_CHECK_BUDGET_TWICE_DAILY if twice_daily_on() else DEAL_CHECK_BUDGET


def can_afford_deal_check(conn: sqlite3.Connection) -> bool:
    if not ALLOW_LOOKUPS or not SERPAPI_KEY or not deal_check_budget():
        return False
    if deal_check_budget() - deal_credits_used(conn) < 3:
        print("  Deal check skipped: this period's deal-check budget is used up.")
        return False
    if CREDITS_LEFT is None:
        print("  Deal check skipped: SerpAPI credits unknown.")
        return False
    if CREDITS_LEFT - 3 < CREDIT_RESERVE:
        print("  Deal check skipped: SerpAPI credits too low.")
        return False
    return True


def sensible(option: dict) -> bool:
    """No layover longer than DEAL_CHECK_MAX_LAYOVER_MIN, and none overnight."""
    return all(
        isinstance(l.get("duration"), int) and l["duration"] <= DEAL_CHECK_MAX_LAYOVER_MIN and not l.get("overnight")
        for l in option.get("layovers") or []
    )


def pick_option(options: list[dict], token: str) -> dict | None:
    """Cheapest sensible option that has the token needed for the next step, else the cheapest."""
    usable = sorted((o for o in options if o.get(token) and isinstance(o.get("price"), (int, float))),
                    key=lambda o: o["price"])
    return next((o for o in usable if sensible(o)), usable[0] if usable else None)


def trip_summary(option: dict) -> dict:
    legs = option.get("flights") or []
    first, last = (legs[0] if legs else {}), (legs[-1] if legs else {})
    return {
        "from": (first.get("departure_airport") or {}).get("id", ""),
        "to": (last.get("arrival_airport") or {}).get("id", ""),
        "depart": (first.get("departure_airport") or {}).get("time", ""),
        "arrive": (last.get("arrival_airport") or {}).get("time", ""),
        "airline": " / ".join(dict.fromkeys(l.get("airline", "") for l in legs if l.get("airline"))),
        "layovers": [[l.get("id", ""), l.get("duration")] for l in option.get("layovers") or []],
        "total_min": option.get("total_duration"),
    }


def price_insights_summary(data: dict) -> dict | None:
    """Google's price insights from a Flights search (typical range, level, daily price history),
    kept small for deal_checks and the dashboard. None if the response has none."""
    insights = data.get("price_insights") or {}
    low, high = (list(insights.get("typical_price_range") or []) + [None, None])[:2]
    prices = sorted(p[1] for p in insights.get("price_history") or []
                    if isinstance(p, (list, tuple)) and len(p) > 1 and isinstance(p[1], (int, float)))
    if low is None and not prices and not insights.get("price_level"):
        return None
    out = {"level": insights.get("price_level") or "", "typical_low": low, "typical_high": high,
           "lowest": insights.get("lowest_price")}
    if prices:
        out.update({"history_days": len(prices), "history_min": prices[0],
                    "history_median": prices[len(prices) // 2], "history_max": prices[-1]})
    return out


def apply_bag_estimate(result: dict) -> None:
    """Add the estimated carry-on fee to a deal check whose price Google gives without one.

    With a carry-on asked for, Google prices Frontier at the fare that includes one ("1 free
    carry-on"). Allegiant and Breeze sell the bag separately and Google's price leaves it out
    (Orlando, Dec 10: Allegiant $197 with no bag listed, and Houston's Expedia fare said "No
    carry-on bags"). If no fare listed carries a free carry-on, the fee from CARRY_ON_FEES_RT is
    added to the price. Marked in the check as `bags_priced` so it is only done once."""
    if "bags_priced" in result or "out" not in result:
        return
    result["bags_priced"] = True
    if any("free carry-on" in str(b).lower() for f in result.get("fares") or [] for b in f.get("bags") or []):
        return
    airlines = " / ".join(str((result.get(k) or {}).get("airline", "")) for k in ("out", "back")).lower()
    fee = next((v for k, v in CARRY_ON_FEES_RT.items() if k in airlines), 0)
    if not fee or not isinstance(result.get("price"), (int, float)):
        return
    result["bag_est"] = fee
    result["price"] += fee
    if isinstance((result.get("cheapest") or {}).get("price"), (int, float)):
        result["cheapest"]["price"] += fee
    result["bags_note"] = f"Google's price leaves out the carry-on; ${fee} estimated bag fee added"


def fix_stored_checks(conn: sqlite3.Connection) -> None:
    """One-time: apply apply_bag_estimate() to checks saved before it existed."""
    for key, raw in conn.execute("SELECT deal_key, data FROM deal_checks").fetchall():
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        if "bags_priced" in data:
            continue
        apply_bag_estimate(data)
        conn.execute("UPDATE deal_checks SET data = ? WHERE deal_key = ?", (json.dumps(data), key))
    conn.commit()


DEAL_CHECK_CACHE_HOURS = 24


def _cached_deal_check(conn: sqlite3.Connection, deal_key: str) -> dict | None:
    """Return a finished deal check made within the last DEAL_CHECK_CACHE_HOURS, or None."""
    row = conn.execute(
        "SELECT checked_at, data FROM deal_checks WHERE deal_key = ?", (deal_key,)
    ).fetchone()
    if not row:
        return None
    checked_at, raw = row
    try:
        checked_dt = datetime.fromisoformat(checked_at)
        if checked_dt.tzinfo is None:
            checked_dt = checked_dt.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - checked_dt >= timedelta(hours=DEAL_CHECK_CACHE_HOURS):
            return None
        cached = json.loads(raw)
        # Only a finished check is reused. A partial one (a later lookup failed, say with a rate
        # limit) is looked up again, so an alert never goes out with the return flight missing.
        if isinstance(cached, dict) and cached.get("status") in ("ok", "no-flights") and "error" not in cached:
            return cached
    except (TypeError, ValueError):
        return None
    return None


def check_deal(conn: sqlite3.Connection, deal_key: str, airport_code: str, start_date: str, end_date: str) -> dict | None:
    """Look up the exact trip from SLC/PVU with a carry-on: outbound, return and booking
    options (3 credits). Returns a cached summary if checked within DEAL_CHECK_CACHE_HOURS,
    or None when no check was made."""
    if not airport_code:
        return None
    cached = _cached_deal_check(conn, deal_key)
    if cached is not None:
        print(f"  Using cached deal check for {deal_key} ({cached.get('checked_at', 'recent')}).")
        return cached
    if not can_afford_deal_check(conn):
        return None
    base = {
        "departure_id": DEPARTURE_AIRPORTS, "arrival_id": airport_code,
        "outbound_date": start_date, "return_date": end_date,
        "type": 1, "stops": MAX_STOPS, "bags": SEARCH_BAGS,
    }
    result: dict = {"status": "partial", "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        spend_deal_credit(conn)
        first = fetch_flights(base)
        options = flight_options(first)
        insights = price_insights_summary(first)
        if insights:
            result["insights"] = insights  # free with the search: Google's typical range and recent prices
        outbound = pick_option(options, "departure_token")
        if outbound is None:
            result["status"] = "no-flights"
            return result
        result["out"] = trip_summary(outbound)
        result["price"] = outbound["price"]
        priced = [o for o in options if _is_num(o.get("price"))]
        cheapest = min(priced, key=lambda o: o["price"]) if priced else None
        if cheapest is not None and cheapest["price"] < outbound["price"]:
            # Google's round-trip price for its cheapest outbound, skipped because of a long
            # or overnight layover (its return isn't looked up).
            result["cheapest"] = {"price": cheapest["price"], "out": trip_summary(cheapest)}
        spend_deal_credit(conn)
        ret = pick_option(flight_options(fetch_flights({**base, "departure_token": outbound["departure_token"]})),
                          "booking_token")
        if ret is not None:
            result["back"] = trip_summary(ret)
            if _is_num(ret.get("price")):
                result["price"] = ret["price"]
            airlines = f"{result['out']['airline']} / {result['back']['airline']}".lower()
            if not (any(a in airlines for a in CARRY_ON_FEES_RT) or "united" in airlines):
                # These airlines include a carry-on on every fare, and the price above already
                # has one, so the booking options would only repeat it: save the credit.
                result["fares"] = []
                result["bags_note"] = "carry-on included on every fare"
                result["bags_priced"] = True
                result["status"] = "ok"
                return result
            spend_deal_credit(conn)
            booking = fetch_flights({**base, "booking_token": ret["booking_token"]})
            fares = []
            for opt in (booking.get("booking_options") or [])[:4]:
                t = opt.get("together") or {}
                bags = t.get("baggage_prices") or []
                fares.append({"seller": t.get("book_with", ""), "title": t.get("option_title", ""),
                              "price": t.get("price"), "bags": bags[:3]})
            result["fares"] = fares
            result["status"] = "ok"
            apply_bag_estimate(result)
    except Exception as exc:
        print(f"  Deal check incomplete: {redact(str(exc))}")
        result["error"] = redact(str(exc))[:200]
    finally:
        if "out" in result:
            conn.execute(
                """
                INSERT INTO deal_checks (deal_key, checked_at, data) VALUES (?, ?, ?)
                ON CONFLICT(deal_key) DO UPDATE SET checked_at = excluded.checked_at, data = excluded.data
                """,
                (deal_key, result["checked_at"], json.dumps(result)),
            )
            conn.commit()
    return result


FASTEST_OUT: dict[tuple[str, str], int] = {}


def fastest_flight_out(city: str, country: str) -> int | None:
    """The fastest flight out (minutes, layovers included) seen for this destination in the
    price history, read once per run. None if there's none."""
    if not FASTEST_OUT:
        FASTEST_OUT[("", "")] = 0  # marks the history as read
        for path in glob.glob(os.path.join(HISTORY_DIR, "prices-*.csv")):
            try:
                with open(path, newline="", encoding="utf-8") as fh:
                    for row in csv.DictReader(fh):
                        try:
                            mins = int(float(row.get("flight_duration_min") or 0))
                        except ValueError:
                            continue
                        key = (row.get("city") or "", row.get("country") or "")
                        if mins > 0 and (key not in FASTEST_OUT or mins < FASTEST_OUT[key]):
                            FASTEST_OUT[key] = mins
            except OSError:
                continue
    return FASTEST_OUT.get((city, country))


OWN_USUAL: dict[tuple[str, str], int | None] = {}


def own_usual(city: str, country: str) -> int | None:
    """This destination's usual price from our own history: the median of its cheapest fare per
    day over the USUAL_DAYS days before today (Utah time), with at least USUAL_MIN_DAYS days of
    data. One-month searches and old hub rows don't count, as on the dashboard. Read once per run.
    None if there isn't enough history."""
    if not OWN_USUAL:
        OWN_USUAL[("", "")] = None  # marks the history as read
        today = datetime.now(UTAH_TIME).date()
        daily: dict[tuple[str, str], dict] = {}
        for path in glob.glob(os.path.join(HISTORY_DIR, "prices-*.csv")):
            try:
                with open(path, newline="", encoding="utf-8") as fh:
                    for row in csv.DictReader(fh):
                        if row.get("scan") != "direct" or (row.get("source") or "").startswith("month-"):
                            continue
                        try:
                            day = datetime.fromisoformat(row["observed_at"]).astimezone(UTAH_TIME).date()
                            total = int(float(row["total_price"]))
                        except (KeyError, TypeError, ValueError):
                            continue
                        if not 1 <= (today - day).days <= USUAL_DAYS:
                            continue
                        days = daily.setdefault((row.get("city") or "", row.get("country") or ""), {})
                        if day not in days or total < days[day]:
                            days[day] = total
            except OSError:
                continue
        for key, days in daily.items():
            if len(days) >= USUAL_MIN_DAYS:
                v = sorted(days.values())
                n = len(v)
                median = v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2
                OWN_USUAL[key] = int(median + 0.5)
    return OWN_USUAL.get((city, country))


def alert_line(city: str, country: str) -> int:
    """The most a fare to this destination can cost and still alert: its alert price or, once it
    has a usual price of its own, 10% (ALERT_MIN_DROP_PCT) under that, whichever is lower. The
    dashboard shows this as "alerts at". (An exceptional Deals discount can still alert above it.)"""
    line = get_threshold(city, country)
    usual = own_usual(city, country)
    if ALERT_MIN_DROP_PCT and usual:
        line = min(line, math.floor(usual * (100 - ALERT_MIN_DROP_PCT) / 100 + 1e-9))
    return line


def slow_note(city: str, country: str, minutes) -> str:
    """ "about 8h slower than the fastest seen (2h 49m): likely a long layover", or ""."""
    if not isinstance(minutes, (int, float)) or minutes <= 0:
        return ""
    fastest = fastest_flight_out(city, country)
    if not fastest or minutes - fastest <= SLOW_EXTRA_MIN:
        return ""
    return (f"about {round((minutes - fastest) / 60)}h slower than the fastest seen ({fmt_gap(fastest)}): "
            "likely a long layover")


# Cities that share a fare are named for the one nearest the airport, except these pairs: either
# airport works for both, so alerts name both, in this order (also in dashboard/index.html).
SHARED_CITIES = [("Miami", "Fort Lauderdale")]


def airport_spots() -> dict:
    """Airport coordinates by code (dashboard/airports.json: North America and Hawaii)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dashboard", "airports.json")
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)["airports"]
    except Exception as exc:
        print(f"Airport list not read, so shared fares keep the first city's name: {exc}")
        return {}


def airport_miles(dest: dict, spots: dict) -> float:
    """Miles in a straight line from a city to the airport its fare uses; infinity if unknown."""
    spot = spots.get((dest.get("destination_airport") or {}).get("code"))
    gps = dest.get("gps_coordinates") or {}
    lat, lon = gps.get("latitude"), gps.get("longitude")
    if not spot or not _is_num(lat) or not _is_num(lon):
        return math.inf
    a, b = math.radians(spot[0]), math.radians(lat)
    h = (math.sin((b - a) / 2) ** 2
         + math.cos(a) * math.cos(b) * math.sin(math.radians(lon - spot[1]) / 2) ** 2)
    return 7918 * math.asin(math.sqrt(h))


def shared_fares(destinations: list[dict]) -> tuple[dict, set]:
    """Explore lists every city an airport serves, even ones far away, so one fare can show up
    more than once (Kenai is listed for Anchorage's airport, Baltimore for Washington Dulles).
    Same airport, dates and price = one destination: the city nearest the airport, or the first
    one Explore returned if that isn't known. SHARED_CITIES keep both names. Returns (names by id
    for those, ids of the others to skip)."""
    groups: dict = {}
    for d in destinations:
        code = (d.get("destination_airport") or {}).get("code")
        if code and d.get("name") and isinstance(d.get("flight_price"), (int, float)):
            groups.setdefault((code, d.get("start_date"), d.get("end_date"), d["flight_price"]), []).append(d)
    shared = [g for g in groups.values() if len({d["name"] for d in g}) > 1]
    spots = airport_spots() if shared else {}
    shown, skip = {}, set()
    for group in shared:
        nearest = min(group, key=lambda d: airport_miles(d, spots))
        for pair in SHARED_CITIES:
            if set(pair) <= {d["name"] for d in group}:
                nearest = next(d for d in group if d["name"] == pair[0])
                shown[id(nearest)] = " / ".join(pair)
        skip.update(id(d) for d in group if d is not nearest)
    return shown, skip


def process_destinations(
    conn: sqlite3.Connection,
    destinations: list[dict],
    origin_label: str,
    bags_included: bool = False,
):
    destinations = [d for d in (destinations or []) if isinstance(d, dict)]
    log_prices(destinations, origin_label, bags_included)
    remember_places(conn, destinations)

    def priority(dest: dict):
        """Best deals first, so limited deal-check credits go to them: fares under their
        ceiling by how far under, then bargains over the ceiling by discount."""
        price = dest.get("flight_price")
        if not _is_num(price) or price <= 0:
            return (2, 0)
        city_raw = dest.get("name")
        city = city_raw if isinstance(city_raw, str) else ""
        country_raw = dest.get("country")
        country = country_raw if isinstance(country_raw, str) and country_raw.strip() else "United States"
        airline_raw = dest.get("airline")
        airline = airline_raw if isinstance(airline_raw, str) else ""
        est = price + (0 if bags_included else get_carry_on_surcharge(airline, country))
        ratio = est / get_threshold(city, country)
        discount = dest.get("_discount") if _is_num(dest.get("_discount")) else 0
        return (0, ratio) if ratio <= 1 else (1, -discount)

    shown_as, merged_away = shared_fares(destinations)

    for dest in sorted(destinations, key=priority):
        if id(dest) in merged_away:
            continue  # the same flight as a city nearer the airport (e.g. Baltimore and Washington Dulles)
        base_price = dest.get("flight_price")
        city = dest.get("name")
        country_raw = dest.get("country")
        country = country_raw if isinstance(country_raw, str) and country_raw.strip() else "United States"
        start_date = dest.get("start_date")
        end_date = dest.get("end_date")
        airline_raw = dest.get("airline")
        airline = airline_raw if isinstance(airline_raw, str) and airline_raw.strip() else "Multiple airlines"
        stops_raw = dest.get("number_of_stops")
        stops = stops_raw if isinstance(stops_raw, int) and not isinstance(stops_raw, bool) else None
        duration_raw = dest.get("flight_duration")
        duration_mins = duration_raw if _is_num(duration_raw) else None
        dest_airport = dest.get("destination_airport") if isinstance(dest.get("destination_airport"), dict) else {}
        airport_code = dest_airport.get("code", "") if isinstance(dest_airport.get("code"), str) else ""

        if (not _is_num(base_price) or base_price <= 0
                or not isinstance(city, str) or not city.strip()
                or not isinstance(start_date, str) or not start_date.strip()
                or not isinstance(end_date, str) or not end_date.strip()):
            continue

        if country == "United States" and duration_mins is not None and duration_mins > (MAX_DOMESTIC_HOURS * 60):
            continue

        # With bags_included the search already priced a carry-on, so nothing is added.
        bag_fee = 0 if bags_included else get_carry_on_surcharge(airline, country)
        effective_price = base_price + bag_fee
        total_price = effective_price
        ceiling = get_threshold(city, country)

        if city in HAWAII_CITIES or city in FLORIDA_GULF_CITIES:
            fee_note = f" (${base_price}+${bag_fee} bag)" if bag_fee else ""
            print(
                f"  Beach watch -> {city}: ${effective_price}{fee_note} "
                f"({start_date} to {end_date}, {airline})"
            )

        if not is_watched(city, country):
            continue  # logged above, but not a place you'd go (see WARM_BEACHES_ONLY_ABROAD)

        discount = dest.get("_discount") if isinstance(dest.get("_discount"), (int, float)) else 0
        exceptional = discount >= EXCEPTIONAL_DISCOUNT_PCT and total_price > ceiling
        if total_price > ceiling and not exceptional:
            continue
        usual_here = own_usual(city, country)
        if (not exceptional and ALERT_MIN_DROP_PCT and usual_here
                and total_price > usual_here * (1 - ALERT_MIN_DROP_PCT / 100)):
            print(f"  Not a drop: {city} ${total_price} is under the ${ceiling} alert price but not "
                  f"{ALERT_MIN_DROP_PCT}% under its usual ${usual_here}.")
            STATUS.setdefault("not_a_drop", []).append({"city": city, "price": total_price, "usual": usual_here})
            continue

        # One alert per destination: a fare re-alerts only when it drops $25 below the last
        # one, whatever its dates, or after a while (RE_ALERT_AFTER_DAYS, RE_ALERT_ANY_DAYS). Keys with dates (before Nov 30, 2026) still count.
        deal_key = f"{origin_label}|{city}"
        trip_key = f"{origin_label}|{city}|{start_date}|{end_date}"
        row = conn.execute(
            "SELECT MIN(lowest_price), MAX(last_alerted) FROM seen_deals WHERE deal_key = ? OR deal_key LIKE ?",
            (deal_key, deal_key.replace("%", "") + "|%"),
        ).fetchone()
        row = row if row is not None and row[0] is not None else None
        stale = False
        if row is not None and row[1]:
            try:
                age = datetime.now(timezone.utc) - datetime.fromisoformat(row[1])
                stale = ((age >= timedelta(days=RE_ALERT_AFTER_DAYS) and effective_price <= row[0])
                         or (RE_ALERT_ANY_DAYS > 0 and age >= timedelta(days=RE_ALERT_ANY_DAYS)))
            except ValueError:
                pass
        seen_prices = [row[0]] if row is not None else []
        if seen_prices and effective_price > (min(seen_prices) - RE_ALERT_DROP) and not stale:
            continue

        check = check_deal(conn, trip_key, airport_code, start_date, end_date)
        checked_prices = [p for p in ((check or {}).get("price"), ((check or {}).get("cheapest") or {}).get("price"))
                          if isinstance(p, (int, float))]
        best_checked = min(checked_prices) if checked_prices else None
        line = alert_line(city, country)
        if best_checked is not None and best_checked > line and not exceptional:
            # The real trip costs more than the "alerts at" line: no push. Remembered at the
            # search price, so it's checked again only after a $25 drop.
            print(f"  Alert skipped: {city} checked at ${best_checked}, over the ${line} alert price "
                  f"(search showed ${effective_price}).")
            remember_price(conn, deal_key, effective_price)
            continue
        rose = False  # a checked price over the line is skipped above, so every alert is within it

        flights_url = _safe_http_url(
            dest.get("link"),
            "https://www.google.com/travel/flights?hl=en&gl=us&curr=USD",
        )

        code_label = f" ({airport_code})" if airport_code else ""
        drop_note = ""
        if row:
            if effective_price > row[0]:
                drop_note = f" (last alert ${row[0]})"
            elif effective_price > row[0] - RE_ALERT_DROP:
                drop_note = f" (back at ${row[0]} or less)"
            else:
                drop_note = f" (down from ${row[0]})"
        tag = f"[{discount}% OFF] " if exceptional else ""
        usual = dest.get("_usual")

        route_label = departure_airport(dest, DEPARTURE_AIRPORTS.split(",")) or origin_label
        # A checked price is for this exact trip with a carry-on, so it leads.
        checked_price = best_checked
        headline_price = checked_price if checked_price is not None else total_price
        price_label = f"${headline_price}"

        if check and check.get("out", {}).get("from"):
            route_label = check["out"]["from"]
        rose_note = f" (up from ${effective_price})" if rose else ""
        title = (
            f"{tag}{price_label} RT/person: {route_label} -> "
            f"{shown_as.get(id(dest), city)}{code_label}{drop_note}{rose_note}"
        )
        # Short on purpose: the title names the trip, and the rest is a tap away. The last
        # lines appear only when there is something to watch out for.
        stop_text = "nonstop" if stops == 0 else (f"{stops} stop" if stops else "1 stop or less")
        lines = [
            f"{short_dates(start_date, end_date)}, {airline}, {stop_text}",
            f"${headline_price * FAMILY_SIZE} for {FAMILY_SIZE}, carry-on included",
        ]
        usual_price = usual or usual_here
        if _is_num(usual_price) and usual_price > headline_price:
            lines.append(f"Usually ${usual_price}")
        if slow := slow_note(city, country, duration_mins):
            lines.append(f"Flight out {slow}")
        longer = (check or {}).get("cheapest")
        if longer and longer.get("price") == checked_price and _is_num((check or {}).get("price")):
            lines.append(f"Long layover at this price. Without one: ${check['price']}")
        if exceptional and headline_price > ceiling:
            lines.append(f"Over your ${ceiling} alert price, but an exceptional bargain")
        if checked_price is None:
            lines.append("Price not checked" + ("; includes an estimated bag fee" if bag_fee else ""))
        lines.append("Tap to view flights")
        body = "\n".join(lines)

        if (route_label in ("SLC", "PVU") and re.fullmatch(r"[A-Z]{3}", airport_code or "")):
            # A search with the stop, length and layover limits, not the Explore page.
            flights_url = flights_search_link(
                route_label, airport_code, start_date, end_date, FAMILY_SIZE,
                duration_mins if isinstance(duration_mins, (int, float)) else None)

        try:
            send_push(title, body, flights_url)
        except Exception as exc:
            # Not saved as seen, so it is retried on the next run.
            record_error(f"Push failed for {city}: {exc}")
            continue
        print(f"Alert sent: {title}")
        log_alert(conn, title, shown_as.get(id(dest), city), checked_price if checked_price is not None else total_price, flights_url)

        if GROUPME_BOT_ID:
            group_url = flights_url
            if (route_label in ("SLC", "PVU") and re.fullmatch(r"[A-Z]{3}", airport_code or "")):
                # Same search as the alert's link, priced for one traveler.
                group_url = flights_search_link(
                    route_label, airport_code, start_date, end_date, 1, duration_mins)
            try:
                send_groupme(group_message(
                    shown_as.get(id(dest), city), headline_price, usual or usual_here,
                    bool(bag_fee) and checked_price is None,
                    start_date, end_date, route_label, airline, stops, group_url))
            except Exception as exc:
                # The alert itself already went out, so it is not sent again.
                record_error(f"GroupMe post failed for {city}: {exc}")

        conn.execute(
            """
            INSERT INTO seen_deals (deal_key, lowest_price, last_alerted)
            VALUES (?, ?, ?)
            ON CONFLICT(deal_key) DO UPDATE SET
                lowest_price = excluded.lowest_price,
                last_alerted = excluded.last_alerted
            """,
            (deal_key, effective_price, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()


AREA_IDS = {  # Google's IDs for regions, used as Explore's arrival_area_id (Hawaii is /m/03gh4)
    "caribbean": "/m/0261m",
    "mexico": "/m/0b90_r",
    "alaska": "/m/0hjy",
    "central-america": "/m/01tzh",
}
AREA_SEARCHES = set(AREA_IDS) | {"everywhere"}


def run_area_test(areas: list[str], month: int = 0):
    """Manual test (1 SerpAPI credit per search): what Explore returns from SLC/PVU for a
    region or for "everywhere", optionally for one month only. No alerts."""
    for area in areas:
        name = area.lower()
        kwargs = {"bags": SEARCH_BAGS}
        if month:
            kwargs["month"] = month
        if name == "everywhere":
            area_id = "no area"
        else:
            area_id = AREA_IDS.get(name, area)
            kwargs["arrival_area_id"] = area_id
        label = f"{area} ({area_id}{f', month {month}' if month else ''})"
        try:
            dests = fetch_explore_deals(TRIP_DURATIONS[0], **kwargs)
        except Exception as exc:
            print(f"{label}: failed - {redact(str(exc))[:150]}")
            continue
        priced = sorted((d for d in dests if isinstance(d.get("flight_price"), (int, float))),
                        key=lambda d: d["flight_price"])
        countries = collections.Counter(d.get("country") or "?" for d in dests)
        watched = sum(1 for d in priced if is_watched(d.get("name") or "", d.get("country") or ""))
        print(f"{label}: {len(dests)} destinations, {len(priced)} with a price ({watched} watched); "
              + ", ".join(f"{c} {n}" for c, n in countries.most_common()))
        for d in priced[:40]:
            watched = "" if is_watched(d.get("name") or "", d.get("country") or "") else "  [not watched]"
            print(f"  {d.get('name')}, {d.get('country')}: ${d['flight_price']} {d.get('airline') or '?'}"
                  f", {d.get('number_of_stops')} stop(s), {fmt_gap(d.get('flight_duration') or 0)} out, "
                  f"{d.get('start_date')} to {d.get('end_date')}; alert price ${get_threshold(d.get('name') or '', d.get('country') or '')}"
                  + watched)


SEARCH_TESTS_PATH = os.path.join(HISTORY_DIR, "search-tests.json")
US_AREA_ID = "/m/09c7w0"       # Google's ID for the United States
BEACHES_INTEREST = "/m/0b3yr"  # Explore's "beaches" interest


def known_cities() -> set[str]:
    """Every city the price history has seen: what the normal searches already return."""
    cities: set[str] = set()
    for path in glob.glob(os.path.join(HISTORY_DIR, "prices-*.csv")):
        try:
            with open(path, newline="", encoding="utf-8") as fh:
                cities.update(row.get("city") or "" for row in csv.DictReader(fh))
        except OSError:
            continue
    return cities


def run_search_test():
    """Manual test, 4 SerpAPI credits: do other Explore options and the calendar search return
    more useful data than the normal search? Each Explore variant is compared with the cities the
    price history already has. Results go to data/history/search-tests.json. No alerts."""
    known = known_cities()
    base = {"bags": SEARCH_BAGS}
    explore = [
        ("Explore, max_price $300", {**base, "extra": {"max_price": 300}}),
        ("Explore, beaches interest", {**base, "extra": {"interest": BEACHES_INTEREST}}),
        ("Explore, United States only", {**base, "arrival_area_id": US_AREA_ID}),
    ]
    results = []
    for label, kwargs in explore:
        entry = {"test": label, "tested_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        try:
            dests = fetch_explore_deals(TRIP_DURATIONS[0], **kwargs)
            priced = sorted((d for d in dests if isinstance(d.get("flight_price"), (int, float))),
                            key=lambda d: d["flight_price"])
            new = [d for d in priced if (d.get("name") or "") not in known]
            entry.update({
                "destinations": len(dests), "priced": len(priced), "not_in_history": len(new),
                "new": [{"city": d.get("name"), "country": d.get("country"), "price": d["flight_price"],
                         "dates": f"{d.get('start_date')} to {d.get('end_date')}"} for d in new[:25]],
                "cheapest": [{"city": d.get("name"), "price": d["flight_price"]} for d in priced[:5]],
            })
            print(f"{label}: {len(dests)} destinations, {len(priced)} priced, {len(new)} not seen in the history: "
                  + ", ".join(f"{d.get('name')} ${d['flight_price']}" for d in new[:12]))
        except Exception as exc:
            entry["error"] = redact(str(exc))[:200]
            print(f"{label}: failed - {entry['error']}")
        results.append(entry)

    # The calendar search: how far ahead does one lookup reach, and what does it return?
    start = (datetime.now(UTAH_TIME) + timedelta(days=30)).date()
    end = start + timedelta(days=180)
    entry = {"test": "Calendar, SLC to STT, 9-day trips", "tested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "asked": f"{start} to {end}"}
    try:
        query = urlencode({"engine": "google_flights_calendar", "departure_id": "SLC", "arrival_id": "STT",
                           "date_range_start": str(start), "date_range_end": str(end), "round_trip_days": 9,
                           "currency": "USD", "gl": "us", "hl": "en", "api_key": SERPAPI_KEY})
        with urlopen(Request(f"https://serpapi.com/search?{query}"), timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if "error" in data:
            raise RuntimeError(data["error"])
        days = [p for p in data.get("prices") or [] if isinstance(p.get("price"), (int, float))]
        entry.update({"days": len(days),
                      "first": min((p["outbound_date"] for p in days), default=None),
                      "last": max((p["outbound_date"] for p in days), default=None),
                      "cheapest": min((p["price"] for p in days), default=None),
                      "low_price_days": [p["outbound_date"] for p in days if p.get("low_price")][:30]})
        print(f"Calendar SLC-STT: {len(days)} days priced, {entry['first']} to {entry['last']} (asked {start} to {end}), "
              f"cheapest ${entry['cheapest']}, {len(entry['low_price_days'])} low-price days")
    except Exception as exc:
        entry["error"] = redact(str(exc))[:200]
        print(f"Calendar: failed - {entry['error']}")
    results.append(entry)

    if not DRY_RUN:
        os.makedirs(HISTORY_DIR, exist_ok=True)
        try:
            with open(SEARCH_TESTS_PATH, encoding="utf-8") as fh:
                old = json.load(fh)
        except (OSError, ValueError):
            old = []
        with open(SEARCH_TESTS_PATH, "w", encoding="utf-8") as fh:
            json.dump(old + results, fh, indent=1)
        print(f"Saved to {SEARCH_TESTS_PATH}.")
    for entry in results:
        if "error" in entry:
            record_error(f"{entry['test']} failed: {entry['error']}")


PVU_SEARCH = False            # Off since Jan 1, 2027: never found a deal. True = while twice-daily mode is on, also
                              # search from PVU alone (1 credit a run)
PVU_SEARCH_PATH = os.path.join(HISTORY_DIR, "pvu-search.csv")
PVU_SEARCH_COLUMNS = ["observed_at", "city", "country", "airport", "start_date", "end_date", "airline",
                      "stops", "flight_duration_min", "pvu_price", "combined_price", "combined_airline"]


def run_pvu_search(conn: sqlite3.Connection, dur: int, combined: list[dict]):
    """Data only, no alerts: what Explore shows leaving from Provo alone, next to the SLC/PVU
    search's price for the same city. The combined search already returns the cheaper airport, so
    this shows what Provo costs when Salt Lake is cheaper. Saved to data/history/pvu-search.csv."""
    if not (PVU_SEARCH and twice_daily_on()):
        return
    batch = safe_fetch("PVU", dur, departure_id="PVU", bags=SEARCH_BAGS, conn=conn)
    by_city = {d.get("name"): d for d in combined if isinstance(d.get("flight_price"), (int, float))}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows, as_cheap, close = [], 0, 0
    for d in batch:
        price = d.get("flight_price")
        if not isinstance(price, (int, float)):
            continue
        other = by_city.get(d.get("name"))
        rows.append({
            "observed_at": now, "city": d.get("name"), "country": d.get("country") or "",
            "airport": (d.get("destination_airport") or {}).get("code", ""),
            "start_date": d.get("start_date") or "", "end_date": d.get("end_date") or "",
            "airline": d.get("airline") or "", "stops": d.get("number_of_stops", ""),
            "flight_duration_min": d.get("flight_duration") or "", "pvu_price": price,
            "combined_price": other["flight_price"] if other else "",
            "combined_airline": (other.get("airline") or "") if other else "",
        })
        if other:
            as_cheap += price <= other["flight_price"]
            close += price <= other["flight_price"] + 30
    print(f"PVU only: {len(rows)} priced destinations; {as_cheap} as cheap as the SLC/PVU search, "
          f"{close} within $30 of it.")
    if rows and not DRY_RUN:
        os.makedirs(HISTORY_DIR, exist_ok=True)
        new_file = not os.path.exists(PVU_SEARCH_PATH)
        with open(PVU_SEARCH_PATH, "a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=PVU_SEARCH_COLUMNS)
            if new_file:
                writer.writeheader()
            writer.writerows(rows)


# Manual calendar sweep: one Calendar lookup (1 credit) prices every departure date for about 6
# months for one route, so this builds each destination's own price curve and usual price by month.
CALENDAR_SWEEP = {
    "HNL": "Honolulu", "OGG": "Maui", "LIH": "Kauai", "KOA": "Kailua-Kona",
    "CUN": "Cancún", "SJD": "Los Cabos", "PVR": "Puerto Vallarta",
    "SJU": "San Juan", "STT": "Saint Thomas", "STX": "Saint Croix", "MBJ": "Montego Bay",
    "PUJ": "Punta Cana", "NAS": "Nassau", "AUA": "Aruba",
    "MCO": "Orlando", "TPA": "Tampa", "MIA": "Miami", "RSW": "Fort Myers", "PNS": "Pensacola",
    "SAN": "San Diego", "LAX": "Los Angeles", "SEA": "Seattle", "ANC": "Anchorage",
    "YUL": "Montreal", "YVR": "Vancouver", "LAS": "Las Vegas", "PHX": "Phoenix",
    "DFW": "Dallas", "ATL": "Atlanta", "ORD": "Chicago", "JFK": "New York", "BOS": "Boston",
    "MSY": "New Orleans",
}
CALENDAR_SWEEP_TRIP_DAYS = 7
CALENDAR_SWEEP_PATH = os.path.join(HISTORY_DIR, "calendar-sweep.csv")
CALENDAR_SWEEP_COLUMNS = ["observed_at", "departure", "airport", "city", "outbound_date", "return_date",
                          "price", "low_price"]


def fetch_calendar_prices(airport: str, start: date, end: date, departure: str = "SLC") -> list[dict]:
    """One Google Flights Calendar lookup (1 credit): a price per departure date. Raises on errors.
    These are base fares: the Calendar ignores the carry-on option, so budget airlines' prices
    exclude the bag (Las Vegas: Frontier $38 basic vs $102 with a carry-on, Dec 8, 2026)."""
    query = urlencode({"engine": "google_flights_calendar", "departure_id": departure, "arrival_id": airport,
                       "date_range_start": str(start), "date_range_end": str(end),
                       "round_trip_days": CALENDAR_SWEEP_TRIP_DAYS, "stops": MAX_STOPS,
                       "currency": "USD", "gl": "us", "hl": "en", "api_key": SERPAPI_KEY})
    data = _serpapi_get_json(f"https://serpapi.com/search?{query}", timeout=30)
    return [p for p in (data.get("prices") or []) if isinstance(p, dict) and _is_num(p.get("price"))]


def run_calendar_sweep():
    """Manual run, 1 SerpAPI credit per destination in CALENDAR_SWEEP: every departure date in the
    next 6 months for 7-day trips from SLC, up to 1 stop, saved to data/history/calendar-sweep.csv.
    Base fares (no carry-on on budget airlines), so use them for the shape of each route's prices.
    No alerts."""
    start = datetime.now(UTAH_TIME).date() + timedelta(days=7)
    end = start + timedelta(days=180)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    for airport, city in CALENDAR_SWEEP.items():
        try:
            days = fetch_calendar_prices(airport, start, end)
        except Exception as exc:
            record_error(f"Calendar sweep for {airport} failed: {redact(str(exc))[:150]}")
            continue
        prices = sorted(p["price"] for p in days)
        low = sum(1 for p in days if p.get("low_price"))
        for p in days:
            rows.append({"observed_at": now, "departure": "SLC", "airport": airport, "city": city,
                         "outbound_date": p.get("outbound_date", ""), "return_date": p.get("return_date", ""),
                         "price": p["price"], "low_price": 1 if p.get("low_price") else 0})
        if prices:
            cheapest = min(days, key=lambda p: p["price"])
            print(f"{airport} {city}: {len(days)} days, cheapest ${cheapest['price']} ({cheapest.get('outbound_date')}), "
                  f"median ${prices[len(prices) // 2]}, {low} low-price days")
        else:
            print(f"{airport} {city}: no prices")
    if rows and not DRY_RUN:
        os.makedirs(HISTORY_DIR, exist_ok=True)
        new_file = not os.path.exists(CALENDAR_SWEEP_PATH)
        with open(CALENDAR_SWEEP_PATH, "a", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CALENDAR_SWEEP_COLUMNS)
            if new_file:
                writer.writeheader()
            writer.writerows(rows)
        print(f"Saved {len(rows)} prices to {CALENDAR_SWEEP_PATH}.")


def run_bags_test():
    """Spend 2 SerpAPI credits to see what the `bags` option does to Explore prices.

    Prints the cheapest fare per destination without and with one carry-on bag.
    If prices rise by about the fees in CARRY_ON_FEES_RT, `bags=1` can replace
    the fee table. If the cheapest airline changes, it also shows carry-on-friendly
    fares that the normal search hides behind a cheaper budget fare.

    If the carry-on search works while the scan is using fee estimates (see
    fetch_general), the pause ends, so the next scan prices carry-ons directly.
    """
    dur = TRIP_DURATIONS[0]
    plain = safe_fetch("no bags", dur)
    with_bag = safe_fetch("1 carry-on bag", dur, bags=1)
    if with_bag and not DRY_RUN and os.path.exists(DB_PATH):
        conn = init_db()
        paused = carry_on_paused_until(conn)
        if paused:
            conn.execute("DELETE FROM seen_deals WHERE deal_key = ?", (CARRY_ON_PAUSE_KEY,))
            conn.commit()
            print(f"Carry-on pricing works again: the fee-estimate pause (until {paused}) is over, "
                  "so the next scan prices carry-ons directly.")
        conn.close()

    def cheapest_by_city(batch):
        best = {}
        for d in batch:
            price, city = d.get("flight_price"), d.get("name")
            if price and city and (city not in best or price < best[city]["flight_price"]):
                best[city] = d
        return best

    a, b = cheapest_by_city(plain), cheapest_by_city(with_bag)
    both = sorted(set(a) & set(b))
    print(
        f"Bags test: {len(a)} destinations without bags, {len(b)} with 1 carry-on, "
        f"{len(both)} in both. (Dates can differ between the two searches.)"
    )
    changed = 0
    deltas: dict[str, list[int]] = {}
    for city in both:
        x, y = a[city], b[city]
        delta = y["flight_price"] - x["flight_price"]
        if x.get("airline") == y.get("airline"):
            deltas.setdefault(x.get("airline", "?"), []).append(delta)
        else:
            changed += 1
        dates = "" if x.get("start_date") == y.get("start_date") else f" [dates {x.get('start_date')} vs {y.get('start_date')}]"
        print(
            f"  {city}: {x.get('airline')} ${x['flight_price']} -> "
            f"{y.get('airline')} ${y['flight_price']} ({delta:+d}){dates}"
        )
    print(f"Cheapest airline changed for {changed} of {len(both)} destinations.")
    for airline, vals in sorted(deltas.items()):
        vals.sort()
        print(f"  Same airline, price change with 1 carry-on: {airline}: median {vals[len(vals) // 2]:+d} (n={len(vals)})")
    report_errors()


def fetch_deals(departure_id: str | None = None, week: bool = False, one_stop: bool = False,
                max_hours: int | None = None) -> dict:
    """One SerpAPI Google Flights Deals search (uses 1 credit). Raises on errors.

    With no departure_id: SLC/PVU, one-week trips, up to 1 stop. With one: only the
    filters asked for (week = one-week trips, one_stop = up to 1 stop).
    """
    params = {"engine": "google_flights_deals", "departure_id": departure_id or DEPARTURE_AIRPORTS}
    if not departure_id:
        week = one_stop = True
    if week:
        params["travel_duration"] = 1  # Deals numbers these differently from Explore: 1 = one week
    if one_stop:
        params["stops"] = MAX_STOPS
    if max_hours:
        params["max_duration"] = max_hours * 60
    query = urlencode({
        **params,
        "adults": ADULTS,
        "currency": "USD",
        "gl": "us",
        "hl": "en",
        "api_key": SERPAPI_KEY,
    })
    return _serpapi_get_json(f"https://serpapi.com/search?{query}", timeout=30)


def describe_option(option: dict) -> str:
    """One Google Flights itinerary on a line: price, legs with airports and times, layovers."""
    legs = option.get("flights") or []
    parts = []
    for leg in legs:
        dep, arr = leg.get("departure_airport") or {}, leg.get("arrival_airport") or {}
        parts.append(
            f"{dep.get('id', '?')} {str(dep.get('time', ''))[11:]} -> {arr.get('id', '?')} "
            f"{str(arr.get('time', ''))[11:]} ({leg.get('airline', '?')} {leg.get('flight_number', '')})".rstrip()
        )
    layovers = ", ".join(
        f"{fmt_gap(l['duration'])} in {l.get('id', '?')}{' overnight' if l.get('overnight') else ''}"
        for l in option.get("layovers") or [] if isinstance(l.get("duration"), int)
    )
    total = option.get("total_duration")
    first_day = str(((legs[0] if legs else {}).get("departure_airport") or {}).get("time", ""))[:10]
    return (
        f"${option.get('price', '?')} {first_day}: " + " | ".join(parts)
        + (f" | layover {layovers}" if layovers else " | nonstop")
        + (f" | total {fmt_gap(total)}" if isinstance(total, int) else "")
        + (f" | {'; '.join(option['extensions'])}" if option.get("extensions") else "")
    )


def run_deal_check(airport: str, start_date: str, end_date: str):
    """Manual test (up to 3 SerpAPI credits): look up one fare in full. Sends no alerts, saves nothing.

    1. The round trip SLC/PVU -> AIRPORT on these dates with a carry-on: outbound
       options, departure airport, times, layovers, Google's typical price range.
    2. The return flights for the cheapest outbound option.
    3. Booking options for that pair, including baggage prices.
    """
    base = {
        "departure_id": DEPARTURE_AIRPORTS,
        "arrival_id": airport,
        "outbound_date": start_date,
        "return_date": end_date,
        "type": 1,
        "stops": MAX_STOPS,
        "bags": SEARCH_BAGS,
    }
    try:
        data = fetch_flights(base)
        insights = data.get("price_insights") or {}
        if insights:
            low, high = (insights.get("typical_price_range") or [None, None])[:2]
            print(
                f"Price insights: lowest ${insights.get('lowest_price')}, level "
                f"'{insights.get('price_level')}', typical ${low}-${high}, "
                f"{len(insights.get('price_history') or [])} days of history"
            )
        else:
            print("Price insights: none in this response")
        outbound = sorted(flight_options(data), key=lambda o: o.get("price") or 10**9)
        print(f"Outbound options with a carry-on ({len(outbound)}), cheapest first:")
        for option in outbound[:6]:
            print("  " + describe_option(option))
        pick = next((o for o in outbound if o.get("departure_token")), None)
        if pick is None:
            print("No departure_token on the outbound options; can't look up returns.")
            return
        returns_data = fetch_flights({**base, "departure_token": pick["departure_token"]})
        returns = sorted(flight_options(returns_data), key=lambda o: o.get("price") or 10**9)
        print(f"Return options for the cheapest outbound ({len(returns)}), cheapest first:")
        for option in returns[:6]:
            print("  " + describe_option(option))
        ret = next((o for o in returns if o.get("booking_token")), None)
        if ret is None:
            print("No booking_token on the return options; skipping booking options.")
            return
        booking = fetch_flights({**base, "booking_token": ret["booking_token"]})
        top_bags = booking.get("baggage_prices")
        if top_bags:
            print(f"Baggage (whole trip): {top_bags}")
        options = booking.get("booking_options") or []
        print(f"Booking options ({len(options)}):")
        for opt in options[:8]:
            together = opt.get("together") or {}
            print(
                f"  {together.get('book_with', '?')}: ${together.get('price', '?')} "
                f"{together.get('option_title', '')} | bags: {together.get('baggage_prices') or 'not listed'}"
                f"{' | separate tickets' if opt.get('separate_tickets') else ''}"
            )
    except Exception as exc:
        record_error(f"Deal check failed: {exc}")
    finally:
        report_errors()


PRICE_RESEARCH_PATH = os.path.join(HISTORY_DIR, "price-research.csv")
PRICE_RESEARCH_MAX_AIRPORTS = 15
PRICE_RESEARCH_COLUMNS = [
    "checked_at", "departure", "airport", "start_date", "end_date", "cheapest", "cheapest_from",
    "cheapest_airline", "cheapest_stops", "lowest_price", "price_level", "typical_low", "typical_high",
    "history_days", "history_min", "history_median", "history_max",
]


def price_research_row(departure: str, airport: str, start_date: str, end_date: str, data: dict) -> dict:
    """One line of price research: the cheapest fare found and Google's price insights."""
    options = sorted((o for o in flight_options(data) if isinstance(o.get("price"), int)),
                     key=lambda o: o["price"])
    cheapest = options[0] if options else {}
    airlines = sorted({leg.get("airline", "?") for leg in cheapest.get("flights") or []})
    insights = data.get("price_insights") or {}
    low, high = (list(insights.get("typical_price_range") or []) + [None, None])[:2]
    prices = sorted(p[1] for p in insights.get("price_history") or []
                    if isinstance(p, (list, tuple)) and len(p) > 1 and isinstance(p[1], (int, float)))
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "departure": departure,
        "airport": airport,
        "start_date": start_date,
        "end_date": end_date,
        "cheapest": cheapest.get("price", ""),
        "cheapest_from": (((cheapest.get("flights") or [{}])[0].get("departure_airport") or {}).get("id", "")
                          if cheapest else ""),
        "cheapest_airline": " and ".join(airlines),
        "cheapest_stops": max(len(cheapest.get("flights") or []) - 1, 0) if cheapest else "",
        "lowest_price": insights.get("lowest_price", ""),
        "price_level": insights.get("price_level", ""),
        "typical_low": low if low is not None else "",
        "typical_high": high if high is not None else "",
        "history_days": len(prices),
        "history_min": prices[0] if prices else "",
        "history_median": prices[len(prices) // 2] if prices else "",
        "history_max": prices[-1] if prices else "",
    }


def run_price_research(airports: list[str], start_date: str, end_date: str, departure: str = "SLC"):
    """Manual research (1 SerpAPI credit per airport): Google's typical price range for each route.

    Searches a round trip from DEPARTURE (SLC by default; "SLC,PVU" includes Provo's budget
    flights, though Google may then leave out its price insights) on these dates, up to 1 stop, with no
    bags, so the prices are comparable with Google Flights and fare sites (add the carry-on fee
    yourself for budget airlines). Prints each result and adds it to
    data/history/price-research.csv, which the workflow saves. Sends no alerts; deals.db is untouched.
    """
    rows = []
    for airport in airports:
        try:
            data = fetch_flights({
                "departure_id": departure,
                "arrival_id": airport,
                "outbound_date": start_date,
                "return_date": end_date,
                "type": 1,
                "stops": MAX_STOPS,
            })
        except Exception as exc:
            record_error(f"Price research for {airport} failed: {exc}")
            continue
        row = price_research_row(departure, airport, start_date, end_date, data)
        rows.append(row)
        if row["typical_low"] != "":
            insight = (f"Google typical ${row['typical_low']}-${row['typical_high']}, "
                       f"level '{row['price_level']}'")
            if row["history_days"]:
                insight += (f", last {row['history_days']} days ${row['history_min']}-"
                            f"${row['history_max']} (median ${row['history_median']})")
        else:
            insight = "no price insights in this response"
        cheapest = (f"${row['cheapest']} {row['cheapest_airline']} from {row['cheapest_from'] or '?'}"
                    f" ({'nonstop' if row['cheapest_stops'] == 0 else '1 stop'})"
                    if row["cheapest"] != "" else "no fares")
        print(f"{departure}-{airport} {start_date} to {end_date}: cheapest {cheapest}; {insight}")
    if rows and not DRY_RUN:
        try:
            os.makedirs(HISTORY_DIR, exist_ok=True)
            new_file = not os.path.exists(PRICE_RESEARCH_PATH)
            with open(PRICE_RESEARCH_PATH, "a", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=PRICE_RESEARCH_COLUMNS)
                if new_file:
                    writer.writeheader()
                writer.writerows(rows)
            print(f"Saved {len(rows)} line(s) to {PRICE_RESEARCH_PATH}.")
        except Exception as exc:
            print(f"Price research not saved: {redact(str(exc))}")
    report_errors()


STATUS_PATH = os.path.join(DATA_DIR, "status.json")


def move_old_data():
    """deals.db, status.json and history/ used to sit at the top of the repo. Move them into
    data/ once, so the next run's commit carries the move (nothing to upload by hand)."""
    for old, new in (("deals.db", DB_PATH), ("status.json", STATUS_PATH), ("history", HISTORY_DIR)):
        if os.path.abspath(old) != os.path.abspath(new) and os.path.exists(old) and not os.path.exists(new):
            os.makedirs(os.path.dirname(new) or ".", exist_ok=True)
            os.replace(old, new)
            print(f"Moved {old} to {new}.")


def recent_deal_checks(conn: sqlite3.Connection, limit: int = 30) -> dict:
    """The latest deal checks by deal key ("SLC/PVU|City|start|end"), for the dashboard."""
    out = {}
    for key, data in conn.execute(
        "SELECT deal_key, data FROM deal_checks ORDER BY checked_at DESC LIMIT ?", (limit,)
    ):
        try:
            out[key] = json.loads(data)
        except ValueError:
            continue
    return out


BOOKKEEPING_KEEP_DAYS = 45
BOOKKEEPING_PREFIXES = ("deals-scan|", "hawaii-scan|", "area-scan|", "mexico-scan|", "month-scan|", "hub-scan|", "hub-credits|",
                        "hubcheck|", "error|", "quota-empty|", "quota-warning|", "deal-credits|",
                        "rss-fail|", "rss|")


def prune_bookkeeping(conn: sqlite3.Connection) -> int:
    """Delete the watcher's own day-to-day notes ("Deals ran today", error and quota pushes
    sent, deal-check credits of past periods, feed posts already seen) older than
    BOOKKEEPING_KEEP_DAYS. Alerts (the prices remembered per destination) are kept."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=BOOKKEEPING_KEEP_DAYS)).isoformat()
    removed = 0
    for prefix in BOOKKEEPING_PREFIXES:
        removed += conn.execute(
            "DELETE FROM seen_deals WHERE substr(deal_key, 1, ?) = ? AND last_alerted < ?",
            (len(prefix), prefix, cutoff),
        ).rowcount
    conn.commit()
    return removed


def link_filters() -> dict:
    """What the dashboard's Google Flights link sets, so it shows the flights the searches saw
    (up to MAX_STOPS - 1 stops, a flight out no longer than the search allowed) and leaves out the
    long layovers a deal check avoids. The dashboard lengthens the flight limit for a fare that
    was found by a search with a longer limit (the Caribbean's 14 hours) so that fare still shows."""
    return {
        "max_stops": MAX_STOPS - 1 if MAX_STOPS > 0 else None,
        "max_hours": MAX_FLIGHT_HOURS,
        "max_layover_min": DEAL_CHECK_MAX_LAYOVER_MIN,
    }

def _pb_varint(n: int) -> bytes:
    out = bytearray()
    while n > 127:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def _pb_bytes(field: int, data: bytes) -> bytes:
    return _pb_varint(field * 8 + 2) + _pb_varint(len(data)) + data


def _pb_num(field: int, n: int) -> bytes:
    return _pb_varint(field * 8) + _pb_varint(n)


def _pb_text(field: int, text: str) -> bytes:
    return _pb_bytes(field, text.encode())


def _tfs_leg(day: str, origin: str, dest: str, stops, minutes: int, layover: int) -> bytes:
    b = _pb_text(2, day)
    if stops is not None:
        b += _pb_num(5, stops)
    if minutes:
        b += _pb_num(12, minutes)
    b += _pb_bytes(13, _pb_text(2, origin)) + _pb_bytes(14, _pb_text(2, dest))
    if layover:
        b += _pb_num(18, layover)
    return b


def flights_search_link(origin: str, dest: str, start: str, end: str, travelers: int,
                        out_min=None) -> str:
    """A Google Flights round-trip search with the same filters as the dashboard's link
    (link_filters(): stops, flight length, layover). The length limit is the larger of
    MAX_FLIGHT_HOURS and this fare's own flight out, rounded up to the hour, plus
    LINK_SLACK_MIN for the flight back (Google applies one limit to the whole trip)."""
    f = link_filters()
    minutes = 0
    if f["max_hours"]:
        own = -(-int(out_min) // 60) * 60 if isinstance(out_min, (int, float)) and out_min > 0 else 0
        minutes = max(f["max_hours"] * 60, own) + LINK_SLACK_MIN
    layover = f["max_layover_min"] or 0
    data = (_pb_bytes(3, _tfs_leg(start, origin, dest, f["max_stops"], minutes, layover))
            + _pb_bytes(3, _tfs_leg(end, dest, origin, f["max_stops"], minutes, layover))
            + _pb_bytes(8, bytes([1]) * max(1, min(9, travelers)))
            + _pb_num(9, 1) + _pb_num(19, 1))
    tfs = base64.urlsafe_b64encode(data).decode().rstrip("=")
    return f"https://www.google.com/travel/flights/search?tfs={tfs}&hl=en&gl=us&curr=USD"



def search_schedule() -> dict:
    """When each search runs, for the dashboard's search schedule (the run times themselves are
    set in cron-job.org). Days are weekday names; "once" searches run on the first run of the day."""
    sched = {
        "general": {"days": "daily"},
        "SLC-Hawaii": {"days": "daily", **({"once": True} if HAWAII_ONCE_A_DAY and not twice_daily_on() else {})},
        "Month": {"days": MONTH_SCAN_DAYS, "daily_from": MONTH_SCAN_DAILY_FROM, "evenings": True},
        "Deals": {"days": DEALS_SCAN_DAYS, "once": True, "trial": True},
    }
    for name, cfg in AREA_SCANS.items():
        sched[name] = {"days": cfg["days"], "from": AREA_SCANS_FROM, "once": True}
    if PVU_SEARCH:
        sched["PVU"] = {"days": "daily" if twice_daily_on() else ""}
    if twice_daily_on():  # every day, both runs, until TWICE_DAILY_UNTIL
        for name in ("Month", "Deals", "PVU", *AREA_SCANS):
            if name in sched and scan_days(sched[name]["days"]):
                sched[name] = {"days": "daily", "twice_until": TWICE_DAILY_UNTIL, **({"trial": True} if name == "Deals" else {})}
    return {k: {**v, "days": sorted(scan_days(v["days"]), key=WEEKDAYS.index)} for k, v in sched.items()
            if scan_days(v["days"])}


def write_status(conn: sqlite3.Connection, out_of_credits_now: bool):
    """Save what happened this run for the dashboard. Public, so never anything secret:
    the only free text is the error list, and each error goes through redact() again."""
    files = sorted(glob.glob(os.path.join(HISTORY_DIR, "prices-*.csv")))
    regions: dict[str, str] = {}
    for path in files:
        try:
            with open(path, newline="", encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    if row["scan"] == "hub":
                        continue  # the hub scan (LAX/SEA/SFO/PHX -> Hawaii) was removed on Dec 5, 2026
                    key = f"{row['scan']}|{row['city']}|{row['country']}"
                    if key not in regions:
                        regions[key] = (get_region(row["city"], row["country"])
                                        if is_watched(row["city"], row["country"]) else "Not watched")
        except Exception as exc:
            print(f"Status: could not read {path}: {redact(str(exc))}")
    alert_lines = {}
    for key, region_name in regions.items():
        scan, city, country = (key.split("|") + ["", ""])[:3]
        if region_name != "Not watched" and scan == "direct":
            alert_lines[key] = alert_line(city, country)
    status = {
        "schema": 1,
        "last_run": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "credits_left": CREDITS_LEFT,
        "plan": {"searches_per_month": PLAN.get("per_month"), "renews": PLAN.get("renews")},
        "scan_credits_per_day": round(monthly_scan_credits() / 30),
        "out_of_credits": out_of_credits_now,
        "searches": STATUS["searches"],
        "feeds": STATUS["feeds"],
        "errors": [redact(e) for e in ERRORS[:20]],
        "carry_on_estimated_until": carry_on_paused_until(conn),
        "deal_checks_used": deal_credits_used(conn),
        "deal_check_budget": deal_check_budget(),
        "deal_check_max_layover_min": DEAL_CHECK_MAX_LAYOVER_MIN,
        "link_filters": link_filters(),
        "pvu_airlines": PVU_AIRLINES,
        "schedule": search_schedule(),
        "recent_alerts": recent_alerts(conn),
        "exceptional_discount_pct": EXCEPTIONAL_DISCOUNT_PCT,
        "alert_min_drop_pct": ALERT_MIN_DROP_PCT,
        "not_a_drop": STATUS.get("not_a_drop", []),  # under the ceiling this run, but at the usual price
        "deal_checks": recent_deal_checks(conn),
        "family_size": FAMILY_SIZE,
        "ceilings": region_ceilings(),
        "alert_lines": alert_lines,
        "history_files": [p.replace(os.sep, "/") for p in files],
        "regions": regions,
        "places": places_for(conn, regions),
    }
    try:
        os.makedirs(os.path.dirname(STATUS_PATH) or ".", exist_ok=True)
        write_text_atomic(STATUS_PATH, json.dumps(status, indent=1, ensure_ascii=False) + "\n")
    except Exception as exc:
        print(f"Status not saved: {redact(str(exc))}")


def run(fixture: dict | None = None, save_fixture: str | None = None):
    global ALLOW_LOOKUPS, STATUS
    STATUS = {"searches": {}, "feeds": {}}
    FASTEST_OUT.clear()
    OWN_USUAL.clear()
    if fixture is not None:
        ALLOW_LOOKUPS = False  # offline run: no live deal checks
    conn = init_db(dry_run=DRY_RUN)
    recorded: dict[str, dict] = {}

    if fixture is None:
        guarded("SerpAPI quota check", check_quota, conn)
    skip_searches = fixture is None and out_of_credits(conn)

    for dur in ([] if skip_searches else TRIP_DURATIONS):
        if fixture is not None:
            entry = fixture.get(str(dur), {})
            general_batch = entry.get("general", [])
            hawaii_batch = entry.get("hawaii", [])
            area_batches = entry.get("areas") or ({"Mexico": entry["mexico"]} if entry.get("mexico") else {})
            month_batch = entry.get("month", [])
            bags_included = bool(entry.get("bags", 0))  # older fixtures have base fares
            general_bags = bool(entry.get("general_bags", bags_included))
        else:
            # Each call is independent: one failure doesn't stop the others.
            bags_included = bool(SEARCH_BAGS)
            general_batch, general_bags = fetch_general(conn, dur)
            guarded("PVU search", run_pvu_search, conn, dur, general_batch)
            hawaii_batch = []
            if hawaii_scan_due(conn):
                hawaii_batch = safe_fetch(
                    "SLC-Hawaii", dur, departure_id="SLC", arrival_area_id="/m/03gh4", bags=SEARCH_BAGS, conn=conn
                )
                if STATUS["searches"].get("SLC-Hawaii", {}).get("status") == "ok" and not DRY_RUN:
                    remember_price(conn, once_key("hawaii-scan"), 0)
            else:
                print("Hawaii search skipped: already ran today.")
                STATUS["searches"]["SLC-Hawaii"] = {"status": "skipped"}
            for d in hawaii_batch:
                d["_departure"] = "SLC"  # this search only leaves from SLC
            month_batch = []
            if month_scan_due(conn):
                month_index = month_scans_today(conn)
                month = month_to_scan(index=month_index)
                month_batch = safe_fetch("Month", dur, bags=SEARCH_BAGS, month=month, conn=conn)
                for d in month_batch:
                    d["_source"] = f"month-{month}"
                if STATUS["searches"].get("Month", {}).get("status") == "ok":
                    STATUS["searches"]["Month"]["month"] = month
                    if not DRY_RUN:
                        remember_price(conn, month_scan_key(), 0)
                        remember_price(conn, f"month-run|{datetime.now(UTAH_TIME):%Y-%m-%d}|{month_index}", 0)
            elif MONTH_SCAN_DAYS:
                STATUS["searches"]["Month"] = {"status": month_scan_state(conn)}
            area_batches = run_area_scans(conn, dur)
        deals_batch: list[dict] = []
        if fixture is not None:
            deals_batch = entry.get("deals", [])
        elif deals_scan_due(conn):
            deals_batch = fetch_deal_destinations(conn)
        elif scan_day_today(days_for(DEALS_SCAN_DAYS)):
            print(f"Deals search skipped: already ran {'this run' if twice_daily_on() else 'today'}.")
            STATUS["searches"]["Deals"] = {"status": "skipped"}
        elif DEALS_SCAN_DAYS:
            STATUS["searches"]["Deals"] = {"status": "off-day"}
        recorded[str(dur)] = {
            "deals": list(deals_batch),
            "general": general_batch,
            "hawaii": hawaii_batch,
            "areas": area_batches,
            "month": month_batch,
            "bags": SEARCH_BAGS if fixture is None else int(bags_included),
            "general_bags": int(general_bags),
        }
        general_names = {d.get("name") for d in general_batch if isinstance(d, dict) and d.get("name")}
        general_trips = {
            (d.get("name"), d.get("start_date"), d.get("end_date"))
            for d in general_batch
            if isinstance(d, dict) and d.get("name")
        }
        hawaii_batch = [d for d in hawaii_batch if isinstance(d, dict) and d.get("name") not in general_names]
        month_batch = [
            d for d in month_batch
            if isinstance(d, dict) and (d.get("name"), d.get("start_date"), d.get("end_date")) not in general_trips
        ]
        area_batch: list[dict] = []
        seen = set(general_names)
        for name, batch in area_batches.items():
            # Only what the everywhere search (or an earlier region search) didn't already return.
            new = [d for d in batch if isinstance(d, dict) and d.get("name") not in seen]
            seen |= {d.get("name") for d in new if d.get("name")}
            print(f"{name}: {len(new)} destinations not in the everywhere search.")
            area_batch += new
        if deals_batch:
            covered = {d.get("name") for d in general_batch + hawaii_batch + area_batch} | {
                (d.get("destination_airport") or {}).get("code") for d in general_batch + hawaii_batch + area_batch}
            covered.discard(None)
            covered.discard("")
            with_usual = sum(1 for d in deals_batch if d.get("_usual"))
            new = [d for d in deals_batch
                   if d.get("name") not in covered and (d.get("destination_airport") or {}).get("code") not in covered]
            abroad = sorted({d.get("country") for d in new if d.get("country") not in ("", "United States")})
            print(f"Deals: {len(deals_batch)} results, {with_usual} with Google's usual price; "
                  f"{len(new)} not in the Explore searches"
                  + (f" (abroad: {', '.join(abroad)})" if abroad else "") + ".")
            if "Deals" in STATUS["searches"]:
                STATUS["searches"]["Deals"].update({"new": len(new), "with_usual": with_usual})
            deals_batch = new
        print(
            f"Explore scan (duration={dur}) returned "
            f"{len(general_batch)} general + {len(hawaii_batch)} SLC-Hawaii + "
            f"{len(area_batch)} region-search + {len(month_batch)} one-month destinations, "
            f"plus {len(deals_batch)} Deals."
        )

        guarded(
            "Processing general results",
            process_destinations, conn, general_batch, "SLC/PVU",
            bags_included=general_bags,
        )
        guarded(
            "Processing SLC-Hawaii results",
            process_destinations, conn, hawaii_batch, "SLC/PVU",
            bags_included=bags_included,
        )
        guarded(
            "Processing one-month results",
            process_destinations, conn, month_batch, "SLC/PVU",
            bags_included=bags_included,
        )
        guarded(
            "Processing region-search results",
            process_destinations, conn, area_batch, "SLC/PVU",
            bags_included=bags_included,
        )
        guarded(
            "Processing Deals results",
            process_destinations, conn, deals_batch, "SLC/PVU",
            bags_included=False,
        )

    # Check free RSS feeds for SLC/PVU mistake fares (0 API credits)
    guarded("RSS check", check_rss_feeds, conn)

    if save_fixture and fixture is None:
        if ERRORS:
            print("Not saving fixture: this run had errors.")
        else:
            with open(save_fixture, "w", encoding="utf-8") as fh:
                json.dump(recorded, fh)
            print(f"Saved SerpAPI responses to {save_fixture}")

    report_errors(conn)
    if not DRY_RUN:
        removed = prune_bookkeeping(conn)
        if removed:
            print(f"Removed {removed} old bookkeeping row(s) from deals.db.")
    if fixture is None and not DRY_RUN:
        write_status(conn, skip_searches and CREDITS_LEFT is not None)  # unknown credits are not "out of credits"
    conn.close()


def main() -> int:
    global DRY_RUN
    parser = argparse.ArgumentParser(description="SLC/PVU flight deal watcher")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="print alerts instead of sending them; deals.db is not modified",
    )
    parser.add_argument(
        "--fixture", metavar="FILE",
        help="read SerpAPI responses from FILE instead of calling the API "
             "(uses no credits; implies --dry-run)",
    )
    parser.add_argument(
        "--test-push", action="store_true",
        help="send one test notification and exit (uses no SerpAPI credits)",
    )
    parser.add_argument(
        "--deal-check", nargs=3, metavar=("AIRPORT", "START", "END"),
        help="look up one fare in full, e.g. --deal-check DFW 2027-01-30 2027-02-08 "
             "(uses up to 3 SerpAPI credits; sends no alerts)",
    )
    parser.add_argument(
        "--price-research", nargs="+", metavar="ARG",
        help="Google's typical price range per route: AIRPORTS START END [FROM], e.g. "
             "--price-research LAS,MCO,OGG 2027-02-09 2027-02-16 (1 SerpAPI credit per airport; "
             "FROM defaults to SLC)",
    )
    parser.add_argument(
        "--area-test", nargs="*", metavar="AREA",
        help="what Explore returns from SLC/PVU: caribbean, mexico, alaska, central-america, a /m/ ID, "
             "or everywhere, optionally month=1-12 "
             "(default caribbean; 1 SerpAPI credit each)",
    )
    parser.add_argument(
        "--search-test", action="store_true",
        help="try other Explore options and the calendar search (uses 4 SerpAPI credits; "
             "results go to data/history/search-tests.json)",
    )
    parser.add_argument(
        "--calendar-sweep", action="store_true",
        help="price every departure date for the next 6 months to each destination in CALENDAR_SWEEP "
             "(1 SerpAPI credit per destination; results go to data/history/calendar-sweep.csv)",
    )
    parser.add_argument(
        "--bags-test", action="store_true",
        help="compare Explore prices with and without 1 carry-on bag (uses 2 SerpAPI credits)",
    )
    parser.add_argument(
        "--prune-alerts", action="store_true",
        help="remove alerts from the Recent alerts list whose price is over today's alert line "
             "(uses no SerpAPI credits; add --dry-run to only list them)",
    )
    parser.add_argument(
        "--save-fixture", metavar="FILE",
        help="after an error-free live run, save the raw SerpAPI responses to FILE "
             "for later --fixture runs",
    )
    args = parser.parse_args()
    move_old_data()

    DRY_RUN = args.dry_run or bool(args.fixture)
    if args.test_push:
        if not DRY_RUN and not NTFY_TOPIC:
            sys.exit("NTFY_TOPIC is not set.")
        server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        repo = os.environ.get("GITHUB_REPOSITORY", "soBradical/slc-pvu-flight-watcher")
        try:
            send_push(
                "Flight watcher test",
                "Notifications are working. Real deal alerts will look like this.",
                f"{server}/{repo}/actions",
                priority="default",
                tags="white_check_mark",
            )
        except Exception as exc:
            print(f"Test push FAILED: {redact(str(exc))}")
            return 1
        print("Test push sent.")
        if not GROUPME_BOT_ID:
            print("GroupMe is off (no GROUPME_BOT_ID).")
            return 0
        try:
            send_groupme("Test from Wasatch Flight Deals. Deals will show up here.")
        except Exception as exc:
            print(f"GroupMe test FAILED: {redact(str(exc))}")
            return 1
        print("GroupMe test sent.")
        return 0
    if args.prune_alerts:
        run_prune_alerts()
        return 0
    if args.area_test is not None:
        words = args.area_test or []
        months = [w for w in words if re.fullmatch(r"month=\d{1,2}", w.lower())]
        areas = [w for w in words if w not in months] or ["caribbean"]
        month = int(months[-1].split("=")[1]) if months else 0
        if (len(areas) > 3 or not 0 <= month <= 12
                or not all(a.lower() in AREA_SEARCHES or re.fullmatch(r"/[mg]/[0-9a-z_]+", a) for a in areas)):
            sys.exit("Use --area-test with up to 3 of: " + ", ".join(sorted(AREA_SEARCHES))
                     + " (or a /m/ ID), and optionally month=1-12.")
        if not SERPAPI_KEY:
            sys.exit("SERPAPI_KEY is not set.")
        run_area_test(areas, month)
        return 0
    if args.search_test:
        if not SERPAPI_KEY:
            sys.exit("SERPAPI_KEY is not set.")
        run_search_test()
        return 1 if ERRORS else 0
    if args.calendar_sweep:
        if not SERPAPI_KEY:
            sys.exit("SERPAPI_KEY is not set.")
        run_calendar_sweep()
        return 1 if ERRORS else 0
    if args.bags_test:
        if not SERPAPI_KEY:
            sys.exit("SERPAPI_KEY is not set.")
        run_bags_test()
        return 1 if ERRORS else 0
    if args.price_research is not None:
        words = [w.upper() for w in args.price_research]
        codes = r"[A-Z]{3}(,[A-Z]{3})*"
        if not (len(words) in (3, 4)
                and re.fullmatch(codes, words[0])
                and re.fullmatch(r"\d{4}-\d{2}-\d{2}", words[1])
                and re.fullmatch(r"\d{4}-\d{2}-\d{2}", words[2])
                and (len(words) == 3 or re.fullmatch(codes, words[3]))):
            sys.exit("Use --price-research AIRPORTS START END [FROM], "
                     "e.g. --price-research LAS,MCO,OGG 2027-02-09 2027-02-16")
        airports = list(dict.fromkeys(words[0].split(",")))
        if len(airports) > PRICE_RESEARCH_MAX_AIRPORTS:
            sys.exit(f"At most {PRICE_RESEARCH_MAX_AIRPORTS} airports per run (1 credit each).")
        if not SERPAPI_KEY:
            sys.exit("SERPAPI_KEY is not set.")
        run_price_research(airports, words[1], words[2], words[3] if len(words) == 4 else "SLC")
        return 1 if ERRORS else 0
    for flag, value, fn, example in (
        ("--deal-check", args.deal_check, run_deal_check, "DFW 2027-01-30 2027-02-08"),
    ):
        if not value:
            continue
        airport, start_date, end_date = value
        if not (re.fullmatch(r"[A-Z]{3}", airport)
                and re.fullmatch(r"\d{4}-\d{2}-\d{2}", start_date)
                and re.fullmatch(r"\d{4}-\d{2}-\d{2}", end_date)):
            sys.exit(f"Use {flag} AIRPORT START END, e.g. {flag} {example}")
        if not SERPAPI_KEY:
            sys.exit("SERPAPI_KEY is not set.")
        fn(airport, start_date, end_date)
        return 1 if ERRORS else 0
    fixture = None
    if args.fixture:
        with open(args.fixture, encoding="utf-8") as fh:
            fixture = json.load(fh)
    elif not SERPAPI_KEY:
        sys.exit("SERPAPI_KEY is not set (or use --fixture FILE to run offline).")
    if not DRY_RUN and not NTFY_TOPIC:
        sys.exit("NTFY_TOPIC is not set (or use --dry-run to print alerts instead).")

    run(fixture, args.save_fixture)
    # Non-zero exit makes the workflow fail visibly (GitHub emails you as well).
    return 1 if ERRORS else 0


if __name__ == "__main__":
    sys.exit(main())
