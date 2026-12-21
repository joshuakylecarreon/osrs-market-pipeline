import json
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://prices.runescape.wiki/api/v1/osrs"
HEADERS = {"User-Agent": "osrs-market-pipeline - github.com/joshuakylecarreon/osrs-market-pipeline"}
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def fetch(endpoint):
    url = f"{BASE_URL}/{endpoint}"
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()


def save(data, name, run_time):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{name}_{run_time}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    return path


if __name__ == "__main__":
    # One run time for every file, so files from the same run pair up by name.
    # The 1h response also carries the API's own "timestamp" (the hour its prices
    # cover); it's saved as-is inside the file, and that's the one to use for analysis.
    run_time = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M")  # e.g. 2026-12-18T02-27

    mapping_data = fetch("mapping")
    print(f"Saved {save(mapping_data, 'mapping', run_time)}")

    hourly_data = fetch("1h")
    print(f"Saved {save(hourly_data, '1h', run_time)}")
