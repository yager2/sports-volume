"""Monthly 'bettor luck' index from soccer results and closing odds (football-data.co.uk).

For every match, the average closing odds give implied probabilities (margin removed).
Two measures per month:
  fav_edge : share of matches the favourite won minus the share it was expected to win
             (positive = favourites came in more than the odds said = bad month for books)
  sim_hold : hold a book would have earned if bettors staked in proportion to p^2 on each
             outcome (a typical favourite-heavy book) with fair odds, i.e. luck only.
Leagues: Liga MX (football-data 'new/MEX.csv') and the big five European leagues.
Colombian and Peruvian leagues and the Libertadores are not on football-data.
"""
import csv, glob, io, os, sys
from collections import defaultdict
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(path):
    raw = open(path, encoding="utf-8-sig", errors="replace").read()
    for r in csv.DictReader(io.StringIO(raw)):
        yield r


def odds(r, keys):
    for h, d, a in keys:
        try:
            o = [float(r[h]), float(r[d]), float(r[a])]
            if min(o) > 1:
                return o
        except (KeyError, ValueError, TypeError):
            pass
    return None


def matches(src_dir):
    out = []
    for p in sorted(glob.glob(os.path.join(src_dir, "*.csv"))):
        mex = os.path.basename(p).startswith("MEX")
        keys = ([("AvgCH", "AvgCD", "AvgCA"), ("PSCH", "PSCD", "PSCA"), ("B365CH", "B365CD", "B365CA")] if mex else
                [("AvgCH", "AvgCD", "AvgCA"), ("AvgH", "AvgD", "AvgA"), ("B365H", "B365D", "B365A")])
        for r in rows(p):
            res = r.get("Res") if mex else r.get("FTR")
            if res not in ("H", "D", "A"):
                continue
            o = odds(r, keys)
            if not o:
                continue
            try:
                d = datetime.strptime(r["Date"], "%d/%m/%Y" if len(r["Date"]) == 10 else "%d/%m/%y")
            except ValueError:
                continue
            out.append(("MEX" if mex else "EUR", d.strftime("%Y-%m"), o, "HDA".index(res)))
    return out


def monthly(ms, gamma=2.0):
    acc = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])   # n, fav_won, fav_p, stakes, payout
    for grp, m, o, res in ms:
        inv = [1 / x for x in o]
        p = [v / sum(inv) for v in inv]
        f = max(range(3), key=lambda k: p[k])
        s = [pk ** gamma for pk in p]
        for g in (grp, "ALL"):
            a = acc[(g, m)]
            a[0] += 1
            a[1] += f == res
            a[2] += p[f]
            a[3] += sum(s)
            a[4] += s[res] / p[res]          # fair odds = 1/p
    out = {}
    for (g, m), (n, fw, fp, st, po) in acc.items():
        out[(g, m)] = {"n": n, "fav_edge": (fw - fp) / n, "sim_hold": 1 - po / st}
    return out


if __name__ == "__main__":
    src = sys.argv[1]
    res = monthly(matches(src))
    w = csv.writer(open(os.path.join(HERE, "soccer_luck_monthly.csv"), "w", newline=""))
    w.writerow(["group", "month", "matches", "fav_edge", "sim_hold"])
    for (g, m), v in sorted(res.items()):
        if m >= "2021-01":
            w.writerow([g, m, v["n"], round(v["fav_edge"], 4), round(v["sim_hold"], 4)])
    print("rows", sum(1 for k in res if k[1] >= "2021-01"))


def refresh(today=None):
    """Re-download the current season (Liga MX file has every season) and rewrite the months
    from this season's July onward; earlier months stay as committed. Network failures leave
    the CSV untouched."""
    import tempfile, urllib.request
    from datetime import date
    today = today or date.today()
    start = today.year if today.month >= 7 else today.year - 1
    season = f"{start % 100:02d}{(start + 1) % 100:02d}"
    tmp = tempfile.mkdtemp()
    urls = ["https://www.football-data.co.uk/new/MEX.csv"] + [
        f"https://www.football-data.co.uk/mmz4281/{season}/{lg}.csv" for lg in ("E0", "SP1", "I1", "D1", "F1")]
    for u in urls:
        req = urllib.request.Request(u, headers={"User-Agent": "state-gaming-tracker/1.0"})
        with urllib.request.urlopen(req, timeout=60) as r, open(os.path.join(tmp, u.rsplit("/", 1)[1]), "wb") as f:
            f.write(r.read())
    cut = f"{start}-07"
    new = monthly(matches(tmp))
    path = os.path.join(HERE, "soccer_luck_monthly.csv")
    old = [r for r in csv.DictReader(open(path)) if r["month"] < cut]
    w = csv.writer(open(path, "w", newline=""))
    w.writerow(["group", "month", "matches", "fav_edge", "sim_hold"])
    rows = [[r["group"], r["month"], r["matches"], r["fav_edge"], r["sim_hold"]] for r in old]
    rows += [[g, m, v["n"], round(v["fav_edge"], 4), round(v["sim_hold"], 4)] for (g, m), v in new.items() if m >= cut]
    for r in sorted(rows, key=lambda r: (r[0], r[1])):
        w.writerow(r)
    return cut
