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
    python ny_weekly.py watch --minutes 335 [--push]
        Wed-Fri 5am-7pm CT: check every operator still missing the newest week once
        a minute (idle, no requests, outside that window). Rebuild and, with --push,
        commit + push the moment any file changes; alert (push + email) once the
        statewide figure for a week is in.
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
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import smtplib
from email.message import EmailMessage

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CSV_OUT = os.path.join(HERE, "data", "ny_weekly.csv")
STATE = os.path.join(HERE, "data", "state.json")
# The dashboard lives in a hard-to-guess folder and its data is encrypted with the
# passcode in the NY_DASH_PASSWORD secret (the page asks for it once per browser).
PAGE_DIR = "ny-bqypxs9jzbil"
DOCS = os.path.join(ROOT, "docs", PAGE_DIR)
DATA_FILE = "data.enc.json"
KDF_ITERATIONS = 600_000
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
    return drop_placeholders(dict(out))


def drop_placeholders(weeks):
    """{week: (handle, ggr)} without NY's placeholder rows: weeks that haven't ended
    yet, and recent $0/$0 weeks after the last real one (NY's files can carry zero
    rows for the rest of the fiscal year, e.g. the statewide file of Dec 24, 2026).
    Older zero weeks are real (an operator that paused or left, e.g. Resorts World
    Bet from mid-2025) and are kept."""
    today = datetime.now(CT).date()
    key = lambda d: d if isinstance(d, date) else date.fromisoformat(d)
    real = [key(d) for d, v in weeks.items() if v[0] or v[1]]
    last = max(real) if real else date.min
    recent = today - timedelta(days=60)
    return {d: v for d, v in weeks.items()
            if key(d) <= today and (v[0] or v[1] or key(d) < last or key(d) < recent)}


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
    clean = {}
    for op in {op for (op, _) in rows}:
        keep = drop_placeholders({wk: v for (o, wk), v in rows.items() if o == op})
        clean.update({(op, wk): v for wk, v in keep.items()})
    return clean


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


# Kalshi taker hold by NY week (Sunday-ending), from the repo's Kalshi hold tracker
# (sports_hold_report.py -> all_sports_hold_weekly.csv; method in NFL_HOLD_METHODOLOGY.md).
KALSHI_CSV = os.path.join(ROOT, "all_sports_hold_weekly.csv")
KALSHI_COLS = {   # key in data.json -> CSV column
    "incl_parlays": "all_with_parlays_hold",
    "straight": "all_hold",
    "parlays": "parlay_hold",
    "nfl": "nfl_hold",
}


def load_kalshi():
    """{week_end: {key: hold}} for finished weeks only."""
    if not os.path.exists(KALSHI_CSV):
        return {}
    last = target_week().isoformat()
    out = {}
    with open(KALSHI_CSV) as f:
        for r in csv.DictReader(f):
            wk = r.get("week_ending", "")
            if not wk or wk > last:
                continue
            v = {k: float(r[c]) for k, c in KALSHI_COLS.items() if r.get(c) not in (None, "")}
            if r.get("all_taker_dollars"):
                v["dollars"] = round(float(r["all_taker_dollars"]) + float(r.get("parlay_stakes") or 0))
            if v:
                out[wk] = v
    return out


def write_page_data(rows, st):
    derived = derived_rows(rows)
    rows = {**rows, **derived}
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
        "schedule": "Wednesday to Friday, 6am-6pm CT",
        "kalshi": load_kalshi(),
        "derived": {op: sorted(wk for (o, wk) in derived if o == op) for op in {o for (o, _) in derived}},
        "rejected": {op: f.get("rejected") for op, f in st["files"].items() if f.get("rejected")},
    }
    write_encrypted(data)


