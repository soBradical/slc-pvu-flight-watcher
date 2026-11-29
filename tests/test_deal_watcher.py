name: Check SLC and PVU Flight Deals

on:
  workflow_dispatch:
    inputs:
      mode:
        description: "What to run"
        type: choice
        default: "Normal scan (3 credits, or 2 if the hub scan already ran today)"
        options:
          - "Normal scan (3 credits, or 2 if the hub scan already ran today)"
          - "Test notification (0 credits)"
          - "Bags test (2 credits)"
          - "Hub check (2 credits)"
          - "Deal check (3 credits)"
          - "Price research (1 credit per airport)"
      hub_check:
        description: 'Hub check / Deal check: airport and dates, e.g. "DFW 2027-01-30 2027-02-08". Price research: airports and dates, e.g. "LAS,MCO,OGG 2027-02-09 2027-02-16"'
        type: string
        default: ""
  # No GitHub schedule: GitHub's scheduled runs were often hours late or skipped.
  # cron-job.org starts this workflow (Normal scan) at 9:17 AM and 7:17 PM America/Denver
  # through GitHub's API, using a token that can only run this repo's workflows.

permissions:
  contents: write

# Never let two runs overlap (they would race on deals.db).
concurrency:
  group: flight-watcher
  cancel-in-progress: false

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Run flight watcher
        env:
          SERPAPI_KEY: ${{ secrets.SERPAPI_KEY }}
          NTFY_TOPIC: ${{ secrets.NTFY_TOPIC }}
          MODE: ${{ inputs.mode }}
          HUB_CHECK: ${{ inputs.hub_check }}
        run: |
          # Scheduled runs have no inputs, so MODE is empty and a normal scan runs.
          case "$MODE" in
            "Test notification"*)
              python deal_watcher.py --test-push ;;
            "Bags test"*)
              python deal_watcher.py --bags-test ;;
            "Hub check"*)
              if [ -z "$HUB_CHECK" ]; then
                echo "Hub check needs an airport and dates, e.g. LIH 2027-01-07 2027-01-13"
                exit 1
              fi
              # Unquoted on purpose: "AIRPORT START END" becomes three arguments (validated by the script).
              python deal_watcher.py --hub-check $HUB_CHECK ;;
            "Price research"*)
              if [ -z "$HUB_CHECK" ]; then
                echo "Price research needs airports and dates, e.g. LAS,MCO,OGG 2027-02-09 2027-02-16"
                exit 1
              fi
              # Unquoted on purpose: "AIRPORTS START END" becomes separate arguments (validated by the script).
              python deal_watcher.py --price-research $HUB_CHECK ;;
            "Deal check"*)
              if [ -z "$HUB_CHECK" ]; then
                echo "Deal check needs an airport and dates, e.g. DFW 2027-01-30 2027-02-08"
                exit 1
              fi
              # Unquoted on purpose: "AIRPORT START END" becomes three arguments (validated by the script).
              python deal_watcher.py --deal-check $HUB_CHECK ;;
            *)
              if [ -n "$HUB_CHECK" ]; then
                echo "Note: the airport and dates box is only used for Hub check, Deal check and Price research; running a normal scan."
              fi
              python deal_watcher.py ;;
          esac

      # always(): save even if the scan reported errors, so alerts that were
      # already sent aren't forgotten and re-sent on the next run.
      - name: Save deals.db, price history and status
        if: always()
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git add deals.db
          if [ -d history ]; then git add history; fi
          if [ -f status.json ]; then git add status.json; fi
          git diff --staged --quiet || git commit -m "Update seen deals, price history and status"
          # Pick up any commit you made (e.g. from the GitHub web editor) mid-run.
          git pull --rebase
          git push
