# NY weekly mobile sports betting

Live page: `docs/ny/` on GitHub Pages (`<pages-url>/ny/`).

![preview](preview.png)

**Source:** NY State Gaming Commission, <https://gaming.ny.gov/revenue-reports> →
"Mobile Sports Wagering Weekly Reports". One Excel workbook per operator plus a
statewide one (e.g. `/fanduel-weekly-report-excel`, which redirects to
`/system/files/documents/<yyyy>/<mm>/weekly-mobile-sports-wagering-report-fanduel.xlsx`).
Columns: Week-Ending (Sunday) | Handle | GGR. History back to week ending 9 Jan 2022.
Operator rows add up to the statewide file for every week (checked on each build).

**How it updates:** `.github/workflows/ny_weekly.yml` starts Wednesday and runs a relay
of jobs until the week is in or Friday midnight CT. In NY's Thu/Fri 6am-6pm CT window
it checks every file once a minute (HEAD requests with a cache-busting query, since
the site's Cloudflare cache holds the links 15 min and the files up to a day). When a
file changes it re-downloads it, rewrites `docs/ny/data.json` and pushes; Pages
republishes in ~1 minute. The page re-reads `data.json` every minute in the window.

| file | what |
|---|---|
| `ny_weekly.py build` | download everything, rebuild data |
| `ny_weekly.py watch [--week YYYY-MM-DD] [--push]` | poll until the week is in |
| `data/ny_weekly.csv` | week_end, operator, handle, ggr |
| `data/state.json` | last file seen per operator + when each week was picked up |

Definitions: hold = GGR / handle. "LY" = the week ending 364 days earlier (same
weekday alignment). Index = this week / LY week × 100. Share = operator / statewide.
Mobile only; retail sportsbooks are inside each casino's report.
