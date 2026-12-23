# Changelog

What changed and why, newest first. Commits made in the GitHub web editor only say
"Update <file>", so this file is the record. Entries are dated by the day they were pushed to
GitHub (Utah time), not the day the work started.

Each day has at most one of each section, in this order: **Added**, **Changed**,
**Removed**, **Fixed**. Add new lines to the right section of today's date (start the
date if it isn't there yet), for example under Changed:
`- **Hawaii ceiling:** raised HAWAII_MAX from $400 to $420.`

Which section an entry goes in:

- **Added:** a new search, setting, feature or file.
- **Changed:** different behavior, including something turned off but still in the code.
- **Removed:** code, settings or options deleted from the repo.
- **Fixed:** something that didn't work as intended.

Start each entry with a short bold label, then what changed, then why (with the evidence, if
any). When an entry renames or replaces settings, name the old ones.

## Upcoming: Jan 1 recheck

Decisions for the free plan (250 searches a month), made with about 3 weeks of twice-daily data
(Dec 8 to Jan 8) and applied on Jan 8, when twice-daily mode and the paid plan end. Move each
item to that day's entry once it's done.

**Plan and schedule**

- [ ] **Twice-daily month (Dec 8 to Jan 8):** use the extra data to decide what the free plan
  keeps (about 184 scheduled plus 30 for deal checks). `TWICE_DAILY_UNTIL` ends it on Jan 8; then
  remove the README note (the paid plan is already cancelled, ending Jan 8). Three extra scans a
  day (7:47 AM, 11:47 AM and 2:47 PM, a second cron-job.org job, Dec 10 to Jan 7) give 5
  snapshots a day with the 9:17 AM and 7:17 PM runs. Each costs 3 credits, because the first run
  of each half-day (before and after 3 PM) takes the region, one-month and Deals searches: the
  7:47 AM run now takes the morning set (before the 8 AM fare batch) and the 9:17 AM run costs 3.
  Use the snapshots to pick the free plan's run times. Measure, from `data/history/prices-*.csv` (`scan`,
  `source`, `observed_at`):
  - Extra month searches (Dec 10 to Jan 7): alerts and new lows per credit for the months searched
    only by the extra runs, against the first-run month searches. Keep them on the free plan only
    if they find deals the others miss.
  - Time of day: for each of the 5 run times, how many new lows, drops and alerts it found that
    the earlier runs of the same day had missed (airlines publish fares at about 8 AM, 11 AM, 2 PM
    and 6 PM Mountain; 7:47 AM is before the 8 AM batch, the others about 1 to 1.5 hours after one). Pick the one or two times worth keeping.
  - Morning vs. evening: do evening runs add alerts or drops the morning missed? If not, the
    everywhere search can run once a day (saves about 60 credits a month).
  - How long drops last (17 of 21 lasted 2 or more runs through Dec 8): if most last a day or
    more, once a day is enough.
  - Credits used a day against the plan (about 14 a day plus deal checks; 916 left on Dec 8 at
    the 12:40 PM run).
  - Alerts and new cities per credit for each search, as one ranked table (build the report once
    there is a week of data), including which searches mostly repeat the others.
- [ ] **American leaves Provo (Apr 5, 2027):** American ends Phoenix to Provo on Jan 5 and Dallas/Fort Worth to Provo on Apr 5, 2027 (news reports Dec 2026). After Apr 5, change American from "SLC/PVU" to "SLC" in `PVU_AIRLINES` (it feeds the Provo-only search and the "SLC or PVU" label), and check whether the Provo-only search is still worth its credits with only Allegiant and Breeze flying from Provo. The dashboard already treats later trips as SLC (`AMERICAN_LEAVES_PVU`).
- [ ] **Region, one-month and Deals searches on the free plan:** pick their days from the results
  above (now `AREA_SCANS` Mon/Wed/Fri, Tue and Thu; `MONTH_SCAN_DAILY_FROM` evenings every day;
  `DEALS_SCAN_DAYS` Mon/Wed/Fri). Check which weekdays find new cities or drops, and which
  months (2 to 5 ahead) of the one-month search produce deals. If the evidence is thin, keep these,
  which already fit in 250. Hawaii (5 cities, 60 credits a month): run it on the morning only
  (saves about 30) if the evening adds little; from Nov 28 to Dec 8 only about 1 in 10 drops
  appeared and ended within one evening.
- [ ] **Deals trial:** keep it only if it still adds fares the Explore searches missed (since
  Dec 4). It found the $288 Saint Thomas and $207 Akron alerts on Dec 7, which Explore didn't
  return. The "new" count per run shows which days and which run find fares the one before didn't;
  set `DEALS_SCAN_DAYS` from that.
- [ ] **Deal-check budget:** set the free plan's `DEAL_CHECK_BUDGET` (30) from the 100-credit
  month: how many alerts got checked, how often the checked price matched the Explore price, and
  whether any alert was missed for lack of budget. Use a round number. The scheduled searches
  use about 184 a month, which leaves about 36 spare, or about 49 without Deals.
- [ ] **Provo-only search:** from `data/history/pvu-search.csv`, count how often Provo is as cheap
  as, or within $30 of, the everywhere search's price, by city and airline (Breeze, Allegiant,
  American), and decide whether Provo fares deserve their own alert (49 priced cities, 12 as
  cheap and 17 within $30 on the Dec 8 midday run).

**Alert prices and alerts**

- [ ] **If the alert rules change, update the info page sample.** `info.html` hard-codes the sample row (Tampa, alerts at $278, "Close · $21 over") and the legend and info wording of the four statuses. Change them together with the 15% close rule, the 10% under usual, or the alert prices.
- [ ] **Alert prices:** recheck every alert price, including `CITY_CEILINGS` (Dec 8), against
  `data/history/prices-*.csv`. Philadelphia and Pittsburgh: their $249 fares sit under Google's
  typical range ($275 and $285 and up) but were held back as everyday prices.
- [ ] **Drop rule:** check `ALERT_MIN_DROP_PCT` (10%, since Dec 7): which fares it held back
  (`not_a_drop` in each run's `status.json`, in the watcher's commits) and whether any were real
  deals.
- [ ] **Long layovers on the checked trip:** count layovers over 4 hours (or overnight) in the
  saved deal checks (`deal_checks` in `data/deals.db`, or `deal_checks` in `data/status.json`:
  `out.layovers` and `back.layovers`, in minutes). On Dec 18 it was 1 of 21 checks: Nashville
  (Mar 1 to 9, $269, checked Dec 11), whose only return had 15h 52m in Denver. `pick_option()`
  prefers a flight with no layover over `DEAL_CHECK_MAX_LAYOVER_MIN` (240) or overnight, but falls
  back to the cheapest when none passes `sensible()`, and nothing marks that on the dashboard.
  Which hubs the long ones come through (Denver so far) is worth a line. If more than about 1 in
  10 checks have one, propose skipping alerts whose only return is a long layover and a warning
  line in the dashboard's Checked details; if not, leave it.
- [ ] **Per-city alert line:** replace "10% under the median" with a line per city, for example
  the cheapest fifth of that city's last 60 days, under the regional alert price. Cities that swing
  (Kauai $351 to $605) and cities that don't (Philadelphia flat at $249) need different lines.
  Test it on the data available by Jan 1 before switching (the dashboard's "alerts at" follows
  `alert_line()`, so that is the one function to change); `CITY_CEILINGS` (Dec 8) is the first
  step, set by hand.
- [ ] **Canada alert price:** check which Canadian fares alerted or came close at $340
  (`CANADA_MAX`; Montreal was $341 on Dec 8, Toronto $602) and decide whether $340 is too low.
  Canadian fares from SLC run $340 to $630.
- [ ] **Far-out dates the main search never shows (San Juan):** the everywhere search returns one
  date window per destination, and Google picks it. San Juan read $384 for Jan 28 to Feb 3 on Dec 8
  and 9, $460 on Dec 10 morning, then $522 for Jan 7 to 13 (Dec 10 evening). Price research
  (Dec 10, about 2 credits each) found $384 on American from SLC (1 stop) for May 4 to 11 (Google
  "typical" $365 to $720) and Aug 3 to 10 ("typical" $590 to $890, level "low"), the fare a
  deal service advertises for Jan to Oct 2027. The row never showed it. Decide whether to look
  up a few chosen dates for a short list of beach destinations (San Juan, Cancun, Punta Cana and
  similar): about 1 credit a lookup, one a week each, 5 to 10 credits a month against the free
  plan's roughly 36 spare. Use the Dec 22 credit check and the Jan 1 data (how often the window
  changes, how many fares a targeted date would have caught) to decide; don't add it before
  Jan 8, because the paid plan's credits are tight until then. Also consider a free RSS feed from
  other deal sites for SLC departures (0 credits).
- [ ] **Bag estimates vs. real prices:** the estimates (`CARRY_ON_FEES_RT`: Frontier $80 to $95,
  Allegiant, Breeze) were checked against one real price so far (Allegiant to Orlando: $79 round
  trip against the $90 estimate). Compare more of them with what the airlines charge when a fare
  is booked or looked up, and adjust. Also count the "Multiple airlines" rows that were under
  their alert price (only 2 of about 3,050 rows through Dec 10, one of them Minneapolis, whose
  row had no bag fee until the check added $80). If more than a handful, make the row's bag
  estimate read the actual airlines instead of the label.
- [ ] **United carry-on estimate:** review `UNITED_NA_CARRY_ON_RT` ($45). One fare to Ottawa
  showed +$120 (Nov 29).

**Data and charts**

- [ ] **Region groups and charts (check about Dec 15):** the Caribbean, Alaska and Puerto Rico &
  USVI panels start once their cities have 7 days of data (about Dec 14). Check that Mexico (3
  cities with history on Dec 8) fills in, that the 30-day window and 7-day minimum feel right, and
  whether panels stay noisy because Explore returns different dates each day (Canada).
