# State Gaming Tracker

Monthly **online sports betting (OSB)** and **iGaming** figures for every US state
that publishes them, pulled straight from each regulator and assembled into one
Excel workbook: **handle, GGR, promos, NGR / taxable revenue and tax**.

Open **`state_gaming_tracker.xlsx`**:

| Sheet | What it shows |
|---|---|
| Read Me | Definitions and how each state's figures map to the columns |
| By Company | GGR / handle by parent company (Flutter/FanDuel, DraftKings, BetMGM, Caesars, Fanatics, PENN, bet365, ...) and its share of each state: latest month and last 12 months, with share charts |
| Company Trend | Monthly GGR and share by parent company over a fixed set of states, with a share chart |
| Latest Month | One row per state: latest month's handle, GGR, hold %, promo, promo % of GGR, NGR, tax, YoY |
| OSB Handle / GGR / Promo / NGR / Hold % | State x month grids with a trend chart (yellow = online + retail combined) |
| iGaming GGR / NGR / Promo / Handle / Hold % | Same for online casino |
| One sheet per state | Every metric for that state, plus a GGR chart |
| Operators | Operator / licensee level rows where the state publishes them, with brand and parent company |
| Operator Map | Every name a regulator reports -> brand -> parent company, and the basis for each mapping |
| Data | Every number in long format **with the URL of the exact file it came from** |
| Sources | The regulator, URL, format and caveats for every state |

Hold %, promo % and YoY are live Excel formulas.

## Interactive dashboard

`site/index.html` is a web dashboard over the same data: a tile map of the states coloured by
the chosen metric, a ranking, the monthly trend, parent-company share, an operator table for
any state you click, auto-written data notes and the full source list. Every figure links to
the regulator document it came from.

- Controls: vertical (online sports / online casino), metric (GGR, handle, hold, NGR, promos,
  tax) and month. Click a state, or link straight to one with `#st-mi`.
- `run.py` rewrites `site/data.json` on every run (`python build_site.py` does it alone).
- **No hosting needed:** `state_gaming_dashboard.html` is the same page with the data built in.
  Download it and double-click; it opens in any browser, offline.
- **Website (passcode):** `docs/state-lt84go1aygvj/` at the repository root holds the GitHub
  Pages copy (Settings > Pages: branch `main`, folder `/docs`), at
  https://yager2.github.io/sports-volume/state-lt84go1aygvj/ . See "Passcode" below.
- To view the `site` folder locally: `python -m http.server -d site`, then open http://localhost:8000.

## Passcode

The Pages copy sits in a hard-to-guess folder, is marked `noindex`, and its data
(`data.enc.json`, plus the workbook and CSV downloads as `*.enc`) is encrypted (AES-256-GCM,
key from PBKDF2-SHA256 with 600,000 rounds) with the passcode in the `NY_DASH_PASSWORD`
repository secret, the same one as the NY weekly page (`tracker/pagecrypt.py`). The build never
writes the Pages data unencrypted; without the secret it skips it. Visitors type the passcode
once per browser; the page checks for new data every 10 minutes and reloads itself.
The US revenue model page (`docs/usrev-dcd0uqctkgth/`, built by `us-revenue/build_page.py`)
works the same way.

To change the passcode: update `NY_DASH_PASSWORD`, then run `state-gaming` (Actions >
state-gaming > Run workflow) and `ny-weekly`. Browsers holding the old passcode are asked
for the new one.

Note: the repo is public. The folder names, the page code, and this tracker's raw outputs
(`data/all_states_long.csv`, `site/data.json`, `state_gaming_tracker.xlsx`,
`state_gaming_dashboard.html`) are visible on GitHub. The passcode protects the website copy.

## Coverage

