"""Rate path (pipeline/fed_path.py, BUILD-DEC2): the joint least-squares fit recovers a known meeting path from synthetic
ZQ prices exactly; the FedWatch tree gives the textbook odds; the FOMC calendar parser reads the Fed's markup; the panel
and the cushion grid are wired into the Decide tab."""
import calendar
import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import fed_path as F  # noqa: E402


def synth(asof, effr0, meetings, path, months=14):
    """ZQ prices implied by a known path: r0 until the first decision takes effect (day after), then path[k]."""
    eff = [m + dt.timedelta(days=1) for m in meetings]
    prices, y, m = {}, asof.year, asof.month
    hist = {asof - dt.timedelta(days=i): effr0 for i in range(0, 40)}
    for _ in range(months):
        N = calendar.monthrange(y, m)[1]
        tot = 0.0
        for d in range(1, N + 1):
            day = dt.date(y, m, d)
            k = sum(1 for e in eff if e <= day)
            tot += effr0 if (day <= asof or k == 0) else path[k - 1]
        prices[(y, m)] = 100 - tot / N
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return prices, hist


def test_solver_recovers_known_path():
    asof = dt.date(2026, 12, 14)
    meetings = [dt.date(2027, 1, 27), dt.date(2027, 3, 17), dt.date(2027, 4, 28), dt.date(2027, 6, 9), dt.date(2027, 7, 28),
                dt.date(2027, 9, 15), dt.date(2027, 10, 27), dt.date(2027, 11, 17)]
    path = [4.39, 4.64, 4.64, 4.64, 4.39, 4.39, 4.14, 4.14]
    prices, hist = synth(asof, 4.14, meetings, path)
    oi = {k: 50000 for k in prices}
    r0, x, res, eff = F.solve(asof, prices, hist, meetings, oi)
    assert r0 == 4.14 and len(x) == len(meetings)
    assert max(abs(a - b) for a, b in zip(x, path)) < 1e-6
    assert max(abs(v) for v in res.values()) < 1e-6


def test_tree_matches_fedwatch_split():
    t = F.tree(4.14, [4.14 + 0.08, 4.14 + 0.08 + 0.25], lo=4.0)
    own0 = t[0]["own"]
    assert abs(own0[1] - 0.32) < 1e-9 and abs(own0[0] - 0.68) < 1e-9          # +8 bp -> 32% hike / 68% hold
    d1 = t[1]["dist"]                                                           # then one full hike more
    assert abs(sum(d1.values()) - 1) < 1e-9 and abs(d1[1] - 0.68) < 1e-9 and abs(d1[2] - 0.32) < 1e-9


def test_fomc_parser_reads_fed_markup(monkeypatch):
    html = """<h4>2027 FOMC Meetings</h4>
    <div class="fomc-meeting__month"><strong>January</strong></div><div class="fomc-meeting__date">26-27</div>
    <div class="fomc-meeting__month"><strong>March</strong></div><div class="fomc-meeting__date">16-17*</div>
    <div class="fomc-meeting__month"><strong>April/May</strong></div><div class="fomc-meeting__date">30-1</div>
    <div class="fomc-meeting__month"><strong>June</strong></div><div class="fomc-meeting__date">8-9*</div>
    <div class="fomc-meeting__month"><strong>July</strong></div><div class="fomc-meeting__date">27-28</div>
    <div class="fomc-meeting__month"><strong>September</strong></div><div class="fomc-meeting__date">14-15*</div>
    <div class="fomc-meeting__month"><strong>October</strong></div><div class="fomc-meeting__date">26-27</div>
    <div class="fomc-meeting__month"><strong>November</strong></div><div class="fomc-meeting__date">16-17*</div>"""
    monkeypatch.setattr(F, "http", lambda *a, **k: html.encode())
    out, src = F.fomc_dates()
    assert src == "federalreserve.gov"
    d = dict(out)
    assert "2027-01-27" in d and d["2027-03-17"] is True and "2027-05-01" in d and "2027-11-17" in d


def test_shipped_file_shape():
    p = ROOT / "web" / "data" / "fed_path.json"
    if not p.exists():
        pytest.skip("no fed_path.json yet")
    D = json.loads(p.read_text())
    assert D["meetings"] and D["contracts"] and D["target"]["hi"] > D["target"]["lo"]
    for m in D["meetings"]:
        assert abs(m["p_cut"] + m["p_hold"] + m["p_hike"] - 1) < 1e-3
        assert abs(sum(x["p"] for x in m["dist"]) - 1) < 5e-3
    assert D["meta"]["fit_max_bp"] < 15                                     # a bigger residual means a bad contract or calendar


def test_wired():
    idx, dec = (ROOT / "web" / "index.html").read_text(), (ROOT / "web" / "decision.js").read_text()
    assert idx.index('src="fedpath.js') < idx.index('src="decision.js') < idx.index('src="app.js')
    assert 'id="dz-fed"' in dec and "cushion()" in dec and '["cush", "Cushion bp"' in dec
    assert "fed_path.py" in (ROOT / "run_all.sh").read_text()


NODE = r"""
global.window = {}; global.document = { createElement: () => ({}), head: { appendChild() {} } };
require(process.argv[2]);
const D = JSON.parse(require("fs").readFileSync(process.argv[3]));
const el = { innerHTML: "", clientWidth: 420, querySelector: () => null, addEventListener() {} };
global.window.addEventListener = () => {};
window.FedPath.render(el, D, { key: "t" });
const n = (el.innerHTML.match(/class="fp-m( on)?"/g) || []).length;
console.log(JSON.stringify({ n, len: el.innerHTML.length, nan: /NaN|undefined/.test(el.innerHTML) }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_fedpath_renders(tmp_path):
    p = ROOT / "web" / "data" / "fed_path.json"
    if not p.exists():
        pytest.skip("no fed_path.json yet")
    js = tmp_path / "t.js"
    js.write_text(NODE)
    out = json.loads(subprocess.run(["node", str(js), str(ROOT / "web" / "fedpath.js"), str(p)], capture_output=True, text=True,
                                    check=True).stdout)
    assert out["n"] == len(json.loads(p.read_text())["meetings"]) and not out["nan"] and out["len"] > 5000
