#!/usr/bin/env python3
"""bond_promote.py - staged bond-source files go live only through the no-loss QA gate (bond-coverage lane S1).

The weekly refresh jobs (FIRDS, APAC registries, IBKR) never write data/bond_sources/ themselves: they write
data/bond_sources_staged/. Every file there is a CANDIDATE. For each candidate unit this script
  1. checks the file (sanity): JSON with meta + rows, rows not fewer than MIN_ROW_RATIO of the live file's, companies
     (ck) and the share of rows with an id not collapsed, not older than the live file;
  2. builds the bond master + Company-view pack IN MEMORY with the candidate swapped in (pipeline/bond_qa.py run())
     and compares it with the pack that is LIVE on the website now (fetched once per run; re-baselined every run);
  3. PASS = no unexplained loss and no FIRDS attribution error that the current sources do not already produce (a
     control run without the candidate tells the two apart: today's TradingView churn is not the candidate's fault),
     master and pack not shrunk by more than MAX_SHRINK -> the whole unit moves atomically into data/bond_sources/
     (os.replace per file, journaled; the file it replaces is kept in data/bond_sources_prev/ for --rollback);
     FAIL -> the unit stays staged untouched, state/bond_coverage/promote_report_<date>.md says why, and one phone
     push (cockpit/notify.py, the platform's alert channel) goes out per failing candidate version.
Never promotes part of a unit: ibkr.json + ibkr_giants.json are one unit; firds.json + its resolve outputs
(lei/company_lei.json, lei/group_leis.json, lei/group_listed_children.json -> data/) are one unit.
A unit is skipped (left for the next run) while its writer holds data/bond_sources_staged/.lock_<writer> or a member
changed in the last SETTLE_S seconds. No live pack (network down) = nothing promoted (fail closed).

Writes: data/bond_sources/*, data/{company_lei,group_leis,group_listed_children}.json (on pass only),
data/bond_sources_prev/, logs/bond_promote.log, state/bond_coverage/{promote_log.jsonl, promote_state.json,
promote_report_<date>.md, promote_qa_<date>.json, live_baseline.json}. Publishes nothing.

Usage: bond_promote.py [--dry-run] [--baseline PACK] [--only UNIT] [--no-alert]
       bond_promote.py --rollback UNIT          (put back the files the last promotion of UNIT replaced)
       bond_promote.py --status
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import ssl
import sys
import time
import traceback
import urllib.request
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import bond_master as BM  # noqa: E402
import bond_qa as QA  # noqa: E402

ROOT = HERE.parent
DATA = ROOT / "data"
LIVE = BM.SRC_DIR                                   # data/bond_sources
STAGED = DATA / "bond_sources_staged"
PREV = DATA / "bond_sources_prev"
STATE_DIR = ROOT / "state" / "bond_coverage"
LEDGER = STATE_DIR / "promote_log.jsonl"
STATE_F = STATE_DIR / "promote_state.json"
JOURNAL = STATE_DIR / "promote_journal.json"
BASE_F = STATE_DIR / "live_baseline.json"
LOG_F = ROOT / "logs" / "bond_promote.log"
SP = ROOT.parent / "sp500-dashboard"
WEB_PUBLIC = SP / "web_public" / "data" / "company_bonds.json"
LIVE_URL = "https://markets.digantdc.com/data/company_bonds.json"

# the source files bond_master.build() reads, in its order (tests assert this matches bond_master.py)
SOURCES = ("firds", "taiwan", "india", "china", "hongkong", "japan", "singapore", "ibkr", "ibkr_giants")
UNIT_OF = {"ibkr_giants": "ibkr"}                   # files that only go live together
COMPANIONS = {"firds": ("company_lei.json", "group_leis.json", "group_listed_children.json")}   # staged lei/ -> data/
WRITER = {"firds": "firds", "ibkr": "ibkr", "taiwan": "apac", "india": "apac", "china": "apac", "hongkong": "apac",
          "japan": "apac", "singapore": "apac"}     # data/bond_sources_staged/.lock_<writer> = writer still running
MIN_ROW_RATIO = 0.85      # a candidate with fewer rows than this share of the live file is a broken fetch
MIN_CO_RATIO = 0.85       # same for the companies (ck) it joins
MIN_LEI_RATIO = 0.90      # resolve outputs: entries vs the live file
MAX_ID_DROP = 0.05        # share of rows carrying an id (isin/cusip/local_code/conid) may fall by at most this
MAX_SHRINK = 0.02         # master bonds / pack rows may shrink by at most this vs the control run
SETTLE_S = 600            # a member written in the last 10 min may still be mid-run
STALE_LOCK_S = 12 * 3600  # a writer lock older than this with a dead pid is ignored
MAX_LIVE_BYTES = 64 << 20
BASELINE_FAIL_ALERT = 3   # consecutive runs without a live pack (with candidates waiting) before a push

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:  # pragma: no cover - certifi ships with the platform Python
    CTX = ssl.create_default_context()

try:
    from zoneinfo import ZoneInfo
    SGT = ZoneInfo("Asia/Singapore")
except Exception:  # pragma: no cover
    SGT = dt.timezone(dt.timedelta(hours=8))


# ----------------------------------------------------------------------------- small helpers
def now():
    return dt.datetime.now(SGT)


def log(msg: str):
    line = f"{now():%Y-%m-%d %H:%M:%S} {msg}"
    print(line, flush=True)
    try:
        LOG_F.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_F, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def md5_file(p: Path) -> str | None:
    try:
        h = hashlib.md5()
        with open(p, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                h.update(b)
        return h.hexdigest()
    except OSError:
        return None


def read_json(p, default=None):
    return BM.read_json(Path(p), default)


def write_json(p: Path, doc, indent=None):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=indent, default=str)
    os.replace(tmp, p)


def write_text(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)


def rel(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return Path(p).name


def parse_ts(s):
    """ISO timestamp -> aware datetime (naive = SGT: the APAC fetchers write local time); None when unparseable."""
    if not isinstance(s, str) or not s:
        return None
    try:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        try:
            t = dt.datetime.fromisoformat(s[:10])
        except ValueError:
            return None
    return t if t.tzinfo else t.replace(tzinfo=SGT)


def pid_alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, ValueError, TypeError):
        return False


# ----------------------------------------------------------------------------- locks
@contextmanager
def run_lock(path: Path):
    """one bond_promote at a time (mkdir lock + pid; a dead or > 2 h old holder is replaced)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        try:
            path.mkdir()
            break
        except FileExistsError:
            pid = (path / "pid").read_text().strip() if (path / "pid").exists() else ""
            age = time.time() - path.stat().st_mtime
            if pid_alive(pid) and age < 7200:
                raise RuntimeError(f"another bond_promote is running (pid {pid})")
            shutil.rmtree(path, ignore_errors=True)
    else:
        raise RuntimeError("could not take the promote lock")
    (path / "pid").write_text(str(os.getpid()))
    try:
        yield
    finally:
        shutil.rmtree(path, ignore_errors=True)


