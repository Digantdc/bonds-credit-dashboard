#!/usr/bin/env python3
"""build.py — the Sovereign tab's data stage, four files in dependency order:
debt.json -> holders.json (India's foreign share divides by the IMF total) -> bilateral.json -> curves.json (reads debt + holders).

    python3 pipeline/sovereign/build.py            # online: statistical APIs (cached once a day) + the Cockpit store
    python3 pipeline/sovereign/build.py --offline  # cached raw files only (data/sovereign/raw/), no network

Each half is guarded: a failing source keeps that source's fields from the last good debt.json (named in
meta.failed / meta.notes); a half that fails outright keeps its last good file untouched. Prints one summary line;
exit status 0 unless ALL four fail. Idempotent. Lanes A (debt, curves) and B (holders, bilateral), 2026-10-25.
"""
import argparse
import sys
import time

try:
    from . import common as C, curves, debt, holders, bilateral
except ImportError:  # run as a script
    import common as C
    import curves
    import debt
    import holders
    import bilateral


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="read cached raw files only")
    a = ap.parse_args(argv)
    t0 = time.time()
    if a.offline:
        C.set_offline(True)
    parts, ok = [], 0
    dobj = None
    try:
        dobj = debt.run(offline=a.offline)
        parts.append(debt.summary(dobj))
        ok += 1
    except Exception as e:
        parts.append(f"debt: FAIL {type(e).__name__}: {e} (last good debt.json kept)")
    for name, mod in (("holders", holders), ("bilateral", bilateral)):
        try:
            obj = mod.run(offline=a.offline)
            if obj:
                parts.append(" · ".join(l.strip() for l in mod.summary(obj).splitlines() if l.strip()))   # one line per stage
                ok += 1
            else:
                parts.append(f"{name}: FAIL no output (last good {name}.json kept)")
        except Exception as e:
            parts.append(f"{name}: FAIL {type(e).__name__}: {e} (last good {name}.json kept)")
    try:
        cobj = curves.run(debt=dobj)               # None -> reads the last good debt.json from disk
        parts.append(curves.summary(cobj))
        ok += 1
    except Exception as e:
        parts.append(f"curves: FAIL {type(e).__name__}: {e} (last good curves.json kept)")
    st = C.source_status()
    tally = {}
    for v in st.values():
        tally[v["status"]] = tally.get(v["status"], 0) + 1
    bad = [f"{k} ({v['status']}: {v['error']})" for k, v in sorted(st.items()) if v["status"] in ("fallback", "failed")]
    print(f"sovereign build: {ok}/4 OK in {time.time() - t0:.1f}s · sources "
          + " ".join(f"{k}={n}" for k, n in sorted(tally.items()))
          + (" · " + "; ".join(bad) if bad else "") + " | " + " | ".join(parts))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
