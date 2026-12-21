"""Load the JSON files in data/raw into the local Postgres database.

Start the database first (docker compose up -d), then run:
    python src/load_prices.py
It's safe to run again: rows that already exist are updated, not duplicated.
"""

import json
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import psycopg

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"

UPSERT_ITEM = """
    INSERT INTO items (id, name, examine, icon, members, buy_limit, value, lowalch, highalch)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (id) DO UPDATE SET
        name = EXCLUDED.name,
        examine = EXCLUDED.examine,
        icon = EXCLUDED.icon,
        members = EXCLUDED.members,
        buy_limit = EXCLUDED.buy_limit,
        value = EXCLUDED.value,
        lowalch = EXCLUDED.lowalch,
        highalch = EXCLUDED.highalch
"""

UPSERT_PRICE = """
    INSERT INTO prices (item_id, price_hour, avg_high_price, high_volume, avg_low_price, low_volume)
    VALUES (%s, %s, %s, %s, %s, %s)
    ON CONFLICT (item_id, price_hour) DO UPDATE SET
        avg_high_price = EXCLUDED.avg_high_price,
        high_volume = EXCLUDED.high_volume,
        avg_low_price = EXCLUDED.avg_low_price,
        low_volume = EXCLUDED.low_volume
"""


def read_password():
    """Read POSTGRES_PASSWORD from .env, so it never appears in the code."""
    for line in (PROJECT_DIR / ".env").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("POSTGRES_PASSWORD="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("POSTGRES_PASSWORD is missing from .env")


def read_json(path):
    # parse_float=Decimal keeps prices exact; they never pass through float.
    with open(path, encoding="utf-8") as f:
        return json.load(f, parse_float=Decimal)


def load_items(cur):
    """Upsert every item from the newest mapping file, except the junk "Placeholder" entry."""
    path = max(RAW_DIR.glob("mapping_*.json"))  # the dates in the names sort in order
    items = [item for item in read_json(path) if item["name"] != "Placeholder"]
    # .get() gives None (NULL) for the fields some items don't have.
    cur.executemany(
        UPSERT_ITEM,
        [
            (
                item["id"],
                item["name"],
                item["examine"],
                item["icon"],
                item["members"],
                item.get("limit"),
                item.get("value"),
                item.get("lowalch"),
                item.get("highalch"),
            )
            for item in items
        ],
    )
    print(f"Loaded {len(items)} items from {path.name}")


def load_hour(cur, path, item_ids):
    """Upsert one 1h file. Prices for items that aren't in the items table are skipped."""
    hourly = read_json(path)
    price_hour = datetime.fromtimestamp(hourly["timestamp"], UTC)  # the API's hour, not the file name
    rows = []
    for key, price in hourly["data"].items():
        item_id = int(key)
        if item_id not in item_ids:
            print(f"Skipped item {item_id} at {price_hour:%Y-%m-%d %H:%M} UTC: not in items")
            continue
        rows.append(
            (
                item_id,
                price_hour,
                price["avgHighPrice"],
                price["highPriceVolume"],
                price["avgLowPrice"],
                price["lowPriceVolume"],
            )
        )
    cur.executemany(UPSERT_PRICE, rows)
    return len(rows)


if __name__ == "__main__":
    with psycopg.connect(
        host="127.0.0.1", port=5432, dbname="osrs", user="osrs", password=read_password()
    ) as conn:
        with conn.cursor() as cur:
            # Items go first: prices.item_id has to point to an existing item.
            load_items(cur)
            conn.commit()

            cur.execute("SELECT id FROM items")
            item_ids = {row[0] for row in cur}

            paths = sorted(RAW_DIR.glob("1h_*.json"))
            total = 0
            for number, path in enumerate(paths, start=1):
                total += load_hour(cur, path, item_ids)
                conn.commit()  # save after each file, so a stopped run keeps its progress
                if number % 50 == 0:
                    print(f"{number} of {len(paths)} files done")
            print(f"Loaded {total} prices from {len(paths)} hourly files")
