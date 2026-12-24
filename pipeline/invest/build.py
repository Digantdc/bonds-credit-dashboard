#!/usr/bin/env python3
"""build.py — data for the Invest tab (web/invest.js).

    cd pipeline && python3 -m invest.build              # after the main bonds build; ~40 s
    cd pipeline && python3 -m invest.build --offline    # no network: cached reference files, stored histories

Writes web/data/invest/: world.json (22 government markets, signals, funds, per-country corporate summary), corp_US.json and
corp_rest.json (every priced bond, by country of the issuer), issues_US.json / issues_SG.json (government bonds by issue) and _local.json
(every figure worked out from the ICE BofA indices: localhost only, the public build never copies it).
Run invest.series first (run_all.sh does). Method notes: docs/INVEST.md. Any failure leaves the last good files in place.
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as C  # noqa: E402
from invest import corp, credit, gov as G, issues, maths as M, series as S, signals as X  # noqa: E402

OUT = C.WEBDATA / "invest"
SHOCKS = [-200, -100, -50, 0, 50, 100, 200]
WIN = (12, 36, 60, 120)
EDGES = {"carry": [-99, 0, 1, 2, 3, 99], "real": [-99, 0, 1, 2, 3, 99], "cushion": [-9, .5, .75, 1, 1.5, 99]}
SCORED = ("carry", "real", "cushion")
# ICE licenses its bond indices for internal use only (off the public site since 2026-12-24): these watch rows go to _local.json
ICE_WATCH = ("ig", "hy", "bbgap", "cccgap")
SP = {**{v: k for k, v in C.RATING_SP.items()}, **{v: k for k, v in C.RATING_MOODYS.items()}}


def rnd(o, d=3):
    if isinstance(o, dict):
        return {str(k): rnd(v, d) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [rnd(v, d) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else round(float(o), d)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def last_curve(dly):
    """Newest day the market printed, and every tenor that printed within 10 days of it."""
    day = max(x.index[-1] for x in dly.values())
    return day, [(n, float(x.iloc[-1])) for n, x in sorted(dly.items()) if (day - x.index[-1]).days <= G.STALE_DAYS]


def ladder(iso, p, r, dly, f, fx, cash, cash_b):
    """One entry per quoted tenor: today's bond, the next 12 months, and what it returned."""
    day, pts = last_curve(dly)
    now = p.index[-1]
    full = r[r.index < pd.Timestamp.today().to_period("M")]           # finished months only
    c0 = pts[0][1]
    out = {}
    for n, y in pts:
        x = dly[n]
        roll = M.curve_at([q for q in pts if q[0] <= n], n - 1) if n > 1 else y
        if n > 1 and pts[0][0] == n:
            roll = y                                                  # nothing shorter is quoted: no roll-down assumed
        k = M.risk(y, n, y, f)
        ten = x[x.index > day - pd.DateOffset(years=10)]
        hold = M.year_return(y, n, roll, f)
        vol = float(x.diff().iloc[-250:].std() * np.sqrt(252) * 100)
        e = {"y": y, **k, "roll": (y - roll) * 100, "carry": float(hold), "vol": vol,
             "chg": {t: (y - float(x.iloc[-1 - b])) * 100 if len(x) > b else None for t, b in (("1W", 5), ("1M", 21), ("3M", 63), ("1Y", 252))},
             "pct10": float((ten <= y).mean() * 100) if len(ten) > 1250 else None, "since": str(x.index[0].date()),
             "lo10": float(ten.min()), "hi10": float(ten.max()),
             "pay": [float(M.year_return(y, n, roll + s / 100, f)) for s in SHOCKS]}
        if n > 1:
            e["cush"] = float(M.par_cushion(np.array([y]), n, np.array([roll]), f)[0])
            e["cush_cash"] = float(M.par_cushion(np.array([y]), n, np.array([roll]), f, target=c0)[0])
            e["cush_yrs"] = e["cush"] / vol if vol > 0 else None
            mod1 = M.risk(y, n - 1, y, f)["mod"]
            e["per_risk"] = (e["carry"] - c0) / (mod1 * vol / 100) if vol > 0 else None
        m = full[n] if n in full else pd.Series(dtype=float)
        t = G.tail(m)
        e["hist"] = {"L": [G.window(m, w) for w in WIN]}
        for b in ("SGD", "USD"):
            if fx.get(b) is None:
                continue
            u = ((1 + m / 100) * (1 + fx[b].reindex(m.index) / 100) - 1) * 100
            h = m - cash.reindex(m.index) + cash_b[b].reindex(m.index)
            e["hist"][b] = [G.window(u, w) for w in WIN]
            e["hist"][b + "h"] = [G.window(h, w) for w in WIN]
        if len(t) >= 24:
            y12 = G.roll12(t).dropna()
            e["all"] = {"cagr": float((np.prod(1 + t.values / 100) ** (12 / len(t)) - 1) * 100), "from": str(t.index[0]), "n": len(t),
                        "dd": G.drawdown(m), "win12": float((y12 > 0).mean() * 100), "worst12": float(y12.min()), "best12": float(y12.max())}
        yrs = m.groupby(m.index.year)
        e["cal"] = {int(yy): (float(G.compound(z.values)) if z.notna().all() and (len(z) == 12 or yy == now.year) else None)
                    for yy, z in yrs if yy >= now.year - 9}
        out[n] = e
    return str(day.date()), out


