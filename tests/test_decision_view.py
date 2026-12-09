"""Decide tab (web/decision.js): wiring + the one piece of arithmetic it adds (yield − same-currency government yield at
the bond's own maturity) must agree with the pipeline's own g-spread (build.spread_check, gs_src == "own")."""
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
for (const r of B.rows) {
  if (r[C.gs_src] !== "own" || r[C.kind] !== "corporate" || r[C.ytw] == null || !r[C.years] || r[C.years] > 30) continue;
  const g = D._govAt(r[C.ccy], r[C.years]);
  if (g) out.push([r[C.sym], (r[C.ytw] - g.y) * 100, r[C.gs]]);
}
console.log(JSON.stringify(out));
"""

@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_spread_matches_pipeline(tmp_path):
    js = tmp_path / "t.js"; js.write_text(NODE)
    res = subprocess.run(["node", str(js), str(WEB / "decision.js"), str(WEB / "data/curve.json"), str(WEB / "data/bonds.json")],
                         capture_output=True, text=True, check=True)
    rows = json.loads(res.stdout)
    assert len(rows) > 1000
    bad = [r for r in rows if abs(r[1] - r[2]) > 0.6]          # gs is rounded to 0.1 bp
    assert len(bad) / len(rows) < 0.01, bad[:5]
    goog = {s: (a, b) for s, a, b in rows}.get("FINRA:GOOG5025306")
    if goog:
        assert abs(goog[0] - goog[1]) < 0.6
