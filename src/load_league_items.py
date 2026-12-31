"""Load sql/league_items.csv into the staging table league_items_raw.

Start the database first (docker compose up -d), then run:
    python src/load_league_items.py
Run it again after editing the CSV: the table is emptied and refilled each time,
so it always matches the file exactly.
"""

import psycopg

from load_prices import PROJECT_DIR, read_password

CSV_PATH = PROJECT_DIR / "sql" / "league_items.csv"

# Same columns as the CSV. league_points is a number so it can go straight into
# item_categories.league_points (INTEGER); a blank cell becomes NULL.
CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS league_items_raw (
        league          TEXT,
        item_name_wiki  TEXT,
        league_points   INTEGER,
        category        TEXT,
        check_note      TEXT
    )
"""

COPY_CSV = """
    COPY league_items_raw (league, item_name_wiki, league_points, category, check_note)
    FROM STDIN WITH (FORMAT csv, HEADER true)
"""

if __name__ == "__main__":
    with psycopg.connect(
        host="127.0.0.1", port=5432, dbname="osrs", user="osrs", password=read_password()
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLE)
            cur.execute("TRUNCATE league_items_raw")
            with cur.copy(COPY_CSV) as copy, open(CSV_PATH, "rb") as f:
                copy.write(f.read())
            cur.execute("SELECT COUNT(*) FROM league_items_raw")
            print(f"Loaded {cur.fetchone()[0]} rows from {CSV_PATH.name} into league_items_raw")
