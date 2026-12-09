"""New York weekly mobile sports wagering: fetch, build, and watch for new weeks.

Source: NY State Gaming Commission, https://gaming.ny.gov/revenue-reports
("Mobile Sports Wagering Weekly Reports"). One Excel workbook per operator plus
a statewide one; one sheet per fiscal year (April-March); rows are
Week-Ending (Sunday) | Handle | GGR.

Links such as /fanduel-weekly-report-excel answer with a 301 to
/system/files/documents/<yyyy>/<mm>/weekly-mobile-sports-wagering-report-<op>.xlsx.
Both the redirect (max-age=900) and the file (s-maxage=86400) sit behind
Cloudflare, so every request carries a throw-away query string: that skips the
cache and sees a new upload the minute it lands.

    python ny_weekly.py build            # download everything, write data + page data
    python ny_weekly.py watch --minutes 340 [--push]
        Poll for the newest week (Thu/Fri 6am-6pm CT once a minute, otherwise
        every 15 minutes). Rebuild and, with --push, commit + push the moment
        any file changes. Exits 0 when the statewide file and every active
        operator have the week; prints done=true/false for GitHub Actions.
"""
import argparse
import csv
import io
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSV_OUT = os.path.join(HERE, "data", "ny_weekly.csv")
STATE = os.path.join(HERE, "data", "state.json")
DOCS = os.path.join(ROOT, "docs", "ny")
CT = ZoneInfo("America/Chicago")
BASE = "https://gaming.ny.gov/"
PAGE = "https://gaming.ny.gov/revenue-reports"
UA = "Mozilla/5.0 (compatible; weekly-report-check)"

# operator name -> (link slug on the revenue-reports page, note)
FILES = {
    "Statewide": ("statewide-sports-wagering", ""),
    "FanDuel": ("fanduel", ""),
    "DraftKings": ("draftkings-sport-book", ""),
    "Fanatics": ("fanatics", "Fanatics took over the PointsBet licence (Apr 2024)"),
    "BetMGM": ("betmgm", ""),
    "Caesars": ("caesars-sport-book", ""),
    "BetRivers": ("rush-street-interactive", "Rush Street Interactive"),
    "theScore Bet": ("wynn-interactive", "Penn's licence: WynnBET until Jul 2024, ESPN BET Sep 2024 - 2025, then theScore Bet"),
    "Bally Bet": ("ballybet", ""),
    "Resorts World Bet": ("resorts-world-bet", "Stopped reporting after week ending 22 Mar 2026"),
}

WINDOW_DAYS = (3, 4)            # Thursday, Friday
WINDOW = ((5, 45), (18, 30))    # Central time, a little either side of 6am-6pm


# ---------------------------------------------------------------- fetching
def _req(url, method="GET"):
    sep = "&" if "?" in url else "?"
    url = f"{url}{sep}cb={int(time.time() * 1000)}"
    return urllib.request.Request(url, method=method, headers={"User-Agent": UA, "Cache-Control": "no-cache"})


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def locate(slug):
    """(file url, last-modified) for an operator's weekly Excel link - two tiny requests."""
    loc = f"{BASE}{slug}-weekly-report-excel"
    for _ in range(5):      # theScore's link redirects twice (via its old WynnBET slug)
        try:
            r = _opener.open(_req(loc, "HEAD"), timeout=30)
            return loc, r.headers.get("Last-Modified", "")
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 303, 307, 308):
                raise
            loc = e.headers["Location"]
            if loc.startswith("/"):
                loc = BASE.rstrip("/") + loc
            loc = loc.split("?")[0]
    raise RuntimeError(f"too many redirects for {slug}")


def download(url):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(_req(url), timeout=60) as r:
                return r.read()
        except Exception:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))


def parse(body):
    """{week_end date: [handle, ggr]} - weeks repeated across sheets are summed
    (theScore's file has a WynnBET sheet and an ESPN BET sheet for the same FY,
    each zero where the other brand was live)."""
    wb = openpyxl.load_workbook(io.BytesIO(body), data_only=True, read_only=True)
    out = defaultdict(lambda: [0.0, 0.0])
    for ws in wb.worksheets:
        for r in ws.iter_rows(values_only=True):
            c = [x for x in r if x not in (None, "")]
            if len(c) >= 3 and isinstance(c[0], datetime) and isinstance(c[1], (int, float)) and isinstance(c[2], (int, float)):
                d = c[0].date()
                out[d][0] += float(c[1])
                out[d][1] += float(c[2])
    return dict(out)


