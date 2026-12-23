"""Corporate side: what each rating pays over Treasuries, what investors KEPT of it, and whether the entry spread mattered.

Index returns and spreads: ICE BofA US / euro high-yield / emerging-market corporate indices via TradingView's FRED feed.
"Kept" = the index's yearly return minus a government-bond mix of the SAME duration over the same months (the index's
duration is estimated each month from its own returns and yields; Bunds for the euro index, Treasuries for the rest). The difference between
the average spread and that figure is what defaults, downgrades and spread moves took.
"""
import numpy as np
import pandas as pd

from . import gov as G
from . import maths as M
from . import signals as X

# id: (label, total-return series, spread series, yield series, IG?)
IDX = {"IG": ("US investment grade", "BAMLCC0A0CMTRIV", "BAMLC0A0CM", "BAMLC0A0CMEY", True),
       "AAA": ("US AAA", "BAMLCC0A1AAATRIV", "BAMLC0A1CAAA", "BAMLC0A1CAAAEY", True),
       "AA": ("US AA", "BAMLCC0A2AATRIV", "BAMLC0A2CAA", "BAMLC0A2CAAEY", True),
       "A": ("US A", "BAMLCC0A3ATRIV", "BAMLC0A3CA", "BAMLC0A3CAEY", True),
       "BBB": ("US BBB", "BAMLCC0A4BBBTRIV", "BAMLC0A4CBBB", "BAMLC0A4CBBBEY", True),
       "HY": ("US high yield", "BAMLHYH0A0HYM2TRIV", "BAMLH0A0HYM2", "BAMLH0A0HYM2EY", False),
       "BB": ("US BB", "BAMLHYH0A1BBTRIV", "BAMLH0A1HYBB", "BAMLH0A1HYBBEY", False),
       "B": ("US B", "BAMLHYH0A2BTRIV", "BAMLH0A2HYB", "BAMLH0A2HYBEY", False),
       "CCC": ("US CCC and below", "BAMLHYH0A3CMTRIV", "BAMLH0A3HYC", "BAMLH0A3HYCEY", False),
       "EHY": ("Euro high yield", "BAMLHE00EHYITRIV", "BAMLHE00EHYIOAS", "BAMLHE00EHYIEY", False),
       "EM": ("Emerging-market corporates (US$)", "BAMLEMCBPITRIV", "BAMLEMCBPIOAS", "BAMLEMCBPIEY", False)}
SPREAD_ONLY = {"ASIA": ("Asia emerging corporates (US$)", "BAMLEMRACRPIASIAOAS"),
               "LATAM": ("Latin America corporates (US$)", "BAMLEMRLCRPILAOAS")}
BUCKETS = {"HY": [0, 3, 4, 5, 7, 99], "IG": [0, 1, 1.25, 1.75, 2.5, 99]}
SIG = {"level": "Spread level: how much extra yield you start with (pts)",
       "trend": "Spread trend: spread now below its level 3 months ago (pts)",
       "banks": "Bank lending: net % of US banks easing standards on business loans"}


def ser(cr, code):
    return cr["FRED:" + code]


def month(x):
    return G.month_end(x)


def index_duration(r, ey, win=60):
    """The index's own duration, estimated: month's return minus a month of yield = -duration x yield change.
    Rolling 60-month fit through the origin; the first 60 months use the first full window."""
    dy = ey.diff()
    exc = r - ey.shift(1) / 12
    num, den = (exc * dy).rolling(win, min_periods=win).sum(), (dy * dy).rolling(win, min_periods=win).sum()
    return (-num / den).bfill().clip(0.5, 12)


def matched(gov, dur, f=2):
    """Monthly return of a government bond mix whose modified duration equals `dur` at each month's start.
    gov = (month-end yield panel, monthly return panel)."""
    p, ret = gov
    mod = np.column_stack([M.par_mod(p[n].shift(1).values, n, f) for n in p.columns])
    got, want = ret[p.columns].values, dur.reindex(p.index).values
    out = np.full(len(p), np.nan)
    for i in range(1, len(p)):
        ok = np.isfinite(mod[i]) & np.isfinite(got[i])
        if np.isfinite(want[i]) and ok.sum() >= 2:
            out[i] = np.interp(want[i], mod[i][ok], got[i][ok])
    return pd.Series(out, index=p.index).reindex(ret.index)


