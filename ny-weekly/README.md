# NY weekly mobile sports betting

Live page: `docs/ny/` on GitHub Pages (`<pages-url>/ny/`).

![preview](preview.png)

**Source:** NY State Gaming Commission, <https://gaming.ny.gov/revenue-reports> →
"Mobile Sports Wagering Weekly Reports". One Excel workbook per operator plus a
statewide one (e.g. `/fanduel-weekly-report-excel`, which redirects to
`/system/files/documents/<yyyy>/<mm>/weekly-mobile-sports-wagering-report-fanduel.xlsx`).
Columns: Week-Ending (Sunday) | Handle | GGR. History back to week ending 9 Jan 2022.
Operator rows add up to the statewide file for every week (checked on each build).

**How it updates:** `.github/workflows/ny_weekly.yml` runs around the clock. Every
minute it checks each operator file that is still missing the newest week (HEAD
requests with a cache-busting query, since the site's Cloudflare cache holds the links
15 min and the files up to a day). When a file changes it re-downloads it, rewrites
`docs/ny/data.json` and pushes; Pages republishes in ~1 minute, and the page re-reads
`data.json` every minute. Once every operator has the week, nothing is fetched until
the next week ends (Sunday midnight CT). GitHub stops a job after 6 hours, so each run
watches ~5h35m and then starts the next one (about a minute's gap); an hourly schedule
restarts the relay if it ever breaks. To switch it off: Actions → ny-weekly → ⋯ →
Disable workflow.

| file | what |
|---|---|
| `ny_weekly.py build` | download everything, rebuild data |
| `ny_weekly.py watch [--minutes N] [--push]` | check every minute for N minutes |
| `data/ny_weekly.csv` | week_end, operator, handle, ggr |
| `data/state.json` | last file seen per operator + when each week was picked up |

Definitions: hold = GGR / handle. "LY" = the week ending 364 days earlier (same
weekday alignment). Index = this week / LY week × 100. Share = operator / statewide.
Mobile only; retail sportsbooks are inside each casino's report.

## Alerts (phone push + email)

When the statewide figure for the new week lands, the watcher sends one alert:
headline numbers, every operator's handle / y/y / share / GGR / hold, and the page link.
Set these as repository secrets (Settings → Secrets and variables → Actions →
New repository secret). Any channel without its secrets is skipped.

| secret | value |
|---|---|
| `NTFY_TOPIC` | a long random topic name; subscribe to it in the ntfy app (iOS/Android, free, no account) |
| `GMAIL_USER` | the Gmail address that sends the alert |
| `GMAIL_APP_PASSWORD` | a Gmail app password (Google Account → Security → 2-Step Verification → App passwords) |
| `NOTIFY_EMAIL_TO` | optional: where to send it (defaults to `GMAIL_USER`); comma-separate several |

Check it: Actions → **ny-weekly-test-alert** → Run workflow sends a `[TEST]` alert
for the latest week. GitHub also emails the repo owner if a watcher run fails.