- [ ] **Usual prices of the Caribbean cities (check about Dec 15):** Saint Thomas, San Juan and
  Saint Croix get their own usual price once they have 7 days of history (the Caribbean search
  started Dec 8). Compare each with the fares seen, and for Saint Thomas with Google's $569 from
  the Deals search (Dec 7 to 8; Explore carries no usual price, so San Juan and Saint Croix have
  none). Look for a deal that covered most of the first week and set the usual too low (Saint
  Thomas's $288 fare was there Dec 7 to 8; the cheapest fare on Dec 9 was $366). Also check
  whether a fare from the Deals search on some days and Explore on others makes the cheapest fare
  per day jump between two levels. If the usual looks wrong, decide on a fix: a longer minimum
  than `USUAL_MIN_DAYS`, or keeping the last Google usual (up to 14 days old) when the latest fare
  has none. The same check applies to any other city that has only recently got a usual.
- [ ] **Calendar sweep:** use `data/history/calendar-sweep.csv` (base fares, so the shape of each
  route, not exact budget-airline amounts) as a fallback usual price for cities with under 7
  days of history, and to check the alert prices (price research for 46 airports is done). Retry
  Saint Croix, San Diego and Los Angeles (3 credits).
- [ ] **One-month baselines:** build per-city, per-month baselines from the `month-N` rows
  (since Dec 5; twice a day from Dec 8). Firm up alert prices and the usual price with Price research
  for about 30 more airports (about 30 credits) and a test of Aviasales as a free source.

**Parked**

- **One traveler vs. four (dropped Dec 13):** the searches and deal checks price 1 adult (`ADULTS` 1) and the dashboard multiplies by the number of travelers, but Google Flights opened for 4 travelers priced San Juan (SLC to SJU, May 4 to 11, 2027) at $1,824, $456 a person, against $384 for one, because airlines sell few seats at the lowest fare. A 1-versus-4 test would cost about 3 to 6 credits; it is dropped because the credits are tight on the free plan and the aim is a watcher more people can use. A note on the info page already says prices are for one traveler. Revisit only if group fares turn out to matter to alerts.
- **Sign-up notifications for other people (idea, Dec 13):** start with public ntfy topics per region or airport (free, no accounts, nothing personal stored) before any email list or accounts. Credits depend on the routes watched, not the number of people, but the free plan has about 36 spare (about 214 of 250 used), so a second home airport (about 60 a month for a twice-daily search) has to replace something. Alert prices also follow one family's preferences today (carry-on, one-week trips, warm beaches).
- **Suggested dates on alerts (tabled Dec 8):** one Calendar lookup (1 credit) returns 181
  consecutive days for one trip length (Saint Thomas: cheapest $288, 30 low-price days, leaving
  Sunday to Tuesday from Jan 11 to Mar 21, then Apr 13 and Apr 25, none May to July). A mockup
  ("Sample dates": same price as the deal, three at most, in Trip details and the alert) was shelved
  because it isn't clear what it adds. Revisit only if alerts need it (about 1 credit per checked
  alert, from the deal-check budget).
- **Best-month grid (dropped Dec 8):** see Changed on Dec 8.

## 2026-12-22

### Added

