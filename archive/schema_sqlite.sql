-- ARCHIVED for study: my first schema draft, fixed so it runs in SQLite.
-- The version this project uses is the Postgres one, schema.sql in the project root.

-- SQLite ignores foreign keys unless this is on. Run it every time you connect.
PRAGMA foreign_keys = ON;

CREATE TABLE "items" (
    "id" INTEGER,
    "name" TEXT NOT NULL,
    "members" INTEGER NOT NULL,      -- fixed: was "false", a value, not a type. SQLite stores true/false as 1/0
    "buy_limit" INTEGER,
    "value" INTEGER,
    "lowalch" INTEGER,
    "highalch" INTEGER,
    PRIMARY KEY("id")
);

CREATE TABLE "prices" (              -- fixed: was also named "items"
    "item_id" INTEGER NOT NULL,
    "price_hour" TEXT NOT NULL,      -- SQLite has no date type, so store text like '2026-12-18 09:00:00' (UTC)
    "avg_high_price" NUMERIC,        -- SQLite stores decimals as floats; Postgres NUMERIC is exact
    "high_volume" INTEGER NOT NULL,
    "avg_low_price" NUMERIC,
    "low_volume" INTEGER NOT NULL,
    PRIMARY KEY("item_id", "price_hour"),  -- fixed: was "id", which isn't in this table, and the comma was missing
    FOREIGN KEY("item_id") REFERENCES "items"("id")
);