def growth(r, tens, months=120):
    full = r[r.index < pd.Timestamp.today().to_period("M")].iloc[-months:]
    out = {"start": str(full.index[0] - 1)}
    for n in tens:
        if n in full and full[n].notna().all():
            out[str(n)] = [100.0] + list(np.round(100 * np.cumprod(1 + full[n].values / 100), 1))
    return out


def evidence(D):
    """Study + fixed round-number buckets for each government signal, and the count-of-three score."""
    out, per = {}, {}
    for s, lab in X.GOV.items():
        d = D[D["s"] == s][["g", "t", "x", "y"]]
        out[s] = {"name": lab, **X.study(d)}
        ok = {g: X.slope(z) for g, z in d.groupby("g")}
        per[s] = {g: bool(v["b"] > 0) for g, v in ok.items() if v}
        out[s]["right"] = [sum(per[s].values()), len(per[s])]
        if s in EDGES:
            e = EDGES[s]
            z = d.dropna()
            out[s]["buckets"] = [bucket_row(z[(z["x"] >= a) & (z["x"] < b)], a, b) for a, b in zip(e, e[1:])]
    w = D[D["s"].isin(SCORED)].pivot_table(index=["g", "t"], columns="s", values="x").dropna()
    y = D[D["s"] == "carry"].set_index(["g", "t"])["y"].reindex(w.index)
    d = pd.DataFrame({"x": (w >= 1).sum(axis=1).astype(float), "y": y}).reset_index()
    z = d.dropna()
    score = {**X.study(d), "rows": [bucket_row(z[z["x"] == k], k, k) for k in range(4)],
             "right": [sum(bool((X.slope(q) or {"b": -1})["b"] > 0) for _, q in d.groupby("g")), d["g"].nunique()]}
    return out, score, per


def bucket_row(z, a, b):
    post = z[z["t"] >= X.SPLIT]["y"]
    late = z[(z["t"] >= pd.Period("2021-01", "M")) & (z["t"] <= pd.Period("2022-12", "M"))]["y"]
    return {"lo": a, "hi": b, "late": float(late.mean()) if len(late) >= 6 else None, "n": len(z), "avg": float(z["y"].mean()) if len(z) else None, "win": float((z["y"] > 0).mean() * 100) if len(z) else None,
            "p10": float(z["y"].quantile(.1)) if len(z) else None, "worst": float(z["y"].min()) if len(z) else None,
            "post": float(post.mean()) if len(post) >= 24 else None, "n_post": len(post)}


def watch(cr, dly_us, actions, asof):
    """What a rates or credit desk checks each morning: today, and where it sits in its own history."""
    s = lambda c: credit.ser(cr, c)
    y = lambda n: dly_us[n]
    raw = cr["TVC:MOVE"]
    items = [("slope", (y(10) - y(2)).dropna() * 100, "bp"), ("move", raw, "bp a year"), ("tp", s("THREEFYTP10") * 100, "bp"),
             ("real", s("DFII10"), "%"), ("be", s("T10YIE"), "%"), ("ig", s("BAMLC0A0CM") * 100, "bp"), ("hy", s("BAMLH0A0HYM2") * 100, "bp"),
             ("bbgap", (s("BAMLH0A1HYBB") - s("BAMLC0A4CBBB")).dropna() * 100, "bp"),
             ("cccgap", (s("BAMLH0A3HYC") - s("BAMLH0A2HYB")).dropna() * 100, "bp"), ("banks", s("DRTSCILM"), "% net")]
    out = []
    for k, x, u in items:
        if len(x) < 100:
            continue
        ago = x[x.index <= x.index[-1] - pd.DateOffset(months=3)]
        out.append({"k": k, "v": float(x.iloc[-1]), "u": u, "pct": float((x <= x.iloc[-1]).mean() * 100), "from": str(x.index[0].year),
                    "date": str(x.index[-1].date()), "ago": float(ago.iloc[-1]) if len(ago) else None})
    q = (dt.date.fromisoformat(asof) - dt.timedelta(days=90)).isoformat()
    r = [a for a in actions if a["date"] >= q and a.get("agency") in ("snp", "fitch")]
    dn, up = sum(a["dir"] == "down" for a in r), sum(a["dir"] == "up" for a in r)
    out.append({"k": "drift", "v": dn / up if up else None, "u": "down per up", "dn": dn, "up": up, "date": asof})
    return out


