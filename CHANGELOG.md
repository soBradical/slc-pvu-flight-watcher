# Changelog

What changed and why, newest first. Commits made in the GitHub web editor only say
"Update <file>", so this file is the record. Add a line when you change a setting
yourself, for example: `- Raised HAWAII_MAX from $360 to $400.`

## 2026-11-29

### Changed (afternoon)
- **Bags test ends the carry-on pause** when its carry-on search works. The Nov 29 afternoon
  test returned 54 destinations with a carry-on (it had failed since Nov 28), so the scan
  no longer needs to wait until Dec 5 for its own retry. Real carry-on prices matter: the
  cheapest airline changed for 16 of 51 destinations, e.g. Detroit $257 on American
  instead of about $335 estimated for Frontier, and Dallas $199 instead of $213. Fees seen:
  Frontier +$64 to +$85, Breeze +$90, Delta/American/Alaska/Southwest +$0, United +$120
  (Ottawa, one fare; `UNITED_NA_CARRY_ON_RT` is $45, review at the recheck).

### Added (afternoon)
- **Travelers on the dashboard** (1–9, default 4): the total column shows the per-person
  fare times the number chosen ("×2"). Each browser remembers its choice. Alerts still use
  `FAMILY_SIZE` (4).

### Removed (afternoon)
- **Duration test and Deals test** from the Run workflow menu. They answered their questions
  (Explore's travel time is the flight out; Deals works from SLC only, one week, up to 1 stop)
  and both are now built into the scan. Bags test stays, to check by hand whether SerpAPI
  can price a carry-on again (the scan also retries on its own every 7 days).

### Changed (afternoon)
- **Morning run moved from 7:17 AM to 9:17 AM** Mountain time (cron-job.org `17 9,19 * * *`).
  Airlines publish US fare changes on weekdays at about 8 AM, 11 AM, 2 PM and 6 PM Mountain
  time and on weekends at 3 PM, so 7:17 AM saw almost the same fares as the night before.
  9:17 AM comes after the first weekday batch, including Tuesday-morning sales, for the
  Tuesday hub scan. 7:17 PM already follows the last weekday and the weekend batch. The
  dashboard's "next scheduled" time follows.
- **New price ceilings and groups**, set from Google's typical price range for one week
  (Mar 2–9, 2027, from SLC or PVU, Price research) plus the carry-on fee where the
  cheapest airline charges one: about the cheapest 20% of fares. Kayak's 12-month route
  pages for SLC and PVU and the watcher's own history agreed. Most old ceilings were below
  the cheapest fares seen, so they could almost never alert.

  | Group | Old | New | Evidence (typical low, base fare) |
  |---|---|---|---|
  | West | $110 | $135 | Las Vegas $55, Phoenix $55, LAX $65 (Frontier, +$80 carry-on) |
  | Central US (was Mainland US) | $195 | $195 | Dallas $110 (+$80); lowest in 61 days $116 |
  | Eastern US (new) | $195 | $270 | Atlanta $190 (+$80); Philadelphia/Pittsburgh $249 Delta nonstop seen |
  | Florida & Gulf | $230 | $290 | Orlando $185 (+$80), 61-day low $265; Allegiant PVU–Sanford $196 (+$90) |
  | Hawaii | $360 | $400 | Maui $385, Kauai $400, Honolulu $405 (Alaska, carry-on included) |
  | Alaska & territories | $340 | $430 | Anchorage $410, San Juan $470 (today $384, "low") |
  | Mexico beaches (new) | $340 | $400 | Cancún $355, Puerto Vallarta $415, Los Cabos $425 |
  | Caribbean & Central America (new) | $340 | $500 | Kayak about $500+; the 65% bargain alert covers the rest |

  Eastern US is everything east of the Mississippi except Florida and the Gulf
  (`EASTERN_US_CITIES`, e.g. Atlanta, Chicago, Nashville, New York, Boston). Canada and the
  rest of Mexico keep the $340 "Near international" ceiling but stay not watched. Hub to
  Hawaii ($300) and South Pacific ($750) are unchanged.

### Added
- **Price research** in the Run workflow menu (1 credit per airport, 15 at most): the
  cheapest round trip from SLC and Google's typical price range and recent price history
  for each airport on the dates given, saved to `history/price-research.csv`. For
  reviewing the price ceilings against real fares.
- **Runs started by cron-job.org** at 7:17 AM and 7:17 PM Mountain time. GitHub's own
  schedule skipped both morning runs (Nov 28 and 29) and ran evening ones up to 8 hours
  late, so it's removed from `watch.yml`. A fine-grained token that can only run this
  repository's workflows lets cron-job.org start the scan. The dashboard's "next
  scheduled" time follows it, including daylight saving time.
- **Duration test** in the Run workflow menu (2 credits): the everywhere search without
  and with an 11-hour flight-time limit, to find out what Explore's travel time measures
  (Dallas showed 26h 29m, Houston 18h 44m) and whether a limit brings back a better fare.

### Changed
- **Limit on the flight out: 11 hours** (`MAX_FLIGHT_HOURS`; 16 for Deals). The Duration
  test and two deal checks showed that Explore's travel time is the flight out only,
  layovers included, and that its cheapest fare often hides an overnight layover: Dallas
  $123 with 21h 58m in Las Vegas (26h 29m) became $133 at 5h 24m; Houston $134 at 18h 44m
  became $195 at 7h 26m; San Francisco $115 at 18h 15m became $255 at 4h 24m. The limit is
  applied in the search, so Explore returns the cheapest fare that fits. It covers the
  flight out only; the flight back for those cheap fares was just as bad (16h 56m and
  18h 21m), which the deal check avoids by picking a sensible return.
- The dashboard and alerts now say "5h 24m out" / "flight out" instead of "total".
- Nonstop flights show their flight time too ("nonstop · 1h 37m out").
- A Deal check on Dallas Jan 29–Feb 4 showed the 11-hour limit's extra $10 is entirely the
  shorter flight out (5h 24m instead of 26h 29m), so the limit can't be relied on to
  filter the flight back. The dashboard now says the flight back isn't known until a
  trip is checked, and that Google Flights may open on a slightly pricier "best" option.
- **"Empty results" is a warning at first.** SerpAPI returned no results for both Explore
  searches on the 3:28 AM run (the same searches worked the evening before). That's
  usually a passing hiccup, so it now only logs a warning and keeps the run green; one
  error push comes after 3 empty runs in a row for the same search
  (`EMPTY_RESULTS_ALERT_RUNS`). Other errors still alert right away. An empty hub or
  Deals search is retried on the next run that day.

## 2026-11-28

### Added
- **Billing cycle from your SerpAPI account.** The low-credit warning, the
  out-of-credits push and the 36-credit hub-lookup budget now reset when your SerpAPI
  credits do (the plan's renewal date), not on the 1st of the month. The dashboard shows
  your monthly allowance and reset date.
- **Route and travel time on the dashboard.** Each row shows the route, e.g.
  "SLC/PVU - DFW · Mainland US", and flights that aren't nonstop show the total time for
  the flight out, layovers included (e.g. "1 stop · 5h 24m total"). Hawaii fares show
  "SLC", since that search only leaves from Salt Lake. A new `departure_airport` column
  in the price history records it.

### Added (evening)
- **Daily Deals search** (1 credit, first run of each day). Travel Explore's everywhere
  search turned out to return only the US, Canada and Mexico, so the Europe, Caribbean
  and long-haul ceilings never applied. Google Flights Deals from SLC (one week, up to 1
  stop) covers those and gives Google's usual price and discount. A fare 65%+ below
  usual (`EXCEPTIONAL_DISCOUNT_PCT`) alerts even over its ceiling. Price history gains
  `source`, `usual_price` and `discount_pct` columns.
- **Deal check on alerts** (about 3 credits per alert, 30 per billing period): the exact
  trip with a carry-on, out and back, with SLC or PVU, times, layovers and the fares'
  bag rules. Shown in the alert and on the dashboard. The Dallas test showed why: the
  $189 alert's fare had risen to $210, and a PVU nonstop on American was $239.
- **Dashboard:** usual price and discount under each Deals fare, a "Bargain" badge for
  65%+ off, a "Discount" sort, deal-check details under each checked trip, and the
  Deals search and deal-check budget in the health section.
- **Deals test** and **Deal check** in the Run workflow menu, to try two SerpAPI searches
  before building them into the watcher. Deals test (1 credit) shows Google Flights
  Deals for SLC/PVU with departure airports and usual prices. Deal check (up to 3
  credits) shows one trip in full: both directions, layovers, Google's typical price
  range and bag prices. Neither sends alerts or changes `deals.db`.
- The first Deals test (SLC,PVU, one week, up to 1 stop) returned 0 deals. Deals test
  now also takes an optional airport (e.g. `SLC`) to search from it with no other
  filters, and prints the response's sections to show what came back.
- Deals test from SLC with no filters returned 30 deals (Google's usual price and discount
  on each). It now shows their dates, and takes optional `week` and `1stop` filters
  (e.g. `SLC week 1stop`) to find out which filter emptied the first search.

### Changed (evening)
- **Fewer searches:** the hub scan runs on Tuesdays only (`HUB_SCAN_DAYS`) and Deals on
  Monday, Wednesday and Friday (`DEALS_SCAN_DAYS`), about 137 credits a month for the
  scheduled searches instead of about 180.
- **Abroad, only warm beaches alert** (`WARM_BEACHES_ONLY_ABROAD`): the Caribbean,
  Central America, the South Pacific and Mexico's beach towns. The US and its territories
  are unchanged. Everything else abroad is logged as "Not watched".
- Caribbean and Central American countries now get the $340 near-international ceiling
  (some fell through to $750), and Deals' "Saint Croix" and "Saint Thomas" count as US
  territories.
- **Deal checks:** best deals are checked first; the booking-options search is skipped
  for airlines that always include a carry-on (2 credits instead of 3); the checked price
  with a carry-on now leads the alert.
- **Flights only:** the everywhere, Hawaii and hub searches now ask for flights only
  (`travel_mode=1`); by default they can include places reached by other ways of travel.
- **Departure airport for the everywhere search** is shown as "SLC/PVU". The first
  version tried to read SLC or PVU from each fare's link, but SerpAPI's documentation
  shows those links cover the whole search, so it can't tell. A deal check that looks up
  the exact flight is planned.
- **Sorting on the dashboard's SLC/PVU table.** Click a column heading (Destination,
  Per person, ×4, Ceiling, Status, Trip) to sort; click it again to reverse. On a
  phone, where the headings are hidden, use the Sort by menu and its direction button.
- **Dashboard** (`dashboard/index.html`, published with GitHub Pages). Shows watcher
  health, the latest fare for each destination against its ceiling (SLC/PVU and hub
  tables), a chart per region and a chart for any one destination. It updates itself
  after each run and asks search engines not to list it.
- **`status.json`**, saved after each run for the dashboard: run time, credits left,
  how each search went, the deal feed, errors (scrubbed of secrets) and the price
  history files.
- **`*` on the dashboard** for any price that includes an estimate: a carry-on fee the
  search couldn't price, or the SLC/PVU hop for hub fares.
- **Carry-on fallback.** Since this morning SerpAPI returns "Empty results" for the
  everywhere search when it's asked to include a carry-on; the same search without one
  works. The watcher now repeats that search without the carry-on, adds estimated
  fees, and tries carry-on pricing again after 7 days (`CARRY_ON_RETRY_DAYS`). No error
  push. Costs about 5 extra credits a month while it lasts.

### Changed
- **Carry-on fee estimates** (round trip), checked against the bags test and airline
  sites: Frontier $95 → $80, Breeze $85 → $90, Allegiant $85 → $90, United Basic
  Economy $90 → $45. Removed Spirit (stopped flying in 2026) and JetBlue (Blue Basic
  has included a carry-on since September 2024). These are only used when a search
  can't price the carry-on itself.

### Fixed
- **Hana, Ho'olehua and Lanai** are now treated as Hawaii. They had been getting the
  $195 mainland ceiling instead of $360.

### Known issue
- The everywhere search can't price a carry-on right now (see the fallback above), so
  its prices use fee estimates. Budget fares can again hide a cheaper fare on an
  airline with a free carry-on until this clears. Report it to SerpAPI support (support@serpapi.com).

## 2026-11-27

### Added
- **Offline tests** (`tests/test_deal_watcher.py`, 44 at the time) and a **Tests**
  workflow that runs them whenever the code or a workflow changes. Uses no credits.
- **Carry-on pricing.** Searches ask SerpAPI for prices with one carry-on included, so
  bag fees are already in the fare and the cheapest carry-on-friendly airline shows up.
  The bags test found the cheapest airline changed for 15 of 47 destinations.
- **Verified hub deals.** When a hub (LAX, SEA, SFO, PHX) fare to Hawaii could beat
  `HUB_HAWAII_TOTAL_MAX` ($300), the watcher spends 2 credits to find the real
  same-day SLC/PVU hop that lands 3+ hours early. Capped at 36 credits a month and
  never below 20 credits left.
- **Manual runs menu**: Normal scan, Test notification, Bags test and Hub check.
- **Price history** (`history/prices-YYYY-MM.csv`): every fare seen, with its ceiling.
- **Family of 4 estimate** in alerts.
- **Error and credit warnings**: one "Flight watcher error" push per problem per day,
  a low-credit push under 20 credits, and searches pause cleanly at 0 credits with one
  push a month.
- **Dry run and saved-run replay** (`--dry-run`, `--fixture`, `--save-fixture`) for
  testing without credits or pushes.
- **README.**

### Changed
- Hub scan runs once a day (first run of the Utah day), not every run: about 150
  credits a month instead of 180.
- Minimum SLC/PVU hop used for hub deals raised from $90 to $170. Real hops cost about
  $190–$260 round trip, so the old value spent credits on fares that couldn't win.
- A blocked deal feed only warns, and sends one error after 6 failed runs in a row.
- Every search is counted against the credits-left estimate, so the hub-lookup reserve
  check is accurate.

### Removed
- Secret Flying feed (it blocks GitHub's servers).
- School-break tags on alerts (not needed).

### Fixed
- Melbourne, Australia and Panama City, Panama no longer get US ceilings.
- Itineraries like "Delta and United" no longer get the United Basic Economy
  carry-on fee; it applies only when United is the only airline.
- The workflow saves `deals.db` even when a run has errors, pulls your web-editor
  commits before pushing, and never runs two scans at once.

### Decided, not changed
- Price ceilings stay as they are for now; review them once a few weeks of price
  history exist. At the same time, consider checking return-flight timing for hub
  deals (it costs about 2 more credits per deal).
