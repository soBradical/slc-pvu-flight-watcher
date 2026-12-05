# slc-pvu-flight-watcher

A personal flight-deal watcher for Salt Lake City (SLC) and Provo (PVU). It runs twice a day on GitHub Actions, looks for unusually cheap round-trip fares, and sends a push notification to your phone when one beats your price ceilings.

Prices are **per person, round trip, with a carry-on bag included**. The searches ask for carry-on prices directly, so budget airlines' bag fees are already in the fare and the cheapest carry-on-friendly airline is shown. Alerts also show a "family of 4" estimate.

## What it does

Each run makes two SerpAPI "Google Travel Explore" searches for one-week trips (up to one stop):

1. **General:** the cheapest fares from SLC and PVU to everywhere.
2. **Hawaii:** the cheapest fares from SLC to Hawaii.
3. **Positioning hubs** (off since Dec 4, 2026): the cheapest fares from LAX, SEA, SFO and PHX to Hawaii (see [Hub deals](#hub-deals)). In its first week hub totals ran $427–487 while direct Hawaii fares ran $351–516, so `HUB_SCAN_DAYS` is `""`. Set it to `"Tue"` to turn it back on.

From Dec 27, 2026 (`MEXICO_SCAN_FROM`, when credits renew), on Monday, Wednesday and Friday's first run (`MEXICO_SCAN_DAYS`), it also searches **Mexico** on its own (1 credit), the way the Hawaii search works. The everywhere search rarely returns Mexico's beach towns (Cancún, Puerto Vallarta, Tulum, Cozumel); this one does, with its own 11-hour flight-out limit (`MEXICO_MAX_FLIGHT_HOURS`). Only places the everywhere search didn't return are added.

On Monday, Wednesday and Friday (`DEALS_SCAN_DAYS`, first run of the day) it also runs a **Google Flights Deals** search from SLC. Since Dec 4 (a trial) it's searched without Deals' own one-week and stops filters, which returned only US cities and no usual prices; the watcher keeps trips of 5–10 nights (`DEALS_MIN_NIGHTS`, `DEALS_MAX_NIGHTS`) with up to one stop, and only destinations the Explore searches didn't return. Explore's everywhere search only returns the US, Canada and Mexico; Deals adds the Caribbean and farther, with Google's usual price and discount for each fare. Deals searches from SLC only, because it returns nothing for SLC and PVU together. A Deals fare 65% or more below Google's usual price (`EXCEPTIONAL_DISCOUNT_PCT`) alerts even when it's over its ceiling; the alert is tagged, for example `[72% OFF]`.

Day settings take names like `"Tue"` or `"Mon,Wed,Fri"`, `"daily"`, or `""` to turn a search off. There's no reliable best day to search: airlines often launch sales early in the week, which is why the hub scan ran on Tuesday.

**Abroad, only warm beaches alert** (`WARM_BEACHES_ONLY_ABROAD`): the Caribbean, Central America, the South Pacific and Mexico's beach towns (the lists are at the top of `deal_watcher.py`). Everything in the US and its territories still alerts. Other places abroad (Canada, Europe, inland Mexico, Asia) are still logged but never alert or use deal-check credits; on the dashboard they're under "Not watched" in the Region filter.

For each fare it:

- only accepts fares whose flight out takes 11 hours or less, layovers included (`MAX_FLIGHT_HOURS`; 16 for Deals, `DEALS_MAX_FLIGHT_HOURS`). The search itself is limited, so Explore returns the cheapest sensible fare, not a $10-cheaper one with a 20-hour overnight layover,
- compares the total to the price ceiling for that region,
- notes in the alert and on the dashboard when the flight out is more than 4 hours slower than the fastest seen for that destination (`SLOW_EXTRA_MIN`), e.g. "about 8h slower than the fastest seen (2h 49m): likely a long layover". Explore doesn't say how long layovers are, so this is the watcher's own check against its price history; the fare still alerts,
- sends an alert if it's under the ceiling and new for that destination, at least $25 cheaper than its last alert (`RE_ALERT_DROP`), or back at its last alert's price or lower 14 days later (`RE_ALERT_AFTER_DAYS`).

It also checks a free deal feed (The Flight Deal) and alerts on posts that mention SLC or Provo. Feeds cost no SerpAPI credits. (Secret Flying was removed because it blocks GitHub's servers.)

Everything it sees is appended to a monthly price log, so you can tune the ceilings from real data.

## Price ceilings (defaults)

Edit these at the top of `deal_watcher.py`. They are round-trip dollars per person, including carry-on fees.

| Setting | Default | Covers |
|---|---|---|
| `SHORT_HAUL_WEST_MAX` | $135 | Las Vegas, Phoenix, Denver, California, Pacific Northwest, etc. |
| `CENTRAL_US_MAX` | $195 | Rest of the mainland west of the Mississippi (Texas, Midwest, Plains) |
| `EASTERN_US_MAX` | $270 | East of the Mississippi, except Florida and the Gulf (`EASTERN_US_CITIES`) |
| `FLORIDA_GULF_MAX` | $290 | Florida and Gulf Coast |
| `ALASKA_TERRITORY_MAX` | $430 | Alaska, Puerto Rico, US Virgin Islands |
| `HAWAII_MAX` | $400 | SLC/PVU to Hawaii |
| `MEXICO_BEACH_MAX` | $400 | Mexico's beach towns |
| `CARIBBEAN_MAX` | $500 | Caribbean islands and Central America |
| `NEAR_INTL_MAX` | $340 | Canada and the rest of Mexico (not watched while only warm beaches abroad alert) |
| `EUROPE_SA_MAX` | $580 | Europe and South America |
| `LONG_HAUL_PACIFIC_MAX` | $750 | Asia, Oceania, Middle East, Africa |
| `HUB_HAWAII_TOTAL_MAX` | $300 | Hub fare plus the hop from SLC (see below) |
| `RE_ALERT_DROP` | $25 | A destination re-alerts only if its fare drops this much below the last alert, whatever the dates. A deal check that finds the trip more than this over the ceiling sends no alert |

The ceilings were set on Nov 29, 2026 from Google's typical price range for each group's main routes (the Price research run, saved in `history/price-research.csv`) plus the carry-on fee, so a fare under its ceiling is about the cheapest 20% for that route. Review them against `history/prices-*.csv` once a few weeks of data exist.

## Deal check

Before an SLC/PVU alert goes out, the watcher looks up that exact trip with a carry-on: the outbound flights, the return flights and, for airlines that charge for a carry-on (Frontier, Allegiant, Breeze, United), the booking options. That's 2 credits, or 3 with booking options. It prefers flights with no layover over 4 hours (`DEAL_CHECK_MAX_LAYOVER_MIN`, raised from 3 on Nov 30 so trips like Kauai's $399 with two 3h 55m layovers count) and none overnight. When the cheapest trip has a longer layover, the alert shows both prices. The alert then shows:

- the checked price with a carry-on in the title and the family-of-4 line, with the search price for comparison ("up from $X" if it has risen above the ceiling),
- whether it leaves from SLC or PVU,
- times, layovers and total time out and back,
- the fares on offer and their bag rules, for example "Basic Fare $130 (bags not listed); Economy Bundle $210 (1 free carry-on)".

Limits: 30 credits per billing period (`DEAL_CHECK_BUDGET`, about 10–15 deals) and never when it would leave fewer than 20 credits. Fares are handled best first, so the budget goes to the best deals. If a check can't run or fails, the alert goes out as before. The dashboard shows the latest checks under each trip.

## Hub deals

Flights to Hawaii are often cheaper from a West Coast airport. A "hub deal" means: fly SLC/PVU to the hub on the same day, then take a separate ticket from the hub to Hawaii.

When a hub fare could pass the ceiling (the fare plus a $170 minimum hop is at or under `HUB_HAWAII_TOTAL_MAX`), the watcher spends 2 SerpAPI credits to look up the real connection:

1. Find which hub the fare leaves from, and when.
2. Find the cheapest nonstop SLC/PVU round trip that lands at least 3 hours before that flight.

The alert then shows the real total, flight times and connection length. If the lookup can't run or fails, you get an alert using a flat $170 estimate, marked "not verified". Real hops seen so far cost about $190 to $260 round trip, so hub deals are rare.

The watcher does not check the return timing. The alert reminds you to book the flight home so it leaves at least 2 hours after you land. Because these are separate tickets, an airline will not rebook you if the first flight is late.

The hub scan itself runs once a week (`HUB_SCAN_DAYS`, Tuesday; set it to `""` to turn hub deals off). Lookup limits: 36 credits per billing period (`HUB_CHECK_BUDGET_MONTHLY`) and no lookups when SerpAPI credits left would drop below 20 (`HUB_CHECK_CREDIT_RESERVE`). Each fare is only looked up once unless it gets $25 cheaper.

## Setup

1. Put this repository on GitHub (it can be public; secrets are not stored in it).
2. Create a [SerpAPI](https://serpapi.com) account. The free plan includes 250 searches a month.
3. Pick a long, random ntfy topic name (for example `slc-flights-8f3k2m9x`). Anyone who knows the name can read and send to it, so treat it like a password.
4. Install the [ntfy](https://ntfy.sh) app on your phone and subscribe to that topic.
5. In the repository, go to **Settings > Secrets and variables > Actions** and add two repository secrets:
   - `SERPAPI_KEY`: your SerpAPI key
   - `NTFY_TOPIC`: the topic name from step 3
6. Go to the **Actions** tab, choose **Check SLC and PVU Flight Deals**, click **Run workflow**, and choose **Test notification** in the **What to run** list. Your phone should get "Flight watcher test" within seconds. This uses no credits.

### Schedule (cron-job.org)

GitHub's own scheduled runs were often hours late or skipped, so the workflow has no GitHub schedule. Instead, [cron-job.org](https://cron-job.org) (free) starts a **Normal scan** at **9:17 AM and 7:17 PM Mountain time** (it follows daylight saving time) through GitHub's API. Airlines publish US fare changes on weekdays at about 8 AM, 11 AM, 2 PM and 6 PM Mountain time (3 PM on weekends), so each run comes after a batch; nothing new is published overnight.

1. **GitHub token:** Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token. Repository access: **Only select repositories**, this one. Permissions: **Actions: Read and write** (Metadata read-only is added automatically). The token can only start and view this repository's workflow runs.
2. **cron-job.org job:** Create cronjob > **Import from cURL**, and paste this with your token in place of `YOUR_TOKEN` (change the repository path if yours differs):

   ```
   curl -X POST "https://api.github.com/repos/soBradical/slc-pvu-flight-watcher/actions/workflows/watch.yml/dispatches" -H "Authorization: Bearer YOUR_TOKEN" -H "Accept: application/vnd.github+json" -H "X-GitHub-Api-Version: 2022-11-28" -H "Content-Type: application/json" -d '{"ref":"main"}'
   ```

   Schedule: **Custom**, `17 9,19 * * *`, time zone America/Denver. Notifications: on when execution fails.
3. **Test run:** cron-job.org should show **204**, and a run "Manually run by …" appears in Actions.

If the token expires or is deleted, cron-job.org emails you and the dashboard's "Last run" turns amber, then red. Make a new token and paste it into the job's Authorization header.

## Dashboard

`dashboard/index.html` is a page that shows:

- **Watcher health:** the last run, credits left, how each search went, the deal feed and deal checks, and any errors.
- **Closest to a deal:** each destination's latest fare per person and in total for the number of travelers you pick (1–9, default 4; each browser remembers its choice, and 9 is the most Google Flights and most airlines book at once), its ceiling, and how far over or under it is. A green mark means it's under the ceiling; amber means it's within 15%.
- **Trends:** the cheapest fare per day for each region, and a chart for any one destination you pick.

It reads `status.json` and `history/` from the repository, so it updates by itself a minute or so after each run. It costs no SerpAPI credits.

**Turn it on (once):**

1. In the repository, go to **Settings > Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
3. Set **Branch** to `main` and the folder to `/ (root)`, then click **Save**.
4. After a minute or two, the dashboard is at `https://<your-username>.github.io/<repository-name>/dashboard/` (Settings > Pages shows the site address at the top).

The page is public, like the repository. It asks search engines not to list it, and it holds no secrets: `status.json` contains only run results and errors that have already been scrubbed. Don't add trips you've actually booked to the repository, alerts or dashboard. GitHub Pages on the free plan needs a public repository, so making the repository private turns the dashboard off.

Until the first run that writes `status.json`, the health section says "No status yet"; the fare tables and charts work from the price history right away.

## Credit budget

| Item | Credits |
|---|---|
| Each run: everywhere + Hawaii | 2 (4 a day) |
| Hub scan | off (was 1 a week) |
| Mexico (Mon, Wed, Fri, from Dec 27) | 3 a week |
| Deals (Mon, Wed, Fri) | 3 a week |
| Per month, scheduled searches | about 133 now, about 146 from Dec 27 |
| Deal checks (2–3 per alert, capped) | up to 30 a month, usually less |
| Hub lookups | none while the hub scan is off |

That leaves a cushion under the 250 free searches a month. Checking your credit balance and the account details is free. You get a push when fewer than 20 credits are left (once per billing period). The watcher reads your plan's reset date from SerpAPI, so the low-credit warning and the hub-lookup and deal-check budgets reset when your credits do; if SerpAPI gives no date, they reset on the 1st of the month.

## Manual runs

In **Actions > Check SLC and PVU Flight Deals > Run workflow**, pick one option from **What to run**:

| Option | What it does | Credits |
|---|---|---|
| Normal scan | The same scan as the schedule. Sends real alerts. | 2, plus 1 for Deals on a Deals day |
| Test notification | Sends one test push and stops | 0 |
| Bags test | Shows how SerpAPI's `bags` option changes Explore prices and which airline becomes cheapest. If the carry-on search works while the scan is using fee estimates, it also ends that pause, so the next scan prices carry-ons directly. Last run (Nov 29): carry-on pricing works again; Frontier +$64 to +$85, Breeze +$90, Delta, American, Alaska and Southwest +$0; the cheapest airline changed for 16 of 51 destinations. | 2 |
| Hub check | Also fill in the airport and dates box, for example `LIH 2027-01-07 2027-01-13`. Prints the hubs and the cheapest workable hop. Sends no alerts. | 2 |
| Deal check | Also fill in the airport and dates box, for example `DFW 2027-01-30 2027-02-08`. Prints that exact trip in full: outbound and return flights with airports, times and layovers, Google's typical price range, and the booking options with bag prices. Sends no alerts. | up to 3 |
| Price research | Also fill in the box with airports and dates, for example `LAS,MCO,OGG 2027-02-09 2027-02-16` (add `SLC,PVU` at the end to search from both). For each airport, prints the cheapest round trip from SLC (up to 1 stop, no bags) and which airport it leaves from and Google's typical price range and recent price history for those dates, and adds a line to `history/price-research.csv`. Used to set the price ceilings. Sends no alerts. | 1 per airport (15 at most) |
| Area test | Optionally fill in the box with up to 3 of `caribbean`, `mexico`, `central-america`, `everywhere`, `beaches` or `outdoors` (Explore's interests), plus `month=1`–`12` to search one month only (empty means `caribbean`). Examples: `beaches`, `everywhere month=4`. Shows what Explore returns from SLC/PVU, with prices, airlines, ceilings and how many are watched. For deciding on a beach search or month rotation. Sends no alerts. | 1 per search |

The airport and dates box is ignored unless **Hub check**, **Deal check** or **Price research** is chosen.

## Tests

The tests run on GitHub automatically, in the **Tests** workflow, whenever `deal_watcher.py`, the tests or a workflow file changes, including edits you make in the web editor. They use made-up data, so they cost no SerpAPI credits and send no notifications.

- A green check next to your commit means the tests passed.
- A red X means something broke. GitHub emails you, and the **Tests** run in the Actions tab shows which test failed. A bad paste usually shows up here.
- The settings you tune (ceilings, fees, hop estimates) are fixed inside the tests, so changing them won't make tests fail.
- To run them by hand: **Actions > Tests > Run workflow**. On a computer: `python -m unittest discover -s tests -v`.

## Running on a computer

Requires Python 3.10 or newer (the workflow uses 3.12) and no extra packages. Set `SERPAPI_KEY` and `NTFY_TOPIC` as environment variables first.

```
python deal_watcher.py                     # normal run
python deal_watcher.py --dry-run           # print alerts instead of sending; deals.db is not changed
python deal_watcher.py --save-fixture f.json   # normal run, then save the raw search results
python deal_watcher.py --fixture f.json    # re-run from a saved file: no credits, no network searches
python deal_watcher.py --test-push         # send one test notification
python deal_watcher.py --bags-test         # 2 credits
python deal_watcher.py --hub-check LIH 2027-01-07 2027-01-13   # 2 credits
python deal_watcher.py --deal-check DFW 2027-01-30 2027-02-08  # up to 3 credits
```

## Files

| Path | Purpose |
|---|---|
| `deal_watcher.py` | The whole program: settings at the top, then the search, alert and lookup logic |
| `CHANGELOG.md` | What changed and why, newest first. Add a line when you change a setting. |
| `.github/workflows/watch.yml` | The scan and the manual-run options (cron-job.org starts it twice a day) |
| `.github/workflows/tests.yml` | Runs the tests when the code changes |
| `tests/test_deal_watcher.py` | Offline tests |
| `deals.db` | SQLite memory of past alerts, so you aren't alerted twice. Updated by the workflow after each run. |
| `history/prices-YYYY-MM.csv` | Every fare seen, one file per month, with the ceiling that applied. Opens in Excel or Google Sheets. |
| `status.json` | What happened on the last run, for the dashboard. Written by the workflow after each run. |
| `dashboard/index.html` | The dashboard page |
| `.nojekyll` | Empty file that tells GitHub Pages to serve the files as they are |

The workflow commits `deals.db` and `history/` back to the repository after each run. If you edit files in the GitHub web editor while a run is in progress, it will merge the changes first.

## Errors

If anything goes wrong, you get a "Flight watcher error" push and the Actions run is marked failed (GitHub also emails you). Alerts that were already sent are still saved, so they won't repeat. The same error is pushed at most once a day; later runs still log it and still show as failed.

If SerpAPI credits run out completely, the watcher skips the flight searches (they would only fail), keeps checking the deal feed, and sends one "out of SerpAPI credits" push a month. Searches start again on their own when your plan resets.

When SerpAPI returns "Empty results" for a search, which usually clears by itself, the watcher only logs a warning, the run stays green, and the dashboard shows "No results". You get one error push if the same search is empty 3 runs in a row (`EMPTY_RESULTS_ALERT_RUNS`, about a day and a half). Other problems, such as a bad API key, running out of credits or SerpAPI being unreachable, still alert right away. GitHub also emails you about failed runs; you can turn that off under GitHub **Settings > Notifications > Actions**, since the error push covers it.

A deal feed that is blocked or down only logs a warning. You get one error push after it has failed 6 runs in a row (about 3 days). If a feed stays blocked, remove it from `RSS_FEEDS`.

## Known limits

- SerpAPI's Explore search reports only the cheapest fare per destination (now the cheapest with a carry-on). Fares with other bag needs aren't shown.
- `SEARCH_BAGS` (top of `deal_watcher.py`) controls the carry-on pricing. Set it to 0 to go back to base fares plus the estimates in `CARRY_ON_FEES_RT`, which are then hard-coded and change over time.
- If the everywhere search can't price a carry-on (SerpAPI has returned "Empty results" for it), the watcher repeats it without one and adds estimated fees from `CARRY_ON_FEES_RT` and `UNITED_NA_CARRY_ON_RT`. It tries carry-on pricing again after `CARRY_ON_RETRY_DAYS` (7). Alerts say "est. bag fee", and the dashboard marks those prices with *. Current estimates (round trip, checked November 2026): Frontier $80, Breeze $90, Allegiant $90, United Basic Economy $45. Spirit stopped flying in 2026, and JetBlue includes a carry-on on all fares.
- In `history/prices-*.csv`, rows saved before this change list the base fare plus a `bag_fee`; newer rows list the carry-on price with `bag_fee` 0. `total_price` is comparable in both.
- Searches cover one-week trips only (6 to 8 days), up to one stop.
- The departure airport comes from the airline when the search doesn't say (`PVU_AIRLINES`): Allegiant and Breeze fly only from PVU, American from both ("SLC/PVU"), every other airline only from SLC.
- Utah destinations (`UTAH_CITIES`, e.g. St. George, Cedar City, Moab) never alert, since you would drive, and nor do small airports in `NOT_WATCHED_CITIES` (Lanai, Ho'olehua, Hana, Elko, Twin Falls, Idaho Falls, Pocatello, Grand Junction). They're still logged.
- The Deals search only adds destinations the Explore searches didn't return; its log line says how many came with Google's usual price and which were abroad.
- Travel times from the searches are for the **flight out** only, layovers included (checked against the actual flights). The flight back can be much longer; it's only known for trips the deal check has looked up.
- Hub lookups don't check the return timing.
- Fares for 4 people may not all be available at the single-seat price.

## Troubleshooting

- **No alerts:** Normal. Alerts only fire when a fare is under its ceiling. Open the latest `history/prices-*.csv` to see how close the best fares were.
- **Scheduled run didn't happen:** open the job's history on cron-job.org. A 401 means the token expired or was deleted (make a new one); a 404 means the URL or the token's repository access is wrong. Also check that Actions is enabled (Settings > Actions).
- **Red run in Actions:** Open the log. The error is also in your push notification.
- **Test notification doesn't arrive:** Check that the `NTFY_TOPIC` secret exactly matches the topic your phone is subscribed to.
- **Alerts repeat after a code change:** The format of the saved keys in `deals.db` changed. Delete `deals.db` for a clean start. The next run recreates it.