def writer_busy(unit: str, staged: Path = None) -> str | None:
    """the writer lock (.lock_<writer>: a file or dir holding a pid) when that writer still runs."""
    staged = staged or STAGED
    w = WRITER.get(unit, unit)
    p = staged / f".lock_{w}"
    if not p.exists():
        return None
    pidf = p / "pid" if p.is_dir() else p
    try:
        pid = pidf.read_text().strip()
    except OSError:
        pid = ""
    age = time.time() - p.stat().st_mtime
    if pid_alive(pid) or (not pid and age < STALE_LOCK_S):
        return f"writer '{w}' running (lock {p.name}, pid {pid or '?'})"
    return None


def mid_write(unit: str, staged: Path = None) -> str | None:
    """a writer's temp file next to a unit member (<name>.json.*tmp*, written within STALE_LOCK_S): that writer is
    mid-write (catches writers without a .lock_<writer>, e.g. an IBKR export writing ibkr.json then ibkr_giants.json)."""
    staged = staged or STAGED
    pats = [f"{s}.json.*" for s in SOURCES if UNIT_OF.get(s, s) == unit]
    pats += [f"lei/{f}.*" for f in COMPANIONS.get(unit, ())]
    hits = sorted({x.name for pat in pats for x in staged.glob(pat)
                   if ("tmp" in x.name or x.name.endswith(".part")) and time.time() - x.stat().st_mtime < STALE_LOCK_S})
    return f"writer mid-write ({', '.join(hits)})" if hits else None


# ----------------------------------------------------------------------------- candidates
def discover(staged: Path = None, live: Path = None, data: Path = None) -> tuple[dict, list]:
    """{unit: [member]} of staged candidates, and notes on staged files nobody reads. member = {name, kind
    (source|lei), staged, live}."""
    staged, live, data = staged or STAGED, live or LIVE, data or DATA
    units, notes = {}, []
    if not staged.exists():
        return units, notes
    for p in sorted(staged.glob("*.json")):
        stem = p.stem
        if stem not in SOURCES:
            notes.append(f"{p.name}: not a source bond_master reads - left staged")
            continue
        u = UNIT_OF.get(stem, stem)
        units.setdefault(u, []).append({"name": p.name, "kind": "source", "staged": p, "live": live / p.name})
    for u, files in COMPANIONS.items():
        got = [f for f in files if (staged / "lei" / f).exists()]
        for f in got:
            units.setdefault(u, []).append({"name": f"lei/{f}", "kind": "lei", "staged": staged / "lei" / f,
                                            "live": data / f})
    return units, notes


