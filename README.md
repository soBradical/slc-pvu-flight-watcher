# SLC & PVU Flight Watcher

A personal flight-deal watcher for Salt Lake City (SLC) and Provo (PVU). Twice a day it searches Google Flights through SerpAPI for cheap one-week round trips. When a fare drops under the alert price for its region, it sends a push notification to your phone.

- **Prices are per person, round trip, with a carry-on included.** Searches ask for carry-on prices directly, so budget airlines' bag fees are already in the fare. Alerts also show a "family of 4" estimate.
- **It runs on free tiers:** GitHub Actions to run it, the SerpAPI free plan (250 searches a month) and ntfy for push notifications.
- **There's a dashboard** on GitHub Pages with every fare, a map, price trends and the watcher's health.

**Status:** personal project, actively tuned. [`CHANGELOG.md`](CHANGELOG.md) records every setting change and the reason for it.

## Contents

- [How it works](#how-it-works)
- [Alert prices](#alert-prices)
- [Setup](#setup)
- [Credit budget](#credit-budget)
- [Manual runs](#manual-runs)
- [Dashboard](#dashboard)
- [Running locally](#running-locally)
- [Tests](#tests)
- [Files](#files)
- [Errors and warnings](#errors-and-warnings)
- [Known limits](#known-limits)
- [Troubleshooting](#troubleshooting)

## How it works

### Searches

Every search is for one-week trips (6 to 8 days) with up to one stop, priced with a carry-on. Each search costs 1 SerpAPI credit (one credit = one SerpAPI search).

| Search | Covers | Runs | Setting |
|---|---|---|---|
| Everywhere | SLC and PVU to anywhere (in practice, the US, Canada and Mexico) | Twice a day | — |
| Hawaii | SLC to Hawaii | Once a day, on the first run | `HAWAII_ONCE_A_DAY` |
| One month | Everywhere, for a single month 2 to 5 months ahead, a different month each time. Until Jan 8, every extra run of the day (cron-job.org) adds one more month, up to 4 a day, so all four months are searched daily. | Evening runs, every day | `MONTH_SCAN_DAYS`, `MONTH_SCAN_DAILY_FROM`, `MONTH_SCAN_EXTRA`, `MONTH_SCAN_PER_DAY`, `MONTH_EXTRA_MIN_CREDITS` |
| Mexico | Beach towns such as Cancún, Puerto Vallarta, Tulum and Cozumel | Tue, Sat | `AREA_SCANS` |
| Caribbean | San Juan, St. Thomas and the islands | Mon, Wed, Fri | `AREA_SCANS` |
| Alaska | Anchorage and the rest of Alaska | Thu | `AREA_SCANS` |
| Google Flights Deals | From SLC to anywhere, including the Caribbean and farther, with Google's usual price for each fare | Mon, Wed, Fri | `DEALS_SCAN_DAYS` |
| Provo only | Explore from PVU alone, next to the everywhere search's price for each city. Data only, no alerts: it shows what Provo costs when Salt Lake is cheaper (`data/history/pvu-search.csv`). | Off since Jan 1, 2027 (it never found a deal) | `PVU_SEARCH` |

The Hawaii, region and Deals searches run on the first run of their day.

> **Until Jan 8, 2027** (`TWICE_DAILY_FROM` to `TWICE_DAILY_UNTIL`, the paid plan's last day; `PLAN_RENEWS_FALLBACK` stands in for the renewal date, which SerpAPI stops giving once a plan is cancelled), the Mexico, Caribbean, Alaska, one-month and Deals searches all run every day on both runs, morning and evening. Hawaii runs on every run. The days in the table above apply on Jan 8. Delete this note after that date.

Why the extra searches exist:

- **One month:** The everywhere search picks each destination's cheapest dates in the next 6 months, which is almost always January or February, so spring and shoulder-season fares never show up. These fares are saved with `source` set to `month-4` (April) and so on, and can alert. The dashboard's tables and charts show only the everywhere search.
- **Regions:** The everywhere search rarely or never returns these places. A region search adds only destinations the everywhere search didn't return. It allows a longer flight out where needed: 11 hours for Mexico and Alaska, 14 for the Caribbean.
- **Deals:** The watcher searches without Deals' own trip-length and stops filters, because with them Deals returned only US cities. It then keeps trips of 5 to 10 nights (`DEALS_MIN_NIGHTS`, `DEALS_MAX_NIGHTS`) with up to one stop, and only destinations the other searches didn't return. It searches from SLC only, because it returns nothing for SLC and PVU together.

Day settings take names like `"Tue"` or `"Mon,Wed,Fri"`, `"daily"`, or `""` to turn a search off. `TWICE_DAILY_FROM` and `TWICE_DAILY_UNTIL` override the day settings with "every day, both runs" for that period; `TWICE_DAILY_UNTIL = ""` turns it off.

### Which fares alert

A fare alerts when all of these are true:

1. **The destination is watched.** That means anywhere in the US and its territories, except Utah (`UTAH_CITIES`, since you'd drive) and the small airports in `NOT_WATCHED_CITIES`. Abroad, only warm beaches are watched (`WARM_BEACHES_ONLY_ABROAD`): the Caribbean, Central America, the South Pacific and Mexico's beach towns, plus Canada (`ALSO_WATCHED_ABROAD`). Other destinations are still logged and appear under "Not watched" on the dashboard.
2. **The flight out is 11 hours or less**, layovers included (`MAX_FLIGHT_HOURS`; 16 for Deals, `DEALS_MAX_FLIGHT_HOURS`). The searches apply this limit themselves, so they return the cheapest sensible fare rather than a slightly cheaper one with a 20-hour layover.
3. **The fare is under its region's [alert price](#alert-prices).** One exception: a Deals fare 65% or more below Google's usual price (`EXCEPTIONAL_DISCOUNT_PCT`) alerts even when it's over its alert price, tagged for example `[72% OFF]`.
4. **It's a real drop.** Once a destination has 7 days of prices (`USUAL_MIN_DAYS`), the fare must also be 10% or more under its usual price (`ALERT_MIN_DROP_PCT`): the median of its cheapest fare per day over the 30 days before (`USUAL_DAYS`), from the watcher's own history. This keeps places that are always about that cheap, like Las Vegas at $107 or Philadelphia at $249, from alerting at their everyday price. New destinations use the alert price alone, and `0` turns this off. The alert says how far under usual it is.
5. **It's new news.** That means it's the first alert for that destination, or it's at least $25 cheaper than the last alert (`RE_ALERT_DROP`), or it's back at the last alert's price or lower after 14 days (`RE_ALERT_AFTER_DAYS`), or the last alert was 30 or more days ago (`RE_ALERT_ANY_DAYS`).

If the flight out is more than 4 hours slower than the fastest seen for that destination (`SLOW_EXTRA_MIN`), the alert and dashboard say so, for example "about 8h slower than the fastest seen (2h 49m): likely a long layover". Explore doesn't report layover lengths, so this comparison is the watcher's own. The fare still alerts.

The watcher also reads one free deal feed, [The Flight Deal](https://www.theflightdeal.com/), and alerts on posts that mention SLC or Provo. Feeds cost no credits.

Every fare it sees goes into a monthly price log (`data/history/prices-YYYY-MM.csv`), so you can tune the alert prices from real data.

### Deal check

Before an alert goes out, the watcher looks up that exact trip with a carry-on. It gets the outbound and return flights and, for airlines that charge for a carry-on (Frontier, Allegiant, Breeze, United), the booking options. That costs 2 credits, or 3 with booking options.

It prefers flights with no layover over 4 hours (`DEAL_CHECK_MAX_LAYOVER_MIN`) and none overnight. When the cheapest trip has a longer layover, the alert shows both prices. The alert itself is short: dates, airline and stops, the family total and the usual price, plus a line when something needs a look (a long layover, a price over the alert price, or one that could not be checked). The deal check records:

- the checked price, with the search price for comparison. If the checked trip costs more than the alert price, the alert is skipped (unless Google marks it an exceptional deal)
- whether it leaves from SLC or PVU
- times, layovers and total travel time in each direction
- the fares on offer and their bag rules, for example "Basic Fare $130 (bags not listed); Economy Bundle $210 (1 free carry-on)"
- Google's own view of the route, when the search returns it: its price level and typical range, and the lowest and highest price of the last days ("Google: low price; typical $385-$690, last 61 days $296-$655"). It comes free with the first lookup and is saved with the deal check, so the dashboard's Trip details show it too.

Deal checks are capped at 40 credits per billing period (`DEAL_CHECK_BUDGET`, about 13 to 20 deals), or 60 while twice-daily mode is on (`DEAL_CHECK_BUDGET_TWICE_DAILY`, until Jan 8, 2027). They never run if they would leave fewer than 20 credits (`CREDIT_RESERVE`). The best fares are checked first. If a check can't run or fails, the alert still goes out without it.

## Alert prices

Alert prices are round-trip dollars per person, carry-on included. Edit them at the top of `deal_watcher.py`. (The code and data still use the older word "ceiling": `CITY_CEILINGS`, the `ceiling` column in the price log and `ceilings` in `status.json`.)

| Setting | Default | Covers |
|---|---|---|
| `WEST_COAST_MAX` | $135 | California, Oregon and Washington (`WEST_COAST_CITIES`) |
| `MOUNTAIN_DESERT_MAX` | $135 | Las Vegas, Phoenix, Denver, Albuquerque, Boise and the other western airports (`SHORT_HAUL_WEST_CITIES` minus the West Coast) |
| `CENTRAL_US_MAX` | $195 | The rest of the mainland west of the Mississippi (Texas, the Midwest, the Plains) |
| `EASTERN_US_MAX` | $270 | East of the Mississippi, except Florida and the Gulf (`EASTERN_US_CITIES`) |
| `FLORIDA_GULF_MAX` | $290 | Florida and the Gulf Coast |
| `ALASKA_MAX` | $430 | Anchorage, Juneau and the other Alaska airports (`ALASKA_CITIES`) |
| `PR_USVI_MAX` | $430 | Puerto Rico and the US Virgin Islands (`PR_USVI_CITIES`) |
| `HAWAII_MAX` | $400 | Hawaii |
| `MEXICO_BEACH_MAX` | $400 | Mexico. Only the beach towns alert (`MEXICO_BEACH_CITIES`); the rest of Mexico is logged under "Tracked, never alerts" (called "Not watched" in the code) |
| `CARIBBEAN_MAX` | $500 | Caribbean islands and Central America |
| `CANADA_MAX` | $340 | Canada (watched through `ALSO_WATCHED_ABROAD`) |
| `EUROPE_SA_MAX` | $580 | Europe and South America |
| `LONG_HAUL_PACIFIC_MAX` | $750 | Asia, Oceania, the Middle East, Africa |

A few cities have their own alert price in `CITY_CEILINGS`, which replaces their group's (US cities only):

| City | Alert price | Group alert price |
|---|---|---|
| Seattle | $195 | $135 |
| San Diego, San Francisco | $215 | $135 |
| Portland | $235 | $135 |
| Austin, Houston | $255 | $195 |
| Minneapolis | $235 | $195 |
| New Orleans | $300 | $195 |
| Fort Lauderdale, Pensacola | $300 | $290 |

The alert prices were set on Nov 29, 2026 from Google's typical price range for each region's main routes plus the carry-on fee. The city alert prices (Dec 8) use the same rule for 46 airports researched in total. The data is in `data/history/price-research.csv`. A fare under its alert price is roughly in the cheapest 20% for its route. Once a few weeks of data exist, review the alert prices against `data/history/prices-*.csv`.

## Setup

You need a GitHub account, a [SerpAPI](https://serpapi.com) account (the free plan is enough), the [ntfy](https://ntfy.sh) app on your phone and a free [cron-job.org](https://cron-job.org) account.

### 1. Notifications and API key

1. Fork or copy this repository. It can be public, because secrets are not stored in it.
2. Create a SerpAPI account and copy your API key.
3. Pick a long, random ntfy topic name, for example `slc-flights-8f3k2m9x`. Anyone who knows the name can read and send to it, so treat it like a password.
4. In the ntfy app, subscribe to that topic.
5. In the repository, go to **Settings > Secrets and variables > Actions** and add two repository secrets:
   - `SERPAPI_KEY`: your SerpAPI key
   - `NTFY_TOPIC`: your ntfy topic name
   - `GROUPME_BOT_ID` (optional): the ID of a GroupMe bot. Each fare alert is then also posted to the bot's group, worded per person. **Test notification** posts to the group too. Delete the secret to stop.
6. Go to **Actions > Check SLC and PVU Flight Deals > Run workflow** and choose **Test notification**. Your phone should get "Flight watcher test" within seconds. This uses no credits.

### 2. Schedule (cron-job.org)

The workflow has no GitHub schedule, because GitHub's scheduled runs were often hours late or skipped. Instead, cron-job.org starts a normal scan at **7:47 AM and 7:17 PM Mountain time** through GitHub's API (the morning run is at 9:17 AM until Jan 8, 2027). Airlines publish US fare changes on weekdays at about 8 AM, 11 AM, 2 PM and 6 PM Mountain time (3 PM on weekends). Three weeks of five runs a day (Dec 2026) showed these two times catch nearly every deal. If you change them, change `runTimes` in `dashboard/index.html` too.

1. **Create a GitHub token:** go to **Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token**. Under repository access, choose **Only select repositories** and pick this one. Under permissions, set **Actions** to **Read and write**. The token can only start and view this repository's workflow runs.
2. **Create the cron-job.org job:** choose **Create cronjob > Import from cURL** and paste the command below. Replace `YOUR_TOKEN` with your token, and `soBradical/slc-pvu-flight-watcher` with your repository's owner and name.

   ```bash
   curl -X POST "https://api.github.com/repos/soBradical/slc-pvu-flight-watcher/actions/workflows/watch.yml/dispatches" \
     -H "Authorization: Bearer YOUR_TOKEN" \
     -H "Accept: application/vnd.github+json" \
     -H "X-GitHub-Api-Version: 2022-11-28" \
     -H "Content-Type: application/json" \
     -d '{"ref":"main"}'
   ```

   Set the schedule to **Custom**, `17 9,19 * * *`, with the time zone America/Denver, so it follows daylight saving time. Turn on notifications for failed executions.
3. **Test it:** run the job once. cron-job.org should show **204**, and a run "Manually run by …" should appear in Actions.

If you change the run times, also change `RUN_TIMES` in `dashboard/index.html` so the dashboard's "next run" times stay correct.

When the token expires, cron-job.org emails you and the dashboard's "Last run" turns amber, then red. To fix it, make a new token and paste it into the job's Authorization header.

### 3. Dashboard (GitHub Pages)

1. Go to **Settings > Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
3. Set **Branch** to `main` and the folder to `/ (root)`, then click **Save**.
4. After a minute or two, the dashboard is at `https://<your-username>.github.io/<repository-name>/dashboard/`.

**The dashboard is public.** GitHub Pages on the free plan needs a public repository, so making the repository private turns the dashboard off. The page asks search engines not to list it and holds no secrets. Don't add trips you've actually booked to the repository, alerts or dashboard.

## Credit budget

| Item | Credits |
|---|---|
| Everywhere, twice a day | 14 a week |
| Hawaii, once a day | 7 a week |
| One-month search (every evening) | 7 a week |
| Region searches: Mexico (×2), Caribbean (×3), Alaska | 6 a week |
| Deals (Mon, Wed, Fri) | 3 a week |
| **Scheduled searches per month** | **about 159** |
| Deal checks (2–3 per alert) | up to 40 a month |

That totals about 199 of the 250 free searches a month. Until Jan 8, 2027 (the paid plan's 1,000 searches), every search runs on both runs each day: 7 credits a run, about 420 a month, plus up to 60 for deal checks. On the free plan the scheduled searches use about 159 a month plus up to 40 for deal checks.

Checking your credit balance is free. The watcher reads your plan's reset date from SerpAPI, so the deal-check budget and the low-credit warning reset when your credits do, or on the 1st of the month if SerpAPI gives no date.

## Manual runs

Go to **Actions > Check SLC and PVU Flight Deals > Run workflow** and pick an option from **What to run**. **Deal check**, **Price research** and **Area test** also need the airport and dates box. The other options ignore it.

| Option | What it does | Credits |
|---|---|---|
| Normal scan | Same as a scheduled run. Sends real alerts. | 1, plus 1 for each Hawaii, Deals, region or one-month search due on that run |
| Test notification | Sends one test push and stops. | 0 |
| Clean up alerts list | Removes alerts from Recent alerts whose price is over today's alert line. Run once when needed. | 0 |
| Bags test | Compares Explore prices with and without a carry-on and shows which airline becomes cheapest. If the scan is using estimated bag fees and carry-on pricing works again, it also ends that fallback. | 2 |
| Deal check | Box: `AIRPORT START END`, for example `DFW 2027-01-30 2027-02-08`. Prints that trip in full: flights, times, layovers, Google's typical price range and booking options with bag prices. No alerts. | up to 3 |
| Price research | Box: `AIRPORTS START END [FROM]`, for example `LAS,MCO,OGG 2027-02-09 2027-02-16`. Add `SLC,PVU` at the end to search from both (default: SLC). For each airport, it prints the cheapest round trip (up to 1 stop, no bags), Google's typical price range and recent price history, and adds a line to `data/history/price-research.csv`. Used to set alert prices. No alerts. | 1 per airport (15 max) |
| Search test | Tries other Explore options (a $300 price cap, the beaches interest, the United States as an area) and the calendar search (prices for each departure date from SLC to St. Thomas, 9-day trips). It compares each with the cities already in the price history and saves the results to `data/history/search-tests.json`. No alerts. | 4 |
| Calendar sweep | Prices every departure date for the next 6 months, 7-day trips from SLC (up to 1 stop), to each of 33 destinations in `CALENDAR_SWEEP` (Hawaii, Mexico, the Caribbean, Florida and others). Saves one row per date to `data/history/calendar-sweep.csv`. Builds each destination's price curve by month. Prices are base fares: budget airlines' fares leave out the carry-on (Las Vegas showed $38 against $102 with one), so use them for the shape of the prices, not exact amounts. No alerts. | 33 |
| Area test | Box: up to 3 of `caribbean`, `mexico`, `alaska`, `central-america`, a Google `/m/` area ID or `everywhere`, optionally with `month=1`–`12`. Empty means `caribbean`. Example: `everywhere month=4`. Shows what Explore returns, with prices, airlines, alert prices and how many are watched. No alerts. | 1 per search |

## Dashboard

`dashboard/index.html` reads `data/status.json` and `data/history/` from the repository, so it updates by itself a minute or so after each run. It costs no credits.

`dashboard/info.html` is the guide behind the dashboard's "About" link: how to read a row, what the watcher can't see, how to look at other dates in Google Flights, where prices come from and a glossary. It is plain HTML with one picture (`dashboard/img/gf-calendar.jpg`). When the free plan's search count or schedule changes, update its "What to keep in mind" and schedule lines, and retake the picture if Google changes its calendar.

- **Header:** "Prices as of …", an About link and a Light / Dark / Auto theme switch. On a device where the page was opened once with `#owner` on the end of the address, a status pill ("All OK · 130 credits", or amber or red) replaces the subtitle and opens System status. `#owner-off` turns it off.
- **Deals right now:** a card for each Deal or Bargain (price, saving, dates, Google Flights button), and "Almost there" chips for Close fares.
- **Fares:** each destination's latest fare against its alert price. The line under it, "alert price $X", is the most that fare can cost and still alert: the limit for its region, or 10% under the city's usual price once it has one, whichever is lower (`alert_lines` in `status.json`). Green means a deal (at or under the alert price), amber means within 15% over it, and "Normal price" means under the region's limit but at its everyday price, so no alert. You can set the number of travelers (1–9) for totals, star favorites to keep them at the top, and open a trip on Google Flights (the link sets the dates, travelers, up to 1 stop, a flight-length limit that always covers the fare's own flight out, plus 3 hours for the flight back, and no layover over 4 hours; see `link_filters` in `status.json`). Checked trips show their flights when you tap them. Alerts open the same filtered search (for 4 travelers) when the departure airport is known. Click a destination to see its price over time.
- **Price map:** the same fares as pins on a map of the US, Mexico and the Caribbean, colored by status. Tap a pin for its price and dates. Outlines are from Natural Earth (public domain), and no map service is used.
- **vs. usual:** each fare compared with its median over the 30 days before, from the watcher's own history (after 7 days of data), the same usual price the alerts use. The **Price drop** badge means 10% or more below usual. The **Lowest seen** badge means the cheapest in 90 days and at least 5% below usual (after 14 days of data).
- **Recent alerts:** the latest pushes, newest first. The watcher keeps the last 200 (`ALERTS_KEEP`). To remove alerts that wouldn't alert under today's rules, run the workflow with "Clean up alerts list" (`--prune-alerts`; add `--dry-run` to preview).
- **Trends:** a sparkline row per region (the typical city as a percent of its own usual price, with the cheapest city; the green zone is 10% or more under usual) that opens the full 30-day chart when tapped, and a price chart in dollars for any destination. A city needs 7 days of data to have a usual.
- **System status** (in the footer): the last and next run, credits left and when they reset, deal checks used, and each search's last result and next run.

The pages load the Inter font from Google Fonts (the only outside request; they fall back to the system font without it) and nothing else. The dashboard loads the last 3 months of history (`HISTORY_MONTHS`) so it stays fast on a phone. Until the first run writes `data/status.json`, System status says "No status yet". The fare tables and charts work from the price history right away.

## Running locally

You need Python 3.10 or newer (the workflow uses 3.12). There are no packages to install. First, set `SERPAPI_KEY` and `NTFY_TOPIC` as environment variables.

```bash
python deal_watcher.py                          # normal run
python deal_watcher.py --dry-run                # print alerts instead of sending; data/deals.db is not changed
python deal_watcher.py --save-fixture f.json    # normal run, then save the raw search results
python deal_watcher.py --fixture f.json         # re-run from a saved file: no credits, no network searches
python deal_watcher.py --test-push              # send one test notification
python deal_watcher.py --bags-test              # 2 credits
python deal_watcher.py --deal-check DFW 2027-01-30 2027-02-08           # up to 3 credits
python deal_watcher.py --price-research LAS,MCO 2027-02-09 2027-02-16   # 1 credit per airport
python deal_watcher.py --area-test mexico month=4                       # 1 credit per search
python deal_watcher.py --search-test                                    # 4 credits
```

## Tests

The **Tests** workflow runs on every change to `deal_watcher.py`, the tests or a workflow file, including edits made in GitHub's web editor. The tests use made-up data, so they cost no credits and send no notifications.

- A green check next to your commit means the tests passed. A red X means something broke. GitHub emails you, and the Tests run in Actions shows which test failed. A bad paste usually shows up here.
- The settings you tune, such as alert prices and fees, are fixed inside the tests, so changing them won't make tests fail.
- To run them yourself, use **Actions > Tests > Run workflow**, or on your computer:

  ```bash
  pip install pyyaml   # optional: without it, the workflow-file tests are skipped
  python -m unittest discover -s tests -v
  ```

## Files

| Path | Purpose |
|---|---|
| `deal_watcher.py` | The whole program: settings at the top, then search, alert and lookup logic |
| `CHANGELOG.md` | What changed and why, newest first. Add a line when you change a setting. |
| `.github/workflows/watch.yml` | The scan and the manual-run options |
| `.github/workflows/tests.yml` | Runs the tests when the code changes |
| `tests/test_deal_watcher.py` | Offline tests |
| `data/` | Everything the watcher writes. The workflow commits it after each run, so don't edit these by hand. |
| `data/deals.db` | SQLite memory of past alerts, deal checks and destination coordinates |
| `data/history/prices-YYYY-MM.csv` | Every fare seen, one file per month, with the alert price that applied. Opens in Excel or Google Sheets. |
| `data/history/price-research.csv` | Results of Price research runs |
| `data/history/search-tests.json` | Results of Search test runs |
| `data/history/pvu-search.csv` | The Provo-only search next to the everywhere search's price for each city (Dec 8 to Jan 1) |
| `data/history/calendar-sweep.csv` | Results of Calendar sweep runs: a price for each departure date and destination |
| `data/status.json` | The last run's results, for the dashboard |
| `dashboard/index.html` | The dashboard |
| `dashboard/map-geo.json` | The map's outlines (Natural Earth, public domain), already projected. Rarely changes. |
| `dashboard/airports.json` | Airport coordinates and states (OurAirports, public domain): places fares on the map when a search doesn't give a city's location, and adds the state after US cities in the tables |
| `.nojekyll` | Tells GitHub Pages to serve the files as they are |
| `.gitignore` | Keeps Python caches, `.env` files and local test fixtures out of commits |
| `LICENSE` | MIT license |

After each run, the workflow commits `data/`. If you edit files in the web editor during a run, it pulls your changes before pushing.

## Errors and warnings

- **Any error:** you get a "Flight watcher error" push, and the Actions run is marked failed. Alerts already sent are still saved, so they won't repeat. The same error is pushed at most once a day.
- **Empty results from SerpAPI:** this usually clears by itself, so it only logs a warning and the dashboard shows "No results". You get one error push if the same search is empty 3 runs in a row (`EMPTY_RESULTS_ALERT_RUNS`).
- **Low credits:** you get one push per billing period when fewer than 20 credits are left (`LOW_QUOTA_WARN`).
- **Out of credits:** the watcher skips the searches, keeps reading the deal feed and sends one push a month. Searches resume when your plan resets.
- **Deal feed down:** this logs a warning. You get one error push after 6 failed runs in a row (`RSS_FAIL_ALERT_RUNS`, about 3 days). If a feed stays blocked, remove it from `RSS_FEEDS`.

GitHub also emails you about failed runs. Since the error push covers them, you can turn those emails off under GitHub **Settings > Notifications > Actions**.

## Known limits

- **Search coverage:**
  - Explore reports only the cheapest carry-on fare per destination.
  - Searches cover one-week trips with up to one stop.
  - Travel times are for the flight out only. The flight back is known only for deal-checked trips.
- **Departure airport:** when the search doesn't say which airport a fare leaves from, the airline decides it (`PVU_AIRLINES`). Allegiant and Breeze fly only from PVU, American from both, and every other airline only from SLC. Update the list if that changes.
- **Carry-on pricing fallback:** if the everywhere search can't price a carry-on, it repeats without one and adds estimated fees (`CARRY_ON_FEES_RT`, `UNITED_NA_CARRY_ON_RT`). It retries carry-on pricing the next day (`CARRY_ON_RETRY_DAYS`, 1). Alerts say "est. bag fee", and the dashboard marks those prices with \*. The estimates are hard-coded, so check them now and then. Set `SEARCH_BAGS = 0` to always use base fares plus estimates.
- **Price log columns:** older rows in `data/history/prices-*.csv` list the base fare plus a `bag_fee`, and newer rows list the carry-on price with `bag_fee` 0. Compare `total_price`, which means the same in both.
- **Group fares:** fares for 4 people may not all be available at the single-seat price.
- **Bookkeeping cleanup:** day-to-day bookkeeping in `data/deals.db` is deleted after 45 days (`BOOKKEEPING_KEEP_DAYS`). Remembered alert prices are kept.

## Troubleshooting

- **No alerts:** this is normal. Alerts fire only when a fare is under its alert price. To see how close the best fares came, check the dashboard or the latest `data/history/prices-*.csv`.
- **A scheduled run didn't happen:** check the job's history on cron-job.org. A 401 means the token expired or was deleted. A 404 means the URL or the token's repository access is wrong. Also check that Actions is enabled under **Settings > Actions**.
- **Red run in Actions:** open the log. The error is also in your push notification.
- **The test notification doesn't arrive:** check that `NTFY_TOPIC` exactly matches the topic your phone is subscribed to.
- **Alerts repeat after a code change:** the format of the saved keys in `data/deals.db` probably changed. Deleting `data/deals.db` gives a clean start, and the next run recreates it. This also clears the dashboard's Recent alerts, deal checks and map coordinates until new runs fill them in.

## License

MIT. See [LICENSE](LICENSE).
