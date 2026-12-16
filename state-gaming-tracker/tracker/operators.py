"""Map each operator name a regulator reports to a consumer BRAND and its
PARENT company, so revenue can be rolled up to DraftKings, Flutter, etc.

What regulators report differs by state:
  brand / app      IN (skin domain), MI (platform provider), NJ (brand), OH ("proprietor - brand")
  operating entity IA (legal entity; brand from the IRGC licensee list)
  licensee         CT (one app per licensee), DE/RI (state-run), PA/IL (casino licensee)
PA and IL report the casino licence holder only. A licence there can carry
more than one app, and neither regulator publishes which app produced which
dollars, so those rows stay "brand not reported" and are left out of
parent-company totals. They can be mapped by hand in
data/operator_map_overrides.csv (columns: state, reported_name, brand,
parent, basis) - a row there wins over the rules below.

Each rule records its BASIS so the mapping can be checked.
"""

import csv
import os
import re

FLUTTER = "Flutter (FanDuel)"
DK = "DraftKings"
MGM = "BetMGM (MGM/Entain JV)"
CZR = "Caesars"
FAN = "Fanatics"
PENN = "PENN (theScore Bet / ESPN BET)"
RSI = "Rush Street (BetRivers)"
B365 = "bet365"
HRD = "Hard Rock Digital"
BALLY = "Bally's"
OTHER = "Other / independent"
NOT_REPORTED = "Brand not reported (licensee only)"
STATE_RUN = "State-run lottery"

# Order of the main groups in charts and tables
PARENT_ORDER = [FLUTTER, DK, MGM, CZR, FAN, PENN, RSI, B365, HRD, BALLY, OTHER]

IRGC = "https://irgc.iowa.gov/licensing-information/sports-wagering"
NAME = "brand named in the report"

