"""Turn weekly figures into calendar months.

Each week's figures are spread evenly over its days, then summed by calendar
month. A month with every day covered gets a DERIVED label (the only
approximation is the even split of the two weeks that straddle month ends);
a month with at least MIN_DAYS covered is scaled up to the full month at the
covered days' average daily rate and labelled ESTIMATE. Months with fewer days
are left out.

Back-test (West Virginia, which publishes both): online handle built this way
from weekly reports was within about 0.5-2.6% of the official monthly figure.
"""
import calendar
from collections import defaultdict
from datetime import timedelta

MIN_DAYS = 14


def to_months(weeks, what, source):
    """weeks: [(week_end date, days in the row, {metric: value})].
    Returns {period: ({metric: value}, label, estimated)}."""
    per = defaultdict(lambda: defaultdict(float))
    covered = defaultdict(set)
    for end, days, vals in weeks:
        for k in range(days):
            day = end - timedelta(days=k)
            p = f"{day.year}-{day.month:02d}"
            covered[p].add(day)
            for m, v in vals.items():
                per[p][m] += v / days
    out = {}
    for p in sorted(per):
        y, mo = map(int, p.split("-"))
        dim = calendar.monthrange(y, mo)[1]
        n = len(covered[p])
        if n < MIN_DAYS:
            continue
        first, last = min(covered[p]), max(covered[p])
        scale = dim / n
        if n == dim:
            label = (f"DERIVED: {what} summed from {source}; covers all {n} of {dim} days; the weeks "
                     "that straddle a month end are split evenly by day.")
        else:
            label = (f"ESTIMATE: {what} from {source}, weeks split evenly by day; covers "
                     f"{first:%b %d}-{last:%b %d} ({n} of {dim} days), scaled to the full month at the "
                     f"same daily rate (x{scale:.3f}).")
        out[p] = ({m: round(v * scale, 2) for m, v in per[p].items()}, label, n != dim)
    return out


def basis(label):
    """Short note on how a month was built, from a row label; None for a regulator's
    own monthly figure. 'Weekly reports: 28 of 30 days (scaled up)'."""
    import re
    m = re.search(r"(\d+) of (\d+) days", label or "")
    if not m or "week" not in (label or "").lower():
        return None
    n, dim = int(m.group(1)), int(m.group(2))
    return f"Weekly reports: {n} of {dim} days" + ("" if n == dim else " (scaled up to the full month)")