# ---------------------------------------------------------------- state + data
def load_state():
    if os.path.exists(STATE):
        with open(STATE) as f:
            return json.load(f)
    return {"files": {}, "releases": {}}


def save_state(st):
    with open(STATE, "w") as f:
        json.dump(st, f, indent=1, sort_keys=True)


def load_rows():
    rows = {}
    if os.path.exists(CSV_OUT):
        with open(CSV_OUT) as f:
            for r in csv.DictReader(f):
                rows[(r["operator"], r["week_end"])] = (float(r["handle"]), float(r["ggr"]))
    return rows


def write_rows(rows):
    os.makedirs(os.path.dirname(CSV_OUT), exist_ok=True)
    with open(CSV_OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["week_end", "operator", "handle", "ggr"])
        for (op, wk), (h, g) in sorted(rows.items(), key=lambda kv: (kv[0][1], list(FILES).index(kv[0][0]))):
            w.writerow([wk, op, f"{h:.2f}", f"{g:.2f}"])


def target_week(today=None):
    """The most recent finished Sunday-ending week."""
    t = today or datetime.now(CT).date()
    return t - timedelta(days=((t.weekday() + 1) % 7) or 7)


def active_ops(rows, week):
    prev = (week - timedelta(days=7)).isoformat()
    return [op for op in FILES if op == "Statewide" or rows.get((op, prev), (0, 0))[0] > 0]


def have(rows, op, week):
    return (op, week.isoformat()) in rows


def write_page_data(rows, st):
    ops = [op for op in FILES]
    weeks = sorted({wk for (_, wk) in rows})
    series = {}
    for op in ops:
        h = [rows.get((op, wk), (None, None))[0] for wk in weeks]
        g = [rows.get((op, wk), (None, None))[1] for wk in weeks]
        if any(v for v in h if v):
            series[op] = {"handle": [None if v is None else round(v) for v in h],
                          "ggr": [None if v is None else round(v) for v in g]}
    links = {op: f["url"] for op, f in st["files"].items() if f.get("url")}
    data = {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_page": PAGE,
        "weeks": weeks,
        "operators": [op for op in ops if op in series],
        "notes": {op: FILES[op][1] for op in ops if FILES[op][1]},
        "links": links,
        "files": {op: f.get("last_modified") for op, f in st["files"].items()},
        "releases": st.get("releases", {}),
        "series": series,
        "schedule": "Thursdays and Fridays, 6am-6pm CT",
    }
    os.makedirs(DOCS, exist_ok=True)
    with open(os.path.join(DOCS, "data.json"), "w") as f:
        json.dump(data, f, separators=(",", ":"))


def poll(rows, st, ops, force=False):
    """Check each operator's file; download + parse any that changed.
    Returns the operators whose numbers changed."""
    changed = []
    for op in ops:
        slug = FILES[op][0]
        try:
            url, lm = locate(slug)
        except Exception as e:
            print(f"  {op}: locate failed ({e})", flush=True)
            continue
        key = f"{url}|{lm}"
        prev = st["files"].get(op, {})
        if not force and prev.get("key") == key:
            continue
        try:
            got = parse(download(url))
        except Exception as e:
            print(f"  {op}: download/parse failed ({e})", flush=True)
            continue
        new = {(op, d.isoformat()): (round(v[0], 2), round(v[1], 2)) for d, v in got.items()}
        old = {k: v for k, v in rows.items() if k[0] == op}
        if new != old:
            for k in old:
                rows.pop(k, None)
            rows.update(new)
            changed.append(op)
        latest = max(got) if got else None
        st["files"][op] = {"key": key, "url": url, "last_modified": lm,
                           "latest_week": latest.isoformat() if latest else None}
        print(f"  {op}: {url.rsplit('/', 1)[-1]}  modified {lm}  latest week {latest}"
              f"{'  CHANGED' if op in changed else ''}", flush=True)
    return changed