# (states or "*", regex on reported name, brand, parent, basis) - first match wins
RULES = [
    # --- Connecticut: three licences, each one app (law caps it at three) ---
    ("CT", r"^MPI Master Wagering", "DraftKings", DK,
     "CT licensee MPI (Mashantucket Pequot) operates DraftKings Sportsbook / DraftKings Casino"),
    ("CT", r"^Mohegan Digital", "FanDuel Sportsbook", FLUTTER,
     "CT licensee Mohegan Digital operates FanDuel Sportsbook (iGaming handled in classify())"),
    ("CT", r"^CT Lottery|^CLC ", "Fanatics Sportsbook", FAN,
     "CT Lottery's sports partner is Fanatics since Dec 2023 (replaced Rush Street): "
     "https://www.legalsportsreport.com/153944/fanatics-sportsbook-replacing-rush-street-connecticut-lottery-sports-betting/"),
    ("CT", r"On-Reservation", "Tribal on-reservation", OTHER, "tribal casino, not an app"),
    # --- Iowa: legal entities; brands from the IRGC licensee list ---
    ("IA", r"^American Wagering", "Caesars Sportsbook", CZR, f"IRGC: 'American Wagering Inc. d/b/a Caesars Sportsbook' {IRGC}"),
    ("IA", r"^Betfair Interactive", "FanDuel", FLUTTER, f"IRGC: 'Betfair Interactive US LLC d/b/a FanDuel' {IRGC}"),
    ("IA", r"^Crown IA", "DraftKings", DK, f"IRGC: 'Crown IA Gaming LLC d/b/a Draftkings' {IRGC}"),
    ("IA", r"^FBG", "Fanatics Sportsbook", FAN, f"IRGC: 'FBG Iowa, LLC branded as Fanatics Sportsbook' {IRGC}"),
    ("IA", r"^Hillside", "bet365", B365, f"IRGC: 'Hillside (Iowa) LLC d/b/a bet365' {IRGC}"),
    ("IA", r"^Penn Sports", "theScore Bet (ESPN BET until Dec 2025)", PENN, f"IRGC: 'Penn Sports Interactive, LLC branded as theScore Bet' {IRGC}"),
    ("IA", r"^SCE Partners", "Hard Rock Sportsbook", HRD, f"IRGC: 'SCE Partners, LLC - Hard Rock Sportsbook' {IRGC}"),
    ("IA", r"^Rush Street", "BetRivers", RSI, f"IRGC licensee list {IRGC}"),
    ("IA", r"^BetMGM", "BetMGM", MGM, f"IRGC licensee list {IRGC}"),
    ("IA", r"^Bally's Management|^Twin River", "Bally Bet", BALLY, f"IRGC: 'Bally's Management Group, LLC d/b/a Bally Bet' {IRGC}"),
    ("IA", r"^PointsBet", "PointsBet (bought by Fanatics 2023-24)", FAN, "PointsBet's US business was acquired by Fanatics Betting & Gaming"),
    ("IA", r".", None, OTHER, f"smaller operator (IRGC licensee list {IRGC})"),
    # --- state-run / licensee-only markets ---
    ("DE", r".", "Delaware casinos (platform: BetRivers / Rush Street)", STATE_RUN,
     "Delaware Lottery runs iGaming and sports; casinos are the reporting units"),
    ("RI", r".", "Sportsbook Rhode Island", STATE_RUN, "Rhode Island Lottery runs sports betting"),
    ("MT", r".", "Sports Bet Montana", STATE_RUN, "Montana Lottery runs sports betting"),
    ("PA", r".", None, NOT_REPORTED, "PGCB reports by casino licence holder; app-level split not published"),
    ("IL", r".", None, NOT_REPORTED, "IGB reports by licensee; app-level split not published"),
    ("MD", r".", None, NOT_REPORTED, "MLGCA names several mobile apps only by partner licensee ('(M)' rows, e.g. Live! Casino), so the app split is incomplete"),
    # --- brand names (IN, MI, NJ, OH) ---
    ("*", r"fan ?duel|betfair", "FanDuel", FLUTTER, NAME),
    ("*", r"poker ?stars|\bstars ?(casino|sports)", "PokerStars", FLUTTER, NAME + "; PokerStars is owned by Flutter"),
    ("*", r"fox ?bet", "FOX Bet", FLUTTER, NAME + "; FOX Bet was run by The Stars Group, part of Flutter since 2020 (closed 2023)"),
    ("*", r"draft ?kings", "DraftKings", DK, NAME),
    ("*", r"golden nugget|\bgnog\b", "Golden Nugget Online Gaming", DK, NAME + "; GNOG acquired by DraftKings 2022"),
    ("*", r"jackpocket", "Jackpocket", DK, NAME + "; Jackpocket acquired by DraftKings 2024"),
    ("*", r"betmgm|^mgm$|borgata|party ?poker", "BetMGM", MGM, NAME + "; Borgata Online and partypoker US are run by BetMGM"),
    ("*", r"^(?!.*caesars).*\bwsop\b", "WSOP", OTHER, NAME + "; WSOP online sold by Caesars to NSUS (GGPoker) in 2024"),
    ("*", r"caesars|william ?hill|tropicana|horseshoe|harrah", "Caesars", CZR, NAME),
    ("*", r"fanatics|pointsbet", "Fanatics", FAN, NAME + "; PointsBet US acquired by Fanatics 2023-24"),
    ("*", r"the ?score|espn ?bet|penn (sports )?interactive|barstool", "theScore Bet / ESPN BET", PENN, NAME),
    ("*", r"bet ?rivers|\brsi\b|rush street|sugar ?house", "BetRivers", RSI, NAME),
    ("*", r"bet ?365", "bet365", B365, NAME),
    ("*", r"hard ?rock", "Hard Rock Bet", HRD, NAME),
    ("*", r"bally", "Bally Bet", BALLY, NAME),
    ("*", r"parx", "betPARX", OTHER, NAME + " (Greenwood Racing)"),
    ("*", r".", None, OTHER, "not one of the large groups"),
]


def _clean(name):
    return re.sub(r"[¹²³⁰-⁹]", "", re.sub(r"\s+", " ", name)).strip()


