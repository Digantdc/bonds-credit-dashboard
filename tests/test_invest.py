"""Invest tab engine: bond maths against closed forms and hand sums, the rebuilt returns against real Treasury ETFs, the
signal test on synthetic data with a known answer, and the shipped files' internal consistency."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
from invest import build, corp, credit, gov as G, issues, maths as M, series as S, signals as X  # noqa: E402

WEB = ROOT / "web"
DATA = WEB / "data" / "invest"
need_store = pytest.mark.skipif(not (S.DIR / "gov.parquet").exists(), reason="vendor history store not seeded")
need_files = pytest.mark.skipif(not (DATA / "world.json").exists(), reason="invest build not run")


# ── maths ──
def test_par_bond_prices_at_par_and_duration_matches_closed_form():
    for y, n, f in ((5.02, 10, 2), (3.24, 10, 1), (0.5, 30, 2)):
        assert M.dirty(y, n, y, f) == pytest.approx(100, abs=1e-9)
        i = y / 100 / f
        assert M.risk(y, n, y, f)["mod"] == pytest.approx((1 - (1 + i) ** (-n * f)) / (y / 100), rel=1e-9)


def test_macaulay_of_a_zero_is_its_maturity_and_hand_case():
    assert M.risk(0, 7, 4, 2)["mac"] == pytest.approx(7)
    # 2-year 10% annual bond at 10%: (1*10/1.1 + 2*110/1.21)/100 = 1.90909
    assert M.risk(10, 2, 10, 1)["mac"] == pytest.approx(1.9090909, abs=1e-6)


def test_dv01_and_convexity_match_a_reprice():
    k, p = M.risk(4, 12, 5.5, 2), M.dirty(4, 12, 5.5, 2)
    up, dn = M.dirty(4, 12, 5.51, 2), M.dirty(4, 12, 5.49, 2)
    assert (dn - up) / 2 == pytest.approx(k["dv01"], rel=1e-5)
    assert (up + dn - 2 * p) / p / 0.0001 ** 2 == pytest.approx(k["cvx"], rel=1e-3)


def test_accrued_interest_mid_period():
    assert M.accrued(6, 9.75, 2) == pytest.approx(1.5)           # half a semi-annual period of a 3.0 coupon
    assert M.accrued(6, 10, 2) == pytest.approx(0)


def test_vector_forms_equal_scalar_forms():
    for n, f in ((10, 2), (5, 1), (1, 2), (30, 2), (1, 1)):
        for y0, y1 in ((5.02, 5.4), (0.3, -0.2), (8, 7.1)):
            assert float(M.month_return(y0, n, y1, f)) == pytest.approx(M.dirty(y0, n - 1 / 12, y1, f) - 100, abs=1e-8)
            assert float(M.year_return(y0, n, y1, f)) == pytest.approx(M.horizon(y0, n, y1, 1.0, f=f), abs=1e-8)
            if n > 1:
                assert float(M.par_cushion(np.array([y0]), n, np.array([y1]), f)[0]) == pytest.approx(M.cushion(y0, n, y1, f=f), abs=1e-3)


def test_cushion_is_the_break_even():
    c = float(M.par_cushion(np.array([5.02]), 10, np.array([4.99]), 2)[0])
    assert float(M.year_return(5.02, 10, 4.99 + c / 100, 2)) == pytest.approx(0, abs=1e-6)
    assert 60 < c < 90


# ── history ──
def test_bridge_fills_short_holes_only():
    ix = pd.period_range("2020-01", periods=12, freq="M")
    m = pd.Series([1, 2, np.nan, 4, 5, np.nan, np.nan, np.nan, np.nan, 10, 11, 12], ix, dtype=float)
    b = G.bridge(m)
    assert b.iloc[2] == 3 and b.iloc[5:9].isna().all()


def test_flat_curve_returns_the_yield():
    p = pd.DataFrame({1: [4.0] * 13, 10: [4.0] * 13}, index=pd.period_range("2020-01", periods=13, freq="M"))
    r = G.monthly_returns(p, 2)
    assert G.compound(r[10].dropna().values) == pytest.approx(((1 + .02) ** 2 - 1) * 100, abs=0.01)


@need_store
def test_rebuilt_returns_track_treasury_etfs():
    bars = S.SP / "data" / "etf" / "bars.parquet"
    if not bars.exists():
        pytest.skip("ETF store absent")
    p, _ = G.panel("US", S.split(pd.read_parquet(S.DIR / "gov.parquet")))
    r = G.monthly_returns(p, 2)
    want = {"NASDAQ:VGSH": 2, "NASDAQ:IEI": 5, "NASDAQ:IEF": 10, "NASDAQ:TLT": 30}
    b = pd.read_parquet(bars, columns=["sym", "date", "tr"], filters=[("sym", "in", list(want))])
    b["sym"], b["date"] = b["sym"].astype(str), pd.to_datetime(b["date"])
    w = b.pivot_table(index="date", columns="sym", values="tr")
    m = w.groupby(w.index.to_period("M")).last().pct_change() * 100
    for etf, n in want.items():
        z = pd.concat([r[n], m[etf]], axis=1, keys=["s", "e"]).dropna()["2016-07":].iloc[:-1]
        assert len(z) > 110 and z.corr().iloc[0, 1] > 0.97, etf


# ── signal test ──
def _panel(beta, seed=0, flip=False):
    rng, rows = np.random.default_rng(seed), []
    t = pd.period_range("1990-01", "2025-12", freq="M")
    for g in range(12):
        x = np.cumsum(rng.normal(0, .3, len(t))) * .3
        b = np.where(t < X.SPLIT, beta, -beta if flip else beta)
        rows.append(pd.DataFrame({"g": g, "t": t, "x": x, "y": b * x + rng.normal(0, 3, len(t))}))
    return pd.concat(rows)


def test_study_labels_a_real_effect_a_flip_and_a_wrong_way_effect():
    assert X.study(_panel(1.0))["label"] == "Holds up"
    assert X.study(_panel(1.0, flip=True))["label"] == "Noise"
    assert X.study(_panel(-1.0))["label"] == "Noise"             # strong but opposite to its premise


def test_study_rarely_passes_pure_noise():
    assert sum(X.study(_panel(0.0, seed=k))["label"] == "Holds up" for k in range(20)) <= 2


def test_features_use_only_the_past():
    ix = pd.period_range("1995-01", "2015-12", freq="M")
    days = pd.bdate_range("1995-01-01", "2015-12-31")
    rng = np.random.default_rng(1)
    d10 = pd.Series(5 + np.cumsum(rng.normal(0, .03, len(days))), days)
    d1 = d10 - 1
    dly = {1: d1, 10: d10}
    p = pd.DataFrame({n: G.month_end(x) for n, x in dly.items()}).reindex(ix)
    cpi = pd.Series(2.0, index=pd.date_range("1995-01-31", "2015-12-31", freq="ME"))
    a = X.features("US", p, dly, cpi, 2)
    cut = pd.Period("2009-06", "M")
    b = X.features("US", p[p.index <= cut], {n: x[:"2009-06-30"] for n, x in dly.items()}, cpi[:"2009-05-31"], 2)
    pd.testing.assert_frame_equal(a[a.index <= cut], b, check_freq=False)


# ── credit ──
def test_index_duration_recovers_a_known_duration():
    rng = np.random.default_rng(2)
    ix = pd.period_range("2000-01", periods=200, freq="M")
    ey = pd.Series(6 + np.cumsum(rng.normal(0, .2, 200)), ix)
    r = ey.shift(1) / 12 - 4.3 * ey.diff()
    assert credit.index_duration(r, ey).dropna().iloc[-1] == pytest.approx(4.3, abs=1e-6)


# ── corporate ──
def test_relative_value_is_zero_at_the_peer_median_and_skips_thin_groups():
    mk = lambda i, spr, rt=680, ccy="USD": {"spr": spr, "rt": rt, "yrs": 4, "ccy": ccy, "fam": f"F{i % 7}", "fl": 0, "rv": None}
    rows = [mk(i, 100 + i) for i in range(11)] + [mk(1, 300, 610)]
    corp.relative_value(rows)
    assert rows[5]["rv"] == 0 and rows[10]["rv"] == 5 and rows[11]["rv"] is None


# ── ratings parser + shipped files ──
def test_issue_pricing_leaves_linkers_unpriced():
    rows = [{"id": "a", "kind": "Note", "mat": "2030-12-22", "cpn": 4.0, "iss": "2025-12-22", "out": 1},
            {"id": "b", "kind": "Inflation-linked", "mat": "2030-12-22", "cpn": 1.0, "iss": "2025-12-22", "out": 1}]
    o = {r["id"]: r for r in issues.price(rows, [(1, 5.0), (10, 5.0)], "2026-12-22")}
    assert o["a"]["px"] == pytest.approx(M.clean(4.0, o["a"]["yrs"], 5.0, 2), abs=0.02) and "px" not in o["b"]


@need_files
def test_world_file_is_consistent():
    W = json.loads((DATA / "world.json").read_text())
    assert len(W["markets"]) == 22
    z = W["meta"]["shocks"].index(0)
    for c, m in W["markets"].items():
        assert m["rating"] and len(m["rating"]) == 3, c
        for n, e in m["ladder"].items():
            assert e["pay"][z] == pytest.approx(e["carry"], abs=0.002), (c, n)
            assert all(a > b for a, b in zip(e["pay"], e["pay"][1:])) or n == "1", (c, n)
            assert e["mod"] < e["mac"] or e["y"] <= 0, (c, n)
            if m["ccy"] == "SGD" and "SGD" in e["hist"]:
                assert e["hist"]["SGD"] == e["hist"]["L"]
        s = m["entry"]
        assert s["score"] == sum(s[k] >= 1 for k in ("carry", "real", "cushion")), c
    for k, v in json.loads((DATA / "_local.json").read_text())["credit"]["table"].items():
        if v.get("ret") is not None:
            assert v["kept"] == pytest.approx(v["ret"] - v["gov"], abs=0.002) and v["kept"] < v["avg_oas"], k


def bonds_of(iso):
    return json.loads((DATA / "corp_US.json").read_text()) if iso == "US" else json.loads((DATA / "corp_rest.json").read_text())[iso]


@need_files
def test_the_tab_ships_few_files_and_every_country_has_its_list():
    """The public site is at its file limit: every extra file here takes a company page off it."""
    assert {p.name for p in DATA.iterdir()} == {"world.json", "_local.json", "corp_US.json", "corp_rest.json",
                                                "issues_US.json", "issues_SG.json"}
    w = json.loads((DATA / "world.json").read_text())["corp"]
    assert set(w) == {"US"} | set(json.loads((DATA / "corp_rest.json").read_text()))
    assert all(len(bonds_of(i)["rows"]) == w[i]["n"] for i in w)


@need_files
def test_ice_figures_stay_out_of_every_shared_file():
    """ICE licenses its bond indices for internal use only: whatever is worked out from them lives in _local.json, which is never published."""
    w, x = (json.loads((DATA / f"{n}.json").read_text()) for n in ("world", "_local"))
    assert set(x) == {"credit", "watch", "path"} and not {"credit", "path"} & set(w)
    assert {r["k"] for r in x["watch"]} == set(build.ICE_WATCH) and not {r["k"] for r in w["watch"]} & set(build.ICE_WATCH)
    assert set(x["path"]) == {"IG", "HY"} and {"table", "buckets", "signals"} <= set(x["credit"])
    sh = S.SP / "build_public.sh"
    assert not sh.exists() or "--exclude 'data/invest/_local.json'" in sh.read_text(), "the public builder must skip _local.json"


def test_page_asks_for_the_licensed_file_on_localhost_only():
    js = (WEB / "invest.js").read_text()
    assert js.count('get("_local.json")') == 1 and 'LOCAL ? get("_local.json") : null' in js


@need_files
def test_country_files_have_same_date_spreads():
    d = bonds_of("DE")
    c = {k: i for i, k in enumerate(d["cols"])}
    long = S.split(pd.read_parquet(S.DIR / "gov.parquet")) if (S.DIR / "gov.parquet").exists() else pytest.skip("no store")
    by = {"DE": G.daily("DE", long)}
    old = [r for r in d["rows"] if r[c["fl"]] & corp.F["old"] and r[c["ccy"]] == "EUR" and r[c["spr"]] is not None][:40]
    assert old
    for r in old:
        pts = corp.curves_on(by, "DE", r[c["pd"]], {})
        assert r[c["spr"]] == pytest.approx((r[c["y"]] - M.curve_at(pts, r[c["yrs"]])) * 100, abs=1.1)


@need_files
def test_rating_grid_matches_the_bond_list_and_unrated_is_blank():
    w = json.loads((DATA / "world.json").read_text())["corp"]
    for iso in ("US", "DE", "GB"):
        d = bonds_of(iso)
        c = {k: i for i, k in enumerate(d["cols"])}
        g = lambda r, k: r[c[k]]
        assert not [r for r in d["rows"] for k in ("rt", "snp", "mdy", "fit") if g(r, k) is not None and g(r, k) <= 500]
        odd = corp.F["frn"] | corp.F["conv"] | corp.F["perp"] | corp.F["dist"]
        z = [r for r in d["rows"] if g(r, "ccy") == w[iso]["main"] and g(r, "spr") is not None and not g(r, "fl") & odd
             and g(r, "rt") and 660 <= g(r, "rt") < 690 and 5 <= g(r, "yrs") < 7]
        n, y, spr, mac, yrs, gov = w[iso]["cells"]["BBB2"]
        assert n == len(z) and y == pytest.approx(np.median([g(r, "y") for r in z]), abs=0.011)
        assert spr == pytest.approx(np.median([g(r, "spr") for r in z]), abs=1.01)


# ── page (web/invest.js) ──
NODE = shutil.which("node")
need_node = pytest.mark.skipif(not NODE, reason="node not installed")
JS = """
globalThis.window = globalThis; globalThis.location = { hostname: process.argv[1], hash: "" };
await import(process.argv[2]);
const I = window.Invest, m = I._m;
console.log(JSON.stringify({ live: I.live(), on: I.PUBLIC_ON,
  rows: JSON.parse(process.argv[3]).map(([c, n, y, s, f]) => [m.dirty(c, n, y, f), m.horizon(c, n, y + s, y, f), m.cushion(c, n, y, f)]) }));
