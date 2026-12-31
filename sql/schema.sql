-- One row per item, from /mapping
CREATE TABLE items (
    id         INTEGER PRIMARY KEY,
    name       TEXT    NOT NULL,
    examine    TEXT    NOT NULL,
    icon       TEXT    NOT NULL,
    members    BOOLEAN NOT NULL,
    buy_limit  INTEGER,
    value      INTEGER,
    lowalch    INTEGER,
    highalch   INTEGER
);

-- One row per item per hour, from /1h
CREATE TABLE prices (
    item_id         INTEGER     NOT NULL,
    price_hour      TIMESTAMPTZ NOT NULL,
    avg_high_price  NUMERIC(14, 2),
    high_volume     BIGINT      NOT NULL,
    avg_low_price   NUMERIC(14, 2),
    low_volume      BIGINT      NOT NULL,
    PRIMARY KEY (item_id, price_hour),
    FOREIGN KEY (item_id) REFERENCES items (id)
);