def write_encrypted(data):
    """Encrypt the page data (AES-256-GCM, key = PBKDF2-SHA256 of the passcode) into
    DATA_FILE. Never writes the data unencrypted. Rewrites only when the content
    (ignoring the timestamp) or the passcode changed, so idle runs make no commits."""
    import base64, hashlib, hmac
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    pw = os.environ.get("NY_DASH_PASSWORD", "")
    if not pw:
        print("::warning::NY_DASH_PASSWORD is not set: dashboard data not written", flush=True)
        return False
    path = os.path.join(DOCS, DATA_FILE)
    try:
        with open(path) as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    def derive(salt):
        key = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, KDF_ITERATIONS, 32)
        return key, hmac.new(key, b"passcode-check", hashlib.sha256).hexdigest()
    salt = base64.b64decode(old["salt"]) if old.get("salt") else os.urandom(16)
    key, check = derive(salt)
    same_pw = old.get("check") == check
    if not same_pw:   # first write or a new passcode: fresh salt
        salt = os.urandom(16)
        key, check = derive(salt)
    body = {k: v for k, v in data.items() if k != "generated_utc"}
    fp = hmac.new(key, json.dumps(body, sort_keys=True).encode(), hashlib.sha256).hexdigest()
    if same_pw and old.get("fp") == fp:
        return False
    iv = os.urandom(12)
    ct = AESGCM(key).encrypt(iv, json.dumps(data, separators=(",", ":")).encode(), None)
    b64 = lambda b: base64.b64encode(b).decode()
    os.makedirs(DOCS, exist_ok=True)
    with open(path, "w") as f:
        json.dump({"v": 1, "kdf": "PBKDF2-SHA256", "iterations": KDF_ITERATIONS, "salt": b64(salt),
                   "iv": b64(iv), "ct": b64(ct), "check": check, "fp": fp}, f)
    return True


def wrong_file(op, url, new, rows):
    """Why a file can't be the right one for `op` (or None). NY has linked an
    operator's report to a copy of the statewide report (theScore Bet, Dec 2026)
    and the statewide mobile report to the retail casino report (Dec 24, 2026)."""
    name = urllib.parse.unquote(url).lower()
    if any(w in name for w in ("commercial", "casino", "video gaming", "monthly")):
        return "NY's link points to a different report: " + url.rsplit("/", 1)[-1]
    # a real update adds a week and may revise one or two; it doesn't rewrite history
    rewritten = sum(1 for k, v in new.items() if k in rows and rows[k][0] > 0
                    and abs(v[0] - rows[k][0]) > max(1000, 0.01 * rows[k][0]))
    if rewritten >= 3:
        return f"it would change {rewritten} weeks already on file by more than 1%"
    if op == "Statewide":
        return None
    if "statewide" in name:
        return "NY's link for this operator points to a statewide file"
    same = sum(1 for (o, wk), v in new.items()
               if ("Statewide", wk) in rows and v[0] and abs(v[0] - rows[("Statewide", wk)][0]) < 1)
    if same >= 2:
        return f"its figures equal the statewide totals ({same} weeks)"
    return None


def derived_rows(rows):
    """Fill an operator's missing week as statewide minus every other operator, when the
    statewide figure and all the other operators expected that week are in. Operators add up
    to the statewide file exactly in every week NY has published, so this is the operator's
    figure. Returns {(op, week): (handle, ggr)}."""
    out = {}
    for (o, wk), (sh, sg) in rows.items():
        if o != "Statewide":
            continue
        week = date.fromisoformat(wk)
        expected = [op for op in active_ops(rows, week) if op != "Statewide"]
        missing = [op for op in expected if (op, wk) not in rows]
        if len(missing) != 1:
            continue
        others = [rows[(op, wk)] for op in FILES if op not in ("Statewide", missing[0]) and (op, wk) in rows]
        out[(missing[0], wk)] = (round(sh - sum(v[0] for v in others), 2), round(sg - sum(v[1] for v in others), 2))
    return out


def with_derived(rows):
    return {**rows, **derived_rows(rows)}


def sum_mismatch(rows, week):
    """Operators (as published) vs the statewide figure for one week; text if they disagree."""
    wk = week.isoformat()
    s = rows.get(("Statewide", wk))
    ops = [op for op in active_ops(rows, week) if op != "Statewide"]
    if not s or any((op, wk) not in rows for op in ops):
        return None
    h = sum(rows[(op, wk)][0] for op in ops)
    if abs(h - s[0]) > max(1000, 0.001 * s[0]):
        return f"operators add up to ${h:,.0f} but the statewide handle is ${s[0]:,.0f}"
    return None


