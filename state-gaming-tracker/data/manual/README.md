# Hand-entered figures

States whose websites block automated downloads: **AZ, CO, KS, KY, ME, MO**.
These already update automatically from a secondary source (Covers.com). Covers' figures are
**online + retail combined through August 2025 and online only from September 2025**; the
dashboard marks combined months with `*`.

## 0. Kansas: just upload the PDF (30 seconds a month)

1. Open https://www.kslottery.gov/publications/sports-monthly-detail-breakdown/ in your browser and
   download the month's **Sports Wagering Monthly Detail** PDF.
2. On GitHub open `state-gaming-tracker/data/manual/pdfs/ks/`, click **Add file > Upload files**,
   drop the PDF in and click **Commit changes** (any file name).

The next run (started automatically by the upload) reads every PDF in that folder: online and
retail by app, promos, net revenue and state share. It checks that the apps add up to the
report's own subtotals and stops with an error if they don't. A month with a PDF replaces
the Covers figure; `apps/ks.csv` is then not needed.

## 1. By app (best): `apps/<state>.csv` - feeds market share

| file | state | regulator page (also in each row's `source_url`) | columns to fill |
|---|---|---|---|
| `apps/ky.csv` | Kentucky | KHRGC Tableau "Sports Wagering Market Report" | `handle`, `winnings` |
| `apps/az.csv` | Arizona | ADG monthly event-wagering report | `handle`, `ggr` |
| `apps/ks.csv` | Kansas | KRGC monthly sports-wagering report | `handle`, `ggr` |
| `apps/me.csv` | Maine | Maine Gambling Control Unit monthly report | `handle`, `ggr` |
| `apps/mo.csv` | Missouri (from Dec 2025) | MGC monthly sports-wagering report | `handle`, `ggr` |

Colorado and Tennessee don't publish figures by app, so they have no app file.

Each file already has one row per app per month with the app name filled in. Type the
dollars into the empty columns. For Kentucky, type **winnings** (what bettors won) exactly as
the dashboard shows; GGR is worked out as handle minus winnings.

- A month counts only once **every app row of that month has a handle** (and winnings/GGR).
  A half-filled month is skipped, so it can never skew market share.
- When a month is complete, its apps join **market share**, and their sum becomes the state's
  online total for that month, replacing the Covers figure (`[manual entry]` in the label).
- An app that isn't in the list: add a row with the same `period` and the app's name.
  `All other apps` is for whatever the regulator lumps together.

Example (format only, not real figures):

```
period,app,handle,winnings,source_url
2026-10,FanDuel,109200983,99226956,https://public.tableau.com/...
```

## 2. Statewide totals only: `<state>.csv`

`az.csv`, `co.csv`, ... have one row per month for online sports **handle** and **GGR**;
only the `value` column needs filling. A filled row replaces the Covers figure for that month.

## How to update (about 2 minutes a month per state, all in the browser)

1. Open the state's report (the link is in the `source_url` column).
2. On GitHub, open the file (e.g. `state-gaming-tracker/data/manual/apps/ky.csv`) and click the pencil (Edit).
3. Type the numbers between the commas. Plain digits are best; `$1,234,567` also works if
   wrapped in quotes: `"$1,234,567"`.
4. Click **Commit changes** (straight to `main`).

The site rebuilds automatically within a few minutes of the save. New months are added
to each file automatically, so there is always a blank row waiting.

Priority: a regulator figure the scrapers download > a hand-entered figure > Covers.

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
