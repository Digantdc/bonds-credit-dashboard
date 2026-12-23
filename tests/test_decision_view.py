"""Decide tab (web/decision.js): wiring + the one piece of arithmetic it adds (yield − same-currency government yield at
the bond's own maturity, on the day of its price) must agree with the pipeline's own g-spread (build.spread_check, gs_src ==
"own"): for bonds priced today and for bonds whose last price is old."""
import json, shutil, subprocess, pathlib, pytest

WEB = pathlib.Path(__file__).resolve().parents[1] / "web"

def test_wired():
    app, idx = (WEB / "app.js").read_text(), (WEB / "index.html").read_text()
    assert '{ id: "decide", label: "Decide" }' in app and "decide: renderDecide" in app
    assert "window.BondDecision?.mount?.(main" in app
    assert idx.index("decision.js") < idx.index("app.js")   # global exists before app.js renders

NODE = r"""
global.window = {}; global.document = { createElement: () => ({}), head: { appendChild() {} } };
global.location = { hash: "" };
require(process.argv[2]);
const D = window.BondDecision, fs = require("fs");
const curve = JSON.parse(fs.readFileSync(process.argv[3])), B = JSON.parse(fs.readFileSync(process.argv[4]));
D._buildCurves(curve);
const C = Object.fromEntries(B.cols.map((c, i) => [c, i])), out = [];
if (process.argv[5]) { B.cols.push("x"); delete C[process.argv[5]]; }          // a file from before the column existed
const rows = D._rows({ C, rows: B.rows, meta: B.meta });
B.rows.forEach((r, i) => {
  if (r[C.gs_src] !== "own" || r[C.kind] !== "corporate" || !r[C.ytw] || !r[C.years] || r[C.years] > 30) return;
  const g = D._govAt(r[C.ccy], r[C.years]);          // (a yield of exactly 0 is a missing quote to the page: skipped above)
  out.push([r[C.sym], rows[i].spr, r[C.gs], r[C.px_date], g ? (r[C.ytw] - g.y) * 100 : null, rows[i].old]);
});
console.log(JSON.stringify(out));
"""

def run(tmp_path, *more):
    js = tmp_path / "t.js"; js.write_text(NODE)
    res = subprocess.run(["node", str(js), str(WEB / "decision.js"), str(WEB / "data/curve.json"), str(WEB / "data/bonds.json"), *more],
                         capture_output=True, text=True, check=True)
    return json.loads(res.stdout)

@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_spread_matches_pipeline(tmp_path):
    rows = run(tmp_path)
    meta = json.loads((WEB / "data/bonds.json").read_text())["meta"]
    assert len(rows) > 1000
    bad = [r for r in rows if r[1] is None or abs(r[1] - r[2]) > 0.6]          # gs is rounded to 0.1 bp
    assert len(bad) / len(rows) < 0.01, bad[:5]
    today = [r for r in rows if r[3] == meta["as_of"] and r[4] is not None]    # the browser's own curve arithmetic, same day
    off = [r for r in today if abs(r[4] - r[2]) > 0.6]
    assert len(off) / len(today) < 0.01, off[:5]
    goog = {r[0]: r for r in rows}.get("FINRA:GOOG5025306")
    if goog:
        assert abs(goog[1] - goog[2]) < 0.6

@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_old_prices_are_tagged_and_keep_their_own_days_curve(tmp_path):
    rows = run(tmp_path)
    meta = json.loads((WEB / "data/bonds.json").read_text())["meta"]
    assert all(r[5] == (r[3] < meta["old_before"]) for r in rows)
    old = [r for r in rows if r[5]]
    assert all(r[1] is None or abs(r[1] - r[2]) < 0.6 for r in old), old[:5]

@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_a_file_without_the_dated_yield_still_renders_spreads(tmp_path):
    rows = run(tmp_path, "gy")
    assert rows and all(abs(r[1] - r[4]) < 0.01 for r in rows if r[1] is not None and r[4] is not None)
    assert sum(r[1] is not None for r in rows) / len(rows) > 0.99

def test_tags_sit_outside_the_part_of_the_name_that_is_cut():
    js = (WEB / "decision.js").read_text()
    cell = js[js.index('<td class="l bn">'):]; cell = cell[:cell.index("</td>")]
    assert cell.index("</span></span>") < cell.index("dz-chip"), "a long name must not hide the old-price tag"
    assert "td.bn .dz-chip{flex:none}" in js and "td.bn .bnm{" in js