def prepare(cr, us, de):
    """{index: DataFrame(r index return, g matched government return, o spread, d duration)} by month."""
    out = {}
    for k, (_, tr, oas, ey, _) in IDX.items():
        r = month(ser(cr, tr)).pct_change(fill_method=None) * 100
        y = month(ser(cr, ey)).reindex(r.index)
        d = index_duration(r, y)
        z = pd.DataFrame({"r": r, "o": month(ser(cr, oas)).reindex(r.index), "d": d})
        z["g"] = matched(de if k == "EHY" else us, d.shift(1).bfill(), 1 if k == "EHY" else 2).reindex(r.index)
        out[k] = z[z.index >= y.first_valid_index()]
    return out


def table(cr, Z):
    """One row per index: today's spread and its place in history, average spread, what was kept, worst stretch."""
    out = {}
    cagr = lambda s: (np.prod(1 + s.values / 100) ** (12 / len(s)) - 1) * 100
    for k, (lab, tr, oas, ey, ig) in IDX.items():
        o, z = ser(cr, oas), Z[k].dropna()
        rr, gg = float(cagr(z["r"])), float(cagr(z["g"]))
        W = (12, 36, 60, 120)
        out[k] = {"label": lab, "ig": ig, "oas": float(o.iloc[-1]), "ey": float(ser(cr, ey).iloc[-1]),
                  "date": str(o.index[-1].date()), "pct": float((o <= o.iloc[-1]).mean() * 100),
                  "from": str(z.index[0]), "n": len(z), "ret": rr, "gov": gg, "kept": rr - gg,
                  "avg_oas": float(Z[k]["o"].shift(1).reindex(z.index).mean()), "dur": float(z["d"].iloc[-1]),
                  "vol": float(z["r"].std() * 12 ** .5), "dd": G.drawdown(Z[k]["r"]),
                  "worst12": float(G.roll12(Z[k]["r"]).min()),
                  "win": {str(w): G.window(Z[k]["r"], w) for w in W},
                  "win_gov": {str(w): G.window(Z[k]["g"], w) for w in W}}
    for k, (lab, oas) in SPREAD_ONLY.items():
        o = ser(cr, oas)
        out[k] = {"label": lab, "ig": None, "oas": float(o.iloc[-1]), "date": str(o.index[-1].date()),
                  "pct": float((o <= o.iloc[-1]).mean() * 100), "from": str(o.index[0].to_period("M")),
                  "avg_oas": float(o.mean())}
    return out


def buckets(Z, k):
    """Next-12-month return over matched Treasuries by the spread you started with; `spells` = separate visits."""
    z = Z[k]
    d = pd.DataFrame({"y": X.fwd12(z["r"]) - X.fwd12(z["g"]), "o": z["o"]})
    e, now, out = BUCKETS[k], float(z["o"].dropna().iloc[-1]), []
    for a, b in zip(e, e[1:]):
        hit = (d["o"] >= a) & (d["o"] < b)
        y = d[hit & d["y"].notna()]["y"]
        out.append({"lo": a, "hi": b, "n": int(len(y)), "spells": int((hit & ~hit.shift(1, fill_value=False)).sum()),
                    "here": bool(a <= now < b), "avg": float(y.mean()) if len(y) else None,
                    "win": float((y > 0).mean() * 100) if len(y) else None, "worst": float(y.min()) if len(y) else None})
    return {"now": now, "rows": out, "from": str(d.dropna().index.min())}


def study(cr, Z):
    sl = ser(cr, "DRTSCILM")
    sl = sl.groupby(sl.index.to_period("M")).last()
    sl = sl.reindex(pd.period_range(sl.index.min(), sl.index.max() + 4, freq="M")).ffill(limit=3).shift(1)   # out a month later
    out = {}
    for k in ("IG", "HY"):
        z = Z[k]
        y, o = X.fwd12(z["r"]) - X.fwd12(z["g"]), z["o"]
        for s, x in {"level": o, "trend": o.shift(3) - o, "banks": (-sl).reindex(o.index)}.items():
            d = pd.DataFrame({"g": k, "t": o.index, "x": x.values, "y": y.values})
            out[f"{k}_{s}"] = {**X.study(d), "idx": k, "sig": s, "now": float(x.dropna().iloc[-1])}
    return out