def poll(rows, st, ops, force=False):
    """Check each operator's file; download + parse any that changed.
    Returns the operators whose numbers changed."""
    changed, poll.failed, poll.rejected = [], [], []
    for op in ops:
        slug = FILES[op][0]
        try:
            url, lm = locate(slug)
        except Exception as e:
            print(f"  {op}: locate failed ({e})", flush=True)
            poll.failed.append(op)
            continue
        key = f"{url}|{lm}"
        prev = st["files"].get(op, {})
        if not force and prev.get("key") == key:
            continue
        try:
            got = parse(download(url))
        except Exception as e:
            print(f"  {op}: download/parse failed ({e})", flush=True)
            poll.failed.append(op)
            continue
        new = {(op, d.isoformat()): (round(v[0], 2), round(v[1], 2)) for d, v in got.items()}
        why = wrong_file(op, url, new, rows)
        if why:
            # Keep this operator's existing history; remember the file so it isn't re-downloaded
            # every minute, and keep checking the link for NY's fix.
            st["files"][op] = {"key": key, "url": url, "last_modified": lm, "rejected": why}
            poll.rejected.append((op, why, url))
            print(f"  {op}: REJECTED {url.rsplit('/', 1)[-1]} ({why})", flush=True)
            continue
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
    run("git", "add", "-A", "ny-weekly/data", "docs/" + PAGE_DIR)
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


# ---------------------------------------------------------------- alerts
PAGE_URL = os.environ.get("NY_PAGE_URL", f"https://yager2.github.io/sports-volume/{PAGE_DIR}/")


def summary(rows, week):
    """Headline + plain-text body for a finished week."""
    derived = derived_rows(rows)
    rows = {**rows, **derived}
    wk, lw = week.isoformat(), (week - timedelta(days=364)).isoformat()
    g = lambda op, w: rows.get((op, w))
    def yoy(a, b):
        return f"{(a / b - 1) * 100:+.1f}%" if a is not None and b else "n/a"
    def m(v):
        return f"${v / 1e6:,.1f}M"
    s, l = g("Statewide", wk), g("Statewide", lw)
    hold, lhold = s[1] / s[0], (l[1] / l[0] if l and l[0] else None)
    title = f"NY week ending {week:%b} {week.day}: handle {m(s[0])} ({yoy(s[0], l and l[0])} y/y), hold {hold * 100:.1f}%"
    lines = [
        f"NY mobile sports betting, week ending {week:%a %b} {week.day}, {week.year}",
        "",
        f"Handle  {m(s[0]):>10}  {yoy(s[0], l and l[0])} vs same week LY ({m(l[0]) if l else 'n/a'})",
        f"GGR     {m(s[1]):>10}  {yoy(s[1], l and l[1])} vs same week LY ({m(l[1]) if l else 'n/a'})",
        f"Hold    {hold * 100:>9.1f}%  LY {lhold * 100:.1f}%" if lhold is not None else f"Hold    {hold * 100:>9.1f}%",
    ]
    k = load_kalshi().get(wk, {})
    if "incl_parlays" in k:
        lines.append(f"Kalshi  {k['incl_parlays'] * 100:>9.1f}%  taker hold, same week, all sports incl. parlays")
    lines += [
        "",
        f"{'Operator':<14} {'Handle':>8} {'y/y':>7} {'Share':>7} {'GGR':>8} {'Hold':>6}",
    ]
    ops = sorted((op for op in FILES if op != "Statewide" and g(op, wk) and g(op, wk)[0] > 0),
                 key=lambda op: -g(op, wk)[0])
    for op in ops:
        h, gg = g(op, wk)
        lh = g(op, lw)
        star = "*" if (op, wk) in derived else ""
        lines.append(f"{op + star:<14} {m(h):>8} {yoy(h, lh and lh[0]):>7} {h / s[0] * 100:6.1f}% {m(gg):>8} {gg / h * 100:5.1f}%")
    for (op, w) in derived:
        if w == wk:
            lines.append(f"* {op}: statewide minus the other operators (NY's file for {op} isn't available).")
    lines += ["", f"Dashboard: {PAGE_URL}", f"Source: {PAGE}"]
    return title, "\n".join(lines)


def heads_up(rows, week, ops):
    """First alert of the week: NY has started posting; the first operator(s)' numbers."""
    wk, lw = week.isoformat(), (week - timedelta(days=364)).isoformat()
    def m(v):
        return f"${v / 1e6:,.1f}M"
    lines = []
    for op in ops:
        h, g = rows[(op, wk)]
        l = rows.get((op, lw))
        yoy = f" ({(h / l[0] - 1) * 100:+.1f}% vs same week LY)" if l and l[0] else ""
        lines.append(f"{op}: handle {m(h)}{yoy}, GGR {m(g)}, hold {g / h * 100:.1f}%" if h else f"{op}: no handle")
    title = "NEW YORK IS OUT"
    body = (f"NY has started posting the weekly mobile sports wagering reports (week ending {week:%b} {week.day}, {week.year}). "
            f"First in: {', '.join(ops)}.\n\n" + "\n".join(lines) +
            "\n\nThe other operators usually follow within ~20 minutes, with the statewide file near the end. "
            f"A full summary follows when the statewide file lands.\n\nDashboard: {PAGE_URL}\nSource: {PAGE}")
    return title, body


