"""Backtest state-implied GGR against reported US revenue, and estimate the current quarter.

Inputs (us-revenue/data/):
  state_implied.csv          company x quarter x product GGR built from state reports (panel.py)
  state_implied_monthly.csv  the same by state and month, with handle where reported
  reported.csv               reported revenue from 10-Q / 10-K filings (one row per
                             ticker, quarter, product; product igaming | osb), with source URL
  ../../kalshi_hold_monthly.csv  Kalshi taker hold by month (the repo's Kalshi tracker)

Method
  ratio_q   = reported revenue / state-implied GGR (what the company books per $ of state GGR:
              promos deducted, states / Canada outside the state data, accounting differences)
  estimate  = state-implied GGR x average ratio of the 4 quarters before (a true out-of-sample
              test: only information available before the quarter was reported)
  Current quarter: months the states haven't published are filled
    igaming - the company's last month x its typical month-on-month change (same months in the
              two prior years)
    osb     - handle the same way; hold from the Kalshi model
              (company hold = a + b x Kalshi straight-bet taker hold, fit on every month both exist)

Output: us-revenue/data/model.json (for the page) and printed tables.
"""
import csv
import json
import os
import statistics as stat
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
KALSHI = os.path.join(HERE, "..", "kalshi_hold_monthly.csv")
TICKERS = ["DKNG", "FLUT", "RSI"]
# typical error of one estimated month (hide-one-month tests, 2024-01 to 2026-10, mean abs error;
# osb with the Kalshi hold, Sep 2025 on)
FILL_ERR = {"igaming": 0.045, "osb": 0.17, "online": 0.09}
PRODUCTS = ["igaming", "osb", "online"]  # online = igaming + osb (RSI reports only this)


def quarters_before(q, n):
    y, k = int(q[:4]), int(q[5])
    out = []
    for _ in range(n):
        k -= 1
        if k == 0:
            y, k = y - 1, 4
        out.append(f"{y}Q{k}")
    return out


def months_of(q):
    y, k = q[:4], int(q[5])
    return [f"{y}-{m:02d}" for m in range(3 * k - 2, 3 * k + 1)]


def prev_month(m, n=1):
    y, mo = int(m[:4]), int(m[5:])
    for _ in range(n):
        mo -= 1
        if mo == 0:
            y, mo = y - 1, 12
    return f"{y}-{mo:02d}"


def load():
    si = {(r["ticker"], r["quarter"], r["product"]): r for r in csv.DictReader(open(os.path.join(DATA, "state_implied.csv")))}
    for (t, q, p) in list(si):
        if p == "igaming" and (t, q, "osb") in si:
            a, b = si[(t, q, "igaming")], si[(t, q, "osb")]
            si[(t, q, "online")] = {k: (str(float(a[k]) + float(b[k])) if k.startswith("ggr") or k in ("promo", "handle", "ngr") else a[k])
                                    for k in a}
            si[(t, q, "online")]["product"] = "online"
            si[(t, q, "online")]["states"] = " ".join(sorted(set(a["states"].split()) | set(b["states"].split())))
    mon = list(csv.DictReader(open(os.path.join(DATA, "state_implied_monthly.csv"))))
    rep = {}
    p = os.path.join(DATA, "reported.csv")
    if os.path.exists(p):
        for r in csv.DictReader(open(p)):
            if r.get("revenue"):
                rep[(r["ticker"], r["quarter"], r["product"])] = r
    kal = {r["period"]: float(r["straight_hold"]) for r in csv.DictReader(open(KALSHI)) if r.get("straight_hold")}
    return si, mon, rep, kal


def kalshi_fit(mon, kal):
    """company osb hold per month (states reporting GGR and handle by operator) vs Kalshi hold."""
    g, h = defaultdict(float), defaultdict(float)
    for r in mon:
        if r["product"] == "osb" and r["source"] == "direct" and r["handle"]:
            g[(r["ticker"], r["month"])] += float(r["ggr"])
            h[(r["ticker"], r["month"])] += float(r["handle"])
    fits = {}
    for t in TICKERS:
        pts = [(kal[m], g[(t, m)] / h[(t, m)]) for (tt, m) in h if tt == t and m in kal and h[(t, m)]]
        if len(pts) < 6:
            continue
        xs, ys = zip(*pts)
        mx, my = stat.mean(xs), stat.mean(ys)
        b = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x in xs)
        a = my - b * mx
        r = sum((x - mx) * (y - my) for x, y in pts) / (sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys)) ** .5
        fits[t] = {"a": a, "b": b, "r": r, "n": len(pts),
                   "points": sorted([[m, kal[m], g[(t, m)] / h[(t, m)]] for (tt, m) in h if tt == t and m in kal and h[(t, m)]])}
    return fits, g, h


