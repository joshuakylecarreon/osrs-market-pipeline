import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

BASE_URL = "https://prices.runescape.wiki/api/v2/osrs"
HEADERS = {"User-Agent": "osrs-market-pipeline - github.com/joshuakylecarreon/osrs-market-pipeline"}
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
HOUR_FORMAT = "%Y-%m-%dT%H-%M"  # e.g. 2026-12-18T09-00, also used in 1h file names
LOOKBACK_HOURS = 6  # a default run checks this many complete hours and fills any gaps


def fetch(endpoint, params=None):
    url = f"{BASE_URL}/{endpoint}"
    response = requests.get(url, headers=HEADERS, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def save(data, name, label):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{name}_{label}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return path


def last_complete_hour():
    """Start of the most recent hour that has fully ended, in UTC."""
    now = datetime.now(UTC)
    return now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)


def fetch_hour(hour):
    """Fetch the 1h averages for the hour starting at `hour` (UTC, on the hour)."""
    data = fetch("1h", params={"timestamp": int(hour.timestamp())})
    # The API answers an hour it hasn't published yet with HTTP 200 and an empty
    # "data", so an empty result has to be caught here: raise_for_status won't.
    if not data["data"]:
        raise RuntimeError(f"No 1h data for {hour:%Y-%m-%d %H:%M} UTC yet; try again later")
    return data


if __name__ == "__main__":
    # Each 1h file is named after the hour it covers. A default run checks the last
    # LOOKBACK_HOURS complete hours and fetches any that have no file yet, so hours
    # missed by an earlier run (PC off, API late) get filled in by a later one.
    # Pass an hour to fetch just that one, overwriting its file if it exists, e.g.
    #   python src/fetch_prices.py 2026-12-18T07-00
    if len(sys.argv) > 1:
        hours = [datetime.strptime(sys.argv[1], HOUR_FORMAT).replace(tzinfo=UTC)]
        skip_existing = False
    else:
        latest = last_complete_hour()
        hours = [latest - timedelta(hours=n) for n in reversed(range(LOOKBACK_HOURS))]
        skip_existing = True

    for hour in hours:
        hour_label = hour.strftime(HOUR_FORMAT)
        if skip_existing and (OUTPUT_DIR / f"1h_{hour_label}.json").exists():
            print(f"Skipped 1h {hour_label}, already have it")
            continue
        try:
            print(f"Saved {save(fetch_hour(hour), '1h', hour_label)}")
        except RuntimeError as error:  # fetch_hour raises this when the hour isn't published yet
            print(f"Not ready: {error}")

    # Mapping changes rarely, so it's fetched once per UTC day: the first run of
    # the day saves it and later runs that day skip it.
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    mapping_path = OUTPUT_DIR / f"mapping_{today}.json"
    if mapping_path.exists():
        print(f"Skipped mapping, already have {mapping_path.name}")
    else:
        print(f"Saved {save(fetch('mapping'), 'mapping', today)}")
