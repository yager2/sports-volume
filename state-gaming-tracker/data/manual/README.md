# Hand-entered figures

States whose websites block automated downloads: **AZ, CO, KS, KY, ME, MO**.
These already update automatically from a secondary source (Covers.com, online + retail
combined). Filling these files is optional: it replaces the secondary figures with the
regulator's own online-only numbers once you have entered as many months as the secondary
series has (back to January 2024; Missouri from December 2025). Until then the workbook shows
both and the dashboard keeps the combined series.
Each has a file here (`az.csv`, `co.csv`, ...) with one row per month for online
sports **handle** and **GGR**. Only the `value` column needs filling in.

## How to update (about 2 minutes a month, all in the browser)

1. Open the state's monthly report (the link is in the `source_url` column).
2. On GitHub, open `state-gaming-tracker/data/manual/<state>.csv` and click the pencil (Edit).
3. Find the month's two rows and type the number between the two commas after `ggr` / `handle`, e.g.
   `CO,2026-10,osb,TOTAL,ggr,48213345,Online gross gaming revenue,https://...`
   Plain digits are best; `$48,213,345` also works if you wrap it in quotes: `"$48,213,345"`.
4. Click **Commit changes** (straight to `main`).

The site rebuilds automatically within a few minutes of the save. New months are added
to each file automatically, so there is always a blank row waiting. A figure the
scrapers download always wins over a hand-entered one.

---

# Manual entries

For states whose reports can't be downloaded automatically (New York: the
Gaming Commission site sits behind a Cloudflare bot check), type the numbers
into `<state>.csv` here. They are merged into the workbook on the next run.
A scraped number always takes priority over a manual one.

Columns (same as `data/states/*.csv`):

| column | allowed values |
|---|---|
| state | 2-letter code, e.g. `AZ` |
| period | `YYYY-MM` |
| product | `osb`, `retail_sb`, `sb_total`, `igaming`, `igaming_slots`, `igaming_tables`, `igaming_poker` |
| operator | `TOTAL` for the statewide figure, or an operator name |
| metric | `handle`, `ggr`, `promo`, `ngr`, `tax` |
| value | dollars, no commas, e.g. `2214567890` |
| label | what the regulator calls it, e.g. `Gross Gaming Revenue` |
| source_url | the report you copied it from |

Example row (format only - not a real figure):

```
AZ,2026-10,osb,TOTAL,handle,750000000,Gross wagering (online),https://gaming.az.gov/resources/reports
```

## Which app runs under each casino licensee (PA, IL, MD)

Pennsylvania, Illinois and Maryland report revenue by casino licensee, not by app, so
they are left out of market share. `data/operator_map_overrides.csv` lists every licensee
name they report (one row per state, name and product, with its last-12-month GGR so you
can see which ones matter). To map them:

1. On GitHub open `state-gaming-tracker/data/operator_map_overrides.csv` and click the pencil.
2. In the `app` column type the app, e.g. `FanDuel`, `DraftKings`, `Fanatics`, `BetRivers`,
   `BetMGM`, `Caesars`, `bet365`, `ESPN BET`, `Hard Rock`, `Bally Bet`. Short names are fine.
   The company is worked out from it; put it in `parent` only to override that.
   If one licensee runs several apps, type `mixed`.
3. Optionally note your source in `basis`. Commit to `main`; the site rebuilds in a few minutes.

A state joins market share only for months in which **every** row with revenue is mapped,
so a half-filled state never skews the shares. Leave a row blank to keep it unmapped.
