# NY weekly mobile sports betting

Live page: `docs/ny-bqypxs9jzbil/` on GitHub Pages (`<pages-url>/ny-bqypxs9jzbil/`), passcode-protected (see below).

![preview](preview.png)

**Source:** NY State Gaming Commission, <https://gaming.ny.gov/revenue-reports> →
"Mobile Sports Wagering Weekly Reports". One Excel workbook per operator plus a
statewide one (e.g. `/fanduel-weekly-report-excel`, which redirects to
`/system/files/documents/<yyyy>/<mm>/weekly-mobile-sports-wagering-report-fanduel.xlsx`).
Columns: Week-Ending (Sunday) | Handle | GGR. History back to week ending 9 Jan 2022.
Operator rows add up to the statewide file for every week (checked on each build).

**How it updates:** `.github/workflows/ny_weekly.yml` watches **Wednesday to Friday,
5am-7pm CT** (NY posts the prior week Wed-Fri, 6am-6pm CT). In that window it checks
once a minute every operator file still missing the newest week (HEAD requests with a
cache-busting query, since the site's Cloudflare cache holds the links 15 min and the
files up to a day); the first minute of each run re-downloads every file, which also
picks up revised or late weeks. When a file changes it rewrites the dashboard's encrypted data file and
pushes; Pages republishes in ~1 minute. Outside the window it makes no requests.

GitHub stops a job after 6 hours, so each run lasts ~5h35m and starts the next (about a
minute's gap), from Tuesday (idle until Wednesday 5am) to Friday 7pm CT. Tuesday's
schedule starts the week, with backups because GitHub often starts schedules late. To
switch it off: Actions → ny-weekly → ⋯ → Disable workflow.

**Gaps:** a report posted Saturday-Tuesday (e.g. a holiday week) is picked up, and
alerted, the next Wednesday at 5am CT.

| file | what |
|---|---|
| `ny_weekly.py build` | download everything, rebuild data |
| `ny_weekly.py watch [--minutes N] [--push]` | check every minute for N minutes |
| `data/ny_weekly.csv` | week_end, operator, handle, ggr |
| `data/state.json` | last file seen per operator + when each week was picked up |

Definitions: hold = GGR / handle. "LY" = the week ending 364 days earlier (same
weekday alignment). Index = this week / LY week × 100. Share = operator / statewide.
Mobile only; retail sportsbooks are inside each casino's report.

## Passcode

The page sits in a hard-to-guess folder, is marked `noindex`, and its data file
(`data.enc.json`) is encrypted (AES-256-GCM, key from PBKDF2-SHA256 with 600,000
rounds) with the passcode saved in the `NY_DASH_PASSWORD` repository secret. The
watcher never writes the data unencrypted; without the secret it skips the page.
Visitors type the passcode once per browser.

To change the passcode: update the `NY_DASH_PASSWORD` secret (it also protects the state
tracker and US revenue pages: run `state-gaming` too), then start the
`ny-weekly` workflow (Actions > ny-weekly > Run workflow). Its first step re-encrypts
the data, and browsers holding the old passcode are asked for the new one.

Note: the repo is public, so the folder name and the raw CSV (`ny-weekly/data/`, public
NY data) are visible on GitHub. The passcode protects the dashboard itself.

## Wrong files from NY

NY's links sometimes point at the wrong report (theScore's link served the statewide
file; on Dec 24, 2026 the statewide link served the retail casino report). The
watcher rejects a file whose name marks another report (commercial / casino / video
gaming / monthly), that would change 3+ weeks already on file by over 1%, or (for an
operator) that equals the statewide figures. It keeps the history, sends a one-time
alert, and fills the gap: a missing operator = statewide minus the others; a missing
statewide = the sum of the operators. Placeholder rows ($0 weeks NY adds for the rest
of the fiscal year, or weeks that haven't ended) are ignored.

## Alerts (phone push + email)

Two alerts a week: a heads-up titled "NEW YORK IS OUT" when the first operator's file for the new week appears
(that operator's handle, GGR and hold), then the full summary when the statewide figure
lands (headline numbers, Kalshi hold, every operator's handle / y/y / share / GGR / hold,
and the page link). If the statewide file is already in when NY first posts, only the
summary is sent.
Set these as repository secrets (Settings → Secrets and variables → Actions →
New repository secret). Any channel without its secrets is skipped.

| secret | value |
|---|---|
| `NTFY_TOPIC` | a long random topic name; subscribe to it in the ntfy app (iOS/Android, free, no account) |
| `GMAIL_USER` | the Gmail address that sends the alert |
| `GMAIL_APP_PASSWORD` | a Gmail app password (Google Account → Security → 2-Step Verification → App passwords) |
| `NOTIFY_EMAIL_TO` | optional: where to send it (defaults to `GMAIL_USER`); comma-separate several |

## Watchdog (alerts if the watcher itself stops)

The watcher already alerts you (push + email) if NY's site can't be read for 15
minutes in a row, and pushes a note to your phone if an alert email fails. To also
be told if the watcher stops running, use healthchecks.io (free): it expects a ping
every minute in the window and emails you if they stop for 20 minutes.

1. Sign up at <https://healthchecks.io> and click **Add Check**.
2. Schedule: **Cron**, expression `* 5-18 * * 3-5`, time zone `America/Chicago`,
   grace time **20 minutes**. Save.
3. Copy the check's ping URL (`https://hc-ping.com/...`) into a repository secret
   named `HEALTHCHECK_URL`.
4. Optional: Integrations → add **ntfy** with the same topic to get it on your phone.

Check it: Actions → **ny-weekly-test-alert** → Run workflow sends a `[TEST]` alert
for the latest week. GitHub also emails the repo owner if a watcher run fails.