def notify(title, body):
    """Phone push via ntfy (NTFY_TOPIC) and email via Gmail SMTP
    (GMAIL_USER + GMAIL_APP_PASSWORD, to NOTIFY_EMAIL_TO or GMAIL_USER).
    Each channel is skipped quietly if its secrets aren't set."""
    sent = []
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if topic:
        try:
            req = urllib.request.Request(
                f"https://ntfy.sh/{topic}", data=body.encode(), method="POST",
                headers={"Title": title.encode("ascii", "replace").decode(), "Click": PAGE_URL,
                         "Tags": "chart_with_upwards_trend", "Priority": "high"})
            urllib.request.urlopen(req, timeout=30).read()
            sent.append("ntfy")
        except Exception as e:
            print(f"::warning::ntfy failed: {e}", flush=True)
    user, pw = os.environ.get("GMAIL_USER", "").strip(), os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
    if (user or pw or os.environ.get("NOTIFY_EMAIL_TO", "").strip()) and not (user and pw):
        missing = [n for n, v in (("GMAIL_USER", user), ("GMAIL_APP_PASSWORD", pw)) if not v]
        print(f"::warning::email skipped: repository secret(s) {', '.join(missing)} not set "
              "(Settings > Secrets and variables > Actions > Secrets tab)", flush=True)
    if user and pw:
        try:
            msg = EmailMessage()
            msg["Subject"], msg["From"] = title, user
            msg["To"] = os.environ.get("NOTIFY_EMAIL_TO", "").strip() or user
            msg.set_content(body)
            msg.add_alternative(f"<pre style='font:13px Menlo,Consolas,monospace'>{body}</pre>", subtype="html")
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
                smtp.login(user, pw)
                smtp.send_message(msg)
            sent.append("email")
        except Exception as e:
            print(f"::warning::email failed: {e}", flush=True)
            if "ntfy" in sent:   # say so on the phone, e.g. a revoked Gmail app password
                try:
                    urllib.request.urlopen(urllib.request.Request(
                        f"https://ntfy.sh/{topic}", method="POST",
                        data=f"The NY alert email could not be sent: {e}".encode(),
                        headers={"Title": "NY watcher: email failed"}), timeout=30).read()
                except Exception:
                    pass
    print(f"alert sent via: {', '.join(sent) or 'nothing (no secrets set)'}", flush=True)
    return sent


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


POLL_SECONDS = 60
ALERT_LOOKBACK_DAYS = 35     # a week posted late (holidays) still gets its alert
# NY posts the prior week's report Wed-Fri, 6am-6pm CT. Watch Wed/Thu/Fri 5:00am-6:59pm CT
# (whole hours, so the healthchecks.io schedule "* 5-18 * * 3-5" matches it exactly).
WATCH_DAYS = (2, 3, 4)       # Mon=0: Wednesday, Thursday, Friday
WATCH_HOURS = (5, 19)        # from 5:00 up to (not incl.) 19:00 CT
FAIL_ALERT_MINUTES = 15      # NY's site failing this long in a row -> one alert
HEALTHCHECK_URL = os.environ.get("HEALTHCHECK_URL", "").strip()


def in_window(now=None):
    now = now or datetime.now(CT)
    return now.weekday() in WATCH_DAYS and WATCH_HOURS[0] <= now.hour < WATCH_HOURS[1]


def next_window_start(now=None):
    now = now or datetime.now(CT)
    d = now.date()
    for k in range(8):
        day = d + timedelta(days=k)
        start = datetime(day.year, day.month, day.day, WATCH_HOURS[0], tzinfo=CT)
        if day.weekday() in WATCH_DAYS and start > now:
            return start


def keep_relaying(now=None):
    """Hand over to another run only while a watch window is still ahead this week:
    Tuesday (waiting for Wednesday 5am) through Friday 7pm CT. Sat-Mon the relay stops
    and the Tuesday schedule starts it again."""
    now = now or datetime.now(CT)
    wd = now.weekday()
    return 1 <= wd <= 3 or (wd == 4 and now.hour < WATCH_HOURS[1])


