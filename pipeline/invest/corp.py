"""Corporate bonds by issuer country: one small file per country plus the per-country summary for the World page.

Spread = bond yield minus the same-currency government yield at the bond's own maturity ON THE BOND'S OWN PRICE DATE. The
feed's own spread is used when the price is current; European-listed bonds froze on 2026-11-11 when the TradingView screener
closed, and an old yield against today's curve would show a move in Bunds as a move in credit.
`rv` = the bond's spread minus the median of its peers (same currency, rating notch and maturity bucket; at least 10 bonds
from 5 issuers, else the whole rating band). Positive = pays more than similar bonds, usually for a reason: read the flags.
"""
import datetime as dt
import json
import re
from collections import Counter, defaultdict

import numpy as np

import config as C
from . import maths as M

ISO = {"United States": "US", "Germany": "DE", "United Kingdom": "GB", "France": "FR", "Canada": "CA", "Japan": "JP",
       "Switzerland": "CH", "Australia": "AU", "Spain": "ES", "Sweden": "SE", "Denmark": "DK", "Netherlands": "NL",
       "Italy": "IT", "Norway": "NO", "China": "CN", "Brazil": "BR", "Finland": "FI", "Mexico": "MX", "Ireland": "IE",
       "Hong Kong": "HK", "Luxembourg": "LU", "South Korea": "KR", "India": "IN", "Chile": "CL", "Bermuda": "BM",
       "United Arab Emirates": "AE", "Singapore": "SG", "Belgium": "BE", "Saudi Arabia": "SA", "Argentina": "AR",
       "Colombia": "CO", "Turkey": "TR", "Peru": "PE", "Poland": "PL", "Israel": "IL", "Indonesia": "ID", "Taiwan": "TW",
       "Malaysia": "MY", "Thailand": "TH"}
GOVCCY = {"USD": "US", "EUR": "DE", "GBP": "GB", "CHF": "CH", "SEK": "SE", "NOK": "NO", "DKK": "DK", "AUD": "AU", "CAD": "CA",
          "JPY": "JP", "PLN": "PL", "HKD": "HK", "SGD": "SG"}
BANDS = [("AA", 720, 760), ("A", 690, 720), ("BBB", 660, 690), ("BB", 630, 660), ("B", 600, 630), ("CCC", 530, 600)]
BUCK = [(1, 3), (3, 5), (5, 7), (7, 10), (10, 20), (20, 50)]
F = {"call": 1, "frn": 2, "conv": 4, "perp": 8, "sec": 16, "dist": 32, "down": 64, "up": 128, "agency": 256, "old": 512}
COLS = ["sym", "desc", "iss", "fam", "ccy", "px", "cpn", "mat", "yrs", "y", "mac", "mod", "cvx", "spr", "rt", "snp", "mdy", "fit",
        "imp", "out", "rv", "fl", "pd"]
MINB = 5


def band(code):
    return next((b for b, lo, hi in BANDS if code is not None and lo <= code < hi), None)


def bucket(y):
    y = round(y, 2)                                      # as written to the file, so the page lists the same bonds
    return next((i for i, (a, b) in enumerate(BUCK) if a <= y < b), None)


def curves_on(long_by, iso, day, cache):
    """[(tenor, yield)] of a government curve at the last close on or before `day` (within 7 days)."""
    if (iso, day) not in cache:
        pts = []
        for n, x in long_by.get(iso, {}).items():
            z = x[:day]
            if len(z) and (np.datetime64(day) - z.index[-1].to_datetime64()) <= np.timedelta64(7, "D"):
                pts.append((n, float(z.iloc[-1])))
        cache[(iso, day)] = sorted(pts)
    return cache[(iso, day)]