def unit_signature(members) -> str:
    h = hashlib.md5()
    for m in sorted(members, key=lambda m: m["name"]):
        h.update(f"{m['name']}:{md5_file(m['staged'])};".encode())
    return h.hexdigest()


def _src_stats(doc):
    rows = doc.get("rows") if isinstance(doc, dict) else None
    if not isinstance(rows, list):
        return None
    good = [r for r in rows if isinstance(r, dict)]
    ids = sum(1 for r in good if any(r.get(k) for k in ("isin", "cusip", "local_code", "conid")))
    return {"rows": len(rows), "dict_rows": len(good), "ids": ids,
            "cos": len({r.get("ck") for r in good if r.get("ck")}),
            "generated": ((doc.get("meta") or {}) if isinstance(doc.get("meta"), dict) else {}).get("generated")}


def sanity(unit: str, members: list) -> list[str]:
    """problems that fail the unit before any QA (empty = fine)."""
    probs = []
    want = COMPANIONS.get(unit)
    got_lei = [m for m in members if m["kind"] == "lei"]
    if want and got_lei and len(got_lei) != len(want):
        probs.append(f"incomplete resolve set: {sorted(m['name'] for m in got_lei)} of {len(want)} lei/ files")
    for m in members:
        doc = read_json(m["staged"])
        if doc is None:
            probs.append(f"{m['name']}: not readable JSON")
            continue
        old = read_json(m["live"]) if m["live"].exists() else None
        if m["kind"] == "lei":
            if m["name"].endswith("group_listed_children.json"):
                if not isinstance(doc, dict) or not isinstance(doc.get("groups"), dict):
                    probs.append(f"{m['name']}: no 'groups' map")
                continue
            if not isinstance(doc, dict) or not doc:
                probs.append(f"{m['name']}: empty")
                continue
            if isinstance(old, dict) and old and len(doc) < MIN_LEI_RATIO * len(old):
                probs.append(f"{m['name']}: {len(doc):,} entries vs {len(old):,} live (< {MIN_LEI_RATIO:.0%})")
            continue
        st = _src_stats(doc)
        if st is None:
            probs.append(f"{m['name']}: no rows list")
            continue
        if not isinstance(doc.get("meta"), dict):
            probs.append(f"{m['name']}: no meta")
        if st["rows"] == 0:
            probs.append(f"{m['name']}: 0 rows")
            continue
        if st["dict_rows"] != st["rows"]:
            probs.append(f"{m['name']}: {st['rows'] - st['dict_rows']} malformed rows")
        lo = _src_stats(old) if old is not None else None
        if not lo or not lo["rows"]:
            continue
        if st["rows"] < MIN_ROW_RATIO * lo["rows"]:
            probs.append(f"{m['name']}: {st['rows']:,} rows vs {lo['rows']:,} live (< {MIN_ROW_RATIO:.0%})")
        if lo["cos"] and st["cos"] < MIN_CO_RATIO * lo["cos"]:
            probs.append(f"{m['name']}: joins {st['cos']:,} companies vs {lo['cos']:,} live (< {MIN_CO_RATIO:.0%})")
        if st["ids"] / st["rows"] < lo["ids"] / lo["rows"] - MAX_ID_DROP:
            probs.append(f"{m['name']}: rows with an id {st['ids'] / st['rows']:.1%} vs {lo['ids'] / lo['rows']:.1%} live")
        tn, to = parse_ts(st["generated"]), parse_ts(lo["generated"])
        if tn and to and tn < to - dt.timedelta(hours=1):
            probs.append(f"{m['name']}: generated {st['generated']} is older than the live file's {lo['generated']}")
    return probs