"""


def page(host, cases=()):
    r = subprocess.run([NODE, "--input-type=module", "-e", JS, host, (WEB / "invest.js").as_uri(), json.dumps(cases)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)


def test_page_is_wired_before_the_app():
    app, idx = (WEB / "app.js").read_text(), (WEB / "index.html").read_text()
    assert 'window.Invest?.live?.() ? [{ id: "invest", label: "Invest" }]' in app and "invest: renderInvest" in app
    assert idx.index('src="invest.js') < idx.index('src="app.js')


@need_node
def test_tab_shows_on_other_hosts_only_when_switched_on():
    here, away = page("localhost"), page("example.com")
    assert here["live"] is True and away["live"] is away["on"]


@need_node
def test_page_maths_equal_the_engine():
    cases = [(c, n, y, s, f) for c in (0, 3.5, 8) for n in (0.4, 1.7, 7, 28.3) for y in (0.8, 5.02, 11) for s in (-2, 0, 1) for f in (1, 2)]
    for (c, n, y, s, f), (px, ret, room) in zip(cases, page("localhost", cases)["rows"]):
        assert px == pytest.approx(M.dirty(c, n, y, f), rel=1e-9)
        assert ret == pytest.approx(M.horizon(c, n, y + s, 1.0, y, f), abs=1e-7)
        want = M.cushion(c, n, y, 0.0, 1.0, y, f)
        assert (room is None) == (want is None) or n <= 1.02
        if room is not None and want is not None:
            assert room == pytest.approx(want, abs=0.01)