def _overrides():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "data", "operator_map_overrides.csv")
    out = {}
    if os.path.exists(path):
        for r in csv.DictReader(open(path, newline="", encoding="utf-8")):
            if r.get("state") and r.get("reported_name"):
                prod = (r.get("product") or "").strip().lower()
                prod = "osb" if "sport" in prod else "igaming" if "casino" in prod or "igaming" in prod else ""
                out[(r["state"].strip().upper(), _clean(r["reported_name"]).lower(), prod)] = r
    return out


_OVR = None

# short names accepted in data/operator_map_overrides.csv -> parent company
ALIASES = [(r"fan ?duel|flutter", FLUTTER), (r"draft ?kings|golden nugget", DK), (r"fanatics", FAN),
           (r"rsi|rush street|betrivers|bet rivers|playsugarhouse|sugarhouse", RSI), (r"mgm|borgata", MGM),
           (r"caesars|harrah|william hill|horseshoe", CZR), (r"bet ?365", B365),
           (r"penn|espn|thescore|hollywood|barstool", PENN), (r"hard ?rock", HRD), (r"bally", BALLY),
           (r"licensee only|unknown|mixed", NOT_REPORTED)]


def _parent_alias(x):
    for pat, parent in ALIASES:
        if re.search(pat, x, re.I):
            return parent
    return x if x in PARENT_ORDER else OTHER


SPLIT = "Split across apps (assumed shares)"


def _split(text):
    """'BetMGM 30%; DraftKings 50%' -> [('BetMGM', 0.3), ('DraftKings', 0.5)] (None if not a split)."""
    parts = re.findall(r"([^;%]+?)\s*(\d+(?:\.\d+)?)\s*%", text or "")
    return [(n.strip(" ,;"), float(x) / 100) for n, x in parts] if len(parts) > 1 else None


def allocate(state, name, product=""):
    """[(brand, parent, fraction, basis)] - one entry, or several when a licensee's revenue
    is split between apps by assumed shares in data/operator_map_overrides.csv."""
    global _OVR
    if _OVR is None:
        _OVR = _overrides()
    n = _clean(name)
    vert = "osb" if product == "osb" else "igaming" if product.startswith("igaming") else ""
    o = _OVR.get((state, n.lower(), vert)) or _OVR.get((state, n.lower(), ""))
    sp = _split(o.get("app")) if o else None
    if sp:
        basis = "manual assumed split: " + (o.get("basis") or o.get("app"))
        return [(b, _parent_alias(b), f, basis) for b, f in sp]
    brand, parent, basis = classify(state, name, product)
    return [(brand, parent, 1.0, basis)]


def classify(state, name, product=""):
    """(brand, parent, basis) for a reported operator name."""
    global _OVR
    if _OVR is None:
        _OVR = _overrides()
    n = _clean(name)
    vert = "osb" if product == "osb" else "igaming" if product.startswith("igaming") else ""
    o = _OVR.get((state, n.lower(), vert)) or _OVR.get((state, n.lower(), ""))
    if o and _split(o.get("app")):
        return o["app"].strip(), SPLIT, "manual assumed split: " + (o.get("basis") or o["app"].strip())
    if o and (o.get("app") or o.get("parent") or "").strip():
        parent = _parent_alias((o.get("parent") or o.get("app") or "").strip())
        return ((o.get("app") or o.get("brand") or n).strip(), parent,
                "manual mapping: " + (o.get("basis") or "entered in data/operator_map_overrides.csv"))
    if state == "CT" and n.startswith("Mohegan Digital") and product.startswith("igaming"):
        return ("FanDuel Casino (Mohegan Digital)", FLUTTER,
                "CT online casino has two operators, DraftKings (MPI) and FanDuel (Mohegan Digital); owner's correction, Dec 2026")
    if state == "DE" and product.startswith("igaming"):
        return ("BetRivers (Delaware Lottery platform)", RSI,
                "Delaware Lottery's iGaming runs on Rush Street Interactive's platform; revenue counted to RSI (owner's correction, Dec 2026)")
    for st, pat, brand, parent, basis in RULES:
        if st not in ("*", state):
            continue
        if re.search(pat, n, re.I):
            return brand or n, parent, basis
    return n, OTHER, ""


def in_rollup(parent):
    """Parent-company totals use only rows where the brand is known."""
    return parent not in (NOT_REPORTED, STATE_RUN)