# ----------------------------------------------------------------------------- baseline (the live pack)
def fetch_live(url: str = LIVE_URL, dest: Path = None, timeout: int = 120) -> tuple[Path, dict]:
    """GET the pack that is live on the website once; store it (atomic) and say whether web_public equals it."""
    dest = dest or BASE_F
    # The plain URL is immutable for a year at Cloudflare's edge (_headers: the site itself asks for data/x.json?h=<hash>),
    # so a request without a query got the copy the edge cached days earlier (12-18: the 12-11 pack, age 3 days).
    # A fresh ?h= is a new cache key: the edge fetches what Pages serves now.
    live = f"{url}{'&' if '?' in url else '?'}h=gate{int(time.time())}"
    req = urllib.request.Request(live, headers={"User-Agent": "Mozilla/5.0 (bonds-dashboard bond_promote; QA gate)",
                                                "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        body = r.read(MAX_LIVE_BYTES + 1)
    if len(body) > MAX_LIVE_BYTES:
        raise ValueError("live pack larger than the sanity cap")
    doc = json.loads(body)
    if not isinstance(doc, dict) or not isinstance(doc.get("rows"), dict) or not doc["rows"]:
        raise ValueError("live pack has no rows")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + f".{os.getpid()}.tmp")
    tmp.write_bytes(body)
    os.replace(tmp, dest)
    md5 = hashlib.md5(body).hexdigest()
    return dest, {"src": url, "md5": md5, "bytes": len(body), "rows": len(doc["rows"]),
                  "web_public_equal": md5_file(WEB_PUBLIC) == md5}


# ----------------------------------------------------------------------------- QA
@contextmanager
def qa_lei_dir(lei_dir: Path | None):
    """point bond_qa (and through it bond_master.build's lei_dir) at staged resolve outputs for one evaluation."""
    if lei_dir is None:
        yield
        return
    old = QA.COMPANY_LEI, QA.GROUPS
    QA.COMPANY_LEI, QA.GROUPS = Path(lei_dir) / "company_lei.json", Path(lei_dir) / "group_leis.json"
    try:
        yield
    finally:
        QA.COMPANY_LEI, QA.GROUPS = old


def qa_run(baseline: Path, extra=(), lei_dir: Path | None = None, src_dir: Path = None) -> dict:
    with qa_lei_dir(lei_dir):
        return QA.run(Path(baseline), [str(x) for x in extra], None, Path(src_dir or LIVE))


def _loss_key(x):
    return (x.get("ck"), str(x.get("id")))


def _err_key(e):
    return (e.get("ck"), e.get("isin"), e.get("error"))


def verdict(rep: dict, control: dict) -> dict:
    """PASS/FAIL of a candidate QA report against the control (same sources without the candidate)."""
    ctrl_lost = {_loss_key(x) for x in control["losses"]["rows"] if x["reason"] not in QA.EXPLAINED}
    new_lost = [x for x in rep["losses"]["rows"] if x["reason"] not in QA.EXPLAINED and _loss_key(x) not in ctrl_lost]
    ctrl_err = {_err_key(e) for e in control["attribution"].get("error_rows") or ()}
    new_err = [e for e in rep["attribution"].get("error_rows") or () if _err_key(e) not in ctrl_err]
    n_err_extra = max(0, rep["attribution"]["errors"] - control["attribution"]["errors"])
    problems = []
    if new_lost:
        problems.append(f"{len(new_lost)} unexplained losses vs the live pack")
    if new_err or n_err_extra:
        problems.append(f"{max(len(new_err), n_err_extra)} FIRDS attribution errors")
    cb, nb = control["master"]["n_bonds"], rep["master"]["n_bonds"]
    if cb and nb < (1 - MAX_SHRINK) * cb:
        problems.append(f"master shrank {cb:,} -> {nb:,} bonds (> {MAX_SHRINK:.0%})")
    cr, nr = control["rows"]["after"], rep["rows"]["after"]
    if cr and nr < (1 - MAX_SHRINK) * cr:
        problems.append(f"pack rows shrank {cr:,} -> {nr:,} (> {MAX_SHRINK:.0%})")
    return {"pass": not problems, "problems": problems, "new_unexplained": new_lost, "new_attr_errors": new_err,
            "control_unexplained": len(ctrl_lost), "control_attr_errors": control["attribution"]["errors"]}


# ----------------------------------------------------------------------------- promotion
def _move_all(moves):
    for mv in moves:
        src, dst = Path(mv["src"]), Path(mv["dst"])
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(src, 0o644)
            except OSError:
                pass
            os.replace(src, dst)


def roll_forward() -> str | None:
    """finish a promotion that was interrupted between its renames (the journal lists every move)."""
    j = read_json(JOURNAL)
    if not j:
        return None
    _move_all(j.get("moves") or ())
    JOURNAL.unlink(missing_ok=True)
    return f"rolled forward an interrupted promotion of '{j.get('unit')}' ({len(j.get('moves') or ())} files)"


def promote(unit: str, members: list, prev: Path = None) -> list[dict]:
    """atomic per file, journaled across files: back up each live file (hard link into data/bond_sources_prev/),
    then os.replace every staged member over its live path."""
    prev = prev or PREV
    moves = [{"src": str(m["staged"]), "dst": str(m["live"]), "name": m["name"]} for m in members]
    # resolve outputs first, the source file last: a crash leaves the journal for roll_forward()
    moves.sort(key=lambda mv: (not mv["name"].startswith("lei/"), mv["name"]))
    for mv in moves:
        dst = Path(mv["dst"])
        if dst.exists():
            bak = prev / mv["name"]
            bak.parent.mkdir(parents=True, exist_ok=True)
            tmp = bak.with_name(bak.name + ".tmp")
            tmp.unlink(missing_ok=True)
            try:
                os.link(dst, tmp)
            except OSError:
                shutil.copy2(dst, tmp)
            os.replace(tmp, bak)
    write_json(JOURNAL, {"unit": unit, "at": now().isoformat(timespec="seconds"), "moves": moves})
    _move_all(moves)
    JOURNAL.unlink(missing_ok=True)
    return moves


def rollback(unit: str, prev: Path = None, live: Path = None, data: Path = None) -> list[str]:
    """put back the files the last promotion of `unit` replaced; the rolled-back files are kept as *.undone."""
    prev, live, data = prev or PREV, live or LIVE, data or DATA
    names = [s + ".json" for s in SOURCES if UNIT_OF.get(s, s) == unit] + [f"lei/{f}" for f in COMPANIONS.get(unit, ())]
    done = []
    for n in names:
        bak = prev / n
        if not bak.exists():
            continue
        dst = (data / n[4:]) if n.startswith("lei/") else (live / n)
        if dst.exists():
            os.replace(dst, bak.with_name(bak.name + ".undone"))
        os.replace(bak, dst)
        done.append(n)
    return done


# ----------------------------------------------------------------------------- alert + reports
def alert(title: str, message: str, key: str) -> bool:
    """phone push through the platform's channel (sp500-dashboard cockpit/notify.py: ntfy, never raises,
    quiet hours, dedupe). Best effort: a failed push never fails the run."""
    try:
        if str(SP) not in sys.path:
            sys.path.insert(0, str(SP))
        from cockpit.notify import send
        return bool(send(title, message, priority="default", tags="warning", key=key, dedupe=1440))
    except Exception as e:  # noqa: BLE001
        log(f"alert: push skipped ({type(e).__name__})")
        return False


def _fmt_loss(x):
    return (f"- {x['ck']} `{x['id']}` {x.get('desc') or ''}: **{x['reason']}**"
            + (f" -> {x['to']} ({x.get('ck_by')})" if x.get("to") else "")
            + (f" — {x['evidence']}" if x.get("evidence") else ""))


def report_md(day: str, base_info: dict, control: dict, results: dict) -> str:
    L = [f"# Bond-source promotion {day} - "
         + ", ".join(f"{u}: {'PROMOTED' if r.get('promoted') else ('PASS (dry run)' if r.get('pass') else 'HELD')}"
                     for u, r in results.items()) + "\n",
         f"Baseline: the live pack {base_info.get('src')} (md5 {str(base_info.get('md5'))[:8]}, "
         f"{base_info.get('rows', '?')} rows; web_public equal: {base_info.get('web_public_equal')}). "
         f"Control (the sources live before this run, no candidate): {control['master']['n_bonds']:,} bonds, pack rows "
         f"{control['rows']['after']:,}, losses {control['losses']['by_reason']}, unexplained "
         f"{control['losses']['unexplained']}, FIRDS attribution errors {control['attribution']['errors']}.\n",
         "Gate: a candidate passes when it adds no unexplained loss and no FIRDS attribution error to what the current "
         f"sources already produce, and the master / pack do not shrink by more than {MAX_SHRINK:.0%} (pipeline/"
         "bond_promote.py). Held candidates stay in data/bond_sources_staged/.\n"]
    for u, r in results.items():
        L.append(f"## {u}: {'PROMOTED' if r.get('promoted') else ('PASS' if r.get('pass') else 'HELD')}\n")
        L.append("Files: " + ", ".join(f"{m['name']} ({m.get('rows', '?')} rows/entries, md5 {str(m.get('md5'))[:8]})"
                                       for m in r.get("files", [])) + "\n")
        if r.get("skipped"):
            L.append(f"Skipped: {r['skipped']}\n")
            continue
        for p in r.get("sanity") or ():
            L.append(f"- sanity: {p}")
        for p in r.get("problems") or ():
            L.append(f"- gate: {p}")
        rep = r.get("rep")
        if rep:
            c = r.get("control") or {}
            L.append(f"\nCandidate: master {rep['master']['n_bonds']:,} bonds / {rep['master']['n_companies']:,} "
                     f"companies (control {c.get('n_bonds', 0):,} bonds / {c.get('rows', 0):,} rows: the sources "
                     f"as they stood when this unit was judged); pack rows {rep['rows']['before']:,} (live) -> "
                     f"{rep['rows']['after']:,}; losses "
                     f"{rep['losses']['n']} {rep['losses']['by_reason']}; FIRDS bonds {rep['attribution']['firds_bonds']:,},"
                     f" attribution errors {rep['attribution']['errors']} (control {r.get('control_attr_errors')}).\n")
            ev = rep["losses"].get("explained_by_evidence")
            if ev:
                L.append(f"Named by evidence (bond_qa.explain; rows in promote_qa_{day}.json evidence_rows): {ev}\n")
            nu = r.get("new_unexplained") or []
            if nu:
                L.append(f"### New unexplained losses ({len(nu)})\n")
                L += [_fmt_loss(x) for x in nu[:200]]
            ne = r.get("new_attr_errors") or []
            if ne:
                L.append(f"\n### New FIRDS attribution errors ({len(ne)})\n")
                L += [f"- {e['ck']} {e.get('isin')} issuer {e.get('issuer_lei')}: {e.get('error')} "
                      f"{e.get('listed_child') or ''}" for e in ne[:100]]
            cov = [(k, v) for k, v in rep["coverage"].items() if v["bonds_after"] != v["bonds_before"]
                   or v["after"] != v["before"]]
            if cov:
                L.append("\n| Market | Rows live | Rows candidate | Bonds live | Bonds candidate |\n|---|---:|---:|---:|---:|")
                L += [f"| {k} | {v['before']:,} | {v['after']:,} | {v['bonds_before']:,} | {v['bonds_after']:,} |"
                      for k, v in cov]
            L.append("\nSpot checks (n_all live -> candidate): " + "; ".join(
                f"{s} {v['before']}->{v['after']}" for s, v in rep["spots"].items() if v["before"] or v["after"]))
        L.append("")
    return "\n".join(L) + "\n"


def _lite(rep: dict | None) -> dict | None:
    if not rep:
        return None
    out = {k: rep[k] for k in ("generated", "baseline", "extra", "as_of", "pass", "master", "rows", "coverage",
                               "spots", "moves") if k in rep}
    out["losses"] = {k: v for k, v in rep["losses"].items() if k != "rows"}
    out["losses"]["not_explained_rows"] = [x for x in rep["losses"]["rows"] if x["reason"] not in QA.EXPLAINED][:500]
    out["losses"]["evidence_rows"] = [x for x in rep["losses"]["rows"] if x.get("evidence")][:1000]
    out["attribution"] = {k: v for k, v in rep["attribution"].items() if k not in ("override_rows", "tv_family_parent")}
    return out


# ----------------------------------------------------------------------------- main flow
def run(dry_run=False, baseline: str | None = None, only=None, no_alert=False, settle_s: int = SETTLE_S) -> int:
    day = now().strftime("%Y-%m-%d")
    msg = roll_forward()
    if msg:
        log("promote: " + msg)
    units, notes = discover()
    for n in notes:
        log("promote: " + n)
    if only:
        units = {u: m for u, m in units.items() if u in set(only)}
    if not units:
        log("promote: nothing staged")
        return 0
    waiting = {}
    for unit, members in units.items():          # writers still busy: leave them for the next run (no fetch needed)
        fresh = [m["name"] for m in members if time.time() - m["staged"].stat().st_mtime < settle_s]
        why = writer_busy(unit) or mid_write(unit) or (f"written in the last {settle_s}s: {', '.join(fresh)}"
                                                       if fresh else None)
        if why:
            waiting[unit] = why
            log(f"promote: {unit} skipped - {why}")
    units = {u: m for u, m in units.items() if u not in waiting}
    state = read_json(STATE_F, {}) or {}
    if not units:
        if not dry_run:
            state["last_run"] = {"at": now().isoformat(timespec="seconds"),
                                 "results": {u: "skipped: " + w for u, w in waiting.items()}}
            write_json(STATE_F, state, indent=1)
        return 0
    # 1. the live pack (fail closed: no baseline, nothing goes live)
    try:
        if baseline:
            base_path = Path(baseline)
            base_info = {"src": rel(base_path), "md5": md5_file(base_path),
                         "rows": len((read_json(base_path, {}) or {}).get("rows") or {}),
                         "web_public_equal": md5_file(WEB_PUBLIC) == md5_file(base_path)}
        else:
            base_path, base_info = fetch_live()
        state["baseline_failures"] = 0
    except Exception as e:  # noqa: BLE001
        state["baseline_failures"] = int(state.get("baseline_failures") or 0) + 1
        log(f"promote: live pack unavailable ({type(e).__name__}: {str(e)[:120]}) - nothing promoted "
            f"({state['baseline_failures']} run(s) in a row); staged: {', '.join(sorted(units))}")
        if state["baseline_failures"] >= BASELINE_FAIL_ALERT and not no_alert and not dry_run:
            alert("Bonds: staged sources waiting", f"bond_promote could not fetch the live pack for "
                  f"{state['baseline_failures']} runs; {', '.join(sorted(units))} stay staged.", "bond-promote-baseline")
        if not dry_run:
            write_json(STATE_F, state, indent=1)
        return 0
    log(f"promote: baseline {base_info['src']} md5 {str(base_info['md5'])[:8]} rows {base_info.get('rows')} "
        f"(web_public equal: {base_info.get('web_public_equal')}); candidates: {', '.join(sorted(units))}")
    # 2. control = what the current sources give against the live pack
    t0 = time.time()
    control = qa_run(base_path)
    log(f"promote: control {control['master']['n_bonds']:,} bonds, rows {control['rows']['after']:,}, losses "
        f"{control['losses']['by_reason']}, unexplained {control['losses']['unexplained']}, attribution errors "
        f"{control['attribution']['errors']} ({time.time() - t0:.0f}s)")
    results, failed = {}, []
    control0 = control
    order = {s: k for k, s in enumerate(SOURCES)}
    for unit in sorted(units, key=lambda u: order.get(u, 99)):
        members = units[unit]
        res = {"files": [{"name": m["name"], "md5": md5_file(m["staged"]),
                          "rows": (_src_stats(read_json(m["staged"], {}) or {}) or {}).get("rows")
                          if m["kind"] == "source" else len(read_json(m["staged"], {}) or {})} for m in members]}
        results[unit] = res
        busy = writer_busy(unit) or mid_write(unit)
        fresh = [m["name"] for m in members if time.time() - m["staged"].stat().st_mtime < settle_s]
        if busy or fresh:
            res["skipped"] = busy or f"written in the last {settle_s}s: {', '.join(fresh)}"
            log(f"promote: {unit} skipped - {res['skipped']}")
            continue
        sig = unit_signature(members)
        res["sig"] = sig
        probs = sanity(unit, members)
        res["sanity"] = probs
        if not probs:
            lei = [m for m in members if m["kind"] == "lei"]
            t0 = time.time()
            rep = qa_run(base_path, [m["staged"] for m in members if m["kind"] == "source"],
                         lei_dir=lei[0]["staged"].parent if lei else None)
            v = verdict(rep, control)
            res.update(rep=rep, control={"n_bonds": control["master"]["n_bonds"], "rows": control["rows"]["after"]}, **v)
            log(f"promote: {unit} QA {'PASS' if v['pass'] else 'FAIL'} ({time.time() - t0:.0f}s) - master "
                f"{rep['master']['n_bonds']:,} bonds, rows {rep['rows']['after']:,}, losses {rep['losses']['by_reason']}, "
                f"new unexplained {len(v['new_unexplained'])}, attribution errors {rep['attribution']['errors']}"
                + (f"; {'; '.join(v['problems'])}" if v["problems"] else ""))
        else:
            res.update({"pass": False, "problems": ["sanity: " + p for p in probs]})
            log(f"promote: {unit} FAIL sanity - {'; '.join(probs)}")
        entry = {"at": now().isoformat(timespec="seconds"), "unit": unit, "pass": res["pass"], "files": res["files"],
                 "baseline_md5": base_info.get("md5"), "problems": res.get("problems"), "dry_run": dry_run,
                 "losses": (res.get("rep") or {}).get("losses", {}).get("by_reason"),
                 "master": (res.get("rep") or {}).get("master"), "rows": (res.get("rep") or {}).get("rows")}
        if res["pass"] and not dry_run:
            if writer_busy(unit) or mid_write(unit):   # a writer started while we evaluated
                res["skipped"] = "writer started during the evaluation"
                log(f"promote: {unit} not moved - {res['skipped']}")
                continue
            if unit_signature(members) != sig:
                res["skipped"] = "a member changed during the evaluation"
                log(f"promote: {unit} not moved - {res['skipped']}")
                continue
            moves = promote(unit, members)
            res["promoted"] = True
            entry["promoted"] = [rel(Path(mv["dst"])) for mv in moves]
            log(f"promote: {unit} PROMOTED -> {', '.join(entry['promoted'])} (previous kept in {rel(PREV)}/)")
            (state.setdefault("alerted", {})).pop(unit, None)
            control = qa_run(base_path)     # the next unit is judged against the sources as they now are
        elif not res["pass"]:
            failed.append(unit)
        if not dry_run:
            with open(LEDGER, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    # 3. reports, alerts, state
    evaluated = {u: r for u, r in results.items() if r.get("rep") or r.get("sanity")}
    if evaluated or failed:
        rp = STATE_DIR / f"promote_report_{day}.md"
        write_text(rp, report_md(day, base_info, control0, results))
        write_json(STATE_DIR / f"promote_qa_{day}.json",
                   {"baseline": base_info, "control": _lite(control0),
                    "units": {u: {k: (_lite(v) if k == "rep" else v) for k, v in r.items()} for u, r in results.items()}})
        log(f"promote: report -> {rel(rp)}")
        for u in failed:
            r = results[u]
            if state.get("alerted", {}).get(u) == r.get("sig") or no_alert or dry_run:
                continue
            ok = alert(f"Bonds: staged {u} refresh held by QA", "; ".join(r.get("problems") or ["failed"])[:300]
                       + f". Live sources unchanged. Report: state/bond_coverage/promote_report_{day}.md",
                       f"bond-promote-{u}")
            state.setdefault("alerted", {})[u] = r.get("sig")
            log(f"promote: alert for {u} {'sent' if ok else 'not sent (see logs/notify.log)'}")
    if not dry_run:
        state["last_run"] = {"at": now().isoformat(timespec="seconds"), "baseline_md5": base_info.get("md5"),
                             "results": {**{u: "skipped: " + w for u, w in waiting.items()},
                                         **{u: ("promoted" if r.get("promoted") else "skipped: " + r["skipped"]
                                                if r.get("skipped") else "pass" if r.get("pass") else "held")
                                            for u, r in results.items()}}}
        write_json(STATE_F, state, indent=1)
    return 1 if failed else 0


def status() -> int:
    units, notes = discover()
    st = read_json(STATE_F, {}) or {}
    print(f"staged units: {', '.join(f'{u} ({len(m)} files)' for u, m in units.items()) or 'none'}")
    for n in notes:
        print("  " + n)
    print(f"last run: {json.dumps(st.get('last_run'), ensure_ascii=False)}")
    print(f"previous files kept: {sorted(str(p.relative_to(PREV)) for p in PREV.rglob('*.json'))}" if PREV.exists()
          else "previous files kept: none")
    if LEDGER.exists():
        tail = LEDGER.read_text(encoding="utf-8").strip().splitlines()[-5:]
        for t in tail:
            e = json.loads(t)
            print(f"  {e['at']} {e['unit']} {'PASS' if e['pass'] else 'FAIL'} promoted={bool(e.get('promoted'))} "
                  f"{e.get('problems') or ''}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="evaluate and report; move nothing, push nothing")
    ap.add_argument("--baseline", default=None, help="a local pack instead of fetching the live one (manual checks)")
    ap.add_argument("--only", action="append", default=None, help="evaluate only this unit (repeatable)")
    ap.add_argument("--no-alert", action="store_true")
    ap.add_argument("--settle", type=int, default=SETTLE_S, help="skip members written less than this many seconds ago")
    ap.add_argument("--rollback", default=None, metavar="UNIT")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args(argv)
    if a.status:
        return status()
    try:
        with run_lock(STAGED / ".promote.lock"):
            if a.rollback:
                done = rollback(a.rollback)
                log(f"promote: rollback {a.rollback}: {done or 'nothing kept to restore'}")
                if done:
                    with open(LEDGER, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps({"at": now().isoformat(timespec="seconds"), "unit": a.rollback,
                                             "rollback": done}) + "\n")
                return 0
            return run(a.dry_run, a.baseline, a.only, a.no_alert, a.settle)
    except Exception as e:  # noqa: BLE001 - never break the bonds run; say so once
        log(f"promote: ERROR {type(e).__name__}: {e}\n{traceback.format_exc(limit=4)}")
        if not a.dry_run and not a.no_alert and "another bond_promote is running" not in str(e):
            alert("Bonds: bond_promote error", f"{type(e).__name__}: {str(e)[:200]}. Staged sources stay staged.",
                  "bond-promote-error")
        return 2


if __name__ == "__main__":
    sys.exit(main())