def fill_quarter(q, mon, kal, fits):
    """Company x product GGR for quarter q with unpublished state-months estimated.
    Returns {(tic, prod): {"ggr": total, "reported_part": x, "estimated_part": y, "months": {...}}}"""
    ms = months_of(q)
    # series per (tic, prod, state): month -> ggr, handle
    ser = defaultdict(dict)
    hser = defaultdict(dict)
    for r in mon:
        k = (r["ticker"], r["product"], r["state"])
        ser[k][r["month"]] = float(r["ggr"])
        if r["handle"]:
            hser[k][r["month"]] = float(r["handle"])
    out = {}
    for (t, prod, st), s in ser.items():
        o = out.setdefault((t, prod), {"ggr": 0.0, "reported_part": 0.0, "estimated_part": 0.0, "months": defaultdict(float), "est_months": defaultdict(float)})
        if not any(m in s for m in ms) and max(s) < ms[0]:
            # state stopped reporting long ago (or never in this quarter) -> skip
            if max(s) < prev_month(ms[0], 3):
                continue
        for m in ms:
            if m in s:
                o["ggr"] += s[m]
                o["reported_part"] += s[m]
                o["months"][m] += s[m]
                continue
            # base = average of the last two reported months before m; seasonal factor = how month m
            # compared with those same two months in each of the two prior years (handle for osb)
            prior = sorted(x for x in s if x < m)[-2:]
            if not prior or prior[-1] < prev_month(m, 4):
                continue
            src = hser[(t, prod, st)] if prod == "osb" and hser[(t, prod, st)] else s
            base_src = [src[x] for x in prior if x in src] or [s[x] for x in prior]
            fac = []
            for back in (12, 24):
                b = [src.get(prev_month(x, back)) for x in prior]
                c = src.get(prev_month(m, back))
                if c and c > 0 and all(x and x > 0 for x in b):
                    fac.append(c / (sum(b) / len(b)))
            # a launch month or a near-zero month can make the factor absurd: keep it in 0.5-2x
            fac = [min(2.0, max(0.5, x)) for x in fac]
            factor = stat.mean(fac) if fac else 1.0
            if prod == "osb" and src is not s:
                hold = sum(s[x] for x in prior) / sum(src[x] for x in prior if x in src) if all(x in src for x in prior) else None
                v = (sum(base_src) / len(base_src)) * factor * (hold or 0)
                if t in fits and m in kal and all(x in kal for x in prior):
                    f = fits[t]
                    # swap the base months' hold for the Kalshi-implied hold of month m
                    v *= (f["a"] + f["b"] * kal[m]) / (f["a"] + f["b"] * stat.mean(kal[x] for x in prior))
            else:
                v = (sum(s[x] for x in prior) / len(prior)) * factor
                if prod == "osb" and t in fits and m in kal and all(x in kal for x in prior):
                    f = fits[t]
                    v *= (f["a"] + f["b"] * kal[m]) / (f["a"] + f["b"] * stat.mean(kal[x] for x in prior))
            o["ggr"] += v
            o["estimated_part"] += v
            o["months"][m] += v
            o["est_months"][m] += v
    return out