- **Link checks:** an alert or Flight Deal link is only kept if it starts with `http://` or `https://` and has a site name; anything else is dropped. In the watcher (`_safe_http_url`) a Flight Deal alert with a bad link falls back to the Google Flights link, and the alert is saved without a link. On the dashboard (`safeHttpUrl`) the Recent alerts "Google Flights" link is only shown for a safe link. Why: those links come from outside the watcher (The Flight Deal's feed), and a `javascript:` or other odd link should never be clickable. No bad link has been seen; this is a precaution.
- **Clearer search errors (`_serpapi_get_json`):** a failed SerpAPI search now reports the HTTP code and SerpAPI's own message with the key hidden, and a rate limit (HTTP 429) is named as one. Why: an HTTP error used to show only the status text.
- **Fare checks:** a fare is skipped, and the rest of that search is still used, unless its price is a positive number and its city and dates are text (`_is_num`, applied in `log_prices` and `process_destinations`). Fares with a missing value were skipped before; now a wrong type (a text price, say) is skipped too. Why: one odd row in a SerpAPI answer should not stop the whole run.
- **Since alert (Recent alerts):** a new column shows how the cheapest fare to that place has moved since the alert: a small line chart (one point per Utah day, the same smooth curve as the other charts) with a dashed line at the alerted price, and a phrase under it ("Held steady", "Back to alert price", "Above alert price", "Expired"). Within 5% of the alerted price counts as steady. A row with less than two days of data, or whose fare never came within 5% of the alerted price, shows only a phrase ("Cheapest now $277, any dates"). When repeat alerts fold into one row, the line starts at the first alert. The line is the cheapest fare for any dates, the same basis as the Today column, and uses only history the page already loads. Why: the table showed the price at alert time and today's price, so a fare that went up and came back (Gulfport $257, then $313, then $257) looked unchanged.

### Changed

- **Unknown credits stop searching, and say so:** when the watcher can't read its credit count from SerpAPI at the start of a run, it skips that run's flight searches, the extra month search and deal checks (the deal feed is still checked). It used to search anyway. The free credit check is now tried twice, 3 seconds apart, and a run that still can't read it records an error: one push a day, the run shows as failed in GitHub, and the dashboard says "Search problem" (not "out of searches"). Why: the paid plan ends Jan 8 and unused credits are lost, but a blind run could overspend; on Dec 22 there were 503 credits left, about 39 to 57 spare after the scheduled runs. Without the error, a skipped run left only a line in the log.
- **Finished deal checks are reused for 24 hours (`DEAL_CHECK_CACHE_HOURS`):** a deal check for the same trip (route and dates) that finished in the last 24 hours is shown again instead of searching again. A half-finished check (the return flight or bag lookup failed, say with a rate limit) is looked up again. Why: each check costs 3 credits, and a second alert for the same trip within a day gets no new information; a test with a failed return-flight lookup showed that reusing half-finished checks would send alerts without the return flight for a day.
- **Deal-check budget while twice-daily mode is on: 100 to 60 credits (`DEAL_CHECK_BUDGET_TWICE_DAILY`):** Why: 25 of the 100 were used by Dec 22, leaving 75 against about 39 to 57 credits to spare until Jan 8, and a burst of alerts could have used the spare and left the last scheduled scans short. Now 35 are left; the pace so far is about 2 a day.
- **An answer with no destinations (or no deals) counts as empty results:** it used to be saved as "ok, 0 results" with no warning. It now counts like SerpAPI's own "Empty results" error: a warning in the log, one error after 3 runs in a row, and the dashboard shows the search as empty. Why: if SerpAPI changed its answer format, the data would have gone blank without any message.
- **Run time limit:** the scan job now stops after 15 minutes. Why: scans run one at a time (`concurrency`), so a stuck run would hold up every run after it.

### Fixed

- **Houston and Orlando alerts show the price with the carry-on:** both went out in the Dec 9 7:18 PM scan, before alerts included the carry-on, so the push said $120 and $197. That scan's own rows put the fares at $112 + $90 = $202 and $197 + $90 = $287. Recent alerts now records $202 and $287 (`ALERT_PRICE_FIXES`, applied once when the watcher starts; it matches those two alerts and their old prices only). The push already on a phone can't be changed. Why: Houston read "$135 under" and "−57%" against its $247 alert line, when it was $45 under; the Dec 10 fix had already made every later alert include the bag.
- **`status.json` is saved whole or not at all:** it is written to a temporary file and then renamed into place (`write_text_atomic`; the Clean up alerts mode uses it too). Why: a run stopped partway through writing (for example by the new 15-minute limit) would have left a half-written file, which the always-run save step commits and the dashboard cannot read.
- **Saving the run's data to GitHub:** the last step (`git pull --rebase`, then `git push`) now retries up to 3 times, 5 seconds apart, and fails the run if all 3 attempts fail. It tried once. Why: a commit made in the GitHub web editor while a run is going can make the pull or push fail, and the run's prices, alerts and status would be lost.

## 2026-12-18

### Added

- **Fallback pages (`dashboard/index-old.html`, `dashboard/info-old.html`):** the previous fares page and Guide, kept in case the new ones have a problem. They link to each other, not to the new pages. Why: going back is then a file rename. Delete them once the new pages have run for a few days.

### Changed

- **Map button and note:** the map button now says "Deals & close" (it said "Deals & close only"), and the note under the map says "Starred places always show." The filter always kept starred places on the map, so the old wording was wrong: Orlando showed as a grey pin at $419 against a $290 alerts-at price because it is starred. The Guide's price-map line says the same.
- **New fares page and Guide:** `dashboard/index.html` and `dashboard/info.html` have a new look. Prices, thresholds, status rules, alerts, the schedule and the stored data are unchanged; it reads the same files and keeps the same saved settings (stars, travelers, theme, map). What is different: the deals at the top are cards with a green strip (route and dates), and the close fares sit beside them in an amber "Almost there" panel (chips on phones); each table row has a status line, deal rows have a green edge, and the filter bar stays at the top until the table ends; on phones each fare is a card with its own sort choices; the map legend shows ↓ Price drop and ★ Lowest seen; the Region view names any region 5% or more away from usual; and monospace is now only for prices, percentages, codes and dates. The Guide was updated to match, and its wording on flight length, long layovers and the Recent alerts statuses was corrected. Why: the new look was tried on real data first, and checked at phone and desktop widths in light and dark, with no text under 4.5:1 contrast.

## 2026-12-15

### Fixed

- **"Today" in Recent alerts now follows today's status:** it used to say "Still available"
  whenever today's fare was at or under the price that was alerted, even if the fares table now
  called that fare Normal price or Over (for example Akron at $207, alerted at $207, now Normal
  price and $21 over its alerts-at line). It now uses the same rule as the fares table: "Still
  available" only when the fare is a Deal or Bargain today, "higher" when it is Close, and
  "Expired" (with "now Normal" or the amount higher) otherwise. The live and expired lists, the
  "N expired alerts" count and the Guide's wording use the same rule.

## 2026-12-13

### Changed
- **Close and Over now count from "alerts at".** The 15% cutoff and the "$X over" amount both use the "alerts at" price in the status labels, the Today column, the map's close counts and dots, the "Almost there" chips and the collapsed-map line; the legend and the info page say so. Before, the amount used the alert price while "$X under" used "alerts at", so 5 of 13 Close/Over rows showed a number that did not match the line beside it (Atlanta read "$15 over" against a line $54 below its fare). Atlanta moves from Close to Over; no other label changes. Alerts fire exactly as before.
- **"One destination over time" remembers your pick.** On a first visit it opens on the current deal furthest below its usual price (today Akron, −49%), not the fare closest to its alert price (which was always Saint Croix); after that it reopens on the last place you picked on that device.
- **Status wording simplified (legend and info page).** Both name only the "alerts at" price (the one printed under each fare), list Deal, Normal price, Close and Over from cheapest to priciest, say a fare gets the first label that fits, and describe Bargain in one sentence; the deals subtitle says the same. The info page's sample row is now Tampa ($299, Close · $21 over, alerts at $278) because the old Minneapolis row would read Normal price under today's alert price, and the glossary explains how "alerts at" is set. Wording also clearer for Today, Price drop, Checked, "New, no history yet", two-airline trips and travelers. Why: a visitor can see only "alerts at" on a row, and two near-identical prices were hard to follow.
- **"Usual price" label renamed "Normal price".** The status label (a fare about normal for that place) no longer shares a name with the glossary's usual price (typical lowest fare over 30 days). Display text only; the rules are unchanged.
- **"Searches" instead of "credits".** The header pill, System status and info page say searches (deal checks use searches too), with "a limited monthly search budget (250 on the free plan)" on the info page.
- **Map toolbar and heading:** the "▼ Map" label and the duplicate "Per person, round trip" note are gone. One toolbar holds the toggle ("Deals & close only | Show all prices") on the left and the legend on the right (it wraps under the toggle on a phone). The heading is "Price map" (renamed from "Where the deals are"; the chevron's screen-reader labels say "price map") and its spacing matches the other headings. Hiding the map is a chevron after the heading, and the subheading hides with the map: the map opens on a computer and starts closed on a phone, remembered per browser. While hidden, a muted line reads "Map hidden · 4 deals, 6 close" and opens the map when tapped ("4 deals" when nothing is close, "no deals, 6 close", or "no deals right now"). On a phone the toggle starts on "Deals & close only"; a saved choice wins on any screen. The subheading is "Per person, round trip. Tap a city for its fare and booking link." Display only.
- **Deals right now cards line up:** from 540px wide the cards in a row share seven rows (heading, price, total for the group, savings line, trip line, note, button), so prices and Google Flights buttons sit level even when one card has an extra line; older browsers keep the stacked layout. The savings line is shorter ("−49% vs usual · $63 under") and the note carries the usual price ("Usual $409 from Google, not yet our own history." or "Usual $309, from our own history."; new cities still say it builds after 7 days). Phones (under 540px) show two cards and a full-width "See N more deals" button. Display only.
- **Prices by region opens in place:** tapping a region grows its chart under that row (200px tall, 160px on phones) instead of opening a separate panel; the small line fades into the chart, one region is open at a time, and motion is skipped for people who ask their device for reduced motion. The chart is drawn at the width you see, so its 12px labels stay 12px, and it names the cheapest city at the band's lowest point ("Seattle 65%"). The tooltip reads "Dec 6 · typical 100% · cheapest Santa Barbara 99%". The small lines now use the same 70–125% scale as the chart. A key under the heading says "Line = typical city. Shaded band = cheapest city that day", and "green band" became "green zone". Display only: the numbers, the 7-day usual rule and the 90% line are unchanged.
- **System status is one fold:** the nested "Search schedule" fold is gone; the table sits under the status tiles with a small heading, so opening System status shows everything (`scheduleOpen` is no longer used). A link ending in `#h-health` or `#system`, like the one on the info page, opens it. Display only.
- **"SLC/PVU" origin shows less often and reads "SLC or PVU":** when a fare's origin isn't known (American flies from both airports) the dashboard says "SLC or PVU - STX" with a hover note that Google didn't say which airport. American leaves Provo only for Dallas/Fort Worth (until Apr 5, 2027) and Phoenix (until Jan 5, 2027), so an American-only fare for a trip after Apr 5, 2027, or a nonstop anywhere except Dallas or Phoenix, now shows SLC, and its Google Flights link searches Salt Lake only. A deal check still wins with the real airport. Today all six unresolved rows are before April and connect, so nothing changes yet. Display only; `PVU_AIRLINES` in the watcher is unchanged (see the Jan 1 checklist).
- **Recent alerts link label:** it reads "Google Flights ↗" like the one in All fares (it said "Check ↗"). The card button stays "Check on Google Flights".
- **Lists and labels:** "One destination over time" lists the places that are currently watched (the same set as All fares) first, then everything else the history holds under "Other places in the history". In the Region filter, "Not watched" reads "Tracked, never alerts" (the places are logged but never alert); the stored region name is unchanged.

### Fixed
- **Small consistency fixes.** Tap targets of 44px for the star, city names, sort headers and summaries; a darker star color in light mode (it was under 3:1); the info page's sample table header, card corners, text sizes and wording now match the fares page; a note says the info sample row is simplified.
- **Alaska cut off from Canada, pins over water:** the Alaska box ended at an empty edge; it now also draws the neighboring Canadian land and the border. Key West, St. Thomas, Tortola, Sint Maarten, Providenciales, Aruba and Nassau floated over water because their islands were too small for the outlines, so 64 small Caribbean and Bahamas islands are drawn from Natural Earth's more detailed data. Checked against all 139 pins: each sits on or within 1 pixel of land. Adds `akland` and `isles` to `dashboard/map-geo.json` (47 KB to 81 KB). Display only.
- **Deal cards showed 3 + 1 at about 1009px:** the grid now has fixed breakpoints: four columns from 1020px, two from 540px, one below.
- **Today column said "Price rose" for live alerts:** a fare over the alert price but within 15% is still live (amber stripe) yet said "Price rose". Now: "● Still available" or "▲ $X higher" (green) under the alert price, "▲ $X higher" (amber) within 15%, and "Expired · ▲ $X" beyond 15%, the same fares as the "N expired alerts" row. "No price now" is unchanged.
- **Info page header and buttons didn't match the fares page:** the info page kept its older small buttons (35px tall, 8px corners, regular weight), a small pill for "← Back to the fares", a taller title line and larger phone margins after the fares page was restyled. It now uses the same buttons (44px, 10px corners, medium weight, same colors), the same title and heading line heights and the same phone margins. Display only.
- **Info page names and wording:** it said "Watcher health" (now "System status", at the bottom of the fares page; the status pill's hover text too), its Today description now lists the labels the dashboard shows and notes that Today is the cheapest fare in the latest scan (which can be for different dates than the alerted trip), and its sample row says "our usual $269" like the table.

## 2026-12-12

### Added
- **Clean up alerts list (new run option and `--prune-alerts`):** removes alerts from Recent alerts whose price is over today's alert line ("alerts at") for that destination, in `deals.db` and `status.json`; add `--dry-run` to only list them. It uses no credits and sends nothing. Why: ten alerts from Nov 28 to Dec 10 (set-up period, before the 10%-under-usual rule and the Dec 10 fix) were still listed as if they were true deals. Run it once; it is not part of normal scans.
- **Map toggle:** "Deals & close only | Show all prices" above the map. All prices stays the default (it keeps the grey reference prices); the choice is remembered in the browser. Display only.
- **Deals right now cards and Today column (dashboard only):** a new section above the fares shows every Deal or Bargain as a card (price, saving, dates, Google Flights link), with "Almost there" buttons for Close fares and a "No deals right now" state; phones show two cards and a "See more" button. Recent alerts gained a Today column showing what the alerted fare costs now. Why: the deals were buried in a 3,000-row table, and an old alert gave no way to tell if it was still available. Nothing in alert logic, thresholds or stored data changed.
- **Info page and "About" link:** `dashboard/info.html` explains the dashboard: how to read a row (with a Minneapolis example), what to keep in mind (250 searches a month, one date range per place, about 6 months ahead, prices for one traveler, estimates, mixed-airline fares, long layovers), how to look at more dates in Google Flights, where the prices come from, and a glossary. The header has an "About" link and "How to read these fares" ends with "More in the guide". One picture, `dashboard/img/gf-calendar.jpg`. Why: the limits kept needing explaining one at a time (San Juan's $384 fare on dates the table never shows, the Minneapolis price without its bag), and Google's own calendar finds other dates without using any watcher searches. Keep it current: the 250-search line and the schedule line when the free plan starts on Jan 8, and the picture if Google changes its calendar.

### Changed
- **Recent alerts, live vs expired:** live alerts (today's fare still meets the alert price, or is within the 15% Close rule) are table rows, newest first, with a green or amber left stripe and a Google Flights link. One row, "9 expired alerts ▾", opens the rest (muted, grey stripe) in place, closed by default; with no live alerts the table says "No live alerts right now". Today is stacked lines: today's price, a status ("● Still available", "▲ $X higher", "Price rose · ▲ $X" or "No price now"), then "now <dates>" when the trip dates differ. The status column is now "At the time", judged only from the alerted price against the alert price (Nashville $269 against $270 reads "Deal · $1 under", not "Usual price"), and the usual-price comparison became a line under the alerted price ("−12% vs usual", shown only when known; hover for whether it was Google's or ours). The 5-row cut-off is gone, since live alerts are few. Why: a sent alert is a deal by definition, and it wasn't clear which alerts could still be booked. Display only.
- **Dashboard restyle and Prices by region rows:** new colors (a token list for light and dark), the Inter font from Google Fonts (the only outside request; `info.html` too), rounder cards, uppercase table headers, a 1200px page, and a layout order of header, Deals right now, map ("Where the deals are"), All fares, Recent alerts, Prices by region, One destination over time, then a footer with System status and the disclaimer. Deal cards put the badge top-right and pin the Google Flights button to the bottom, four to a row on desktop; "Almost there" fares are chips. Prices by region is one list with a sparkline per region (typical city as a percent of usual, with the green zone at 90% and below), the percent now and the cheapest city, which opens that region's chart; regions without history (Alaska, Puerto Rico & USVI) are one line ("Still building history: …") until their cities have 7 days of data. This also ends the 2,000px phone scroll. The dark-mode Google Flights button is #23864b (the mockup's #2f9e5b with white text is 3.4:1, under the 4.5:1 minimum). Display only.
- **Status words:** Recent alerts use the fare table's words (Minneapolis reads "Close · $19 over" under the 15% rule). A fare more than 15% over the alert price says "Over · $44 over" (a new grey badge) instead of sharing a label with Close, a fare under the alert price but within 10% of usual says "Usual price" in neutral grey, and a row with no usual price yet says "New, no history yet" instead of a blank. Why: one word covered several different situations. The rules for alerts are unchanged.
- **Location lines:** a destination shows its airport and the country once ("YUL · Canada", "SJU · Puerto Rico"), or the region for US cities, instead of "Puerto Rico · Puerto Rico & USVI".
- **Smaller display touches:** the vs. usual column says "our usual" when the baseline is the watcher's own 30-day history and "Google usual" when it is Google's; the footer says prices are per person, one traveler's carry-on, with a link to the guide; keyboard focus rings are visible on all links, buttons and dropdowns.
- **System status and the header chip:** Watcher health became a collapsible "System status" at the bottom. Visitors see "Prices as of …" in the header; the "All OK · N credits" chip shows only on a device where the page was opened once with `#owner` on the end of the address (`#owner-off` clears it). Why: credits and watcher health mean nothing to anyone else, and the page may be shared. This hides nothing that isn't already public (status.json is public).
- **Map labels favor well-known places:** grey (not-a-deal) pins for 18 familiar places (New York, Los Angeles, Chicago, Miami, Orlando, Las Vegas, Seattle, Boston, Washington, Philadelphia, Austin, Honolulu, San Juan, Nassau, Cancún, Punta Cana, Aruba, Toronto) get a price label before other grey pins, instead of by how close the fare is to its alert price. Deals, Close fares and starred places still come first. Why: reference prices for big cities were missing while small towns had labels. Display only.

### Fixed
- **Phone page scrolled sideways:** the "One destination over time" dropdown was 21px wider than a 375px screen. Selects in the filter bar are now capped at the screen width.

## 2026-12-11

### Changed
- **Carry-on pause is 1 day, not 7:** `CARRY_ON_RETRY_DAYS` went from 7 to 1. When the everywhere search with a carry-on returns "Empty results", the watcher still repeats it without one and adds estimated fees, but now tries the carry-on version again the next day. Why: the empty result looks intermittent, and one blip kept every everywhere-search fare on estimated bag fees for a week (until Dec 16 this time; the dashboard showed "estimated fees until Dec 16"). The retry costs at most about 1 extra credit a day if it keeps failing. A pause saved under the old 7 days ends at the next run (`carry_on_paused_until()` drops any pause longer than the setting).

## 2026-12-10

### Fixed
- **Alert above the "alerts at" line:** after the deal check, an alert is now skipped when the checked price is over the destination's "alerts at" line (its alert price, or 10% under its usual price, whichever is lower). It used to allow up to $25 over the alert price, and tagged the alert "(up from $X)" when the check came out higher. On Dec 10 the Minneapolis alert went out at $254 (search $174 plus an estimated $80 bag fee) although its line was $235 and $254 is only about 6% under its usual $269. The "(up from $X)" tag is gone because an alert can no longer be over the line. Exceptional Deals discounts still alert above it, and a skipped trip is checked again only after a $25 drop.
- **Row showed the search price after a check added a bag fee:** Minneapolis read "$174", "Deal · $61 under" and "-35% vs usual" next to "Checked $254 with a carry-on (est.)". The check found Google's price left the carry-on out and added an estimated $80 (`bag_est`), but the row kept the search price. The dashboard now shows the checked price on the row ("$254*", "incl. est. $80 bag"), so the fare, the x4 total, "vs. usual" (-6%) and the badge ("Close · $19 over" the $235 alerts-at line) agree with the check. Only the latest fare is changed, and only when the check says a bag was added; the saved price history is not touched. Dashboard only (`withCheckedBag()`).

## 2026-12-09

### Added
- **Extra one-month searches** (`MONTH_SCAN_EXTRA`, `MONTH_SCAN_PER_DAY` 4, `MONTH_EXTRA_MIN_CREDITS`
  200): in twice-daily mode, every extra run of the day (the cron-job.org scans at 9:17 AM,
  11:47 AM and 2:47 PM, besides the first run of each half-day) now also runs a one-month search for
  the next month in turn (1 credit), so all four months (2 to 5 ahead) are searched every day instead
  of two. Why: the paid plan's credits end on Jan 8 and unused ones are lost, and months with a deal
  are only found when they are searched; the Calendar sweep (Dec 9) showed prices vary only about
  10% by month, so two more sweeps were not worth 66 credits. It stops by itself below 200 credits.
  Each such run costs 4 credits, about 87 over the month. `month_to_scan()` takes an `index` for the
  day's Nth month search, and the day's searches are counted in `seen_deals` (`month-run|DATE|N`).
- **Fallback renewal date** (`PLAN_RENEWS_FALLBACK` "2027-01-08"): the paid plan was cancelled on
  Dec 8, ending Jan 8, and since the Dec 8 evening run SerpAPI's account response no longer gives a
  renewal date (`plan.renews` in `status.json` went to null). The watcher then fell back to the
  calendar month for the deal-check budget, which restarted the count at 0 and would have restarted
  it again on Jan 1. Until Jan 8 it now uses that date when SerpAPI gives none; a date from SerpAPI
  always wins. "" turns it off.
- **"Alerts at" line on each fare:** under each fare's status the dashboard now shows the most it can
  cost and still alert, for example "alerts at $94" for Las Vegas, instead of the group's alert
  price ($135). Why: on Dec 9 Las Vegas ($102), Phoenix ($120), San Francisco ($194), San Diego
  ($197), Philadelphia and Pittsburgh ($249) all sat under their alert prices but said "Usual price",
  because none was 10% under its own usual price (`ALERT_MIN_DROP_PCT`), and the row gave no way to
  see that. The watcher works the line out (new `alert_line()`: the alert price, or 10% under the
  city's usual price once it has 7 days of history, whichever is lower) and writes it to
  `status.json` as `alert_lines`; the dashboard only displays it, and shows the alert price until
  a run has written the lines. The green "Deal · $X under" badge now counts from that line too (Dallas: $184 against
  "alerts at $186" is $2 under; it used to say $11 under, counted from the $195 alert price). The Jan 1 per-city alert line only needs to change `alert_line()`.

### Changed
- **"Alert price" replaces "ceiling":** the dashboard, the alerts, the log lines and the README now
  say "alert price" for the most a fare can cost and still alert (old word: "ceiling"). Why:
  "ceiling" reads as a hard cap, but an exceptional discount or a deal check can still alert above
  it, and "alert price" says what it does. Code names are unchanged: `CITY_CEILINGS`, the
  `*_MAX` settings, the `ceiling` column in `data/history/prices-*.csv` and `ceilings` in
  `status.json`. Entries below this one keep the word "ceiling" as it was then.
- **"Mountain & Desert":** the region was "Mountain & desert" (capital D now). It is a name in
  `status.json` and in the dashboard's region list; the dashboard accepts the old spelling until
  the next run rewrites `status.json`.
- **"Twice a day" in the schedule:** the search table in the README and the dashboard's schedule
  said "Every run" for searches that run on both daily scans. They now say "Twice a day", the same
  as the rest of the page ("Every evening" stays for evening-only searches).

### Fixed
- **Deal checks left the bag fee out for Allegiant and Breeze:** the Orlando row showed "$287*
  (incl. est. $90 bag)" and, under it, "Checked $197 with a carry-on". Google's price with a carry-on
  asked for is the fare that includes one for Frontier ("1 free carry-on": Las Vegas $102, Phoenix
  $130), but Allegiant sells the bag separately and Google's $197 had no bag in it (no fare listed a
  carry-on; Houston's Expedia fare said "No carry-on bags"). So the check, the alert and the family
  estimate were about $90 too low: the Dec 9 alerts for Houston ($120) and Orlando ($197) both
  went out at the bag-free price. A check now adds the estimated fee (`CARRY_ON_FEES_RT`) when no
  fare lists a free carry-on, says so under "Bags:", and marks the dashboard's line "(est.)"; checks
  saved before this are corrected once when the watcher starts. New `apply_bag_estimate()`.
- **One-month search asked for a month Explore rejects:** the 7:17 PM run on Dec 9 logged
  `SerpAPI 'Month' call failed: HTTP Error 400: Bad Request` (the workflow run ended red, but the
  other searches, alerts and data were saved). The rotation took months 2 to 6 ahead, and the
  failed call was for June (6 ahead); every month that worked on Dec 8 and 9 was 3, 4 or 5, and 6
  had never been searched. It now takes months 2 to 5 ahead (new `MONTH_AHEAD`), so a day's four
  month searches cover Feb to May, and `MONTH_SCAN_PER_DAY` is 4. Explore's limit is "within the next
  6 months". Confirmed on Dec 10: the 7:17 PM run's one-month search returned 87 destinations with no
  400.

## 2026-12-08

### Added
- **Search test:** a new "Search test (4 credits)" option in the workflow (`--search-test`). It
  tries three other Explore options (`max_price` $300, the beaches `interest`, and the United
  States as `arrival_area_id`) and the Calendar search (a price for each departure date, SLC to
  St. Thomas, 9-day trips, about 6 months ahead). It compares each with the cities already in the
  price history and saves the results to `data/history/search-tests.json`. Why: in Nov 28 to
  Dec 8 the normal search returned the same 62 cities every run, so about 120 credits a month
  re-check places already known, while Deals found 28 new cities for 4 credits. This shows
  whether another option returns places the normal search never does.
  Result (Dec 8, 4 credits): `max_price` $300 returned 17 priced cities, all already known. The
  beaches interest found 8 new places ($412 to $686, for example Sarasota, Havana, Nassau) and the
  United States area 5 (Kansas City $300, Myrtle Beach $404, Alaska $633 and up). None came close
  to a ceiling, so the normal search already covers the cheap places and the Explore options
  aren't worth searching regularly. The Calendar search reached 181 days from one lookup.
- **Google's price data on deal checks:** the first lookup of a deal check already returns Google's
  price level, typical range and about 60 days of daily prices for that route. It's now kept in
  `deal_checks` (`insights`), shown on the alert ("Google: low price; typical $385-$690, last 61
  days $296-$655") and in the dashboard's Trip details. It costs no extra credits. Shown only
  when Google returns it for that search.
- **Calendar sweep:** a new "Calendar sweep (33 credits)" workflow option
  (`--calendar-sweep`, destinations in `CALENDAR_SWEEP`). One Calendar lookup prices every
  departure date for about 6 months, 7-day trips from SLC, up to 1 stop. It saves one row per
  date and destination to `data/history/calendar-sweep.csv`. Why: the Search test showed one lookup
  returns 181 days for 1 credit; 33 lookups give each main destination its own price curve and
  usual price by month, which can feed the ceilings and a fallback usual price.
  Result (Dec 8, 33 credits): 30 destinations returned 181 days each (5,430 prices); Saint Croix,
  San Diego and Los Angeles returned no results. The prices are base fares, not carry-on prices:
  Las Vegas shows $38 where a Deal check (3 credits) found Frontier's $38 basic fare and its
  $102 bundle with a carry-on. Where the cheapest fare is American, Delta or Alaska the sweep
  matches Explore to the dollar (Montreal $341, Vancouver $590, Anchorage $633). So the sweep is
  for the shape of each route's prices, not exact budget-airline amounts, and the `bags` option
  isn't passed. What it shows: Saint Thomas's $288 is about 58% under its $678 median and only 2
  days are flagged low; Nassau, Aruba, Montego Bay and Punta Cana never go under $686; Hawaii's
  cheapest in 6 months is $482 to $486 against a $400 ceiling.
- **Provo-only search (data only):** while twice-daily mode is on (`PVU_SEARCH`), each run also
  searches Explore from PVU alone (1 credit) and saves each city's price next to the everywhere
  search's price to `data/history/pvu-search.csv`. No alerts. Why: the combined SLC/PVU search
  returns only the cheaper airport, so Provo's price was hidden whenever Salt Lake was cheaper;
  this shows what Provo costs and settles the open Provo question. It shows as "Provo only" on
  the dashboard's schedule.
- **Per-city ceilings:** a new `CITY_CEILINGS` list replaces the group ceiling for 10 cities
  (US cities only): Seattle $195, San Diego $215, San Francisco $215, Portland $235 (group West
  Coast $135); Austin $255, Houston $255, Minneapolis $235, New Orleans $300 (Central US $195); Fort
  Lauderdale $300, Pensacola $300 (Florida & Gulf $290). Why: Price research for 30 more airports
  (Dec 8, Mar 2-9, 2027) showed the cities in a group differ more than the group ceilings allow.
  Typical low price plus the carry-on fee (about the cheapest 20%, the Nov 29 rule): Dallas $190
  and Orange County $190 but Houston $255 and Austin $255; Denver $125, Las Vegas $135 and Phoenix
  $135 but Seattle $195, San Diego $215, San Francisco $215 and Portland $235. New Orleans (typical
  $295 to $475), Fort Lauderdale ($310 to $510) and Pensacola ($280 to $480) are set lower than
  that rule gives ($375, $390, $360) to keep only real deals. The 10% drop rule (Dec 7) keeps
  everyday fares from alerting at the higher ceilings. The other groups already fit: Eastern US,
  Florida, Hawaii, territories and Canada. Caribbean stays $500, so Nassau (typical low $570),
  Punta Cana ($620), Montego Bay ($780) and Aruba ($790) alert only on fares far under typical.
- **Canada watched:** a new `ALSO_WATCHED_ABROAD` setting ({"Canada"}) lets Canadian cities alert
  under the $340 Canada ceiling (now `CANADA_MAX`, which was `NEAR_INTL_MAX` when this was added);
  an empty set goes back to beaches only. No new search: the everywhere search already returns Canada (Montreal, Victoria, Ottawa,
  Toronto, Québec City in the 27 runs since Nov 28; Montreal's cheapest was $326, Victoria $469).
  Until now they were logged under "Not watched".
- **Area test:** Dec 8, 3 credits, on wider areas, to see whether fewer searches could cover more:
  - Central America: 22 places, only 4 with a price ($629 Liberia, $648 Guatemala City, $670
    Belize City, $750 San José), all above the $500 ceiling.
  - North America (`/m/059g4`): 65 places, 43 of them in the United States, 12 in Canada
    (Montreal $341, Winnipeg $547, Vancouver $590, Toronto $628) and only 9 Mexican or Caribbean.
    It can't replace the Mexico and Caribbean searches, which add 43 and 55 places the everywhere
    search doesn't return.
  - Oceania (`/m/05nrg`): 82 places, only 2 with a price (Kailua-Kona and Hilo, which we already
    watch). No South Pacific fares came back from SLC.
  Decision: keep the three region searches, and add no Central America or South Pacific search.
- **Google Flights link sets stops, flight length and layover:** the dashboard's "Google Flights ↗"
  link (fare table and map) now opens a search with the exact dates, airports and travelers and
  these filters on: up to 1 stop (`MAX_STOPS` 2), a flight-length limit of 11 hours
  (`MAX_FLIGHT_HOURS`) or the fare's own flight out rounded up to the hour, if longer, plus 3 hours
  of room for the flight back, and no layover over 4 hours (`DEAL_CHECK_MAX_LAYOVER_MIN` 240) in
  either direction. Google applies one length limit to the whole trip, and the flight back's length
  is mostly unknown. The watcher writes the settings to
  `status.json` as `link_filters` (new `link_filters()`), so changing one changes the link. A city
  with no airport code keeps the old plain-language link, which can't set filters. Why: opening
  other dates from the link showed itineraries with 2 stops and very long layovers that the
  searches had excluded. Saint Croix's fare (11 h 14 min, found by the Caribbean search's 14-hour
  limit) showed nothing under a flat 11-hour limit, hence the per-fare length. Saint Thomas (8 h 27 m
  out, 11 h 1 m back, layovers of 66 and 84 minutes) showed nothing because its flight back was
  1 minute over 11 hours, hence the 3 hours of room. The link's encoding
  was checked byte for byte against the fast-flights library. The layover cap can hide a fare the
  search priced with a long layover, so the price on Google may be higher than the table's. Alert
  taps now open the same filtered search (new `flights_search_link()`, `LINK_SLACK_MIN` 180,
  4 travelers = `FAMILY_SIZE`), where they used to open Google's Explore page, which has no stop or
  length filter. When the departure airport or the destination's airport code is unknown, the alert
  keeps the old link. Same encoding as the dashboard's; a test pins the two together.

### Changed
- **Twice-daily searches until Jan 8:** the Mexico, Caribbean, Alaska, one-month and Deals
  searches now run every day on both runs (morning and evening) until the paid plan renews
  (`TWICE_DAILY_FROM` "2026-12-08", `TWICE_DAILY_UNTIL` "2027-01-08"). The one-month search takes
  a different month on each run. Before this: region searches started Dec 27 (Mexico Mon/Wed/Fri,
  Caribbean Tue, Alaska Thu), the one-month search ran on Tue to Thu evenings (daily from Dec 27)
  and Deals ran Mon/Wed/Fri on the first run. On Jan 8 those settings apply again by themselves.
  Why: the Starter plan gives 1,000 searches until Jan 8 (about 31 days). Every search on both
  runs is 7 credits a run, about 420, plus up to 30 for deal checks. The dashboard's schedule
  shows "Twice a day until Jan 8" and its credits note uses about 14 a day.
- **Deal-check budget 100 until Jan 8:** `DEAL_CHECK_BUDGET` stays 30; a new
  `DEAL_CHECK_BUDGET_TWICE_DAILY` of 100 applies while twice-daily mode is on. Why: about 500 of
  the 1,000 credits are spare, and checking more alerts shows how often the Explore price holds up
  on Google Flights, which decides how small the budget can be on 250.
- **Regions regrouped:** the dashboard's region groups now match geography. "Alaska & territories"
  became **Alaska** (Anchorage, Juneau and the other Alaska airports) and **Puerto Rico & USVI**
  (San Juan, Saint Thomas, Saint Croix). "West" became **West Coast** (California, Oregon and
  Washington, `WEST_COAST_CITIES`) and **Mountain & desert** (Las Vegas, Phoenix, Denver,
  Albuquerque, Boise, Montana, Wyoming and the rest). "Mexico beaches" is now **Mexico** (only the
  beach towns still alert; the rest of Mexico stays under "Not watched"). "Near international"
  became **Canada**; Guatemala moved to "Caribbean & Central America". Settings renamed:
  `ALASKA_TERRITORY_MAX` ($430) is now `ALASKA_MAX` and `PR_USVI_MAX` (both $430),
  `SHORT_HAUL_WEST_MAX` ($135) is now `WEST_COAST_MAX` and `MOUNTAIN_DESERT_MAX` (both $135), and
  `NEAR_INTL_MAX` ($340) is now `CANADA_MAX`; `ALASKA_TERRITORY_CITIES` is split into
  `ALASKA_CITIES` and `PR_USVI_CITIES`. Every new group keeps its old ceiling, so no alert
  changes. Why: Alaska is nowhere near the territories, and West mixed Seattle with Las Vegas, so
  one always-cheap city (Las Vegas, usually about $107) set the whole group's line on the region
  charts. The history files don't store regions, so past data is unaffected.
- **Region charts show price level, not the cheapest fare:** each region's panel now draws the
  typical city (the median of each city's daily cheapest fare as a percent of its own usual, the
  median over the last 30 days with 7 days needed) with a band down to the cheapest city that day
  and a green zone 10% or more under usual (`status.alert_min_drop_pct`). Regions where no city has
  7 days of data say "Needs 7 days of data per city". The heading is "Price level by region" (was
  "Cheapest fare per day, by region") and "Show as a table" now lists the typical and cheapest
  percents. Chart lines (these and the destination chart) are drawn as smooth curves that never
  overshoot the real prices. Why: the old chart drew the single cheapest fare in each region, so
  one always-cheap city (Las Vegas, about $107) set the line for the whole region; each city is now
  compared with itself, so only real dips show. "One destination over time" stays in dollars.
- **Best-month grid dropped:** the planned grid of each city's cheapest months (approved Dec 5,
  due Jan 22) isn't being built. Mockups from the calendar sweep (a grid, price curves, a month
  picker) were reviewed on Dec 8 and rejected: the fare table and Recent alerts already show the
  actual deals with real dates, and months further out have fewer deals, so a month ranking would
  restate them with base fares that leave out the carry-on. The sweep data is kept for ceilings
  and a fallback usual price (see the Jan 1 recheck).

### Fixed
- **Region searches waited for Dec 27 in twice-daily mode:** the first twice-daily run (Dec 8)
  showed Mexico, Caribbean and Alaska as "Not started", because they still waited for
  `AREA_SCANS_FROM` (Dec 27). Twice-daily mode now starts them at once. Found from that run's
  `status.json`; the tests had set the start date to the past.

## 2026-12-07

### Added
- **Alerts need a real drop:** `ALERT_MIN_DROP_PCT` (10), `USUAL_DAYS` (30) and `USUAL_MIN_DAYS` (7).
  A fare under its ceiling now alerts only if it's also 10% or more under the destination's usual
  price (the median of its cheapest fare per day over the 30 days before, from the price history).
  Destinations with under 7 days of history use the ceiling alone. The alert adds a "Usual here"
  line. Why: one ceiling per region can't fit both Las Vegas (usually $107) and Los Angeles
  (usually $190). 7 of the 13 alerts since Nov 28 were everyday prices (Las Vegas, Phoenix,
  Philadelphia, Pittsburgh twice, Atlanta, Detroit), each with a deal check, and they would have
  re-alerted on Dec 14 under `RE_ALERT_AFTER_DAYS`. With Dec 7's data, Las Vegas alerts at $96 or
  less, Phoenix $105, Philadelphia and Pittsburgh $224, Atlanta and Detroit $231, Dallas $186.
  Kauai's $351 (usual $453) and fares with no history yet, like Saint Thomas and Akron, still alert.
  The ceilings themselves are unchanged. Each run lists the fares it held back in `status.json`
  (`not_a_drop`), so the Jan 1 recheck can see whether 10% is too strict.
- **Airport locations file:** `dashboard/airports.json` has the coordinates and US state of 1,128
  airports with scheduled flights in North America, the Caribbean and Hawaii, plus the state of each
  US city name that's in only one state (from OurAirports, public domain).

### Changed
- **State after the city:** the fare table and Recent alerts show US cities with their state
  ("Akron, OH"), so a city like Jackson or Portland is clear without opening the row. Two cities in
  one row share it when they're in the same state ("Miami / Fort Lauderdale, FL"). A name that's in
  more than one state gets the airport's state. The map labels stay as they were. Long names now
  wrap next to the star instead of below it.
- **Dashboard deals match the alerts:** a fare under its ceiling but not 10% under its usual price
  shows "Usual price" in gray instead of a green Deal, sorts after the Close fares, and
  is a gray pin on the map (the legend's "Over ceiling" is now "Not a deal"). "vs. usual" now
  compares the latest fare with the 30 days before it, as the alerts do, instead of the last 30
  days including that day.
- **Recent alerts vs. usual:** an alert from the Deals search with under 7 days of history before
  it now compares with Google's usual price ("Google usual $414"), as the fare table already does.
  Evidence: the Dec 7 Akron and Saint Thomas alerts showed "usual: too new", though Google gave a
  usual price for both. The column header "vs. usual then" is now "vs. usual at the time".

### Fixed
- **Deals always labeled on the map:** a deal or close fare now always gets a price label. If every
  spot next to its pin is taken, the label tries the corners, then covers other pins (never another
  label). Evidence: the $207 Akron deal on Dec 7 had a pin but no label, because the pins around
  Cleveland and Detroit took all four spots.
- **Missing map pins:** fares found only by the Deals search had no pin, because Deals results don't
  include coordinates. The map now places them by airport code from `airports.json`. Evidence: the
  $288 Saint Thomas (STT) alert on Dec 7 wasn't on the map, and neither were 13 other Deals-only
  destinations (Oakland, Yuma, Grand Rapids and others). The note under the map now says a
  destination's location isn't known, instead of saying it's added the next time a search returns it.

## 2026-12-06

### Added
- **MIT `LICENSE` file** (Copyright (c) 2026 soBradical), which the README links to.
- **`.gitignore`** for Python caches, `.env` files and local test fixtures.

### Changed
- **Everything the watcher writes is now in `data/`:** `data/deals.db`, `data/status.json` and
  `data/history/`. The first run with the new code moves the old files there itself
  (`move_old_data()`), and the workflow commits the move. The dashboard reads either place
  until then.
- **The map's outlines moved from `dashboard/index.html` into `dashboard/map-geo.json`**, so the
  page is about 95 KB of readable code instead of 134 KB with one 40 KB line.
- **Dashboard travelers:** a first visit starts at 1 traveler (it was 4); each browser still
  remembers what was picked. With 1 traveler, the ×N Travelers column (and the "Total for N"
  sort option) is hidden, since it would repeat the per-person price.
- **Dashboard footer:** one line (the link to the data files is gone).

### Fixed
- **The low-credit push overstated monthly use before Dec 27.** `monthly_scan_credits()`
  counted the Mexico, Caribbean and Alaska searches every week even before they start
  (`AREA_SCANS_FROM`), giving about 167 a month instead of about 146. It now counts them only
  from that date.

## 2026-12-05

### Added
- **Region searches for the Caribbean and Alaska**, alongside Mexico, in one setting
  (`AREA_SCANS`, all from Dec 27, `AREA_SCANS_FROM`; replaces `MEXICO_SCAN_DAYS`,
  `MEXICO_SCAN_FROM` and `MEXICO_MAX_FLIGHT_HOURS`). Mexico runs Monday, Wednesday and
  Friday (11-hour limit), the Caribbean on Tuesday (14 hours) and Alaska on Thursday
  (11 hours), 1 credit each. The everywhere search has never returned San Juan or
  Anchorage, so the $430 Alaska & territories ceiling watched nothing, though both look
  reachable: San Juan was $384 in the Nov 29 research and $420 in the Dec 4 Caribbean test;
  Anchorage's typical low was $410. The Caribbean gets 14 hours because only 13 of its 56
  places had a price at 11. Smaller Alaska towns (Kodiak, Nome, Juneau...) are listed so
  they get the Alaska ceiling.
- **One-month search on evening runs** (1 credit; Tuesday, Wednesday and Thursday until
  Dec 27, then every evening: `MONTH_SCAN_DAYS`, `MONTH_SCAN_DAILY_FROM`). The normal
  search picks each destination's cheapest dates in the next 6 months; on Dec 5 that was
  January or February for 55 of 60 places, so later trips never showed up. An April-only
  Area test found the same places at a median $62 more, with Breeze nonstops from Provo
  cheapest to Las Vegas, Phoenix, San Francisco, Dallas and Washington. This search takes
  a different month each time, 2 to 6 months ahead, and saves its prices (`source`
  "month-N") for per-city, per-month baselines at the Dec 28 recheck. Its fares can
  alert, but the dashboard's tables and charts show only the normal search. Weekdays
  because airlines publish fare changes four times a weekday and once on weekends.
- **Dashboard map** above the fare table's filters: pins colored by status with per-person
  prices, ↓/★ for price drops and lowest seen, a home marker for SLC · PVU, tap for the price,
  status and dates with "Show in table", and zoom (+/−, pinch, double-click, Ctrl/⌘ + scroll)
  with drag to pan. Open by default on a computer, closed on a phone. The watcher now saves
  each destination's coordinates from Explore (`places` table, `places` in `status.json`).
- **Map arcs:** pointing at a pin draws a dashed arc from SLC · PVU to it, and the pin you open
  gets a solid one, as on Google Flights Explore. For Alaska and Hawaii the arc heads where the
  place really is, stops at the map's edge and picks up in the box from the direction of Utah
  (east-northeast of Hawaii, southeast of Alaska). Lines pass under the Alaska and Hawaii boxes.
- **Dashboard: Recent alerts:** the latest pushes, newest first, at the price they alerted
  at. The watcher keeps the last 200 and filled in past alerts it already knew about.
- **Dashboard: vs. usual column:** the fare against its median over the last 30 days of our
  own history, with "Price drop" and "Lowest seen" badges at 10% below usual and the cheapest
  in 90 days; sortable, with details on hover.
- **Dashboard: favorites:** a star that keeps a destination at the top; saved per browser.

### Changed
- **Dashboard layout and wording:**
  - Fares (map and table) come first, then Recent alerts, the charts and Watcher health at
    the bottom. The header shows a status pill ("All OK · 130 credits") that links to Watcher
    health, and the theme button says what it's set to (Auto, Light or Dark).
  - The fare section is "Fares from SLC & PVU" with a one-line summary and a "How to read
    these fares" note you can open, with one short line per term (Deal, Close, vs. usual,
    Price drop, Lowest seen, Flight time, Flight back, Checked, Google Flights).
  - "Search" links are now "Google Flights ↗" (also on the map) and use the number of
    travelers picked and the trip's departure airport. The map's "Show in table" is
    "Trip details ↓".
  - The Ceiling column is now a line under each status, so the table has room for vs. usual.
  - Checked trips fold into one line in the fare table; tap it for the flights and bags.
  - Recent alerts are a small table with the fare table's columns in the same order: city,
    alert price, vs. its usual price at the time, status vs. the ceiling, and the trip and
    day sent; 5 at first, and a city jumps to its row. Opening a checked trip no longer
    repeats the "Checked $X" line.
  - Readable chart labels (12 px), a destination's name opens its chart, and the phone
    filters fit on two rows.
- **Dashboard travelers:** the heading says how many ("×4 Travelers"). "of 250 / mo" sits next
  to the number of credits left. The Per person, total and Ceiling columns are centered under
  their headings (the sort arrow no longer shifts the heading); phones are unchanged.
- **Dashboard: Watcher health redesigned.** Three boxes (Last run with the next run; SerpAPI
  credits with deal checks; Searches with "All OK" or the problem, and what the next run will
  search and cost) and a Search schedule table with each search's last result, days and next
  run, open by itself when something fails. The feed is listed with the searches. The watcher
  adds each search's days to `status.json` (`schedule`). "One month" says why it didn't run:
  "Not a scan day", "Not this run" (a morning run) or "Ran earlier today".
- **One row and one alert when a fare serves two cities** (same airport, dates and price, e.g.
  "Washington, D.C. / Baltimore" for PVU-IAD).
- **Dashboard loads the last 3 months of price history** (`HISTORY_MONTHS`). Each month
  is about 500 KB, so loading every month would reach about 6 MB a visit after a year.
  The full history stays in `history/`.
- **Old bookkeeping in `deals.db` is deleted after 45 days** (`BOOKKEEPING_KEEP_DAYS`):
  which searches ran on a given day, error and quota pushes sent, feed posts seen and
  past deal-check budgets. Remembered alert prices are kept.
- **Area test takes `alaska`, `everywhere` and `month=1`–`12`**, to check Alaska and to
  compare one month with the normal search (which covers the next 6 months).
- **Departure airport from the airline** (`PVU_AIRLINES`). Explore doesn't say whether a
  SLC,PVU fare leaves from SLC or PVU, so most rows said "SLC/PVU". Allegiant and Breeze
  fly only from Provo, American from both, and every other airline only from Salt Lake
  (checked Dec 5, 2026), so fares now show PVU or SLC, and "SLC/PVU" only for American.
  Deal checks still show the airport they found. Sun Country starts SLC–Mesa on April 15,
  2027 (an SLC airline); update the list if an airline starts or stops flying from Provo.

### Removed
- **Hub scan code** (LAX/SEA/SFO/PHX to Hawaii plus a separate SLC/PVU flight), its
  settings (`HUB_SCAN_DAYS`, `HUB_HAWAII_TOTAL_MAX`, `POSITIONING_*`, `HUB_CHECK_*`), the
  Hub check manual run and the "Hub to Hawaii" ceiling. It had been off since Dec 4 (see
  that day for why). The 20-credit reserve that deal checks keep is now
  `CREDIT_RESERVE`. Old hub rows in the price history are ignored.
- **Beaches and outdoors options in the Area test**, added earlier the same day. Both
  interests returned mostly US cities (beaches: 57 of 71, led by Las Vegas, Phoenix and
  Denver; no Cancún, Puerto Vallarta or Caribbean islands), so the one-month search and the
  region searches cover beach trips better.

### Fixed
- **"null" in chart tooltips** (after the date or city) and in the status pill when the credits
  are unknown.

## 2026-12-04

### Added
- **Area test** in the Run workflow menu (1 credit per area): what Explore returns from
  SLC/PVU when searched by region (Caribbean, Mexico, Central America), the way the Hawaii
  search works. The everywhere search has never returned Cancún, Puerto Vallarta, San Juan
  or any Caribbean island; this shows whether a beach search would.
- **Mexico search** (1 credit, Monday, Wednesday and Friday from Dec 27, when credits
  renew: `MEXICO_SCAN_DAYS`, `MEXICO_SCAN_FROM`). The Area test showed the everywhere
  search misses most of Mexico's beach towns; searched on its own, Mexico returned 47
  places, including Cancún ($583), Puerto Vallarta ($621), Tulum and Cozumel. Google's
  typical lows for those are $355–425 and they dipped to $345–397 in the 61 days before
  the Nov 29 research, so the $400 ceiling catches real drops. It has its own 11-hour
  flight-out limit (`MEXICO_MAX_FLIGHT_HOURS`) and only adds places the everywhere search
  didn't return. About 13 credits a month. (Folded into `AREA_SCANS` on Dec 5.)
- **"Slower than usual" note** (`SLOW_EXTRA_MIN`, 4 hours): when a fare's flight out is
  more than 4 hours slower than the fastest seen for that destination, the alert and the
  dashboard say so ("about 8h slower than the fastest seen (2h 49m): likely a long
  layover"). Explore doesn't report layover length; in the first week 20 of 535 fares
  (4%) were that much slower, none under its ceiling.
- **Re-alert at the same price after 14 days** (`RE_ALERT_AFTER_DAYS`). A destination
  that alerted and went back up (Kauai: $351 on Dec 2, $605 on Dec 4) alerts again if
  it's back at that price or lower two weeks later. A $25 drop still re-alerts any time.

### Changed
- **Deals trial without its own filters.** With the one-week and 1-stop filters, the
  first three Deals searches returned only US cities (mostly small western airports),
  nothing abroad and no usual prices; without them, the Nov 28 test returned the
  Caribbean and usual prices. The watcher now keeps trips of 5–10 nights
  (`DEALS_MIN_NIGHTS`, `DEALS_MAX_NIGHTS`) with up to 1 stop and a flight out of 16 hours
  or less. To be reviewed at the Dec 28 recheck: if it still adds nothing, turn Deals off.
- **Hub scan turned off** (`HUB_SCAN_DAYS = ""`) and its table removed from the
  dashboard. In its first week hub totals (with the trip to the hub) ran $427–487, while
  direct Hawaii fares ran $351–516; nothing came near the $300 hub ceiling. Saves about
  4 credits a month. (The code was removed on Dec 5.)
- **Small airports not watched** (`NOT_WATCHED_CITIES`): Lanai, Ho'olehua and Hana
  (commuter flights around $800–950), and Elko, Twin Falls, Idaho Falls, Pocatello and
  Grand Junction. Still logged; hidden on the dashboard unless you pick "Not watched".

### Fixed
- **Caribbean countries written with "&"** (St. Kitts & Nevis, Turks & Caicos Islands,
  Antigua & Barbuda, Trinidad & Tobago, St. Vincent & Grenadines) got the $750 long-haul
  ceiling and "Not watched"; the lists used "and". Found by the first Area test, which
  returned 56 Caribbean destinations (13 with a price). Cuba and Haiti stay not watched.

## 2026-11-30

### Changed
- **One alert per destination.** Alerts were remembered by destination and dates, so
  Pittsburgh alerted again at the same $249 when its dates moved from Jan 30 to Jan 23,
  spending another deal check. Now a destination re-alerts only when its fare drops $25
  below the last alert, whatever the dates. Alerts remembered the old way still count.
- **Deal checks show the cheapest trip too.** For Kauai the search showed $399 and the
  check reported $497, because the $399 trip has layovers of about 4 hours (3h 58m in LAX,
  3h 55m in SEA) and the check picks trips without layovers over 3 hours. The alert and
  dashboard now lead with the cheapest checked price and also show the shorter-layover
  price. If even the cheapest checked price is more than $25 over the ceiling, no alert
  is sent (it's checked again only after a $25 drop).
- **Deals only adds what Explore missed.** Monday's first scheduled Deals search returned
  30 US destinations, all also in the everywhere search and none with Google's usual
  price. Deals can't price a carry-on, so its estimates replaced real prices on the
  dashboard (Las Vegas showed $118 with an estimated bag instead of $102). The log and
  `status.json` now show how many Deals results had a usual price and how many were new.
- **Deal checks accept layovers up to 4 hours** (`DEAL_CHECK_MAX_LAYOVER_MIN` 180 → 240),
  so trips like Kauai's $399 (3h 58m in LAX, 3h 55m in SEA) are looked up in full,
  including the flight back. Longer layovers, like the 8 hours in Denver that cheap
  Dallas fares hide, are still skipped.
- **Western cities** like Santa Rosa, Monterey, Jackson, Twin Falls, Idaho Falls, Elko and
  Grand Junction get the West ceiling ($135); they were getting Central US ($195).
- **Utah destinations not watched** (`UTAH_CITIES`: St. George, Cedar City, Moab and others),
  since you'd drive. Still logged.

## 2026-11-29

### Added
- **Price research** in the Run workflow menu (1 credit per airport, 15 at most): the
  cheapest round trip from SLC (or `SLC,PVU`), which airport it leaves from, and Google's
  typical price range and recent price history for those dates. Saved to
  `history/price-research.csv`. Used to set the new ceilings below.
- **Travelers on the dashboard** (1–9, default 4): the total column shows the per-person
  fare times the number chosen. Each browser remembers its choice. Alerts still use
  `FAMILY_SIZE` (4). Nine is the most Google Flights and most airlines book at once.
- **Runs started by cron-job.org** at 9:17 AM and 7:17 PM Mountain time
  (`17 9,19 * * *`, America/Denver). GitHub's own schedule skipped both morning runs
  (Nov 28 and 29) and ran evening ones up to 8 hours late, so it's removed from
  `watch.yml`. A fine-grained token that can only run this repository's workflows lets
  cron-job.org start the scan. Airlines publish US fare changes on weekdays at about
  8 AM, 11 AM, 2 PM and 6 PM Mountain time (3 PM on weekends), so each run comes after a
  batch; the first schedule's 7:17 AM run saw almost the same fares as the night before.
  The dashboard's "next scheduled" time follows, including daylight saving time.

### Changed
- **New price ceilings and groups**, set from Google's typical price range for one week
  (Mar 2–9, 2027, from SLC or PVU) plus the carry-on fee where the cheapest airline
  charges one: about the cheapest 20% of fares. Kayak's 12-month route pages for SLC and
  PVU and the watcher's own history agreed. Most old ceilings were below the cheapest
  fares seen, so they could almost never alert. To be rechecked after the Dec 27 credit
  reset with 4 weeks of history and shoulder-season research.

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
- **Limit on the flight out: 11 hours** (`MAX_FLIGHT_HOURS`; 16 for Deals). Explore's
  travel time turned out to be the flight out only, layovers included, and its cheapest
  fare often hid an overnight layover: Dallas $123 with 21h 58m in Las Vegas became $133
  at 5h 24m; Houston $134 at 18h 44m became $195 at 7h 26m; San Francisco $115 at 18h 15m
  became $255 at 4h 24m. The limit is applied in the search, so Explore returns the
  cheapest fare that fits. It can't filter the flight back (those cheap fares came back
  in 16h 56m and 18h 21m); the deal check picks a sensible return, and the dashboard now
  says the flight back isn't known until a trip is checked.
- **Flight time wording:** dashboard and alerts say "5h 24m out" instead of "total", and nonstop flights show
  their flight time too ("nonstop · 1h 37m out").
- **"Empty results" is a warning at first.** SerpAPI once returned no results for both
  Explore searches on a run, though the same searches worked hours earlier. It now only
  logs a warning and keeps the run green; one error push comes after 3 empty runs in a
  row for the same search (`EMPTY_RESULTS_ALERT_RUNS`). Other errors still alert right
  away. An empty hub or Deals search is retried on the next run that day.
- **Bags test ends the carry-on pause** when its carry-on search works, so the scan
  doesn't have to wait for its own 7-day retry.

### Removed
- **Deals test** and the short-lived **Duration test** from the Run workflow menu. They
  answered their questions (Deals works from SLC only, one week, up to 1 stop; Explore's
  travel time is the flight out), and both answers are built into the scan.

### Fixed
- **Carry-on pricing works again** for the everywhere search (it failed from Nov 28; the
  Bags test returned 54 destinations with a carry-on). Real carry-on prices matter: the
  cheapest airline changed for 16 of 51 destinations, e.g. Detroit $257 on American
  instead of about $335 estimated for Frontier, and Dallas $199 instead of $213. Fees
  seen: Frontier +$64 to +$85, Breeze +$90, Delta/American/Alaska/Southwest +$0, United
  +$120 (one fare to Ottawa; `UNITED_NA_CARRY_ON_RT` is $45, review at the recheck).

## 2026-11-28

### Added
- **Dashboard** (`dashboard/index.html`, published with GitHub Pages): watcher health,
  the latest fare for each destination against its ceiling (SLC/PVU and hub tables), a
  chart per region and a chart for any one destination. Each row shows the route, region
  and flight time. Click a column heading (or use Sort by on a phone) to sort. A `*`
  marks any price that includes an estimate (a carry-on fee or the SLC/PVU hop for hub
  fares). It updates itself after each run and asks search engines not to list it.
- **`status.json`**, saved after each run for the dashboard: run time, credits left,
  how each search went, the deal feed, and errors scrubbed of secrets.
- **Deals search** (1 credit, Monday, Wednesday and Friday, `DEALS_SCAN_DAYS`). Travel
  Explore's everywhere search only returns the US, Canada and Mexico, so the Europe,
  Caribbean and long-haul ceilings never applied. Google Flights Deals from SLC (one
  week, up to 1 stop) covers those and gives Google's usual price and discount. A fare
  65%+ below usual (`EXCEPTIONAL_DISCOUNT_PCT`) alerts even over its ceiling and gets a
  "Bargain" badge on the dashboard. Price history gains `source`, `usual_price` and
  `discount_pct` columns.
- **Deal check on alerts** (2–3 credits per alert, 30 per billing period): the exact trip
  with a carry-on, out and back, with SLC or PVU, times, layovers and the fares' bag
  rules. The checked price leads the alert, best deals are checked first, and the details
  show on the dashboard. The Dallas test showed why: the $189 alert's fare had risen to
  $210, and a PVU nonstop on American was $239.
- **Deal check** and **Deals test** in the Run workflow menu.
- **Billing cycle from your SerpAPI account.** The low-credit warning, the
  out-of-credits push and the 36-credit hub-lookup budget reset when your SerpAPI credits
  do (the plan's renewal date), not on the 1st of the month. The dashboard shows your
  monthly allowance and reset date.
- **Carry-on fallback.** When SerpAPI returns "Empty results" for the everywhere search
  with a carry-on, the watcher repeats it without one, adds estimated fees, and tries
  carry-on pricing again after 7 days (`CARRY_ON_RETRY_DAYS`). No error push.
- **Departure airport column** (`departure_airport`) in the price history.

### Changed
- **Fewer searches:** the hub scan runs on Tuesdays only (`HUB_SCAN_DAYS`), about 137
  credits a month for the scheduled searches instead of about 180.
- **Abroad, only warm beaches alert** (`WARM_BEACHES_ONLY_ABROAD`): the Caribbean,
  Central America, the South Pacific and Mexico's beach towns. The US and its territories
  are unchanged. Everything else abroad is logged as "Not watched".
- **Flights only:** the everywhere, Hawaii and hub searches ask for flights only
  (`travel_mode=1`); by default they can include places reached by other ways of travel.
- **"SLC/PVU" as the departure airport:** the everywhere search's departure airport shows as "SLC/PVU": SerpAPI's links cover
  the whole search, so they can't tell which airport a fare leaves from. The deal check
  finds it.
- **Carry-on fee estimates** (round trip), checked against the bags test and airline
  sites: Frontier $95 → $80, Breeze $85 → $90, Allegiant $85 → $90, United Basic Economy
  $90 → $45. Removed Spirit (stopped flying in 2026) and JetBlue (Blue Basic has included
  a carry-on since September 2024). Only used when a search can't price the carry-on
  itself.

### Fixed
- **Hana, Ho'olehua and Lanai** are treated as Hawaii; they had the $195 mainland
  ceiling instead of $360.
- **Caribbean and Central America ceilings:** these countries got the $340 near-international ceiling (some
  fell through to $750), and Deals' "Saint Croix" and "Saint Thomas" count as US
  territories.

## 2026-11-27

### Added
- **The watcher** (`deal_watcher.py`, Python with no extra packages) and a GitHub Actions
  workflow (`watch.yml`) that runs it on a schedule. It searches SerpAPI's Google Travel
  Explore from SLC and PVU and sends an ntfy push, with a Google Flights link, for each
  fare under its price ceiling. `deals.db` remembers what has been alerted, so a fare
  re-alerts only after dropping $25 more (`RE_ALERT_DROP`). The SerpAPI key and ntfy topic
  are GitHub secrets.
- **Regional price ceilings**, replacing the first three (US $140, near international
  $320, everywhere else $550): West $110, rest of the mainland $195, Florida & Gulf $230,
  Alaska & territories $340, Hawaii $360, Mexico/Canada/Caribbean $340, Europe & South
  America $580, long haul $750, with city and country lists to sort destinations.
- **Searches:** one-week trips with up to 1 stop (`TRIP_DURATIONS`, `MAX_STOPS`), plus SLC
  to Hawaii and the hubs LAX, SEA, SFO and PHX to Hawaii.
- **Verified hub deals.** When a hub fare to Hawaii could beat `HUB_HAWAII_TOTAL_MAX`
  ($300, including the trip to the hub), the watcher spends 2 credits to find the real
  same-day SLC/PVU hop that lands 3+ hours early. Capped at 36 credits a month and never
  below 20 credits left. This replaced a $215 ceiling on the hub fare alone.
- **No US fares over 11 hours** (`MAX_DOMESTIC_HOURS`), to skip overnight layovers. Fares
  over the limit were dropped after the search (since Nov 29 the limit is part of the
  search).
- **Carry-on pricing.** Searches ask SerpAPI for prices with one carry-on included, so
  bag fees are already in the fare and the cheapest carry-on-friendly airline shows up.
  The bags test found the cheapest airline changed for 15 of 47 destinations. Fee
  estimates (`CARRY_ON_FEES_RT`) cover fares the search can't price.
- **Free deal feeds** (0 credits): The Flight Deal and Secret Flying, alerting on posts
  that mention SLC, Salt Lake, PVU or Provo.
- **Manual runs menu**: Normal scan, Test notification, Bags test and Hub check.
- **Price history** (`history/prices-YYYY-MM.csv`): every fare seen, with its ceiling.
- **Family of 4 estimate** in alerts.
- **Error and credit warnings**: one "Flight watcher error" push per problem per day, a
  low-credit push under 20 credits, and searches pause cleanly at 0 credits with one push
  a month.
- **Offline tests** (`tests/test_deal_watcher.py`) and a **Tests** workflow that runs them
  whenever the code or a workflow changes. Uses no credits.
- **Dry run and saved-run replay** (`--dry-run`, `--fixture`, `--save-fixture`) for
  testing without credits or pushes.
- **README.**

### Changed
- **Schedule**, to save credits: every 3 hours, then every 2, then every 4, and finally
  twice a day at about 7:17 AM and 7:17 PM Mountain time.
- **Hub scan once a day:** it runs once a day (first run of the Utah day), not every run: about 150 credits
  a month instead of 180.
- **Hub hop estimate:** the minimum SLC/PVU hop used for hub deals raised from $90 to $170. Real hops cost about
  $190–$260 round trip, so the old value spent credits on fares that couldn't win.
- **Blocked feeds:** a blocked deal feed only warns, and sends one error after 6 failed runs in a row.
- **Credit tracking:** every search is counted against the credits-left estimate, so the hub-lookup reserve
  check is accurate.
- **Ceilings unchanged:** price ceilings were left as they were, to be reviewed once price history existed (done
  Nov 29).

### Removed
- **Secret Flying feed** (it blocks GitHub's servers).
- **School-break tags** on alerts, added earlier in the day (not needed).

### Fixed
- **Foreign cities with US names:** Melbourne, Australia and Panama City, Panama no longer get US ceilings.
- **United carry-on fee:** itineraries like "Delta and United" no longer get the United Basic Economy carry-on
  fee; it applies only when United is the only airline.
- **Workflow safety:** the workflow saves `deals.db` even when a run has errors, pulls your web-editor commits
  before pushing, and never runs two scans at once.
