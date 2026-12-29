"""Rush Street Latin America revenue: backtest of simple forecasting rules and the
current-quarter estimate.

revenue = MAUs x ARPMAU x 3 (holds to within ~2% every quarter since Q4 2022).
Rules tested, one quarter ahead, using only what was known before that quarter's earnings:
  naive    : last quarter's revenue
  seasonal : last quarter x the median same-season quarter-on-quarter change of earlier years
  mau_arp  : MAUs (last x seasonal MAU change) x ARPMAU (last, adjusted for soccer luck) x 3
Soccer luck: soccer_luck_monthly.csv (ALL leagues, sim_hold); ARPMAU elasticity fitted
within Colombia tax regimes (pre-VAT, VAT 2025, 16% GGR tax 2026) on quarters before the one forecast.
"""
import csv, json, math, os, statistics as S

HERE = os.path.dirname(os.path.abspath(__file__))
H = list(csv.DictReader(open(os.path.join(HERE, "history.csv"))))
Q = [r["quarter"] for r in H]
REV = {r["quarter"]: float(r["revenue_k"]) * 1000 for r in H}
MAU = {r["quarter"]: float(r["mau"]) for r in H if r["mau"]}
ARP = {r["quarter"]: float(r["arpmau"]) for r in H if r["arpmau"]}
L = {}
for r in csv.DictReader(open(os.path.join(HERE, "soccer_luck_monthly.csv"))):
    if r["group"] == "ALL":
        q = r["month"][:4] + "Q" + str((int(r["month"][5:]) - 1) // 3 + 1)
        L.setdefault(q, []).append((int(r["matches"]), float(r["sim_hold"])))
LUCK = {q: sum(n * s for n, s in v) / sum(n for n, _ in v) for q, v in L.items()}
REGIME = lambda q: "pre-VAT" if q < "2025Q1" else ("VAT 2025" if q < "2026Q1" else "16% GGR tax")


def prev(q, k=1):
    y, n = int(q[:4]), int(q[5])
    i = y * 4 + n - 1 - k
    return f"{i // 4}Q{i % 4 + 1}"


def seasonal(series, q):
    """median change from the previous quarter to quarter q's season in earlier years"""
    ch = [series[x] / series[prev(x)] for x in series if x[4:] == q[4:] and x < q and prev(x) in series]
    return S.median(ch) if ch else 1.0


def elasticity(upto):
    xs, ys = [], []
    for reg in {REGIME(q) for q in ARP}:
        rs = [q for q in ARP if REGIME(q) == reg and q < upto and q in LUCK]
        if len(rs) < 2:
            continue
        mx, my = S.mean(LUCK[q] for q in rs), S.mean(math.log(ARP[q]) for q in rs)
        xs += [LUCK[q] - mx for q in rs]
        ys += [math.log(ARP[q]) - my for q in rs]
    return sum(x * y for x, y in zip(xs, ys)) / sum(x * x for x in xs) if len(xs) > 3 else 0.0


def forecast(q):
    p = prev(q)
    out = {"naive": REV[p], "seasonal": REV[p] * seasonal(REV, q)}
    if p in MAU and p in ARP:
        b = elasticity(q)
        mau = MAU[p] * seasonal(MAU, q)
        arp = ARP[p] * math.exp(b * (LUCK.get(q, 0) - LUCK.get(p, 0)))
        out["mau_arp"] = mau * arp * 3
        out["_mau"], out["_arp"], out["_b"] = mau, arp, b
    return out


def main():
    rows = []
    for q in Q[4:]:
        f = forecast(q)
        rows.append({"quarter": q, "actual": REV[q], "regime": REGIME(q), "luck": LUCK.get(q),
                     **{k: v for k, v in f.items() if not k.startswith("_")},
                     **{f"err_{k}": f[k] / REV[q] - 1 for k in ("naive", "seasonal", "mau_arp") if k in f}})
    nxt = f"{int(Q[-1][:4]) + (Q[-1][5] == '4')}Q{int(Q[-1][5]) % 4 + 1}"
    f = forecast(nxt)
    summ = {}
    for r in rows:
        if "mau_arp" in r:
            r["blend"] = (r["naive"] + r["mau_arp"]) / 2
            r["err_blend"] = r["blend"] / r["actual"] - 1
    for k in ("naive", "seasonal", "mau_arp", "blend"):
        e = [abs(r[f"err_{k}"]) for r in rows if f"err_{k}" in r]
        e2 = [abs(r[f"err_{k}"]) for r in rows if f"err_{k}" in r and r["quarter"] not in ("2025Q1", "2026Q1")]
        summ[k] = {"mape": S.mean(e), "n": len(e), "mape_ex_tax_switch": S.mean(e2), "n_ex": len(e2),
                   "bias": S.mean(r[f"err_{k}"] for r in rows if f"err_{k}" in r)}
    est = (f["naive"] + f["mau_arp"]) / 2
    rp = summ["blend"]["mape_ex_tax_switch"]
    f.update({"estimate": est, "range_pct": rp, "range_low": est * (1 - rp), "range_high": est * (1 + rp),
              "mau": f.pop("_mau"), "arpmau": f.pop("_arp"), "luck_elasticity": f.pop("_b"),
              "luck_prev": LUCK.get(Q[-1])})
    out = {"history": H, "luck_quarterly": LUCK, "backtest": rows, "summary": summ,
           "next": {"quarter": nxt, "luck": LUCK.get(nxt), **f}}
    json.dump(out, open(os.path.join(HERE, "latam_model.json"), "w"), indent=1)
    for r in rows:
        print(r["quarter"], f"{r['actual']/1e6:6.1f}", " ".join(f"{k} {r[k]/1e6:6.1f} ({r['err_'+k]:+.0%})" for k in ("naive", "seasonal", "mau_arp", "blend") if k in r))
    for k, v in summ.items():
        print(k, f"MAPE {v['mape']:.1%} (n={v['n']}); excluding the two tax-switch quarters {v['mape_ex_tax_switch']:.1%} (n={v['n_ex']})")
    print("NEXT", nxt, {k: round(v, 3) for k, v in f.items() if v is not None}, "luck", LUCK.get(nxt))


if __name__ == "__main__":
    main()
