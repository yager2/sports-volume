"""State-implied US online revenue by company and quarter.

Reads a tracker data.json (state-gaming-tracker/site/data.json, or a backfilled
copy that starts in 2022) and builds, for FanDuel (Flutter), DraftKings and
Rush Street (BetRivers), per calendar quarter and product (igaming, osb):

  ggr_direct  - GGR in states that report it by operator, mapped to the parent
  ggr_imputed - GGR in states that publish a statewide total but no operator
                split that month: state total x the company's share of that state
                (its average share over the first 3 months the state does split),
                or, for a state that never splits, the company's share of all
                states that split that month
  ggr         - direct + imputed
  promo, handle (direct only, where reported)
  States with no figure at all for a month (PA before July 2023, OH before 2024 ...)
  are simply absent: compare the "states" column across quarters.

Output: us-revenue/data/state_implied.csv
"""
import csv
import json
import os
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
COS = {"Flutter (FanDuel)": "FLUT", "DraftKings": "DKNG", "Rush Street (BetRivers)": "RSI"}
SKIP_PARENTS = {"Brand not reported (licensee only)", "State-run lottery"}


def q_of(m):
    return f"{m[:4]}Q{(int(m[5:]) - 1) // 3 + 1}"


# First full month each product was live online (state regulator launch announcements).
# Months between launch and a state's first published figure are backcast (see build()).
LAUNCH = {
    "igaming": {"NJ": "2013-12", "PA": "2019-07", "WV": "2020-07", "MI": "2021-02", "CT": "2021-10"},
    "osb": {"NJ": "2018-08", "PA": "2019-06", "WV": "2019-09", "IN": "2019-10", "IA": "2019-09",
            "OR": "2019-10", "NH": "2020-01", "CO": "2020-05", "IL": "2020-06", "TN": "2020-11",
            "VA": "2021-01", "MI": "2021-01", "AZ": "2021-09", "WY": "2021-09", "NY": "2022-01",
            "LA": "2022-01", "KS": "2022-09", "MD": "2022-11", "OH": "2023-01", "MA": "2023-03",
            "KY": "2023-09", "ME": "2023-11", "VT": "2024-01", "NC": "2024-03", "MO": "2025-12"},
}
# Markets the three companies are not in (state-run or casino-tied apps), or months they weren't.
EXCLUDE = {("igaming", "RI"), ("igaming", "DE"), ("osb", "RI"), ("osb", "MT"), ("osb", "NV"), ("osb", "DE")}
NOT_BEFORE = {("osb", "DC"): "2024-07",      # GambetDC (lottery) until FanDuel took over in July 2024
              ("igaming", "DE"): "2023-12"}   # Delaware's iGaming moved to Rush Street's platform Dec 2023
ONLY = {("igaming", "DE"): {"RSI"}}


