"""Clearly-labelled estimates for figures a state does not publish.

Every estimated row carries a label starting with "ESTIMATE:" that says how it
was made and with what inputs, so the workbook (Data sheet) and the dashboard
can mark it and nobody mistakes it for a reported number.

Tennessee online sports GGR
    Tennessee taxes handle (1.85%), so the Sports Wagering Council publishes
    handle and tax but never GGR. Estimate:
        TN GGR = TN handle x pooled hold of the other states that month
        pooled hold = sum(online GGR) / sum(online handle)   (handle-weighted)
    Pool: every other state that published BOTH online-sports handle and GGR
    for that month. States that only publish online + retail combined (VA, DE,
    WV) are left out, so the hold is online-only like Tennessee's handle.
"""

EST_PREFIX = "ESTIMATE:"


def tennessee_ggr(rows):
    """Extra rows: TN osb ggr per month. rows = long-format dicts (all states)."""
    handle, ggr, tn, tn_src = {}, {}, {}, {}
    for r in rows:
        if r["product"] != "osb" or r["operator"] != "TOTAL" or not r["value"]:
            continue
        if r["label"].startswith(EST_PREFIX):
            continue
        key = (r["state"], r["period"])
        if r["state"] == "TN":
            if r["metric"] == "handle":
                tn[r["period"]] = float(r["value"])
                tn_src[r["period"]] = r["source_url"]
            continue
        if r["metric"] == "handle":
            handle[key] = float(r["value"])
        elif r["metric"] == "ggr":
            ggr[key] = float(r["value"])
    if any(r["state"] == "TN" and r["product"] == "osb" and r["metric"] == "ggr"
           and r["operator"] == "TOTAL" and not r["label"].startswith(EST_PREFIX) for r in rows):
        return []  # Tennessee started publishing GGR: use theirs, estimate nothing
    out = []
    for period, h_tn in sorted(tn.items()):
        pool = sorted(st for (st, p) in handle if p == period and (st, p) in ggr and handle[(st, p)] > 0)
        if len(pool) < 3:
            continue
        H = sum(handle[(st, period)] for st in pool)
        G = sum(ggr[(st, period)] for st in pool)
        hold = G / H
        out.append({
            "state": "TN", "period": period, "product": "osb", "operator": "TOTAL",
            "metric": "ggr", "value": round(h_tn * hold, 2),
            "label": (f"{EST_PREFIX} TN handle ${h_tn:,.0f} x {hold:.2%} handle-weighted online hold of "
                      f"{len(pool)} states ({', '.join(pool)}: GGR ${G:,.0f} / handle ${H:,.0f}). "
                      "Tennessee publishes no GGR."),
            "source_url": tn_src[period],
        })
    return out