def company_totals(cur, current, rep):
    """Total US revenue for the current quarter: the state-based sportsbook and iGaming
    estimates plus the hand-entered items in data/adjustments.csv (other revenue, contra-revenue).
    The range covers the state-based parts only (sportsbook and iGaming ranges combined)."""
    adj = []
    p = os.path.join(DATA, "adjustments.csv")
    if os.path.exists(p):
        adj = [r for r in csv.DictReader(open(p, newline="")) if r["quarter"] == cur]
    by = {(c["ticker"], c["product"]): c for c in current if c.get("estimate_final")}
    out = []
    for t in TICKERS:
        a = [r for r in adj if r["ticker"] == t]
        if (t, "osb") not in by or (t, "igaming") not in by or not a:
            continue
        sb, ig = by[(t, "osb")], by[(t, "igaming")]
        parts = [{"label": "Sportsbook (state data)", "amount": sb["estimate_final"], "kind": "state",
                  "low": sb["range_low"], "high": sb["range_high"]},
                 {"label": "iGaming (state data)", "amount": ig["estimate_final"], "kind": "state",
                  "low": ig["range_low"], "high": ig["range_high"]}]
        for r in a:
            parts.append({"label": r["item"], "amount": round(float(r["amount"])), "kind": "input",
                          "applies_to": r["applies_to"], "note": r["note"]})
        est = sum(x["amount"] for x in parts)
        spread = sum(((x["high"] - x["low"]) / 2) ** 2 for x in parts if x["kind"] == "state") ** .5
        ly = quarters_before(cur, 4)[-1]
        lyv = {k: float(rep[(t, ly, k)]["revenue"]) for k in ("osb", "igaming", "other", "total") if (t, ly, k) in rep}
        out.append({"ticker": t, "quarter": cur, "estimate": est, "range_low": round(est - spread),
                    "range_high": round(est + spread), "parts": parts,
                    "sportsbook_net": sb["estimate_final"] + sum(x["amount"] for x in parts if x.get("applies_to") == "osb"),
                    "other": sum(x["amount"] for x in parts if x.get("applies_to") == "other"),
                    "last_year": lyv, "last_year_quarter": ly})
    return out


