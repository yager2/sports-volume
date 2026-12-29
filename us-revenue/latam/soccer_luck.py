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