Every state has an update mode (shown as a chip on the dashboard's coverage table, a dot on the
map, and the Status column of the workbook's Sources sheet):

- **Automatic (24)**: CT, DC, DE, IA, IL, IN, LA, MA, MD, MI, MT, NC, NH, NJ, NV, NY, OH, OR, PA, RI, VA, VT, WV, WY.
  (NV: online = the Gaming Control Board's "Sports - Mobile" line; handle derived as win / win %.
  OH: the Commission's yearly workbook, now on dam.assets.ohio.gov.)
  Read from the regulator's own files on every scheduled run (4 times each weekday).
- **Secondary fallback (1)**: TN (tn.gov refuses automated downloads). Each run tries the regulator
  first; months it cannot fetch take handle from Covers.com, labelled `SECONDARY:`, and are replaced by
  the regulator's figure once it can be fetched. Stored regulator months are kept. (OH also falls back to
  Covers if its file server fails, but normally reads the Commission's own workbook.)
- **Secondary source (6)**: AZ, CO, KS, KY, ME, MO. AZ, CO, KS, ME and MO refuse automated requests
  (a firewall / bot challenge) and KY publishes only a Tableau dashboard with downloads switched off, so
  monthly handle and gross revenue come from Covers.com's betting revenue tracker
  (<https://www.covers.com/betting/betting-revenue-tracker>), which compiles the regulators' reports.
  Covers changed method in September 2025: figures are online + retail combined up to August 2025
  (marked `*`) and online only from September 2025 (checked against IA, IN, LA, NH, PA, RI, WV). Labelled `SECONDARY:` in the data, and were typically
  within 1-5% of official figures in a cross-check of 17 states downloaded directly. Official figures
  typed in by hand replace the Covers figure month by month: by app in `data/manual/apps/<st>.csv`
  (KY, AZ, KS, ME, MO; a complete month also joins market share) or as totals in `data/manual/<st>.csv`.
  See `data/manual/README.md`.
- **No usable public data (7)**: AR (combined casino + sports tax only), FL, ND, NE, NM, WA, WI

The scrapers identify themselves honestly (`User-Agent: state-gaming-tracker/1.0`) and do not try to
get past bot protection.

Weekly-only states (MT, and the newest months of WV and NY) are turned into calendar months by splitting each
week evenly over its days (`tracker/weekly.py`); a month with missing days is scaled up and marked
ESTIMATE. NY's weekly figures come from `ny-weekly/data/ny_weekly.csv` (kept up to date by the
ny-weekly workflow) and fill each operator's months until the Commission's monthly report replaces
them; back-tested on Jan 2025 to Nov 2026, handle was within ~1% of the monthly report and GGR ~3-4%.
Tennessee's online GGR (it publishes handle only) is estimated from the other states'
pooled hold (`tracker/estimates.py`). Every estimate is labelled as such in the data and dashboard.

Full detail, with links, is in [SOURCES.md](SOURCES.md).

## Company (operator) breakdown

Regulators report operators at different levels, which decides what can be rolled up by company:

| Level reported | States | In company totals? |
|---|---|---|
| Brand / app | IN (skin), MI (platform provider), NJ (brand; online sports from Dec 2025, iGaming from Jan 2025), OH (proprietor - brand) | yes |
| Operating company | IA (entity; brand from the [IRGC licensee list](https://irgc.iowa.gov/licensing-information/sports-wagering)) | yes |
| Licensee with one app each | CT (DraftKings, FanDuel, Fanatics) | yes |
| Casino licensee only | PA, IL, MD | yes - app per licensee from the owner's mapping in `data/operator_map_overrides.csv`; PA's Penn National iGaming licence split 30/50/15/5% (BetMGM/DraftKings/Fanatics/theScore) by assumption |
| State-run | DE, RI | no |

The mapping lives in `tracker/operators.py`. If you know how a PA or IL licensee's revenue
splits, add a row to `data/operator_map_overrides.csv` (state, reported_name, brand, parent,
basis); it overrides the built-in rules on the next build.

## Definitions used

| Column | Meaning |
|---|---|
| handle | Amount wagered, as the state defines it |
| ggr | Handle minus payouts (before promo deductions) |
| promo | Promotional credits / free bets the state reports (deducted or not) |
| ngr | Revenue after the state's allowed deductions, usually the taxable base |
| tax | State tax / revenue share for the month |

When a state does not publish a figure directly but publishes its parts, the value is
**derived**, and its label in the Data sheet starts with `DERIVED:` and gives the formula
(e.g. Michigan promo = gross receipts - adjusted gross receipts).

## Running it

```bash
sudo apt-get install poppler-utils tesseract-ocr     # pdftotext; OCR for WV's scanned statements
pip install -r requirements.txt
python run.py                 # all states, then rebuild the workbook
python run.py pa nj           # just some states
python run.py --no-excel      # data only
```

Results: `data/states/<st>.csv` (one per state, merged so history is kept),
`data/all_states_long.csv`, `data/run_log.txt`, `SOURCES.md`, `state_gaming_tracker.xlsx`.
Downloads are cached in `.cache/`. `START_PERIOD` (default `2024-01`) sets the earliest month.

`.github/workflows/state_gaming.yml` (at the repository root, so GitHub runs it) does all of
this 4 times each weekday (Mon–Fri at 6am, 9am, noon and 3pm New York time) on GitHub Actions once it is on `main`, and commits the new data, workbook
and dashboard, which refreshes the GitHub Pages site.

## Adding a state

Write `tracker/states/<st>.py` with `STATE = "XX"` and a `scrape()` that returns `Row`s
(see `tracker/common.py`), then set its status to `automated` in `tracker/sources.py`.