def ping_health(ok=True):
    """Dead-man's switch: healthchecks.io alerts if these pings stop during the window."""
    if not HEALTHCHECK_URL:
        return
    try:
        urllib.request.urlopen(HEALTHCHECK_URL + ("" if ok else "/fail"), timeout=10).read()
    except Exception as e:
        print(f"  healthcheck ping failed ({e})", flush=True)


def missing_ops(rows, week):
    """Operators (incl. Statewide) still short of the target week. An operator is
    expected if it reported the week before."""
    return [op for op in active_ops(rows, week) if not have(rows, op, week)]


def alert_due(rows, st):
    """Weeks with a statewide figure that have not been alerted (recent ones only)."""
    cutoff = (datetime.now(CT).date() - timedelta(days=ALERT_LOOKBACK_DAYS)).isoformat()
    return sorted(wk for (op, wk) in rows
                  if op == "Statewide" and wk >= cutoff and rows[(op, wk)][0] > 0
                  and not st["releases"].get(wk, {}).get("alerted"))


def _output(**kv):
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            for k, v in kv.items():
                f.write(f"{k}={v}\n")


def watch(minutes, push, week=None):
    """Check NY once a minute during the watch window (Wed-Fri 5am-7pm CT) for up to
    `minutes`; sleep, making no requests, outside it. The first minute in the window
    re-downloads every file (catches revised or late weeks); after that only files
    still missing the newest week are checked."""
    st, rows = load_state(), load_rows()
    if not st.get("alert_baseline"):
        # first run: don't alert for weeks that were already published
        for wk in alert_due(rows, st):
            st["releases"].setdefault(wk, {})["alerted"] = "baseline"
        st["alert_baseline"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        save_state(st)
    write_page_data(rows, st)   # picks up a new passcode or new Kalshi weeks
    if push:
        git_push("NY weekly: refresh dashboard data")
    stop = time.time() + minutes * 60
    print(f"leg runs until {datetime.fromtimestamp(stop, CT):%a %H:%M} CT; "
          f"watch window Wed-Fri {WATCH_HOURS[0]}:00-{WATCH_HOURS[1]}:00 CT", flush=True)
    last_note, refreshed, fail_streak, fail_alerted = None, False, 0, False
    while time.time() < stop:
        now = datetime.now(CT)
        if not in_window(now):
            if not keep_relaying(now):
                print(f"{now:%a %H:%M} CT  past Friday's window: stopping until next week", flush=True)
                break
            nxt = next_window_start(now)
            wait = min(nxt.timestamp(), stop) - time.time()
            if wait > 0:
                print(f"{now:%a %H:%M} CT  outside the window; idle until {nxt:%a %H:%M} CT", flush=True)
                time.sleep(wait)
            continue
        tick = time.time()
        wk = week or target_week()
        missing = missing_ops(rows, wk)
        note = f"week ending {wk}: " + (f"waiting on {', '.join(missing)}" if missing else "all in")
        if note != last_note:
            print(f"{now:%a %H:%M:%S} CT  {note}", flush=True)
            last_note = note
        changed, failed = [], []
        if not refreshed:    # full re-download once per leg, inside the window
            changed, failed = poll(rows, st, list(FILES), force=True), poll.failed
            refreshed = True
        elif missing:
            changed, failed = poll(rows, st, missing), poll.failed
        if failed:
            fail_streak += 1
            if fail_streak >= FAIL_ALERT_MINUTES and not fail_alerted:
                notify("NY watcher: can't read NY's site",
                       f"For {fail_streak} minutes in a row the watcher could not read these files: "
                       f"{', '.join(failed)}.\nIt keeps trying every minute. If NY changed or blocked the "
                       f"files, the page won't update until it's fixed.\nSource: {PAGE}")
                fail_alerted = True
        else:
            if fail_alerted:
                notify("NY watcher: NY's site is reachable again", "The watcher is reading NY's files again.")
            fail_streak, fail_alerted = 0, False
        ping_health(ok=not failed)
        for op, why, url in getattr(poll, "rejected", []):
            seen = st.setdefault("problems", {})
            if seen.get(f"rejected:{op}") != url:
                seen[f"rejected:{op}"] = url
                fallback = ("uses the sum of the operators for the new week (they have matched the statewide "
                            "file in every week NY has published)") if op == "Statewide" else (
                            f"shows {op}'s new week as statewide minus the other operators (marked *)")
                notify(f"NY watcher: wrong file for {op}",
                       f"NY's weekly report link for {op} gives a file that isn't the right one ({why}):\n{url}\n\n"
                       f"Nothing on file was changed. The dashboard keeps {op}'s earlier weeks and {fallback}. "
                       f"The watcher keeps checking the link every minute in the window and switches back to "
                       f"NY's file when it is fixed.\n\nDashboard: {PAGE_URL}")
                save_state(st)
        if (changed and st["files"].get("Statewide", {}).get("rejected")
                and missing_ops(rows, wk) == ["Statewide"]):
            # NY's statewide link is wrong but every operator is in: statewide = their sum
            ops_in = [op for op in active_ops(rows, wk) if op != "Statewide"]
            rows[("Statewide", wk.isoformat())] = (round(sum(rows[(op, wk.isoformat())][0] for op in ops_in), 2),
                                                   round(sum(rows[(op, wk.isoformat())][1] for op in ops_in), 2))
            st["releases"].setdefault(wk.isoformat(), {})["statewide_from_operators"] = True
            print(f"statewide for {wk} = sum of operators (NY's statewide file is rejected)", flush=True)
        if changed:
            bad = sum_mismatch(rows, wk)
            seen = st.setdefault("problems", {})
            if bad and seen.get(f"sum:{wk}") != bad:
                seen[f"sum:{wk}"] = bad
                notify(f"NY watcher: week ending {wk:%b} {wk.day} doesn't add up",
                       f"For the week ending {wk}, {bad}. One operator's file may be wrong; check the dashboard and "
                       f"NY's reports.\n\nDashboard: {PAGE_URL}\nSource: {PAGE}")
                save_state(st)
        if changed:
            rel = st["releases"].setdefault(wk.isoformat(), {})
            first_file = not any(isinstance(v, dict) for v in rel.values())
            note_release(rows, st, wk, changed)
            new_ops = [op for op in changed if have(rows, op, wk) and op != "Statewide"]
            # Heads-up on the week's first operator file. Skipped when the statewide file is
            # already in: then the full summary below goes out in the same minute.
            if first_file and new_ops and not have(rows, "Statewide", wk) and not rel.get("first_alerted"):
                title, body = heads_up(rows, wk, new_ops)
                print(body, flush=True)
                notify(title, body)
                rel["first_alerted"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            write_rows(rows)
            save_state(st)
            write_page_data(rows, st)
            if push:
                got = [op for op in changed if have(rows, op, wk)]
                git_push(f"NY weekly: week ending {wk} - {', '.join(got or changed)}")
        due = alert_due(rows, st)
        if due:
            sent = []
            for w in due:    # after the push, so the link in the alert shows the new week
                title, body = summary(rows, date.fromisoformat(w))
                print(body, flush=True)
                if notify(title, body):
                    st["releases"].setdefault(w, {})["alerted"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    sent.append(w)
            if sent:
                save_state(st)
                write_page_data(rows, st)
                if push:
                    git_push(f"NY weekly: alert sent for week ending {', '.join(sent)}")
            else:
                # nothing went out (no channel set, or all failed): retry for ~10 minutes, then stop
                for w in due:
                    rel = st["releases"].setdefault(w, {})
                    rel["alert_tries"] = rel.get("alert_tries", 0) + 1
                    if rel["alert_tries"] >= 10:
                        rel["alerted"] = "failed"
                        print(f"::error::alert for week ending {w} could not be sent", flush=True)
                save_state(st)
        time.sleep(max(1, POLL_SECONDS - (time.time() - tick)))
    cont = keep_relaying()
    _output(relay="true" if cont else "false")
    print(f"leg finished; next run: {'yes' if cont else 'no (weekend)'}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "watch", "page", "test-alert"])
    ap.add_argument("--minutes", type=float, default=340)
    ap.add_argument("--push", action="store_true")
    ap.add_argument("--week", help="week-ending date to wait for (default: last Sunday)")
    a = ap.parse_args()
    if a.cmd == "build":
        build(a.push)
    elif a.cmd == "test-alert":
        rows = load_rows()
        week = date.fromisoformat(a.week) if a.week else max(date.fromisoformat(w) for (op, w) in rows if op == "Statewide")
        title, body = summary(rows, week)
        print(title + "\n\n" + body)
        if not notify("[TEST] " + title, body):
            return 1
    elif a.cmd == "page":
        write_page_data(load_rows(), load_state())
    else:
        watch(a.minutes, a.push, date.fromisoformat(a.week) if a.week else None)


if __name__ == "__main__":
    sys.exit(main())
