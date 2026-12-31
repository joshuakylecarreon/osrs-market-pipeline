# Membership weekend analysis plan

One path from setup to findings. Each step says which hypothesis it tests.
Fill in every `____` yourself. The hint next to it says what goes there.

**Periods (UTC)**
- before: 2026-12-01 00:00 → 2026-12-18 13:00
- during: 2026-12-18 13:00 → 2026-12-21 13:00
- after: 2026-12-21 13:00 → now

**Hypotheses**
- H0 (mechanism): alts sold far more than they bought during the weekend
- H1: bulk consumables (runes, food, potions) were dumped
- H2: league items were hit harder than bulk items
- H3: big-ticket items were mostly unaffected
- H4: items cheaper in league points spiked more
- H5: combat kits and animations traded more than cosmetics

---

## Step 1: Sanity checks (data quality)

Run these first. If the data is broken, every result after this is wrong.

```sql
-- Items loaded (expect ~4,000)
SELECT COUNT(*) FROM items;

-- Time range and row count (expect Dec 1 → now)
SELECT MIN(price_hour), MAX(price_hour), COUNT(*) FROM prices;

-- Hours collected vs hours expected (a big gap = missing data)
SELECT COUNT(DISTINCT price_hour) AS hours_collected,
       EXTRACT(EPOCH FROM (MAX(price_hour) - MIN(price_hour))) / 3600 + 1 AS hours_expected
FROM prices;
```

Write the results in notes.md.

---

## Step 2: Build two views (do this once, reuse everywhere)

Every hypothesis compares before, during and after. Instead of rewriting
that logic in every query, save it once as views (CS50 week 4).

**View 1: one row per item per period**
```sql
CREATE VIEW item_period_stats AS
SELECT
    item_id,
    CASE
        WHEN price_hour < '2026-12-18 13:00+00' THEN 'before'
        WHEN price_hour < '____'                THEN 'during'   -- hint: weekend end time
        ELSE 'after'
    END                 AS period,
    COUNT(*)            AS hours,
    AVG(avg_low_price)  AS sell_price,
    AVG(low_volume)     AS sells_per_hour,
    AVG(high_volume)    AS buys_per_hour
FROM prices
GROUP BY item_id, ____;                                          -- hint: the CASE alias
```

**View 2: one row per item, with before/during/after side by side**
```sql
CREATE VIEW item_changes AS
SELECT
    item_id,
    MAX(sell_price)     FILTER (WHERE period = 'before') AS before_price,
    MAX(sell_price)     FILTER (WHERE period = 'during') AS during_price,
    MAX(sell_price)     FILTER (WHERE period = 'after')  AS after_price,
    MAX(sells_per_hour) FILTER (WHERE period = 'before') AS before_sells,
    MAX(sells_per_hour) FILTER (WHERE period = 'during') AS during_sells,
    MAX(sells_per_hour) FILTER (WHERE period = 'after')  AS after_sells,
    MAX(buys_per_hour)  FILTER (WHERE period = 'before') AS before_buys,
    MAX(buys_per_hour)  FILTER (WHERE period = '____')   AS during_buys   -- hint
FROM item_period_stats
GROUP BY item_id;
```

Why `MAX`: each item has exactly one row per period in View 1, so MAX just
picks that one value. `FILTER` decides which period's row it picks.

Save both in `sql/views.sql` and commit.

Check: `SELECT * FROM item_changes LIMIT 10;` should show one row per item.

---

## Step 3: H3, the whole market by price tier (no categories needed)

```sql
SELECT
    CASE WHEN before_price < 1000     THEN '1: under 1k'
         WHEN before_price < 100000   THEN '2: 1k-100k'
         WHEN before_price < 10000000 THEN '3: 100k-10m'
         ELSE '4: over 10m'
    END AS tier,
    COUNT(*) AS items,
    ROUND(AVG((during_price - before_price) / NULLIF(before_price, 0) * 100), 1) AS price_pct,
    ROUND(AVG((during_sells - before_sells) / NULLIF(before_sells, 0) * 100), 1) AS sells_pct
FROM item_changes
WHERE before_sells >= ____          -- hint: minimum sells per hour, try 10
GROUP BY tier
ORDER BY tier;
```

`NULLIF(x, 0)` turns a 0 into NULL so dividing by it gives NULL instead of an error.

- **Supports H3:** tiers 1–2 have bigger changes than tiers 3–4.
- **Disproves H3:** all tiers move about the same.

---

## Step 4: Market timing (context for every finding)

```sql
SELECT price_hour,
       SUM(low_volume)  AS market_sells,
       SUM(high_volume) AS market_buys
FROM prices
WHERE price_hour >= '2026-12-17 13:00+00'
  AND price_hour <  '2026-12-22 13:00+00'
GROUP BY price_hour
ORDER BY price_hour;
```

Look for: did sells jump right at 2026-12-18 13:00, or build up slowly?
This becomes chart 1.

---

## Step 5: Load item_categories (needed for H0, H1, H2, H4, H5)

**5a. Add bulk and control rows to `sql/league_items.csv`** (leave league_points blank):
- rune: Nature rune, Death rune, Blood rune
- food: Shark, Manta ray, Cooked karambwan
- potion: Prayer potion(4), Super combat potion(4), Saradomin brew(4)
- control: 2–3 items alts wouldn't have or sell (e.g. Twisted bow)

