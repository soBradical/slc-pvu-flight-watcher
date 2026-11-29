# Changelog

What changed and why, newest first. Commits made in the GitHub web editor only say
"Update <file>", so this file is the record. Add a line when you change a setting
yourself, for example: `- Raised HAWAII_MAX from $360 to $400.`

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