def note_release(rows, st, week, changed):
    """Record when each operator's newest week was first seen (and its file time)."""
    wk = week.isoformat()
    rel = st["releases"].setdefault(wk, {})
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for op in changed:
        if have(rows, op, week) and op not in rel:
            rel[op] = {"seen_utc": now, "file_modified": st["files"][op]["last_modified"]}


def git_push(msg):
    def run(*a):
        return subprocess.run(a, cwd=ROOT, capture_output=True, text=True)
    run("git", "add", "ny-weekly/data", "docs/ny")
    if run("git", "diff", "--cached", "--quiet").returncode == 0:
        return
    run("git", "commit", "-m", msg)
    for attempt in range(5):
        run("git", "fetch", "origin", "main")
        if run("git", "rebase", "origin/main").returncode != 0:
            run("git", "rebase", "--abort")
            print("::warning::rebase conflict, retrying", flush=True)
        elif run("git", "push", "origin", "HEAD:main").returncode == 0:
            print(f"pushed: {msg}", flush=True)
            return
        time.sleep(3 * (attempt + 1))
    print("::error::push failed", flush=True)


# ---------------------------------------------------------------- commands
def build(push=False):
    st, rows = load_state(), {}
    poll(rows, st, list(FILES), force=True)
    write_rows(rows)
    save_state(st)
    write_page_data(rows, st)
    check(rows)
    if push:
        git_push(f"NY weekly: full rebuild {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")


def check(rows):
    """Operators should add up to the statewide figure."""
    by = defaultdict(lambda: [0.0, 0.0])
    for (op, wk), (h, g) in rows.items():
        if op != "Statewide":
            by[wk][0] += h
            by[wk][1] += g
    bad = 0
    for wk, (h, g) in sorted(by.items()):
        s = rows.get(("Statewide", wk))
        if s and abs(s[0] - h) > max(1000, 0.001 * s[0]):
            bad += 1
            print(f"  check: {wk} operators sum {h:,.0f} vs statewide {s[0]:,.0f}")
    print(f"check: {len(by)} weeks, {bad} where operator handle != statewide", flush=True)


def in_window(now):
    if now.weekday() not in WINDOW_DAYS:
        return False
    hm = (now.hour, now.minute)
    return WINDOW[0] <= hm <= WINDOW[1]


def watch(minutes, push, week=None):
    st, rows = load_state(), load_rows()
    week = week or target_week()
    # Give up for the week at midnight CT going into Saturday (Sunday week-end + 6 days).
    give_up = datetime(week.year, week.month, week.day, tzinfo=CT) + timedelta(days=6)
    stop = min(time.time() + minutes * 60, give_up.timestamp())
    print(f"watching for week ending {week} until {datetime.fromtimestamp(stop, CT):%a %H:%M} CT", flush=True)
    done = False
    while True:
        ops = active_ops(rows, week)
        missing = [op for op in ops if not have(rows, op, week)]
        if not missing:
            done = True
            print(f"week ending {week}: statewide + {len(ops) - 1} operators all in", flush=True)
            break
        now = datetime.now(CT)
        print(f"{now:%a %H:%M:%S} CT  waiting on: {', '.join(missing)}", flush=True)
        changed = poll(rows, st, missing)
        if changed:
            note_release(rows, st, week, changed)
            write_rows(rows)
            save_state(st)
            write_page_data(rows, st)
            if push:
                got = [op for op in changed if have(rows, op, week)]
                git_push(f"NY weekly: week ending {week} - {', '.join(got or changed)}")
            continue
        wait = 60 if in_window(now) else 900
        if time.time() + wait > stop:
            if stop - time.time() > 5:
                time.sleep(stop - time.time())
                continue
            break
        time.sleep(wait)
    over = time.time() >= give_up.timestamp() - 60
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"done={'true' if done else 'false'}\nover={'true' if over else 'false'}\nweek={week}\n")
    print(f"done={'true' if done else 'false'}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "watch", "page"])
    ap.add_argument("--minutes", type=float, default=340)
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--week", help="week-ending date to wait for (default: last Sunday)")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.push)
    elif a.cmd == "page":
        write_page_data(load_rows(), load_state())
    else:
        watch(a.minutes, a.push, date.fromisoformat(a.week) if a.week else None)


if __name__ == "__main__":
    sys.exit(main())