**5b. Create the table** (add this to `sql/schema.sql`):
```sql
CREATE TABLE item_categories (
    item_id        INTEGER PRIMARY KEY REFERENCES items (id),
    category       TEXT    NOT NULL,
    league_points  INTEGER            -- NULL for non-league items
);
```

**5c. Get the CSV into the database.** Ask Claude Code to load `sql/league_items.csv`
into a staging table `league_items_raw` with the same columns as the CSV (loading
plumbing is the AI's side of the split).

**5d. Match names to item IDs (your SQL):**
```sql
-- Which CSV names don't match any GE item? Fix these in the CSV and reload.
SELECT r.item_name_wiki
FROM league_items_raw r
LEFT JOIN items i ON LOWER(i.name) = LOWER(r.item_name_wiki)
WHERE i.id IS ____;                 -- hint: no match means the id is missing

-- Once that returns nothing (or only items you choose to drop), insert:
INSERT INTO item_categories (item_id, category, league_points)
SELECT i.id, r.category, r.league_points
FROM league_items_raw r
JOIN items i ON LOWER(i.name) = LOWER(r.item_name_wiki);
```

Check: `SELECT category, COUNT(*) FROM item_categories GROUP BY category;`

---

## Step 6: H1, H2, H5, comparing categories

```sql
SELECT
    c.category,
    COUNT(*) AS items,
    ROUND(AVG((ch.during_price - ch.before_price) / NULLIF(ch.before_price, 0) * 100), 1) AS price_pct,
    ROUND(AVG((ch.during_sells - ch.before_sells) / NULLIF(ch.before_sells, 0) * 100), 1) AS sells_pct
FROM item_changes ch
JOIN item_categories c ON c.item_id = ch.____     -- hint: the shared column
GROUP BY c.category
ORDER BY sells_pct DESC;
```

- **H1 supported:** rune, food and potion show sells up and price down.
- **H2 supported:** league categories show bigger changes than rune, food and potion.
- **H5 supported:** league_combat_kit and league_animation sit above league_cosmetic.
- **Control rows should barely move.** If they move as much as the rest, it's a
  market-wide (holiday) effect, not the free weekend.

This becomes chart 2.

---

## Step 7: H0, the mechanism (sells vs buys)

```sql
SELECT
    CASE WHEN c.category LIKE 'league%' THEN 'league items'
         ELSE c.category
    END AS grp,
    ROUND(AVG(ch.before_sells / NULLIF(ch.before_buys, 0)), 2) AS ratio_before,
    ROUND(AVG(ch.during_sells / NULLIF(ch.during_buys, 0)), 2) AS ratio_during
FROM item_changes ch
JOIN item_categories c ON c.item_id = ch.item_id
WHERE c.category LIKE 'league%' OR c.category = '____'   -- hint: the comparison group
GROUP BY grp;
```

Ratio above 1 = more selling than buying.

- **Supports H0:** the league ratio jumps during the weekend; control stays near its baseline.
- **Disproves H0:** no jump, or control jumps just as much.

This is the most important check. It separates "the free weekend did this"
from "December did this."

---

## Step 8: H4, affordability

```sql
SELECT
    i.name,
    c.league_points,
    ROUND((ch.during_sells - ch.before_sells) / NULLIF(ch.before_sells, 0) * 100, 1) AS sells_pct
FROM item_changes ch
JOIN item_categories c ON c.item_id = ch.item_id
JOIN items i           ON i.id      = ch.item_id
WHERE c.league_points IS NOT NULL
ORDER BY c.league_points ____;      -- hint: cheapest first
```

- **Supports H4:** sells_pct is generally higher near the top (cheap items) and lower at the bottom.
- **Disproves H4:** no pattern.

This becomes chart 3 (league points on the x-axis, sells_pct on the y-axis).

---

## Step 9: Recovery (after the weekend)

Reuse Step 6, but compare after vs before:

```sql
SELECT
    c.category,
    ROUND(AVG((ch.after_price - ch.before_price) / NULLIF(ch.before_price, 0) * 100), 1) AS after_vs_before_pct
FROM item_changes ch
JOIN item_categories c ON c.item_id = ch.item_id
GROUP BY c.category
ORDER BY after_vs_before_pct;
```

Close to 0 = prices recovered. Still very negative = the drop stuck.
(Needs collection running after Dec 21.)

---

## Step 10: Charts (3–4 is enough)

1. Hourly market sells and buys, Dec 17–22, with the weekend window marked (Step 4)
2. Sells % change by category, as a bar chart (Step 6)
3. League points vs sells % change, as a scatter plot (Step 8)
4. Optional: one league item's daily price, Dec 1 → now (Q1 from before)

---

## Step 11: Write the findings

One short block per hypothesis, in your own words:

> **H2: Supported / Partly supported / Not supported.**
> League items' sells rose X% per hour during the weekend, vs Y% for runes, food and potions.
> Control items moved Z%, so the change wasn't market-wide.

Then caveats: the holiday overlap, the short 3-day window, and the minimum-volume filter.

---

## Suggested order

| Day | Steps |
|---|---|
| 1 | 1 (sanity checks), 2 (views), 3 (H3), 4 (timing) |
| 2 | 5 (categories: CSV rows, table, matching) |
| 3 | 6 (H1, H2, H5), 7 (H0), 8 (H4) |
| 4 | 9 (recovery), 10 (charts) |
| 5 | 11 (findings + README) |