def main():
    si, mon, rep, kal = load()
    fits, _, _ = kalshi_fit(mon, kal)
    qs = sorted({k[1] for k in si})
    rows = []
    for t in TICKERS:
        for prod in PRODUCTS:
            for q in qs:
                s = si.get((t, q, prod))
                if not s:
                    continue
                ggr = float(s["ggr"])
                r = rep.get((t, q, prod))
                rev = float(r["revenue"]) if r else None
                prior = [quarters_before(q, i + 1)[-1] for i in range(4)]
                ratios = []
                for pq in prior:
                    pr, ps = rep.get((t, pq, prod)), si.get((t, pq, prod))
                    if pr and ps and float(ps["ggr"]):
                        ratios.append(float(pr["revenue"]) / float(ps["ggr"]))
                est = ggr * stat.mean(ratios) if len(ratios) >= 2 else None  # needs 2+ of the 4 prior quarters reported
                # seasonal variant: the ratio of the same quarter a year earlier, scaled by how the
                # last 4 quarters' average moved vs the 4 quarters before them (trend in promos / mix)
                ly = prior[3]
                est_s = None
                if (t, ly, prod) in rep and (t, ly, prod) in si:
                    r_ly = float(rep[(t, ly, prod)]["revenue"]) / float(si[(t, ly, prod)]["ggr"])
                    est_s = ggr * r_ly
                rows.append({
                    "ticker": t, "product": prod, "quarter": q, "state_ggr": round(ggr),
                    "ggr_direct": round(float(s["ggr_direct"])), "ggr_share": round(float(s["ggr_share"])),
                    "ggr_backcast": round(float(s["ggr_backcast"])), "states": s["states"],
                    "reported": rev, "source": r["source_url"] if r else "",
                    "ratio": rev / ggr if rev and ggr else None,
                    "estimate": round(est) if est else None,
                    "error": (est / rev - 1) if est and rev else None,
                    "estimate_seasonal": round(est_s) if est_s else None,
                    "error_seasonal": (est_s / rev - 1) if est_s and rev else None,
                })
    # current quarter: the latest quarter with any state data
    cur = qs[-1]
    filled = fill_quarter(cur, mon, kal, fits)
    for t in TICKERS:
        a, b = filled.get((t, "igaming")), filled.get((t, "osb"))
        if a and b:
            filled[(t, "online")] = {k: (a[k] + b[k] if not isinstance(a[k], dict) else
                                         {m: a[k].get(m, 0) + b[k].get(m, 0) for m in set(a[k]) | set(b[k])})
                                     for k in a}
    current = []
    for t in TICKERS:
        for prod in PRODUCTS:
            f = filled.get((t, prod))
            if not f:
                continue
            prior = quarters_before(cur, 4)
            ratios = [float(rep[(t, pq, prod)]["revenue"]) / float(si[(t, pq, prod)]["ggr"])
                      for pq in prior if (t, pq, prod) in rep and (t, pq, prod) in si]
            ly = quarters_before(cur, 4)[-1]
            ly_ratio = (float(rep[(t, ly, prod)]["revenue"]) / float(si[(t, ly, prod)]["ggr"])
                        if (t, ly, prod) in rep and (t, ly, prod) in si else None)
            errs = [abs(x["error"]) for x in rows if x["ticker"] == t and x["product"] == prod and x["error"] is not None]
            errs_s = [abs(x["error_seasonal"]) for x in rows if x["ticker"] == t and x["product"] == prod and x["error_seasonal"] is not None]
            # use whichever method tested better for this company and product
            seasonal = bool(errs_s and ly_ratio and stat.mean(errs_s) < stat.mean(errs))
            ratio = ly_ratio if seasonal else (stat.mean(ratios) if ratios else None)
            mape = stat.mean(errs_s) if seasonal else (stat.mean(errs) if errs else None)
            final = f["ggr"] * ratio if ratio else None
            current.append({
                "method": "same quarter last year" if seasonal else "average of last 4 quarters",
                "ratio_used": ratio,
                "estimate_final": round(final) if final else None,
                # uncertainty: the revenue/GGR ratio (backtest error) and the months states haven't
                # published yet (share of the quarter x typical error of a filled month), combined
                "fill_error": FILL_ERR[prod],
                "range_pct": ((mape or 0) ** 2 + (f["estimated_part"] / f["ggr"] * FILL_ERR[prod]) ** 2) ** .5 if f["ggr"] else None,
                "mape_used": mape,
                "ticker": t, "product": prod, "quarter": cur,
                "state_ggr": round(f["ggr"]), "reported_part": round(f["reported_part"]),
                "estimated_part": round(f["estimated_part"]),
                "months": {m: round(v) for m, v in sorted(f["months"].items())},
                "est_months": {m: round(v) for m, v in sorted(f["est_months"].items())},
                "ratio_4q": stat.mean(ratios) if ratios else None,
                "ratio_ly": ly_ratio,
                "estimate": round(f["ggr"] * stat.mean(ratios)) if ratios else None,
                "estimate_ly_ratio": round(f["ggr"] * ly_ratio) if ly_ratio else None,
                "backtest_mape": stat.mean(errs) if errs else None,
                "backtest_n": len(errs),
            })
    for c in current:
        if c["estimate_final"] and c["range_pct"] is not None:
            c["range_low"] = round(c["estimate_final"] * (1 - c["range_pct"]))
            c["range_high"] = round(c["estimate_final"] * (1 + c["range_pct"]))
    totals = company_totals(cur, current, rep)
    out = {"rows": rows, "current": current, "totals": totals, "kalshi_fit": fits,
           "kalshi_month": {m: v for m, v in sorted(kal.items())}}
    with open(os.path.join(DATA, "model.json"), "w") as f:
        json.dump(out, f, indent=1)
    for t in TICKERS:
        for prod in PRODUCTS:
            print(f"\n{t} {prod}")
            for x in rows:
                if x["ticker"] == t and x["product"] == prod:
                    rv = f"{x['reported'] / 1e6:8.1f}" if x["reported"] else "       -"
                    es = f"{x['estimate'] / 1e6:8.1f}" if x["estimate"] else "       -"
                    er = f"{x['error']:+6.1%}" if x["error"] is not None else "     -"
                    ra = f"{x['ratio']:.3f}" if x["ratio"] else "  -  "
                    es2 = f"{x['error_seasonal']:+6.1%}" if x["error_seasonal"] is not None else "     -"
                    print(f"  {x['quarter']} seasonal err {es2} | state GGR {x['state_ggr'] / 1e6:8.1f}  reported {rv}  ratio {ra}  est {es}  err {er}")
    for t in TICKERS:
        for prod in PRODUCTS:
            e1 = [abs(x["error"]) for x in rows if x["ticker"] == t and x["product"] == prod and x["error"] is not None]
            e2 = [abs(x["error_seasonal"]) for x in rows if x["ticker"] == t and x["product"] == prod and x["error_seasonal"] is not None]
            if e1:
                print(f"MAPE {t} {prod}: 4Q-avg {stat.mean(e1):.1%} (n={len(e1)})  same-Q-LY {stat.mean(e2):.1%} (n={len(e2)})" if e2 else f"MAPE {t} {prod}: {stat.mean(e1):.1%}")
    print("\nCurrent quarter", cur)
    for c in current:
        print(json.dumps({k: v for k, v in c.items() if k not in ("months", "est_months")}))
    for t, f in fits.items():
        print("kalshi fit", t, {k: round(v, 3) for k, v in f.items() if k != "points"})
    return out


if __name__ == "__main__":
    main()