def build(data_json):
    d = json.load(open(data_json))
    M = d["months"]
    cell = {}   # (tic, prod, st, i) -> (value, source) source: direct | share | backcast
    hcell = {}  # (tic, prod, st, i) -> handle, where the state reports it by operator
    side = defaultdict(float)  # (tic, q, prod, metric) promo/handle/ngr, direct only
    for prod in ("igaming", "osb"):
        sts = sorted({k.split("|")[0] for k in d["totals"] if k.split("|")[1] == prod})
        split = {}
        for st in sts:
            by = defaultdict(lambda: defaultdict(float))
            for _, _, parent, vals in d["ops"].get(f"{st}|{prod}|ggr", []):
                for i, v in enumerate(vals):
                    if v is not None:
                        by[i][parent] += v
            tot = d["totals"].get(f"{st}|{prod}|ggr") or [None] * len(M)
            ok = {}
            for i, p in by.items():
                known = sum(v for k, v in p.items() if k not in SKIP_PARENTS)
                t = tot[i] if tot[i] else sum(p.values())
                if t and known / t > 0.8:   # most of the state's GGR mapped to a known company
                    ok[i] = p
            split[st] = ok
        pooled = {}
        for i in range(len(M)):
            num, den = defaultdict(float), 0.0
            for st in sts:
                p = split[st].get(i)
                if p and (prod, st) not in EXCLUDE:
                    den += sum(p.values())
                    for k, v in p.items():
                        num[k] += v
            pooled[i] = {k: v / den for k, v in num.items()} if den else {}
        for st in sts:
            tot = d["totals"].get(f"{st}|{prod}|ggr") or [None] * len(M)
            first = sorted(split[st])[:3]
            own = {co: sum(split[st][i].get(co, 0) / sum(split[st][i].values()) for i in first) / len(first)
                   for co in COS} if first else {}
            for i, m in enumerate(M):
                if m < NOT_BEFORE.get((prod, st), ""):
                    continue
                p = split[st].get(i)
                for co, tic in COS.items():
                    if (prod, st) in EXCLUDE and tic not in ONLY.get((prod, st), ()):
                        continue
                    q = q_of(m)
                    if p:
                        cell[(tic, prod, st, i)] = (p.get(co, 0.0), "direct")
                        hs = [vals[i] for _, _, parent, vals in d["ops"].get(f"{st}|{prod}|handle", [])
                              if parent == co and vals[i] is not None]
                        if hs:
                            hcell[(tic, prod, st, i)] = sum(hs)
                        for met in ("promo", "handle", "ngr"):
                            for _, _, parent, vals in d["ops"].get(f"{st}|{prod}|{met}", []):
                                if parent == co and vals[i] is not None:
                                    side[(tic, q, prod, met)] += vals[i]
                    elif tot[i] is not None:
                        share = own.get(co) if own else pooled[i].get(co, 0.0)
                        cell[(tic, prod, st, i)] = (tot[i] * share, "share")
        # backcast: live but no figure yet -> the company's GGR in its other states that month
        # x its ratio (this state / other states) over the state's first 6 months of figures
        for st, launch in LAUNCH[prod].items():
            for co, tic in COS.items():
                have = sorted(i for (t, pr, s, i) in cell if t == tic and pr == prod and s == st)
                if not have or M[have[0]] <= launch:
                    continue
                def others(i):
                    return sum(v for (t, pr, s, j), (v, src) in cell.items()
                               if t == tic and pr == prod and s != st and j == i and src != "backcast")
                ref = have[:6]
                den = sum(others(i) for i in ref)
                if not den:
                    continue
                ratio = sum(cell[(tic, prod, st, i)][0] for i in ref) / den
                for i, m in enumerate(M):
                    if launch <= m < M[have[0]]:
                        cell[(tic, prod, st, i)] = (others(i) * ratio, "backcast")
    out = defaultdict(float)
    states_used = defaultdict(set)
    for (tic, prod, st, i), (v, src) in cell.items():
        q = q_of(M[i])
        out[(tic, q, prod, "ggr_" + src)] += v
        if v:
            states_used[(tic, q, prod)].add(st + ("*" if src == "backcast" else ""))
    out.update(side)
    # monthly detail (for the current-quarter estimate)
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    with open(os.path.join(HERE, "data", "state_implied_monthly.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "product", "state", "month", "ggr", "source", "handle"])
        for (tic, prod, st, i), (v, src) in sorted(cell.items()):
            h = hcell.get((tic, prod, st, i))
            w.writerow([tic, prod, st, M[i], round(v, 2), src, "" if h is None else round(h, 2)])
    rows = []
    keys = sorted({k[:3] for k in out})
    for tic, q, prod in keys:
        r = {"ticker": tic, "quarter": q, "product": prod}
        for f in ("ggr_direct", "ggr_share", "ggr_backcast", "promo", "handle", "ngr"):
            r[f] = round(out.get((tic, q, prod, f), 0.0), 2)
        r["ggr"] = round(r["ggr_direct"] + r["ggr_share"] + r["ggr_backcast"], 2)
        r["states"] = " ".join(sorted(states_used[(tic, q, prod)]))
        r["months"] = len({M[i] for (t, pr, s, i) in cell if t == tic and pr == prod and q_of(M[i]) == q})
        rows.append(r)
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    path = os.path.join(HERE, "data", "state_implied.csv")
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


if __name__ == "__main__":
    print(build(sys.argv[1] if len(sys.argv) > 1 else
                os.path.join(HERE, "..", "state-gaming-tracker", "site", "data.json")))