def load(gov_daily, asof):
    B = json.loads((C.WEBDATA / "bonds.json").read_text())
    ix = {c: i for i, c in enumerate(B["cols"])}
    A = json.loads((C.WEBDATA / "actions.json").read_text())["rows"]
    year = (dt.date.fromisoformat(asof) - dt.timedelta(days=365)).isoformat()
    moved = defaultdict(Counter)
    for a in A:
        if a["date"] >= year:
            moved[a["fam"]][a["dir"]] += 1
    impl = {r["t"]: r.get("implied") for r in json.loads((C.WEBDATA / "issuers.json").read_text())["rows"]}
    fresh = (dt.date.fromisoformat(asof) - dt.timedelta(days=5)).isoformat()
    rows, cache, skipped = [], {}, Counter()
    for r in B["rows"]:
        g = lambda k: r[ix[k]]
        yrs, desc = g("years"), g("desc") or g("name") or ""
        y = g("ytw") if g("ytw") is not None else g("ytm")
        if y is None or (y == 0 and (g("coupon") or 0) > 0) or g("price") is None:
            skipped["no yield"] += 1
            continue
        if yrs is None or yrs <= 0:
            skipped["no maturity"] += 1
            continue
        pday, ccy, fl = str(g("px_date"))[:10], g("ccy") or "USD", 0
        perp = yrs > 50 or bool(re.search(r"\bperp", desc, re.I))
        if re.search(r"callable|\bclbl\b|redeemable", desc, re.I) or (g("ytw") is not None and g("ytm") is not None
                                                                      and g("ytw") < g("ytm") - 0.05):
            fl |= F["call"]
        if re.search(r"\bFRN\b|float|fltg", desc, re.I):
            fl |= F["frn"]
        if re.search(r"\bconv", desc, re.I):
            fl |= F["conv"]
        fl |= F["perp"] * perp | F["sec"] * bool(g("secured")) | F["dist"] * bool(g("distressed"))
        mv = moved.get(g("fam") or g("prefix"), {})
        fl |= F["down"] * (mv.get("down", 0) > mv.get("up", 0)) | F["up"] * (mv.get("up", 0) > mv.get("down", 0))
        fl |= F["agency"] * (g("kind") == "government") | F["old"] * (pday < fresh)
        spr = g("gs")
        if pday < fresh or spr is None:
            pts = curves_on(gov_daily, GOVCCY.get(ccy, ""), pday, cache) if not perp else []
            spr = (y - M.curve_at(pts, min(yrs, 30))) * 100 if len(pts) >= 2 else None
        rated = lambda k: g(k) if g(k) and g(k) > 500 else None                     # 500 = not rated or withdrawn
        rows.append({"sym": g("sym"), "desc": desc, "iss": g("issuer") or "", "fam": g("fam") or g("prefix") or "", "ccy": ccy,
                     "px": g("price"), "cpn": g("coupon"), "mat": g("maturity"), "yrs": yrs, "y": y, "mac": g("mac"), "mod": g("dur"),
                     "cvx": g("cvx"), "spr": spr, "rt": rated("official"), "snp": rated("snp"), "mdy": rated("moodys"), "fit": rated("fitch"),
                     "imp": impl.get(g("fam")), "out": g("out"), "fl": fl, "pd": pday, "country": g("country"), "rv": None})
    return rows, skipped


def relative_value(rows):
    plain = F["frn"] | F["conv"] | F["perp"] | F["sec"] | F["dist"]
    notch, wide = defaultdict(list), defaultdict(list)
    for r in rows:
        b = bucket(r["yrs"])
        if r["spr"] is None or r["rt"] is None or r["rt"] <= 500 or b is None or r["fl"] & plain:
            continue
        r["_k"] = (r["ccy"], r["rt"], b)
        r["_w"] = (r["ccy"], band(r["rt"]), b)
        notch[r["_k"]].append(r)
        wide[r["_w"]].append(r)
    ok = lambda v: len(v) >= 10 and len({x["fam"] for x in v}) >= 5
    med = {k: float(np.median([x["spr"] for x in v])) for d in (notch, wide) for k, v in d.items() if ok(v)}
    for r in rows:
        k, w = r.pop("_k", None), r.pop("_w", None)
        m = med.get(k, med.get(w))
        r["rv"] = None if m is None or k is None else r["spr"] - m