def funds(sgx):
    src = json.loads((S.DIR / "funds.json").read_text())["rows"]
    e = json.loads((S.SP / "web" / "data" / "etf.json").read_text())
    ix = {c: i for i, c in enumerate(e["cols"])}
    us = {r[ix["s"]]: r for r in e["rows"]}
    u = json.loads((S.SP / "data" / "etf" / "ucits_scan.json").read_text())
    eu = {k.split(":")[1]: v for k, v in u["rows"].items() if k.startswith("LSE:")}
    out = []
    for r in src:
        a, b, g = us.get(r.get("us")), eu.get(r.get("eu")), ((sgx or {}).get("rows") or {}).get(r.get("sg"))
        x = {k: r[k] for k in ("c", "side", "what")}
        if a:
            pc = lambda k: None if a[ix[k]] is None else a[ix[k]] * 100
            x["us"] = {"t": r["us"], "n": a[ix["n"]], "er": pc("er"), "aum": a[ix["aum"]], "r1y": pc("r1y"), "a5y": pc("a5y"), "yld": pc("yld")}
        if b:
            x["eu"] = {"t": r["eu"], "n": b["description"], "er": b["expense_ratio"], "aum": b["aum"], "ccy": b["currency"]}
        if g:
            x["sg"] = {"t": r["sg"], "n": g["n"], "er": g["er"], "aum": g["aum"], "ccy": g["ccy"]}
        if a or b or g:
            out.append(x)
    return {"us_as_of": e["as_of"], "eu_as_of": u["fetched"][:10], "sg_as_of": (sgx or {}).get("fetched"), "rows": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    gen = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    L, MC, CR, FX = (S.split(pd.read_parquet(S.DIR / f"{n}.parquet")) for n in ("gov", "macro", "credit", "fx"))
    none = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    econ = lambda iso, k: MC.get(f"ECONOMICS:{iso}{k}", none)
    fxm = {c: credit.month(x) for c, x in FX.items()}
    fxm["USD"] = pd.Series(1.0, index=fxm["SGD"].index)
    P, R, DLY, CASH, rows = {}, {}, {}, {}, []
    for iso, (_, _, f) in G.MK.items():
        p, d = G.panel(iso, L)
        p = p[p.index >= "1980-01"]
        P[iso], DLY[iso], R[iso] = p, d, G.monthly_returns(p, f)
        CASH[iso], _ = G.cash_returns(p)
        ft = X.features(iso, p, d, econ(iso, "IRYY"), f)
        y = X.fwd12(R[iso][10]) - X.fwd12(CASH[iso])
        rows += [pd.DataFrame({"g": iso, "t": p.index, "x": ft[s].values, "y": y.values, "s": s}) for s in X.GOV]
    D = pd.concat(rows)
    today = {k: x.iloc[-1] for k, x in D.groupby(["g", "s"])["x"]}
    sig, score, per = evidence(D)
    rt = issues.cached("ratings.json", issues.ratings, 7, a.offline) or {"by": {}, "fetched": None}
    debt = json.loads((C.WEBDATA / "sovereign" / "debt.json").read_text())["countries"]
    iso3 = {k: v["iso3"] for k, v in json.loads((C.WEBDATA / "sovereign" / "curves.json").read_text())["markets"].items()}
    cash_b = {"SGD": CASH["SG"], "USD": CASH["US"]}
    MKT = {}
    for iso, (name, ccy, f) in G.MK.items():
        fx = {}
        for b in ("SGD", "USD"):
            rate = fxm[b] / fxm[ccy]                                  # base currency per unit of local
            fx[b] = rate.pct_change(fill_method=None) * 100 if b != ccy else rate * 0
        asof, lad = ladder(iso, P[iso], R[iso], DLY[iso], f, fx, CASH[iso], cash_b)
        cpi, pol = econ(iso, "IRYY"), econ(iso, "INTR")
        now = {s: today[iso, s] for s in X.GOV}
        val = [now[s] for s in SCORED]
        codes = [SP.get(v["r"]) for v in (rt["by"].get(iso) or {}).values()]
        codes = [c for c in codes if c]
        ds = (debt.get(iso3.get(iso)) or {}).get("series", {})
        fis = {}
        ly = (debt.get(iso3.get(iso)) or {}).get("last_actual_year")
        for k in ("debt_gdp", "balance_gdp", "interest_rev_pct"):
            v = ds.get(k)
            if isinstance(v, dict) and v.get(str(ly)) is not None:
                fis[k] = v[str(ly)]
        MKT[iso] = {"name": name, "ccy": ccy, "as_of": asof, "rating": rt["by"].get(iso), "code": float(np.mean(codes)) if codes else None,
                    "cash": [int(min(lad)), lad[min(lad)]["y"]], "cpi": [float(cpi.iloc[-1]), str(cpi.index[-1].date())] if len(cpi) else None,
                    "policy": [float(pol.iloc[-1]), str(pol.index[-1].date())] if len(pol) else None, "fiscal": {**fis, "year": ly},
                    "entry": {**now, "score": sum(v >= 1 for v in val) if all(np.isfinite(val)) else None,
                              "here": {s: per[s].get(iso) for s in SCORED}},
                    "ladder": lad, "growth": growth(R[iso], [n for n in (2, 5, 10, 30, 20) if n in lad])}
    asof = json.loads((C.WEBDATA / "bonds.json").read_text())["meta"]["as_of"]
    Z = credit.prepare(CR, (P["US"], R["US"]), (P["DE"], R["DE"]))
    done = lambda z: z[z.index < pd.Timestamp.today().to_period("M")]
    Zc = {k: done(z) for k, z in Z.items()}
    ctab = credit.table(CR, Zc)
    for k, z in Zc.items():
        yrs = z["r"].groupby(z.index.year)
        ctab[k]["cal"] = {int(y): float(G.compound(v.values)) for y, v in yrs if y >= z.index[-1].year - 9 and v.notna().all()}
        ctab[k]["keptw"] = {w: (ctab[k]["win"][w] - ctab[k]["win_gov"][w]) if None not in (ctab[k]["win"][w], ctab[k]["win_gov"][w]) else None
                            for w in ctab[k]["win"]}
    q = {k: Z[k]["o"].iloc[::-3].iloc[::-1] for k in ("IG", "HY")}
    acts = json.loads((C.WEBDATA / "actions.json").read_text())["rows"]
    desk = watch(CR, DLY["US"], acts, asof)
    # everything worked out from the ICE indices: a file of its own, which the public build always leaves out (docs/INVEST.md)
    ice = {"credit": {"table": ctab, "buckets": {k: credit.buckets(Z, k) for k in ("IG", "HY")}, "signals": credit.study(CR, Z), "names": credit.SIG},
           "watch": [w for w in desk if w["k"] in ICE_WATCH],
           "path": {k: {"start": str(v.index[0]), "step": 3, "v": [round(float(x), 2) for x in v]} for k, v in q.items()}}
    corp.put(OUT / "_local.json", rnd(ice))
    (OUT / "spread_path.json").unlink(missing_ok=True)                # what this file was called until 2026-12-24
    crows, skipped = corp.load(DLY, asof)
    corp.relative_value(crows)
    csum = corp.write(crows, OUT, asof, gen)
    us, sg = (issues.cached(n, fn, 7, a.offline) for n, fn in (("issues_us.json", issues.us), ("issues_sg.json", issues.sg)))
    cj = json.loads((C.WEBDATA / "curve.json").read_text())["treasury"]
    ten = {"US01MY": 1 / 12, "US03MY": .25, "US06MY": .5, "US01Y": 1, "US02Y": 2, "US03Y": 3, "US05Y": 5, "US07Y": 7, "US10Y": 10,
           "US20Y": 20, "US30Y": 30}
    uspts = sorted((n, cj[k]["y"]) for k, n in ten.items() if k in cj)
    for iso, doc, pts in (("US", us, uspts), ("SG", sg, last_curve(DLY["SG"])[1])):
        if doc:
            day = MKT[iso]["as_of"]
            o = {"meta": {"as_of": day, "list_as_of": doc["as_of"], "generated": gen, "ccy": G.MK[iso][1], "bills": doc.get("bills")},
                 "rows": issues.price(doc["rows"], pts, day)}
            corp.put(OUT / f"issues_{iso}.json", o)
    world = {"meta": {"generated": gen, "as_of": max(m["as_of"] for m in MKT.values()), "corp_as_of": asof, "shocks": SHOCKS, "windows": WIN,
                      "ratings_read": rt["fetched"], "split": str(X.SPLIT), "skipped": dict(skipped),
                      "hist_to": str(pd.Timestamp.today().to_period("M") - 1)},
             "markets": MKT, "signals": sig, "score": score, "watch": [w for w in desk if w["k"] not in ICE_WATCH], "funds": funds(issues.cached("funds_sgx.json", issues.sgx_funds, 1, a.offline)), "corp": csum}
    corp.put(OUT / "world.json", rnd(world))
    print(f"invest build: {len(MKT)} government markets, {sum(c['n'] for c in csum.values()):,} corporate bonds in {len(csum)} countries, "
          f"{(OUT / 'world.json').stat().st_size // 1024} KB, as of {world['meta']['as_of']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
