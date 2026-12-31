# Project notes

## Data exploration (first pass, my original notes)

Mapping

its in a list format

What fields does each item have?
id, name, examine, members, icon are required seemily to be in the included and value missing only one so this might be and edge case or a special item in game, limit is the most missing and this is due to how popular or needed the item is for example consumable items like runes which cost to cast a spell will usually be bought in a big quantity so the player doesn't have to come back every now and then to cast spells

most of them have the same fields but some are missing lowalch and highalch( if lowalch is missing or highalch is missing the other is also missing IE they seem to be pairs)

"value": is the closest to price data

1h
seems to be in dictionary format and top level if i had to assume is ID number since it seems to be unique and it is missing some in numerical order because not all items in OSRS are tradeable

seems to be in dictionary

"avgHighPrice":"highPriceVolume":"avgLowPrice":"lowPriceVolume"

some are null which i would assume is due to the low volume of trade thus skewing it to either high or low, low demand items that just sit

just not traded if its not in 1h but is in mapping

## Corrections after review

- **Join key:** `id` connects mapping to 1h, not `value`. 1h is keyed by id as a string ("2"), mapping has it as a number. Every item in 1h matched a mapping id.
- **`value`** is the fixed Jagex base value, not a market price. highalch = floor(0.6 × value), lowalch = floor(0.4 × value), which is why the alch fields always come as a pair. Renamed to `base_value` in the schema.
- **Missing `limit`** means the wiki doesn't know the buy limit yet (mostly newer items), not popularity. Store as NULL, never 0.
- **Item missing `value`** is id 34035 "Placeholder", junk data. Filter it out.
- **1h top level** has two keys: `data` (items keyed by id) and `timestamp` (Unix seconds, the start of the hour the averages cover, UTC).
- **Null prices:** "high" = instant-buy, "low" = instant-sell. Null means no trades on that side that hour (volume is 0). Keep as NULL, never fill with 0.
- **In mapping but not 1h:** not traded that hour, or not tradeable at all.
- **Run time vs API timestamp:** the hour the prices cover is always at least an hour before I fetch them. Analyze with the API timestamp, never the run time.
- **API version:** switched to v2 (v1 may be removed). v2 average prices can have up to 2 decimals. Data collection started on v2 on 2026-12-18; backfilled hourly data from 2026-12-01.

## Membership weekend study

### The event
- **Home for the Holidays Free Membership Weekend**
- **Window (UTC):** 2026-12-18 13:00 → 2026-12-21 13:00
- **Window (Manila, UTC+8):** 2026-12-18 21:00 → 2026-12-21 21:00
- Open to every existing non-member character and any new character made during the weekend, with no limit per Jagex account.

### Why I think the market moved (the mechanism)
- During Leagues, a lot of players make alt accounts to try different builds. When the league ends, those alts are left with unspent league points.
- The Leagues Reward Shop is members-only, so a non-member alt can't spend its points.
- The free weekend gave those alts members access. They could log in, spend their points on tradeable rewards, and sell the rewards on the GE.
- Result: a sudden burst of supply for league reward items, plus general dumping of items people had sitting on non-member accounts.
- League point totals vary a lot by account. Many alts probably have only 1–5k points, so they can only afford the cheaper rewards.

### Hypotheses (written before looking at the data)
1. **Bulk consumables were dumped.** Runes, food and potions show higher sell volume and lower prices during the weekend.
2. **League reward items were dumped.** Their sell volume rose and prices dropped, likely more strongly than for bulk items.
3. **Big-ticket items were mostly unaffected.** Expensive items show smaller % changes than cheap ones.
4. **Affordability.** League items with a lower league-point cost show bigger volume increases, because low-point alts can only afford those.
5. **Demand matters.** Combat ornament kits and animations (used often) had higher trade volume than non-combat cosmetics (Relic Hunter outfits, banners, house items).

### How I'll measure it
- **Baseline:** 2026-12-01 00:00 UTC → 2026-12-18 13:00 UTC (hourly data from backfill + collection)
- **During:** 2026-12-18 13:00 UTC → 2026-12-21 13:00 UTC
- **After:** 2026-12-21 13:00 UTC onward (for recovery; needs collection to keep running)
- Use **% change**, not raw change, so cheap and expensive items compare fairly.
- Set a **minimum baseline volume** so rarely traded items don't show huge % swings from noise.
- **Selling pressure** = sells (`low_volume`) vs buys (`high_volume`). Sells far above buys = evidence of dumping.
- **Controls:** 2–3 items alts wouldn't have or wouldn't sell (TBD).

### Item categories (my own context added to the data)
- Stored in a new table `item_categories (item_id, category, league_points)`, filled in by hand.
- League items and their league-point costs are listed in `league_items.csv`, taken from the wiki's Leagues Reward Shop page.
- Categories:
  - `league_combat_kit`: ornament kits for combat gear people use (void, mystic, blowpipe, bulwark, venator, virtus, ahrim's, trident, staff, cannon)
  - `league_utility_kit`: kits for commonly used non-combat gear (graceful dye, tool kit, axe kit)
  - `league_animation`: teleport, home teleport, death, alchemy, vengeance and astral contact animations
  - `league_cosmetic`: banners, Relic Hunter outfits, rugs, curtains, house (POH) items, other cosmetics
  - Still to add: `rune`, `food`, `potion`, `big_ticket`, `control`
- Items marked "unsure category" in the CSV need a second look.
- **Name check:** wiki names and API names may differ slightly. Relic Hunter tiers may be sets with different GE names. Match the names against `items` before loading.

### SQL questions
**Doable now (items + prices):**
1. Daily average price and sell volume for one item, Dec 1 → now
2. Before vs during the weekend for one item
7. Market-wide: which price tier (<1k, 1k–100k, 100k–10m, >10m) changed most
8. Hour by hour: when did volume start rising?
9. Recovery: how long until prices returned to baseline (needs post-weekend data)

**Needs `item_categories` first:**
3. All categorized items: before price, during price, % change, sorted by biggest drop
4. Which category had the biggest sell-volume increase
5. Affordability: lower league-point cost → bigger volume increase?
6. League items vs controls: sells vs buys during the weekend

### Caveats
- **Holiday season.** The weekend overlaps with Christmas and other in-game events, which could move prices for reasons unrelated to the free weekend. Control items help separate the two.
- **Short "during" window:** 3 days, so 72 hourly data points per item.
- All data is after 2026-09-30, so it all comes from the same Jagex-sourced feed. No data-source change inside the study.

### Other ideas (later)
- **Fractured Archive event study** (released 2026-10-20): crush-bonus items (inquisitor's) before release, and the effect on blowpipe and scythe prices from new competing items. Needs daily history from `/timeseries`.
- **Tower of Xophoros** (anticipated Autumn 2027): write predictions now, test with my own data after release.