def cells(rows, main):
    """Medians [n, yield, spread bp, Macaulay, years, same-day government yield] of plain bonds in the main currency, keyed
    rating band + maturity bucket ("BBB2"), band + "m" for 3-7 years, and "G" + bucket for every rating together."""
    odd, box = F["frn"] | F["conv"] | F["perp"] | F["dist"], {}
    for r in rows:
        if r["ccy"] != main or r["spr"] is None or r["fl"] & odd or r["yrs"] < 1:
            continue
        b, g = bucket(r["yrs"]), band(r["rt"])
        if b is None:
            continue
        for k in [f"G{b}"] + ([f"{g}{b}"] if g else []) + ([f"{g}m"] if g and b in (1, 2) else []):
            box.setdefault(k, []).append((r["y"], r["spr"], r["mac"], r["yrs"], r["y"] - r["spr"] / 100))
    med = lambda v: float(np.median([x for x in v if x is not None]))
    return {k: [len(v)] + [round(med(c), d) for c, d in zip(zip(*v), (2, 0, 1, 1, 2))] for k, v in sorted(box.items()) if len(v) >= 3}


def summary(rows):
    """Per country: main currency, counts, and the 3-7 year medians that compare like with like."""
    s = {"n": len(rows), "ccy": Counter(r["ccy"] for r in rows).most_common(5)}
    s["main"] = s["ccy"][0][0]
    plain = F["frn"] | F["conv"] | F["perp"] | F["dist"]
    for k, lo, hi in (("ig", 660, 760), ("hy", 530, 660)):
        z = [r for r in rows if r["ccy"] == s["main"] and r["rt"] and lo <= r["rt"] < hi and 3 <= r["yrs"] < 7
             and r["spr"] is not None and not r["fl"] & plain]
        s[k] = {"n": len(z), "y": round(float(np.median([r["y"] for r in z])), 2), "spr": round(float(np.median([r["spr"] for r in z]))),
                "mac": round(float(np.median([r["mac"] for r in z if r["mac"]])), 1)} if len(z) >= MINB else {"n": len(z)}
    s["cells"] = cells(rows, s["main"])
    s["issuers"] = len({r["fam"] for r in rows})
    s["old"] = sum(bool(r["fl"] & F["old"]) for r in rows)
    s["price_date"] = Counter(r["pd"] for r in rows).most_common(1)[0][0]
    return s


R = {"px": 3, "cpn": 3, "yrs": 2, "y": 3, "mac": 2, "mod": 2, "cvx": 1, "spr": 0, "rv": 0}


def put(path, doc):
    """Whole or not at all: a publish can copy this folder at any moment."""
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False))
    tmp.replace(path)


def write(rows, outdir, asof, generated):
    """Bond lists of every country with 5+ priced bonds: corp_US.json, and corp_rest.json = {iso2: list} for the others.
    Two files, not one per country: the public site is at its file limit, so each extra file pushes a company page out.
    Returns {iso2: summary}."""
    by, out, rest = defaultdict(list), {}, {}
    for r in rows:
        if r["country"] in ISO:
            by[ISO[r["country"]]].append(r)
    name = {v: k for k, v in ISO.items()}
    for iso, z in by.items():
        if len(z) < MINB:
            continue
        z.sort(key=lambda r: -(r["out"] or 0))
        issuers = sorted({r["iss"] for r in z})
        ii = {n: i for i, n in enumerate(issuers)}
        data = []
        for r in z:
            v = []
            for c in COLS:
                x = r[c]
                if c == "iss":
                    x = ii[x]
                elif c == "out":
                    x = None if x is None else int(x)
                elif c in R and x is not None:
                    x = round(x, R[c]) if R[c] else int(round(x))
                v.append(x)
            data.append(v)
        s = {"name": name[iso], **summary(z)}
        doc = {"meta": {"as_of": asof, "generated": generated, "country": iso, **s}, "cols": COLS, "flags": F, "issuers": issuers,
               "rows": data}
        out[iso] = s
        if iso == "US":
            put(outdir / "corp_US.json", doc)
        else:
            rest[iso] = doc
    put(outdir / "corp_rest.json", rest)
    return out
