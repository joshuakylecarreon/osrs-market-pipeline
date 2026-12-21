import json
import os
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import boto3
import requests

BASE_URL = "https://prices.runescape.wiki/api/v2/osrs"
HEADERS = {"User-Agent": "osrs-market-pipeline - github.com/joshuakylecarreon/osrs-market-pipeline"}
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
HOUR_FORMAT = "%Y-%m-%dT%H-%M"  # e.g. 2026-12-18T09-00, also used in 1h file names
LOOKBACK_HOURS = 6  # a default run checks this many complete hours and fills any gaps

# Where files go. The GitHub Actions workflow sets S3_BUCKET, so files are checked
# and uploaded there (as raw/1h/... and raw/mapping/...). Without it, for example
# when run on your own PC, they're saved to data/raw as before.
S3_BUCKET = os.environ.get("S3_BUCKET")


def fetch(endpoint, params=None):
    url = f"{BASE_URL}/{endpoint}"
    response = requests.get(url, headers=HEADERS, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def s3_key(name, label):
    return f"raw/{name}/{name}_{label}.json"  # e.g. raw/1h/1h_2026-12-18T09-00.json


def exists(name, label):
    """Whether this file has already been saved, in S3 or in data/raw."""
    if S3_BUCKET:
        key = s3_key(name, label)
        listing = boto3.client("s3").list_objects_v2(Bucket=S3_BUCKET, Prefix=key, MaxKeys=1)
        return listing["KeyCount"] > 0
    return (OUTPUT_DIR / f"{name}_{label}.json").exists()


def save(data, name, label):
    """Save to S3 if S3_BUCKET is set, otherwise to data/raw. Returns where it went."""
    if S3_BUCKET:
        key = s3_key(name, label)
        boto3.client("s3").put_object(
            Bucket=S3_BUCKET,
            Key=key,
            Body=json.dumps(data, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
        return f"s3://{S3_BUCKET}/{key}"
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
    # Use --backfill to fetch every missing hour from a start hour until now, e.g.
    #   python src/fetch_prices.py --backfill 2026-12-01T00-00
    backfill = sys.argv[1:2] == ["--backfill"]
    if backfill:
        hour = datetime.strptime(sys.argv[2], HOUR_FORMAT).replace(tzinfo=UTC)
        hours = []
        while hour <= last_complete_hour():
            hours.append(hour)
            hour += timedelta(hours=1)
        skip_existing = True
    elif len(sys.argv) > 1:
        hours = [datetime.strptime(sys.argv[1], HOUR_FORMAT).replace(tzinfo=UTC)]
        skip_existing = False
    else:
        latest = last_complete_hour()
        hours = [latest - timedelta(hours=n) for n in reversed(range(LOOKBACK_HOURS))]
        skip_existing = True

    for hour in hours:
        hour_label = hour.strftime(HOUR_FORMAT)
        if skip_existing and exists("1h", hour_label):
            print(f"Skipped 1h {hour_label}, already have it")
            continue
        try:
            print(f"Saved {save(fetch_hour(hour), '1h', hour_label)}")
        except RuntimeError as error:  # fetch_hour raises this when the hour isn't published yet
            print(f"Not ready: {error}")
        if backfill:
            time.sleep(1)  # go easy on the wiki's API when fetching hundreds of hours

    # Mapping changes rarely, so it's fetched once per UTC day: the first run of
    # the day saves it and later runs that day skip it.
    today = datetime.now(UTC).strftime("%Y-%m-%d")
    if exists("mapping", today):
        print(f"Skipped mapping, already have mapping_{today}.json")
    else:
        print(f"Saved {save(fetch('mapping'), 'mapping', today)}")
