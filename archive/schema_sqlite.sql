CREATE TABLE boolean (
    "id" INTEGER,
    "name" TEXT,
    "members" BOOLEAN,
    "buy_limit" INTEGER,
    "value" INTEGER,
    "lowalch" INTEGER,
    "highalch" INTEGER,
    PRIMARY KEY("id")
);

CREATE TABLE prices (
    "item_id" INTEGER,
    "price_hour" TIMESTAMPTZ,
    "avg_high_price" NUMERIC,
    "high_volume" BIGINT,
    "avg_low_price" NUMERIC,
    "low_volume" BIGINT,
    PRIMARY KEY("item_id","price_hour"),
    FOREIGN KEY("item_id") REFERENCES "items"("id")
);
