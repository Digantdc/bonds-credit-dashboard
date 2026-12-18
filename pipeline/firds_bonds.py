#!/usr/bin/env python3
"""Lane B3 (bond-coverage engagement): the official EU/UK bond lists (ESMA + FCA FIRDS) joined to Cockpit
companies through legal-entity identifiers (GLEIF), so every company gets the bonds issued by itself and by
its subsidiaries (finance vehicles such as Siemens Financieringsmaatschappij, Volvo Treasury, Ford Credit).

Subcommands (run with `python3 -I`: the downloads are untrusted data and are only ever read as data)
  download   owner-approved bulk files, each into its own new empty dir data/downloads/<name>_<date>/:
             ESMA FIRDS FULINS_D (latest weekly full, debt) + DLTINS deltas since that week, FCA FIRDS FULINS_D,
             GLEIF Level 2 relationship golden copy (rr), GLEIF ISIN-LEI map, GLEIF MIC-LEI map
  parse      stream-parse the zips (no extraction) into data/firds_work/firds.sqlite (slim tables), then delete
             the zips (--keep-zips to keep them)
  resolve    company -> LEI (data/company_lei.json) and LEI -> group (data/group_leis.json)
  export     group LEIs -> live bonds -> data/bond_sources/firds.json (+ QA in state/bond_coverage/B3_firds_qa.json)
  status     downloads, parse state, table counts, outputs, disk footprint
  run        download + parse + resolve + export (long on a cold cache: run detached with nohup)
  --staged   (resolve / export / run / status) write data/bond_sources_staged/firds.json + lei/{company_lei,
             group_leis,group_listed_children}.json instead of the live files; pipeline/bond_promote.py moves them
             live only when the QA gate passes. `run --staged` = the weekly job (pipeline/firds_weekly_job.sh):
             new GLEIF name searches off unless --name-budget is given (cached answers are used).

ESMA deltas: every DLTINS set dated on/after the latest FULINS_D is applied to it once, in date order (New/Modified/
Terminated overwrite, Cancelled removes the venue row). A new weekly full resets them: deltas already applied to the
older full are re-applied to the new one, re-downloaded first when their zips were deleted (run does this pass).

Company -> LEI, in order: GLEIF ISIN-LEI map on the TradingView equity ISIN; the issuer LEI on the ESMA FIRDS
equity record (venue-operator LEIs skipped); GLEIF API name + country (exact normalised name, ACTIVE);
data/lei_overrides.json last ({"map": {symbol: lei | null}}). An LEI claimed by several companies with
unrelated names (ADR depositary banks) is dropped for the names that do not match.
Group = the listed LEI + its GLEIF Level 2 ultimate children + direct children walked downward (never upward),
minus LISTED children: a child LEI that is itself another Cockpit company's resolved LEI leaves the group with its whole
subtree (its bonds are that company's: Sunoco LP under Energy Transfer, LG Energy Solution under LG Chem) unless the
two symbols are lines of one company (sp500-dashboard dup_lines.json; data/group_listed_children.json records every
exclusion and export tags those rows child_of = [parent symbols]), plus a name-family fallback: FIRDS bond issuers with no Level 2 parent whose GLEIF parent reporting exception is
non-public and whose legal name starts with a brand token unique to that group (TSMC Arizona -> TSMC).

Bond rules (CFI = ISO 10962 debt classes: DB bonds, DC convertibles, DW bonds with warrants, DT medium-term
notes are KEPT; DS/DE structured, DY money market, DA/DG asset/mortgage-backed, DN municipal, DD depositary
receipts on debt and DM other debt are dropped): live (maturity > today, or perpetual) and not terminated on
every venue; total issued nominal >= USD 50M when known; rows whose issuer LEI is a trading-venue operator (GLEIF
MIC-LEI map) are dropped unless the instrument name carries the issuer's brand. GLEIF ISIN-map ISINs of group LEIs
that FIRDS lacks are added only when TradingView's bond scanner or data/bond_sources/ibkr.json confirms them.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import ssl
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
DL = DATA / "downloads"
WORK = DATA / "firds_work"
DB_F = WORK / "firds.sqlite"
MANIFEST_F = WORK / "manifest.json"
PROGRESS_F = WORK / "progress.json"
LOG_F = ROOT / "logs" / "firds_bonds.log"
COMPANY_LEI_F = DATA / "company_lei.json"
GROUP_F = DATA / "group_leis.json"
OVR_F = DATA / "lei_overrides.json"
OUT_F = DATA / "bond_sources" / "firds.json"
PROMOTED_F = DATA / "bond_sources" / "firds.json"      # the live (promoted) file, also under --staged
IBKR_F = DATA / "bond_sources" / "ibkr.json"
QA_F = ROOT / "state" / "bond_coverage" / "B3_firds_qa.json"
COCKPIT = ROOT.parent / "sp500-dashboard"
ROTATION_F = COCKPIT / "web" / "data" / "rotation.json"
SYMMAP_F = COCKPIT / "data" / "tv_symbol_map.json"
BASELINE_F = COCKPIT / "web" / "data" / "company_bonds.json"
STAGED_DIR = DATA / "bond_sources_staged"     # --staged outputs; pipeline/bond_promote.py gates them live


def use_staged():
    """--staged (lane S1): resolve + export write data/bond_sources_staged/{firds.json, lei/company_lei.json,
    lei/group_leis.json, lei/group_listed_children.json} and the QA summary to state/bond_coverage/
    firds_staged_qa.json, so nothing the nightly bond_master reads changes until bond_promote.py passes the unit."""
    global COMPANY_LEI_F, GROUP_F, OUT_F, QA_F
    COMPANY_LEI_F = STAGED_DIR / "lei" / "company_lei.json"
    GROUP_F = STAGED_DIR / "lei" / "group_leis.json"
    OUT_F = STAGED_DIR / "firds.json"
    QA_F = ROOT / "state" / "bond_coverage" / "firds_staged_qa.json"

ESMA_FILES = "https://registers.esma.europa.eu/solr/esma_registers_firds_files/select"
ESMA_SOLR = "https://registers.esma.europa.eu/solr/esma_registers_firds/select"
FCA_FILES = "https://api.data.fca.org.uk/fca_data_firds_files"
GLEIF_API = "https://api.gleif.org/api/v1"
GLEIF_GC = "https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest"
GLEIF_MAP = "https://mapping.gleif.org/api/v2/{kind}/latest"
TV_BOND = "https://scanner.tradingview.com/bond/scan"
TV_GLOBAL = "https://scanner.tradingview.com/global/scan"
ALLOWED_HOSTS = {"firds.esma.europa.eu", "data.fca.org.uk", "goldencopy.gleif.org", "mapping.gleif.org"}
NAME_RE = re.compile(r"^[A-Za-z0-9_.-]{1,160}$")

KEEP_CFI = ("DB", "DC", "DT", "DW")           # bonds, convertibles, medium-term notes, bonds with warrants
VENUE_CFI = KEEP_CFI + ("DM",)                # per-venue rows are stored for these classes
MIN_USD = 50e6
# A bond the promoted (live) file lists with the same native amount is not dropped as 'small' unless it is worth less
# than EXPORT_FLOOR x MIN_USD at this file's FX: bond_master.py applies the USD 50M floor itself with the pack's
# daily FX, and a weekly export reading another FX table must not take a live bond off the site on its own
# (12-17: SMBC AUD 78M 2028 = USD 49.94M at this file's FX, 50.26M at the master's -> lost from the site).
EXPORT_FLOOR = 0.9
MIN_FREE_GB = 4.0
MAX_DOWNLOAD = 1_500_000_000                  # bytes per file (sanity cap; largest approved file ~80 MB)
MAX_MEMBER = 30_000_000_000                   # uncompressed bytes per zip member (zip-bomb guard)
NONPUBLIC = {"NON_PUBLIC", "BINDING_LEGAL_COMMITMENTS", "LEGAL_OBSTACLES", "DISCLOSURE_DETRIMENTAL",
             "DETRIMENT_NOT_EXCLUDED", "CONSENT_NOT_OBTAINED"}
RECORD_TAGS = {"RefData", "NewRcrd", "ModfdRcrd", "TermntdRcrd", "CancRcrd"}
CONTAINER_TAGS = {"FinInstrmRptgRefDataRpt", "FinInstrmRptgRefDataDltaRpt"}
REGION_ISO = {"United States": {"US"}, "India": {"IN"}, "Japan": {"JP"}, "Korea": {"KR"},
              "Hong Kong": {"HK", "CN", "KY", "BM", "VG"}, "China": {"CN", "HK", "KY", "BM", "VG"},
              "Taiwan": {"TW", "KY"}, "Canada": {"CA"}, "UK": {"GB", "JE", "GG", "IM", "IE"},
              "Australia": {"AU", "NZ"}, "Sweden": {"SE"}, "France": {"FR"}, "Germany": {"DE"},
              "Singapore": {"SG", "BM"}, "Switzerland": {"CH"}, "Italy": {"IT"}, "Norway": {"NO"},
              "Spain": {"ES"}, "Poland": {"PL"}, "Finland": {"FI"}, "Netherlands": {"NL"}, "Denmark": {"DK"}}
GENERIC = set("""bank banco banque the first national international general united american china chinese japan
japanese korea korean india indian hong kong taiwan singapore asia asian pacific euro europe european global
new great royal capital financial finance holding holdings group investment investments industrial industries
energy power trust securities insurance life development state city central north south east west northern
southern eastern western credit commercial standard new world home union federal community citizens mutual
real estate property properties resources oil gas mining metals steel shipping air airlines auto motor motors
pharma pharmaceutical health care medical technology technologies tech systems electric electronics services
agricultural agriculture land sun star gold silver green blue red ocean river mountain""".split())

# bank structured notes that FIRDS files under bond CFI classes (DT/DB): dropped by instrument name
STRUCT_RE = re.compile(r"(?<!inflation[- ])\blinked\b|autocall|range accrual|dual range|duel range|\brange\b|accret|"
                       r"decrement|\bbasket\b|certificate|\btracker\b|\bexpress\b|phoenix|reverse conv|snowball|"
                       r"\bdigital\b|barrier|\bcms\b|steepener|knock[- ]?(in|out)|callable zero|zero coupon callable|"
                       r"call acc|\bsdrv\b|\bwarrants?\b|\bindex\b|participation", re.I)
NOT_BOND_RE = re.compile(r"\b(pfd|pref|preferred|preference|depositary|shs|shares?|stock|units?|trust pfd|cd)\b", re.I)
FIN_WORDS = {"finance", "financing", "finco", "funding", "treasury", "issuer", "borrower", "mtn", "notes", "debt",
             "bond", "bonds", "fin", "capital", "investment", "investments", "kapitalmarkt", "financiering",
             "financieringsmaatschappij", "finanz", "finanzierung", "financement", "financiere", "financiera",
             "financeira", "realty", "partners", "operating"}
FIN_CORE = FIN_WORDS - {"realty", "partners", "operating", "capital", "investment", "investments"}   # rule R4 only
# orphan issuers never joined by name: securitisation / reinsurance / fund vehicles, charities, numbered series
FAMILY_EXCLUDE = re.compile(r"\b(clo|cdo|clos|re|sukuk|research|center|centre|foundation|university|hospital|fund|"
                            r"structured|securitisation|securitization|receivables|mortgage|abs|rmbs|cmbs|"
                            r"master trust|master issuer)\b")
ROMAN_RE = re.compile(r"\b(?=[ivxl]{2,}\b)(xl|lx{0,3}|x{0,3})(ix|iv|vi{0,3}|i{0,3})\b|\b(19|20)\d\d \d\b")

TODAY = dt.date.today().isoformat()
_lock = threading.Lock()

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:  # pragma: no cover
    CTX = ssl.create_default_context()


# ---------------------------------------------------------------- small helpers
def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    try:
        LOG_F.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG_F, "a") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def now_utc():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_json(p, default=None):
    try:
        with open(p) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def write_json(p, obj, indent=None):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w") as fh:
        json.dump(obj, fh, indent=indent, ensure_ascii=False, separators=None if indent else (",", ":"))
    os.replace(tmp, p)


def progress(stage, **kw):
    pr = read_json(PROGRESS_F, {}) or {}
    pr[stage] = dict(kw, at=now_utc())
    write_json(PROGRESS_F, pr, indent=1)


def fold(s):
    """lower-case ASCII fold: Börse -> borse, Société -> societe (umlaut 'oe' spellings handled in _norm)."""
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


LEGAL = (r"s a r l|s a u|s p a|limited partnership|kabushiki kaisha|sab de cv|class [a-z]|inc|incorporated|corp|corporation|co|company|cos|ltd|limited|llc|lp|plc|ag|sa|se|nv|bv|ab|"
         r"asa|as|a s|oyj|oy|spa|s p a|sab de cv|de cv|sab|sas|kgaa|gmbh|tbk|pt|bhd|berhad|kk|kabushiki kaisha|"
         r"the|holdings?|group|registered|shares?|shs|ordinary|common|stock|adr|ads|pcl|public|n v|s a|ltda|cv|b v|"
         r"s a r l|s r l|sarl|srl|s p a|a g|d a c|dac|l p|l l c|p l c|limited partnership|ulc|sl|s l|sau|s a u")


def _norm(s):
    s = fold(s).replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\b(" + LEGAL + r")\b", " ", s)
    return " ".join(s.split())


ACRO_DROP = {"of", "and", "the", "de", "der", "des", "du", "la", "le", "et", "und", "ltd", "limited", "inc", "plc",
             "ag", "sa", "se", "nv", "bv", "ab", "asa", "spa", "kk", "llc", "lp", "holdings", "holding", "group", "corp",
             "corporation", "incorporated", "class", "registered", "shares", "shs", "adr", "ads", "sponsored"}


def acronym(name):
    """initials of a 3+ word name ('Taiwan Semiconductor Manufacturing Company Ltd.' -> 'tsmc')."""
    w = [x for x in re.sub(r"[^a-z0-9 ]", " ", fold(name).replace("&", " ")).split() if x not in ACRO_DROP]
    if len(w) < 3 or any(x.isdigit() for x in w):
        return ""
    return "".join(x[0] for x in w)


def brand_tokens(name):
    """distinctive leading token of a name ('' when generic/short)."""
    toks = _norm(name).split()
    for t in toks[:2]:
        if len(t) >= 3 and t not in GENERIC and not t.isdigit():
            return t
    return ""


def cusip_of(isin):
    return isin[2:11] if isin and len(isin) == 12 and isin[:2] in ("US", "CA") else None


def is_cins(isin):
    return bool(isin) and len(isin) == 12 and isin[:2] in ("US", "CA") and isin[2].isalpha()


# ---------------------------------------------------------------- HTTP (paced per host)
class Pace:
    def __init__(self, gap):
        self.gap, self.lock, self.last, self.n, self.err = gap, threading.Lock(), 0.0, 0, 0

    def wait(self):
        with self.lock:
            w = self.last + self.gap - time.time()
            if w > 0:
                time.sleep(w)
            self.last = time.time()
            self.n += 1


PACE = {"gleif": Pace(1.1), "esma": Pace(1.0), "fca": Pace(1.0), "tv": Pace(1.0), "dl": Pace(1.0)}
UA = {"User-Agent": "Mozilla/5.0 (bonds-dashboard firds_bonds; reference-data ingest)"}


def http_json(host, url, data=None, headers=None, timeout=90, tries=4):
    hdr = dict(UA, Accept="application/json")
    hdr.update(headers or {})
    p = PACE[host]
    for attempt in range(tries):
        p.wait()
        try:
            req = urllib.request.Request(url, data=data, headers=hdr, method="POST" if data else "GET")
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            p.err += 1
            if e.code == 404:
                return None
            if e.code == 429:
                log(f"{host} 429 -> sleeping 65s")
                time.sleep(65)
            else:
                log(f"{host} HTTP {e.code} (attempt {attempt + 1}) {url[:140]}")
                time.sleep(5 * (attempt + 1))
        except Exception as e:  # timeouts, resets, bad JSON
            p.err += 1
            log(f"{host} {type(e).__name__}: {str(e)[:100]} (attempt {attempt + 1})")
            time.sleep(3 * (attempt + 1))
    return None


def tv_post(url, payload, timeout=90):
    return http_json("tv", url, data=json.dumps(payload).encode(),
                     headers={"Content-Type": "application/json", "Origin": "https://www.tradingview.com",
                              "Referer": "https://www.tradingview.com/"}, timeout=timeout)


# ---------------------------------------------------------------- manifest
def load_manifest():
    return read_json(MANIFEST_F, None) or {"sets": {}}


def save_manifest(m):
    write_json(MANIFEST_F, m, indent=1)


# ---------------------------------------------------------------- download
_PART = re.compile(r"^(FULINS_D|DLTINS)_(\d{8})_(\d\d)of(\d\d)\.zip$")


def _complete_sets(names_links, prefix):
    """{date: [(name, link)...]} for file families whose every part (NNofMM) is listed."""
    by = defaultdict(dict)
    tot = {}
    for name, link in names_links:
        m = _PART.match(name or "")
        if not m or m.group(1) != prefix:
            continue
        by[m.group(2)][int(m.group(3))] = (name, link)
        tot[m.group(2)] = int(m.group(4))
    return {d: [parts[i] for i in sorted(parts)] for d, parts in by.items() if len(parts) == tot[d]}


def plan_downloads(since_days=21):
    """What the approved sources currently publish: [{set, kind, date, files: [{name, url}]}]."""
    since = (dt.date.today() - dt.timedelta(days=since_days)).isoformat()
    sets = []
    # ESMA: weekly full debt file + daily deltas since it
    q = [("q", "*"), ("fq", f"publication_date:[{since}T00:00:00Z TO *]"), ("wt", "json"), ("rows", 1000),
         ("sort", "publication_date desc")]
    d = http_json("esma", ESMA_FILES + "?" + urllib.parse.urlencode(q))
    docs = ((d or {}).get("response") or {}).get("docs", [])
    nl = [(x.get("file_name"), x.get("download_link")) for x in docs]
    fulls = _complete_sets(nl, "FULINS_D")
    if fulls:
        fd = max(fulls)
        sets.append({"set": f"esma_fulins_d_{fd}", "kind": "esma_full", "date": fd,
                     "files": [{"name": n, "url": u} for n, u in fulls[fd]]})
        for dd, parts in sorted(_complete_sets(nl, "DLTINS").items()):
            if dd >= fd:
                sets.append({"set": f"esma_dltins_{dd}", "kind": "esma_delta", "date": dd,
                             "files": [{"name": n, "url": u} for n, u in parts]})
    else:
        log("download: no complete ESMA FULINS_D set listed")
    # FCA: weekly full debt file
    fq = f"((file_type:FULINS) AND (publication_date:[{since} TO {TODAY}]))"
    d = http_json("fca", FCA_FILES + "?" + urllib.parse.urlencode(
        {"q": fq, "from": 0, "size": 500, "sort": "publication_date:desc"}))
    hits = ((d or {}).get("hits") or {}).get("hits", [])
    nl = [((h.get("_source") or h).get("file_name"), (h.get("_source") or h).get("download_link")) for h in hits]
    fulls = _complete_sets(nl, "FULINS_D")
    if fulls:
        fd = max(fulls)
        sets.append({"set": f"fca_fulins_d_{fd}", "kind": "fca_full", "date": fd,
                     "files": [{"name": n, "url": u} for n, u in fulls[fd]]})
    else:
        log("download: no complete FCA FULINS_D set listed")
    # GLEIF Level 2 relationships (rr) golden copy, CSV
    d = http_json("gleif", GLEIF_GC)
    rr = (((d or {}).get("data") or {}).get("rr") or {}).get("full_file", {}).get("csv") or {}
    if rr.get("url"):
        day = (rr.get("publish_date") or d["data"].get("publish_date") or "")[:10].replace("-", "")
        sets.append({"set": f"gleif_rr_{day}", "kind": "gleif_rr", "date": day,
                     "files": [{"name": rr["url"].rsplit("/", 1)[-1], "url": rr["url"], "size": rr.get("size")}]})
    # GLEIF ISIN-LEI and MIC-LEI mapping files
    for kind, setname in (("isin-lei", "gleif_isin_lei"), ("mic-lei", "gleif_mic_lei")):
        d = http_json("gleif", GLEIF_MAP.format(kind=kind), headers={"Accept": "*/*"})
        a = ((d or {}).get("data") or {}).get("attributes") or {}
        if a.get("downloadLink") and a.get("fileName"):
            m = re.search(r"(\d{8})", a["fileName"])
            sets.append({"set": f"{setname}_{m.group(1) if m else TODAY.replace('-', '')}",
                         "kind": setname, "date": m.group(1) if m else None,
                         "files": [{"name": a["fileName"], "url": a["downloadLink"]}]})
    return sets


def fetch_file(url, dest):
    """Stream one approved file to dest (.part then rename); verify it is a sound zip."""
    u = urllib.parse.urlparse(url)
    if u.scheme != "https" or u.hostname not in ALLOWED_HOSTS:
        raise ValueError(f"refusing non-approved URL {url}")
    part = dest.with_name(dest.name + ".part")
    for attempt in range(3):
        PACE["dl"].wait()
        try:
            req = urllib.request.Request(url, headers=dict(UA, Accept="*/*"))
            h, n = hashlib.sha256(), 0
            with urllib.request.urlopen(req, timeout=180, context=CTX) as r, open(part, "wb") as fh:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    n += len(b)
                    if n > MAX_DOWNLOAD:
                        raise ValueError("file larger than the sanity cap")
                    fh.write(b)
                    h.update(b)
            if not zipfile.is_zipfile(part):
                raise ValueError("not a zip")
            with zipfile.ZipFile(part) as z:
                bad = z.testzip()
                if bad:
                    raise ValueError(f"bad CRC in {bad}")
            os.replace(part, dest)
            return n, h.hexdigest()
        except Exception as e:
            log(f"download {dest.name}: {type(e).__name__} {str(e)[:120]} (attempt {attempt + 1})")
            try:
                part.unlink()
            except OSError:
                pass
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}")


def cmd_download(args):
    WORK.mkdir(parents=True, exist_ok=True)
    m = load_manifest()
    plan = plan_downloads()
    want = set((args.only or "esma_full,esma_delta,fca_full,gleif_rr,gleif_isin_lei,gleif_mic_lei").split(","))
    got = 0
    for s in plan:
        if s["kind"] not in want:
            continue
        rec = m["sets"].get(s["set"])
        if rec and rec.get("parsed"):
            log(f"download: {s['set']} already parsed {rec['parsed']} - skip")
            continue
        d = DL / s["set"]
        if not d.exists():
            d.mkdir(parents=True)      # a new, empty directory per downloaded set
        rec = rec or {"kind": s["kind"], "date": s["date"], "dir": str(d.relative_to(ROOT)), "files": {}}
        for f in s["files"]:
            if not NAME_RE.match(f["name"] or ""):
                raise ValueError(f"unexpected file name {f['name']!r}")
            dest = d / f["name"]
            fr = rec["files"].get(f["name"])
            if fr and dest.exists() and dest.stat().st_size == fr.get("size"):
                continue
            free = shutil.disk_usage(DATA).free / 1e9
            if free < MIN_FREE_GB:
                raise RuntimeError(f"only {free:.1f} GB free - stopping downloads")
            t0 = time.time()
            n, sha = fetch_file(f["url"], dest)
            rec["files"][f["name"]] = {"url": f["url"], "size": n, "sha256": sha, "downloaded": now_utc()}
            got += n
            log(f"download: {s['set']}/{f['name']} {n / 1e6:.1f} MB in {time.time() - t0:.0f}s")
            m["sets"][s["set"]] = rec
            save_manifest(m)
        m["sets"][s["set"]] = rec
        save_manifest(m)
    progress("download", bytes=got, sets=[s["set"] for s in plan])
    log(f"download: done, {got / 1e6:.1f} MB new")


# ---------------------------------------------------------------- parse: storage
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS gleif_name(lei TEXT PRIMARY KEY, name TEXT, country TEXT, status TEXT, other TEXT,
  fetched TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS gleif_exc(lei TEXT PRIMARY KEY, reason TEXT, fetched TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS firds_eq(isin TEXT PRIMARY KEY, leis TEXT, fetched TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS name_search(sym TEXT PRIMARY KEY, lei TEXT, name TEXT, fetched TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS tv_eq(tv TEXT PRIMARY KEY, isin TEXT, descr TEXT, country TEXT, fetched TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS tv_bond(isin TEXT PRIMARY KEY, found INT, cpn REAL, mat TEXT, ccy TEXT, amt REAL,
  descr TEXT, issuer TEXT, fetched TEXT) WITHOUT ROWID;
"""


def inst_schema(src):
    return f"""
CREATE TABLE IF NOT EXISTS inst_{src}(isin TEXT PRIMARY KEY, cfi TEXT, ccy TEXT, name TEXT, mat TEXT, cpn REAL,
  frn TEXT, amt REAL, amt_ccy TEXT, sen TEXT, lei TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS venue_{src}(isin TEXT, mic TEXT, lei TEXT, term TEXT, PRIMARY KEY(isin, mic)) WITHOUT ROWID;
"""


def db_connect(path=None):
    path = Path(path or DB_F)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=60)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.executescript(SCHEMA + inst_schema("esma") + inst_schema("fca"))
    return con


def meta_get(con, k, default=None):
    r = con.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
    return json.loads(r[0]) if r else default


def meta_set(con, k, v):
    con.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, json.dumps(v)))


# ---------------------------------------------------------------- parse: zip + XML streaming
class _Head:
    """Wrap a binary stream; refuse documents that declare a DTD or entities (untrusted XML)."""
    def __init__(self, raw):
        self.raw = raw
        self.buf = raw.read(1 << 16)
        head = self.buf[:1 << 16].upper()
        if b"<!DOCTYPE" in head or b"<!ENTITY" in head:
            raise ValueError("XML declares a DTD/entities - refusing")

    def read(self, n=-1):
        if self.buf:
            if n is None or n < 0:
                out, self.buf = self.buf + self.raw.read(), b""
                return out
            out, self.buf = self.buf[:n], self.buf[n:]
            if len(out) < n:
                out += self.raw.read(n - len(out))
            return out
        return self.raw.read(n)


def zip_members(path, exts):
    with zipfile.ZipFile(path) as z:
        out = []
        for i in z.infolist():
            if i.is_dir():
                continue
            base = i.filename.rsplit("/", 1)[-1]
            if not base.lower().endswith(exts) or ".." in i.filename or i.filename.startswith("/"):
                continue
            if i.file_size > MAX_MEMBER:
                raise ValueError(f"{base}: uncompressed size {i.file_size} over the cap")
            out.append(i.filename)
        return out


def _ln(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _frn(el):
    idx = term = spread = None
    for c in el.iter():
        t = _ln(c.tag)
        if t in ("Indx", "Nm") and c.text and not idx:
            idx = c.text.strip()
        elif t == "ISIN" and c.text and not idx:
            idx = c.text.strip()
        elif t == "Unit" and c.text:
            term = (term or "") + {"DAYS": "D", "WEEK": "W", "MNTH": "M", "YEAR": "Y"}.get(c.text, c.text)
        elif t == "Val" and c.text:
            term = c.text + (term or "")
        elif t == "BsisPtSprd" and c.text:
            spread = c.text
    out = idx or "float"
    if term:
        out += f" {term}"
    if spread:
        try:
            out += f" {float(spread):+g}bp"
        except ValueError:
            pass
    return out


def parse_record(el):
    """One FIRDS (ISIN, venue) record -> flat dict (fields absent when not reported)."""
    r = {}
    for c in el:
        t = _ln(c.tag)
        if t == "FinInstrmGnlAttrbts":
            for g in c:
                gt = _ln(g.tag)
                if gt == "Id":
                    r["isin"] = (g.text or "").strip()
                elif gt == "FullNm":
                    r["name"] = (g.text or "").strip()
                elif gt == "ShrtNm":
                    r["short"] = (g.text or "").strip()
                elif gt == "ClssfctnTp":
                    r["cfi"] = (g.text or "").strip().upper()
                elif gt == "NtnlCcy":
                    r["ccy"] = (g.text or "").strip()
        elif t == "Issr":
            r["lei"] = (c.text or "").strip()
        elif t == "TradgVnRltdAttrbts":
            for g in c:
                gt = _ln(g.tag)
                if gt == "Id":
                    r["mic"] = (g.text or "").strip()
                elif gt == "TermntnDt" and g.text:
                    r["term"] = g.text.strip()[:10]
        elif t == "DebtInstrmAttrbts":
            for g in c:
                gt = _ln(g.tag)
                if gt == "TtlIssdNmnlAmt" and g.text:
                    try:
                        r["amt"] = float(g.text)
                    except ValueError:
                        pass
                    r["amt_ccy"] = g.get("Ccy")
                elif gt == "MtrtyDt" and g.text:
                    r["mat"] = g.text.strip()[:10]
                elif gt == "DebtSnrty" and g.text:
                    r["sen"] = g.text.strip()
                elif gt == "IntrstRate":
                    for h in g:
                        ht = _ln(h.tag)
                        if ht == "Fxd" and h.text:
                            try:
                                r["cpn"] = float(h.text)
                            except ValueError:
                                pass
                        elif ht == "Fltg":
                            r["frn"] = _frn(h)
    return r


def iter_records(stream):
    """Yield (record_tag, dict) from a FIRDS full or delta XML stream with flat memory use."""
    container = None
    for ev, el in ET.iterparse(_Head(stream), events=("start", "end")):
        if ev == "start":
            if container is None and _ln(el.tag) in CONTAINER_TAGS:
                container = el
            continue
        t = _ln(el.tag)
        if t in RECORD_TAGS:
            yield t, parse_record(el)
            el.clear()
            if container is not None:
                container.clear()


def _inst_row(r, cfi2):
    bond = cfi2 in VENUE_CFI
    return (r["isin"], r.get("cfi"), r.get("ccy"), r.get("name") if bond else None, r.get("mat"),
            r.get("cpn") if bond else None, r.get("frn") if bond else None, r.get("amt"), r.get("amt_ccy"),
            r.get("sen") if bond else None, r.get("lei"))


def load_firds_zip(con, src, path, delta=False, stats=None):
    """Stream one FIRDS zip into inst_<src>/venue_<src>. Full files: first non-null attribute wins.
    Delta files: New/Modified/Terminated records overwrite; Cancelled records delete the venue row."""
    stats = stats if stats is not None else Counter()
    if delta:
        ins = (f"INSERT INTO inst_{src} VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(isin) DO UPDATE SET "
               "cfi=COALESCE(excluded.cfi,cfi), ccy=COALESCE(excluded.ccy,ccy), name=COALESCE(excluded.name,name), "
               "mat=COALESCE(excluded.mat,mat), cpn=COALESCE(excluded.cpn,cpn), frn=COALESCE(excluded.frn,frn), "
               "amt=COALESCE(excluded.amt,amt), amt_ccy=COALESCE(excluded.amt_ccy,amt_ccy), "
               "sen=COALESCE(excluded.sen,sen), lei=COALESCE(excluded.lei,lei)")
    else:
        ins = (f"INSERT INTO inst_{src} VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(isin) DO UPDATE SET "
               "cfi=COALESCE(cfi,excluded.cfi), ccy=COALESCE(ccy,excluded.ccy), name=COALESCE(name,excluded.name), "
               "mat=COALESCE(mat,excluded.mat), cpn=COALESCE(cpn,excluded.cpn), frn=COALESCE(frn,excluded.frn), "
               "amt=COALESCE(amt,excluded.amt), amt_ccy=COALESCE(amt_ccy,excluded.amt_ccy), "
               "sen=COALESCE(sen,excluded.sen), lei=COALESCE(lei,excluded.lei)")
    ven = f"INSERT OR REPLACE INTO venue_{src} VALUES(?,?,?,?)"
    i_buf, v_buf, cancels = [], [], []

    def flush():
        if i_buf:
            con.executemany(ins, i_buf)
        if v_buf:
            con.executemany(ven, v_buf)
        for isin, mic in cancels:
            con.execute(f"DELETE FROM venue_{src} WHERE isin=? AND mic=?", (isin, mic))
            if not con.execute(f"SELECT 1 FROM venue_{src} WHERE isin=? LIMIT 1", (isin,)).fetchone():
                con.execute(f"DELETE FROM inst_{src} WHERE isin=? AND substr(cfi,1,2) IN "
                            f"({','.join('?' * len(VENUE_CFI))})", (isin, *VENUE_CFI))
        i_buf.clear()
        v_buf.clear()
        cancels.clear()

    for member in zip_members(path, (".xml",)):
        with zipfile.ZipFile(path) as z, z.open(member) as raw:
            for tag, r in iter_records(raw):
                stats["records"] += 1
                isin, cfi = r.get("isin"), r.get("cfi") or ""
                if not isin or not cfi.startswith("D"):
                    stats["non_debt"] += 1
                    continue
                stats["debt"] += 1
                cfi2 = cfi[:2]
                if tag == "CancRcrd":
                    if r.get("mic"):
                        cancels.append((isin, r["mic"]))
                    stats["cancelled"] += 1
                else:
                    i_buf.append(_inst_row(r, cfi2))
                    if cfi2 in VENUE_CFI and r.get("mic"):
                        v_buf.append((isin, r["mic"], r.get("lei"), r.get("term")))
                    if tag != "RefData":
                        stats[tag] += 1
                if len(i_buf) >= 20000 or len(cancels) >= 2000:
                    flush()
                if stats["records"] % 500000 == 0:
                    log(f"parse {path.name}: {stats['records']:,} records ({stats['debt']:,} debt)")
    flush()
    return stats


def load_rr(con, path):
    """GLEIF Level 2 relationship golden copy (CSV) -> rr(child, parent, kind D/U/B); ACTIVE only."""
    con.execute("DROP TABLE IF EXISTS rr")
    con.execute("CREATE TABLE rr(child TEXT, parent TEXT, kind TEXT)")
    kinds = {"IS_DIRECTLY_CONSOLIDATED_BY": "D", "IS_ULTIMATELY_CONSOLIDATED_BY": "U",
             "IS_INTERNATIONAL_BRANCH_OF": "B"}
    n = Counter()
    buf = []
    for member in zip_members(path, (".csv",)):
        with zipfile.ZipFile(path) as z, z.open(member) as raw:
            rd = csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
            for row in rd:
                n["rows"] += 1
                k = kinds.get(row.get("Relationship.RelationshipType"))
                if not k:
                    continue
                if (row.get("Relationship.RelationshipStatus") or "ACTIVE") != "ACTIVE":
                    n["inactive"] += 1
                    continue
                if row.get("Registration.RegistrationStatus") in ("ANNULLED", "RETIRED", "DUPLICATE"):
                    n["retired"] += 1
                    continue
                c, p = row.get("Relationship.StartNode.NodeID"), row.get("Relationship.EndNode.NodeID")
                if c and p and len(c) == 20 and len(p) == 20:
                    buf.append((c, p, k))
                    n[k] += 1
                if len(buf) >= 50000:
                    con.executemany("INSERT INTO rr VALUES(?,?,?)", buf)
                    buf.clear()
    if buf:
        con.executemany("INSERT INTO rr VALUES(?,?,?)", buf)
    con.execute("CREATE INDEX rr_parent ON rr(parent)")
    con.execute("CREATE INDEX rr_child ON rr(child)")
    return n


def load_isin_lei(con, path):
    con.execute("DROP TABLE IF EXISTS isin_lei")
    # clustered by LEI (group -> ISINs); equity ISIN lookups scan once per resolve (no second index: ~10M rows)
    con.execute("CREATE TABLE isin_lei(lei TEXT, isin TEXT, PRIMARY KEY(lei, isin)) WITHOUT ROWID")
    n, buf = 0, []
    for member in zip_members(path, (".csv",)):
        with zipfile.ZipFile(path) as z, z.open(member) as raw:
            rd = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
            head = [h.strip().upper() for h in next(rd)]
            il, ii = head.index("LEI"), head.index("ISIN")
            for row in rd:
                if len(row) <= max(il, ii):
                    continue
                lei, isin = row[il].strip(), row[ii].strip()
                if len(lei) == 20 and len(isin) == 12:
                    buf.append((lei, isin))
                    n += 1
                if len(buf) >= 100000:
                    con.executemany("INSERT OR IGNORE INTO isin_lei VALUES(?,?)", buf)
                    buf.clear()
    if buf:
        con.executemany("INSERT OR IGNORE INTO isin_lei VALUES(?,?)", buf)
    return {"rows": n}


def load_mic_lei(con, path):
    """GLEIF MIC-LEI map -> venue_lei(lei, mic, name): trading-venue operators (FIRDS 'issuer' trap)."""
    con.execute("DROP TABLE IF EXISTS venue_lei")
    con.execute("CREATE TABLE venue_lei(lei TEXT, mic TEXT, name TEXT)")
    rows = []
    for member in zip_members(path, (".csv",)):
        with zipfile.ZipFile(path) as z, z.open(member) as raw:
            data = raw.read(50_000_000).decode("utf-8-sig", "replace")
        rd = csv.reader(io.StringIO(data))
        head = [h.strip().upper() for h in next(rd)]

        def col(*names):
            for nm in names:
                for i, h in enumerate(head):
                    if h == nm:
                        return i
            for nm in names:
                for i, h in enumerate(head):
                    if nm in h:
                        return i
            return None
        il, im = col("LEI"), col("MIC")
        iname = col("LEGAL ENTITY NAME", "LEGAL_ENTITY_NAME", "MARKET NAME-INSTITUTION DESCRIPTION", "NAME")
        for row in rd:
            if il is None or im is None or len(row) <= max(il, im):
                continue
            lei = row[il].strip()
            if len(lei) == 20:
                rows.append((lei, row[im].strip(), row[iname].strip() if iname is not None and
                             len(row) > iname else None))
    con.executemany("INSERT INTO venue_lei VALUES(?,?,?)", rows)
    con.execute("CREATE INDEX venue_lei_lei ON venue_lei(lei)")
    return {"rows": len(rows), "leis": len({r[0] for r in rows})}


def reset_deltas(m, full_date):
    """a new ESMA full replaced inst_esma/venue_esma: every delta dated on/after it that was applied to the older
    full must be applied again. Zips still on disk -> just unparsed; zips deleted -> cleared for re-download
    (`run` downloads and parses them in a second pass). Returns the reset set names."""
    out = []
    for k2, v2 in m["sets"].items():
        if v2.get("kind") != "esma_delta" or (v2.get("date") or "") < full_date or not v2.get("parsed"):
            continue
        if v2.get("deleted"):
            v2.update(parsed=None, deleted=None, files={}, redownload=now_utc())
        else:
            v2["parsed"] = None
        v2.pop("skipped", None)
        out.append(k2)
    return out


def pending_deltas():
    """ESMA delta sets in the manifest that are not applied yet."""
    return sorted(k for k, v in load_manifest()["sets"].items() if v.get("kind") == "esma_delta" and not v.get("parsed"))


def cmd_parse(args):
    m = load_manifest()
    con = db_connect()
    order = ["gleif_mic_lei", "gleif_rr", "gleif_isin_lei", "esma_full", "fca_full", "esma_delta"]
    todo = sorted(((k, v) for k, v in m["sets"].items() if not v.get("parsed") and v.get("files")),
                  key=lambda kv: (order.index(kv[1]["kind"]), kv[1].get("date") or ""))
    if not todo:
        log("parse: nothing new to parse")
    for name, rec in todo:
        kind = rec["kind"]
        paths = [ROOT / rec["dir"] / f for f in sorted(rec["files"])]
        missing = [p.name for p in paths if not p.exists()]
        if missing:
            log(f"parse: {name} missing {missing} - run download first")
            continue
        t0 = time.time()
        st = Counter()
        try:
            if kind == "esma_delta":
                full = meta_get(con, "esma_full_date")
                applied = set(meta_get(con, "esma_deltas", []))
                if not full:
                    log(f"parse: {name} waits for an ESMA full file")
                    continue
                if rec["date"] < full or name in applied:
                    log(f"parse: {name} older than the full ({full}) or applied - skipped")
                    rec["parsed"] = now_utc()
                    rec["skipped"] = True
                else:
                    with con:
                        for p in paths:
                            load_firds_zip(con, "esma", p, delta=True, stats=st)
                        meta_set(con, "esma_deltas", sorted(applied | {name}))
            elif kind in ("esma_full", "fca_full"):
                src = "esma" if kind == "esma_full" else "fca"
                with con:
                    con.execute(f"DROP TABLE IF EXISTS inst_{src}")
                    con.execute(f"DROP TABLE IF EXISTS venue_{src}")
                    con.executescript(inst_schema(src))
                    for p in paths:
                        load_firds_zip(con, src, p, delta=False, stats=st)
                    con.execute(f"CREATE INDEX IF NOT EXISTS inst_{src}_lei ON inst_{src}(lei)")
                    con.execute(f"CREATE INDEX IF NOT EXISTS venue_{src}_lei ON venue_{src}(lei)")
                    meta_set(con, f"{src}_full_date", rec["date"])
                    meta_set(con, f"{src}_files", sorted(rec["files"]))
                    if src == "esma":
                        meta_set(con, "esma_deltas", [])
                if src == "esma":   # deltas parsed against an older full must be re-applied to this one
                    reset_deltas(m, rec["date"])
            elif kind == "gleif_rr":
                with con:
                    st.update(load_rr(con, paths[0]))
                    meta_set(con, "rr_file", paths[0].name)
            elif kind == "gleif_isin_lei":
                with con:
                    st.update(load_isin_lei(con, paths[0]))
                    meta_set(con, "isin_lei_file", paths[0].name)
            elif kind == "gleif_mic_lei":
                with con:
                    st.update(load_mic_lei(con, paths[0]))
                    meta_set(con, "mic_lei_file", paths[0].name)
        except Exception as e:
            log(f"parse: {name} FAILED {type(e).__name__}: {e} - zips kept")
            raise
        rec["parsed"] = rec.get("parsed") or now_utc()
        rec["stats"] = dict(st)
        rec["parse_s"] = round(time.time() - t0)
        log(f"parse: {name} done in {rec['parse_s']}s {dict(st)}")
        if not args.keep_zips:
            for p in paths:
                try:
                    p.unlink()
                except OSError:
                    pass
            try:
                (ROOT / rec["dir"]).rmdir()
            except OSError:
                pass
            rec["deleted"] = now_utc()
        m["sets"][name] = rec
        save_manifest(m)
    if not args.keep_zips:     # zips of sets parsed earlier with --keep-zips
        for name, rec in m["sets"].items():
            if rec.get("parsed") and not rec.get("deleted"):
                for f in rec.get("files", {}):
                    try:
                        (ROOT / rec["dir"] / f).unlink()
                    except OSError:
                        pass
                try:
                    (ROOT / rec["dir"]).rmdir()
                except OSError:
                    pass
                rec["deleted"] = now_utc()
                log(f"parse: deleted the zips of {name}")
        save_manifest(m)
    with con:
        meta_set(con, "parsed_at", now_utc())
    progress("parse", sets=[k for k, _ in todo])
    con.close()


# ---------------------------------------------------------------- resolve: company -> LEI
def load_cockpit():
    rows = read_json(ROTATION_F)["rows"]
    symmap = (read_json(SYMMAP_F) or {}).get("map", {})
    return [{"symbol": r["symbol"], "region": r.get("region"), "name": r.get("name"), "mcap": r.get("mcap") or 0,
             "tv": symmap.get(r["symbol"])} for r in rows]


def tv_equity(con, comps, max_age_days=6):
    """equity ISIN per TradingView ticker (global scanner, 'isin' column), cached in tv_eq."""
    cut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=max_age_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    have = {r[0] for r in con.execute("SELECT tv FROM tv_eq WHERE fetched>=?", (cut,))}
    todo = sorted({c["tv"] for c in comps if c["tv"] and c["tv"] not in have})
    for i in range(0, len(todo), 800):
        chunk = todo[i:i + 800]
        pl = tv_post(TV_GLOBAL, {"symbols": {"tickers": chunk}, "columns": ["isin", "description", "country"]})
        got = {r["s"]: r["d"] for r in (pl or {}).get("data", [])}
        with con:
            con.executemany("INSERT OR REPLACE INTO tv_eq VALUES(?,?,?,?,?)",
                            [(t, *(got.get(t) or [None, None, None]), now_utc()) for t in chunk])
        log(f"resolve: TV equity ISINs {min(i + 800, len(todo))}/{len(todo)}")
    return {r[0]: {"isin": r[1], "descr": r[2], "country": r[3]} for r in con.execute("SELECT * FROM tv_eq")}


def venue_leis(con):
    return set(venue_mics(con))


def venue_mics(con):
    """{venue-operator LEI: {MICs}} from the GLEIF MIC-LEI map."""
    out = defaultdict(set)
    try:
        for lei, mic in con.execute("SELECT lei, mic FROM venue_lei"):
            out[lei].add(mic)
    except sqlite3.OperationalError:
        pass
    return dict(out)


def gleif_names(con, leis, max_age_days=30):
    """legal name, country, status, other names for LEIs (GLEIF API, 200 per call, cached)."""
    cut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=max_age_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    leis = sorted({x for x in leis if x and len(x) == 20})
    have = set()
    for i in range(0, len(leis), 900):
        ch = leis[i:i + 900]
        have |= {r[0] for r in con.execute(
            f"SELECT lei FROM gleif_name WHERE fetched>=? AND lei IN ({','.join('?' * len(ch))})", (cut, *ch))}
    todo = [x for x in leis if x not in have]
    for i in range(0, len(todo), 200):
        ch = todo[i:i + 200]
        d = http_json("gleif", f"{GLEIF_API}/lei-records?" + urllib.parse.urlencode(
            {"filter[lei]": ",".join(ch), "page[size]": 200}), headers={"Accept": "application/vnd.api+json"})
        if d is None:
            continue
        got = {}
        for x in d.get("data", []):
            e = x["attributes"]["entity"]
            other = [o.get("name") for o in (e.get("otherNames") or []) + (e.get("transliteratedOtherNames") or [])]
            got[x["id"]] = (e["legalName"]["name"], (e.get("legalAddress") or {}).get("country"), e.get("status"),
                            json.dumps([o for o in other if o], ensure_ascii=False))
        with con:
            con.executemany("INSERT OR REPLACE INTO gleif_name VALUES(?,?,?,?,?,?)",
                            [(lei, *(got.get(lei) or (None, None, "UNKNOWN", "[]")), now_utc()) for lei in ch])
        if (i // 200) % 25 == 0:
            log(f"gleif names {min(i + 200, len(todo))}/{len(todo)}")
    out = {}
    for i in range(0, len(leis), 900):
        ch = leis[i:i + 900]
        for r in con.execute(f"SELECT lei,name,country,status,other FROM gleif_name WHERE lei IN "
                             f"({','.join('?' * len(ch))})", ch):
            out[r[0]] = {"name": r[1], "country": r[2], "status": r[3], "other": json.loads(r[4] or "[]")}
    return out


def firds_equity_leis(con, isins, vleis):
    """{isin: Counter(issuer LEI -> venue records)} from the ESMA FIRDS equity records (venue LEIs included:
    the caller keeps a venue-operator LEI only when its GLEIF name matches the company, e.g. a bank that also
    runs a systematic internaliser)."""
    have = {r[0] for r in con.execute("SELECT isin FROM firds_eq")}
    todo = sorted({i for i in isins if i and i not in have})
    for i in range(0, len(todo), 25):
        ch = todo[i:i + 25]
        params = [("q", "isin:(" + " OR ".join(ch) + ")"), ("fq", "latest_received_flag:1"), ("rows", 2000),
                  ("wt", "json"), ("fl", "isin,lei")]
        d = http_json("esma", ESMA_SOLR + "?" + urllib.parse.urlencode(params), timeout=90)
        if d is None:
            continue
        got = defaultdict(Counter)
        for x in (d.get("response") or {}).get("docs", []):
            if x.get("lei"):
                got[x["isin"]][x["lei"]] += 1
        with con:
            con.executemany("INSERT OR REPLACE INTO firds_eq VALUES(?,?,?)",
                            [(s, json.dumps(dict(got.get(s, {}))), now_utc()) for s in ch])
        if (i // 25) % 20 == 0:
            log(f"resolve: FIRDS equity records {min(i + 25, len(todo))}/{len(todo)}")
    out = {}
    for s in isins:
        r = con.execute("SELECT leis FROM firds_eq WHERE isin=?", (s,)).fetchone()
        if r:
            c = Counter(json.loads(r[0] or "{}"))
            if c:
                out[s] = c
    return out


def name_search(con, comp, tv):
    """GLEIF fulltext on the company name: exact normalised (legal/other) name, ACTIVE, home country."""
    r = con.execute("SELECT lei, name FROM name_search WHERE sym=?", (comp["symbol"],)).fetchone()
    if r:
        return r[0], r[1]
    name = (tv or {}).get("descr") or comp.get("name") or ""
    name = re.sub(r"\s+(Class [A-Z]|Registered Shs.*|Ordinary Shares.*|Common Stock.*|Sponsored ADR.*|ADR.*)$",
                  "", name).strip()
    tgt = _norm(name)
    lei = lname = None
    if tgt:
        d = http_json("gleif", f"{GLEIF_API}/lei-records?" + urllib.parse.urlencode(
            {"filter[fulltext]": tgt, "page[size]": 25}), headers={"Accept": "application/vnd.api+json"})
        isos = REGION_ISO.get(comp.get("region"), set())
        best = None
        for x in (d or {}).get("data", []):
            e = x["attributes"]["entity"]
            names = [e["legalName"]["name"]] + [o.get("name") for o in (e.get("otherNames") or []) +
                                                (e.get("transliteratedOtherNames") or [])]
            hit = any(_norm(n) == tgt for n in names if n)
            ctry = (e.get("legalAddress") or {}).get("country")
            if hit and e.get("status") == "ACTIVE" and ctry in isos:
                cand = (len(e["legalName"]["name"]), x["id"], e["legalName"]["name"])
                best = min(best, cand) if best else cand
        if best:
            lei, lname = best[1], best[2]
    with con:
        con.execute("INSERT OR REPLACE INTO name_search VALUES(?,?,?,?)", (comp["symbol"], lei, lname, now_utc()))
    return lei, lname


def reverse_name_index(con):
    """{normalised name: {lei: (country, status, has_parent, legal name)}} over every live FIRDS bond issuer and
    all of its Level 2 ancestors."""
    up = defaultdict(set)
    try:
        for c, p in con.execute("SELECT child, parent FROM rr"):
            if c != p:
                up[c].add(p)
    except sqlite3.OperationalError:
        return {}
    seen, stack = set(), list(bond_issuer_leis(con))
    while stack:
        x = stack.pop()
        if x in seen:
            continue
        seen.add(x)
        stack.extend(up.get(x, ()))
    names = gleif_names(con, seen)
    idx = defaultdict(dict)
    for lei, n in names.items():
        for nm in [n.get("name")] + (n.get("other") or []):
            k = _norm(nm or "")
            if k and len(k) >= 3:
                idx[k][lei] = (n.get("country"), n.get("status"), lei in up, n.get("name"))
    log(f"resolve: reverse index over {len(seen)} issuer/ancestor LEIs, {len(idx)} names")
    return idx


def comp_names(c, tv):
    """the Cockpit name and the TradingView description (share-class suffixes removed)."""
    d = re.sub(r"\s+(Class [A-Z]|Registered Shs.*|Ordinary Shares.*|Common Stock.*|Sponsored ADR.*|"
               r"Unsponsored ADR.*|ADR.*)$", "", (tv.get(c.get("tv")) or {}).get("descr") or "")
    n = re.sub(r"\s+(Class [A-Z]|Sponsored ADR.*|Unsponsored ADR.*|ADR.*)$", "", c.get("name") or "")
    return [x for x in (n, d) if x]


def names_match_any(cnames, lei_rec):
    if not lei_rec:
        return False
    lnames = [x for x in [lei_rec.get("name")] + (lei_rec.get("other") or []) if x]
    return any(names_match(a, lnames) for a in cnames)


def names_match(a, b_names):
    na = _norm(a)
    ta = set(na.split())
    for b in b_names:
        nb = _norm(b)
        if not nb:
            continue
        if na == nb or (na and (na in nb or nb in na)):
            return True
        tb = set(nb.split())
        if ta and tb and len(ta & tb) / min(len(ta), len(tb)) >= 0.6:
            return True
    return False


def resolve_companies(con, comps, name_budget=None):
    vleis = venue_leis(con)
    tv = tv_equity(con, comps)
    res = {}
    # 1. GLEIF ISIN-LEI map on the equity ISIN (one scan of the map for all equity ISINs)
    for c in comps:
        c["isin"] = (tv.get(c["tv"]) or {}).get("isin")
    con.execute("DROP TABLE IF EXISTS temp.eq")
    con.execute("CREATE TEMP TABLE eq(isin TEXT PRIMARY KEY) WITHOUT ROWID")
    con.executemany("INSERT OR IGNORE INTO eq VALUES(?)", [(c["isin"],) for c in comps if c["isin"]])
    eq_map = defaultdict(list)
    try:
        for isin, lei in con.execute("SELECT m.isin, m.lei FROM isin_lei m WHERE m.isin IN (SELECT isin FROM eq)"):
            eq_map[isin].append(lei)
    except sqlite3.OperationalError:
        log("resolve: no isin_lei table - run download + parse first")
    multi = {x for v in eq_map.values() if len(v) > 1 for x in v}
    mnames = gleif_names(con, multi) if multi else {}
    for c in comps:
        isin = c["isin"]
        if not isin:
            continue
        leis = sorted(eq_map.get(isin, []))      # issuer-reported map: venue-operator LEIs are fine here (banks)
        if leis:
            pick = next((x for x in leis if len(leis) > 1 and names_match_any(comp_names(c, tv), mnames.get(x))),
                        leis[0])
            res[c["symbol"]] = {"lei": pick, "method": "gleif_isin", "isin": isin}
    log(f"resolve: {len(res)} via GLEIF ISIN map")
    # 2. FIRDS equity record: the LEI whose GLEIF name matches the company; else the dominant LEI only when it
    #    holds >= 80% of >= 3 venue records (single-venue filings are often wrong)
    left = [c for c in comps if c["symbol"] not in res and c.get("isin")]
    fe = firds_equity_leis(con, [c["isin"] for c in left], vleis)
    fnames = gleif_names(con, {x for cnt in fe.values() for x in cnt})
    weak = 0
    for c in left:
        cnt = fe.get(c["isin"])
        if not cnt:
            continue
        pick = next((x for x, _ in cnt.most_common() if names_match_any(comp_names(c, tv), fnames.get(x))), None)
        if not pick:
            top, k = cnt.most_common(1)[0]
            if top not in vleis and k >= 3 and k / sum(cnt.values()) >= 0.8:
                pick = top
            else:
                weak += 1
        if pick:
            res[c["symbol"]] = {"lei": pick, "method": "firds_isin", "isin": c["isin"]}
    log(f"resolve: {len(res)} after FIRDS equity records ({weak} weak single-venue filings skipped)")
    # 3a. reverse name match: names of every FIRDS bond issuer and its Level 2 ancestors (GLEIF API, 200 LEIs per
    #     call) matched locally to the unresolved companies (exact normalised name + home country)
    left = [c for c in comps if c["symbol"] not in res]
    rev = reverse_name_index(con)
    for c in left:
        isos = REGION_ISO.get(c.get("region"), set())
        keys = {_norm(c.get("name") or "")} | {_norm(re.sub(r"\s+(Class [A-Z]|Registered Shs.*|Ordinary Shares.*|"
                                                            r"Common Stock.*|Sponsored ADR.*|ADR.*)$", "",
                                                            (tv.get(c["tv"]) or {}).get("descr") or ""))}
        hits = {lei: r for k in keys if k for lei, r in rev.get(k, {}).items() if r[0] in isos}
        if hits:
            lei = min(hits, key=lambda x: (hits[x][1] != "ACTIVE", hits[x][2], len(hits[x][3] or ""), x))
            res[c["symbol"]] = {"lei": lei, "method": "gleif_name_rev", "isin": c.get("isin")}
    log(f"resolve: {len(res)} after the reverse name match on FIRDS issuer groups")
    # 3b. GLEIF name + country (paced 55/min; biggest companies first; cached per symbol)
    left = sorted([c for c in comps if c["symbol"] not in res], key=lambda c: -(c["mcap"] or 0))
    if name_budget is not None:   # cached answers are free; the budget caps new API searches only
        done = {r[0] for r in con.execute("SELECT sym FROM name_search")}
        left = [c for c in left if c["symbol"] in done] + [c for c in left if c["symbol"] not in done][:name_budget]
    for k, c in enumerate(left):
        lei, lname = name_search(con, c, tv.get(c["tv"]))
        if lei:
            res[c["symbol"]] = {"lei": lei, "method": "gleif_name", "isin": c.get("isin")}
        if k % 200 == 0:
            log(f"resolve: name search {k}/{len(left)} ({len(res)} resolved)")
            progress("resolve_names", done=k, total=len(left), resolved=len(res))
    # 4. hand overrides
    ovr = (read_json(OVR_F, {}) or {}).get("map", {})
    for sym, lei in ovr.items():
        if lei:
            res[sym] = {"lei": lei, "method": "override", "isin": (res.get(sym) or {}).get("isin")}
        else:
            res.pop(sym, None)
    # 5. sanity: one LEI claimed by companies with unrelated names (ADR depositary banks, spin-offs): anchor =
    #    the symbol whose name matches the LEI's names, else the biggest home-market listing; keep the symbols
    #    whose names match the anchor's or the LEI's names, drop the rest (overrides always kept)
    names = gleif_names(con, [v["lei"] for v in res.values()])
    by_lei = defaultdict(list)
    for sym, v in res.items():
        by_lei[v["lei"]].append(sym)
    cname = {c["symbol"]: c["name"] for c in comps}
    cnm = {c["symbol"]: comp_names(c, tv) for c in comps}
    creg = {c["symbol"]: c.get("region") for c in comps}
    cmcap = {c["symbol"]: c.get("mcap") or 0 for c in comps}
    dropped = []
    for lei, syms in by_lei.items():
        n = names.get(lei) or {}
        lnames = [x for x in [n.get("name")] + (n.get("other") or []) if x]
        for s_ in syms:
            res[s_]["name"] = n.get("name")
            res[s_]["name_ok"] = names_match_any(cnm.get(s_, []), n)
        if len(syms) < 2:
            continue
        ok = [s_ for s_ in syms if res[s_]["name_ok"]]
        home = [s_ for s_ in syms if n.get("country") in REGION_ISO.get(creg.get(s_), set())]
        # no name match and no home-market listing (e.g. an exchange filing itself as issuer for many
        # foreign shares): nobody keeps it
        anchor = max(ok or home, key=lambda s_: cmcap.get(s_, 0)) if ok or home else None
        for s_ in syms:
            if s_ == anchor or res[s_]["name_ok"] or res[s_]["method"] == "override":
                continue
            if anchor and any(names_match(a, cnm.get(anchor, [])) for a in cnm.get(s_, [])):
                continue
            dropped.append((s_, lei, n.get("name")))
            res.pop(s_)
    if dropped:
        log(f"resolve: dropped {len(dropped)} shared-LEI mismatches e.g. {dropped[:5]}")
    return res, dropped


# ---------------------------------------------------------------- resolve: LEI -> group
def load_rr_maps(con):
    direct, ult, has_parent = defaultdict(set), defaultdict(set), set()
    try:
        for c, p, k in con.execute("SELECT child, parent, kind FROM rr"):
            if c == p:
                continue
            (ult if k == "U" else direct)[p].add(c)
            has_parent.add(c)
    except sqlite3.OperationalError:
        log("resolve: no rr table - run download + parse first")
    return direct, ult, has_parent


def build_group(lei, direct, ult):
    """listed LEI + Level 2 direct and ultimate children, then direct links walked downward (never upward)."""
    g = {lei: "self"}
    for c in direct.get(lei, ()):
        g[c] = "direct"
    for c in ult.get(lei, ()):
        g.setdefault(c, "ultimate")
    stack = list(g)
    while stack:
        p = stack.pop()
        for c in direct.get(p, ()):
            if c not in g:
                g[c] = "desc"
                stack.append(c)
    return g


def bond_issuer_leis(con):
    """issuer LEIs that file live bond-class rows in FIRDS (either register)."""
    out = set()
    for src in ("esma", "fca"):
        q = (f"SELECT DISTINCT v.lei FROM venue_{src} v JOIN inst_{src} i ON i.isin=v.isin WHERE "
             f"substr(i.cfi,1,2) IN ('DB','DC','DT','DW') AND (i.mat IS NULL OR i.mat>?)")
        try:
            out |= {r[0] for r in con.execute(q, (TODAY,)) if r[0]}
        except sqlite3.OperationalError:
            pass
    return out


def gleif_exception(con, lei):
    r = con.execute("SELECT reason FROM gleif_exc WHERE lei=?", (lei,)).fetchone()
    if r:
        return r[0]
    reason = None
    for rel in ("direct-parent-reporting-exception", "ultimate-parent-reporting-exception"):
        d = http_json("gleif", f"{GLEIF_API}/lei-records/{lei}/{rel}", headers={"Accept": "application/vnd.api+json"})
        a = (((d or {}).get("data") or {}).get("attributes") or {})
        if a.get("reason"):
            reason = a["reason"]
            break
    with con:
        con.execute("INSERT OR REPLACE INTO gleif_exc VALUES(?,?,?)", (lei, reason or "", now_utc()))
    return reason or ""


def same_company_pairs(res=None):
    """Cockpit symbols that are lines of one company, from bond_master.same_company(): A+H twins, the reviewed
    sp500-dashboard adr_home.json pairs and second listings (dup_lines.json) with the same resolved LEI (res = this
    resolve's {symbol: {lei, ...}}); never market value. {} when either file is missing."""
    dup = read_json(ROTATION_F.parent / "dup_lines.json")
    rot = read_json(ROTATION_F)
    if not isinstance(dup, dict) or not isinstance(rot, dict):
        return {}
    try:
        if str(HERE) not in sys.path:
            sys.path.insert(0, str(HERE))
        import bond_master as BM          # our own pipeline module (no network, no downloaded data)
    except Exception as e:  # noqa: BLE001
        log(f"resolve: same-company lines unavailable ({e}) - listed children are excluded without exceptions")
        return {}
    leis = {s: v["lei"] for s, v in (res or {}).items() if isinstance(v, dict) and v.get("lei")} or None
    return BM.same_company({r["symbol"]: r for r in rot.get("rows", []) if r.get("symbol")}, dup, leis)


def exclude_listed_children(groups, res, direct, ult, pairs=None):
    """A Level 2 child that is the resolved LEI of ANOTHER Cockpit company is a listed child: it leaves every parent
    group with its subtree (direct + ultimate children, walked down), unless the parent's and the child's symbols are
    lines of one company (pairs). Mutates groups; returns {parent lei: {removed lei: listed child lei}}."""
    pairs = pairs or {}
    syms = defaultdict(set)
    for s, v in res.items():
        syms[v["lei"]].add(s)

    def same(a, b):
        return any(y in pairs.get(x, ()) for x in syms[a] for y in syms[b])

    def subtree(c):
        out, stack = {c}, [c]
        while stack:
            p = stack.pop()
            for k in (*direct.get(p, ()), *ult.get(p, ())):
                if k not in out:
                    out.add(k)
                    stack.append(k)
        return out
    excl = {}
    for p, g in groups.items():
        kids = sorted(c for c in g if c != p and c in syms and not same(p, c))
        drop = {}
        for c in kids:
            for x in subtree(c):
                if x != p and x in g:
                    drop.setdefault(x, c)
        for x in drop:
            g.pop(x, None)
        if drop:
            excl[p] = drop
    return excl


def listed_children_file():
    return GROUP_F.with_name("group_listed_children.json")


def build_groups(con, res, comps, pairs=None, excl_out=None):
    direct, ult, has_parent = load_rr_maps(con)
    groups = {}
    for v in res.values():
        if v["lei"] not in groups:
            groups[v["lei"]] = build_group(v["lei"], direct, ult)
    excl = exclude_listed_children(groups, res, direct, ult, pairs)
    if excl_out is not None:
        excl_out.update(excl)
    log(f"resolve: listed children excluded from {len(excl)} groups ({sum(len(v) for v in excl.values())} LEIs)")
    members = set().union(*[set(g) for g in groups.values()]) if groups else set()
    log(f"resolve: {len(groups)} groups, {len(members)} member LEIs")
    # name-family fallback: FIRDS bond issuers with no Level 2 parent and a non-public parent exception
    issuers = bond_issuer_leis(con)
    orphans = sorted(x for x in issuers if x not in members and x not in has_parent)
    log(f"resolve: {len(issuers)} FIRDS bond issuers, {len(orphans)} without a Level 2 parent outside groups")
    # brand tokens per group: company names + legal names of the listed LEI and its direct children
    first_level = set()
    for lei, g in groups.items():
        first_level |= {c for c, how in g.items() if how in ("self", "direct")}
    names = gleif_names(con, first_level | set(orphans))
    tvd = {r[0]: r[1] for r in con.execute("SELECT tv, descr FROM tv_eq")}
    cname = defaultdict(set)
    for c in comps:
        v = res.get(c["symbol"])
        if v:
            cname[v["lei"]] |= {c.get("name") or "", tvd.get(c.get("tv")) or ""} - {""}
    phrases, ctoks, kidtoks, acros = (defaultdict(set) for _ in range(4))   # -> {group lei}
    kidctry = defaultdict(set)                                              # (token, group) -> countries
    grpctry = defaultdict(set)                                              # group -> its children's countries
    kidnames = defaultdict(list)                                            # (token, group) -> child name tokens
    for lei, g in groups.items():
        grpctry[lei] = {(names.get(c) or {}).get("country") for c, how in g.items() if how == "direct"} - {None}
        own = names.get(lei) or {}
        full = cname[lei] | {own.get("name") or ""} | set(own.get("other") or [])
        for nm in full - {""}:
            ph = _norm(nm)
            if ph and brand_tokens(ph):
                phrases[ph].add(lei)
                ctoks[brand_tokens(ph)].add(lei)
            ac = acronym(nm)
            if ac:
                acros[ac].add(lei)
        kids = [(brand_tokens((names.get(c) or {}).get("name") or ""), (names.get(c) or {}).get("country"),
                 set(_norm((names.get(c) or {}).get("name") or "").split())) for c, how in g.items() if how == "direct"]
        kc = Counter(t for t, _, _ in kids if t)
        for t, n in kc.items():
            if n >= 2 or n / max(1, len(kids)) >= 0.5:
                kidtoks[t].add(lei)
                kidctry[(t, lei)] |= {ct for tt, ct, _ in kids if tt == t}
                kidnames[(t, lei)] += [tk for tt, _, tk in kids if tt == t]
    uniq = lambda d, *others: {k: next(iter(v)) for k, v in d.items()  # noqa: E731
                               if len(v) == 1 and all(o.get(k, v) == v for o in others)}
    uphr, utok, ukid, uacr = uniq(phrases), uniq(ctoks, kidtoks), uniq(kidtoks, ctoks), uniq(acros)
    fam = defaultdict(list)
    cands = []
    for o in orphans:
        rec = names.get(o) or {}
        n = rec.get("name")
        if not n or FAMILY_EXCLUDE.search(_norm(n)) or ROMAN_RE.search(_norm(n)):
            continue
        nn, t, octry = _norm(n), brand_tokens(n), rec.get("country")
        toks = nn.split()
        fin = bool(set(toks[1:]) & FIN_WORDS)
        same = lambda g: octry and octry == (names.get(g) or {}).get("country")  # noqa: E731
        glei = None
        for k in range(len(toks), 0, -1):          # R1: the company / listed-entity name itself
            g = uphr.get(" ".join(toks[:k]))
            if not g:
                continue
            if (k == len(toks) and (fin or same(g) or octry in grpctry[g])) or fin or (k >= 2 and same(g)):
                glei = g
            break
        if not glei and toks and toks[0] in uacr and (len(toks[0]) >= 4 or fin):   # R2: acronym (TSMC Arizona)
            glei = uacr[toks[0]]
        if not glei and t in ukid and octry in kidctry[(t, ukid[t])] and any(   # R3: recurring child brand,
                set(toks) <= kn or len(set(toks) & kn) >= 2 for kn in kidnames[(t, ukid[t])]):  # name close to a child
            glei = ukid[t]
        if not glei and t in utok and len(t) >= 4 and set(toks[1:]) & FIN_CORE and same(utok[t]):   # R4
            glei = utok[t]
        if glei:
            cands.append((o, glei, n))
    log(f"resolve: {len(cands)} name-family candidates; checking parent reporting exceptions")
    for o, glei, n in cands:
        reason = gleif_exception(con, o)
        if reason in NONPUBLIC:
            groups[glei][o] = "family"
            fam[glei].append((o, n, reason))
    log(f"resolve: name-family added {sum(len(v) for v in fam.values())} LEIs to {len(fam)} groups")
    return groups, fam


def cmd_resolve(args):
    con = db_connect()
    comps = load_cockpit()
    res, dropped = resolve_companies(con, comps, name_budget=args.name_budget)
    out = {s: {k: v[k] for k in ("lei", "method", "name", "isin", "name_ok") if k in v} for s, v in sorted(res.items())}
    write_json(COMPANY_LEI_F, out, indent=0)
    meth = Counter(v["method"] for v in res.values())
    log(f"resolve: {len(res)}/{len(comps)} companies with an LEI {dict(meth)}")
    excl = {}
    groups, fam = build_groups(con, res, comps, same_company_pairs(res), excl)
    write_json(GROUP_F, {lei: g for lei, g in sorted(groups.items())})
    write_json(listed_children_file(), {"_doc": "parent group LEI -> {LEI removed from it: the listed child LEI whose "
                                                "subtree it is} (firds_bonds.py exclude_listed_children)",
                                        "groups": {k: excl[k] for k in sorted(excl)}})
    sizes = sorted(len(g) for g in groups.values())
    progress("resolve", companies=len(comps), with_lei=len(res), methods=dict(meth), groups=len(groups),
             members=sum(sizes), median_group=sizes[len(sizes) // 2] if sizes else 0,
             max_group=sizes[-1] if sizes else 0, family_added=sum(len(v) for v in fam.values()),
             shared_lei_dropped=len(dropped))
    qa = read_json(QA_F, {}) or {}
    by_region = defaultdict(lambda: [0, 0])
    for c in comps:
        by_region[c["region"]][0] += 1
        by_region[c["region"]][1] += c["symbol"] in res
    qa["resolve"] = {"at": now_utc(), "with_lei": len(res), "companies": len(comps), "methods": dict(meth),
                     "by_region": {k: {"companies": a, "with_lei": b} for k, (a, b) in sorted(by_region.items())},
                     "groups": len(groups), "group_members": sum(sizes),
                     "group_size_pctl": {p: sizes[min(len(sizes) - 1, int(len(sizes) * p / 100))]
                                         for p in (50, 90, 99)} if sizes else {},
                     "largest_groups": sorted(((len(g), lei) for lei, g in groups.items()), reverse=True)[:10],
                     "name_family": {k: v for k, v in fam.items()},
                     "shared_lei_dropped": dropped[:50],
                     "unresolved_top": [c["symbol"] for c in sorted(comps, key=lambda c: -(c["mcap"] or 0))
                                        if c["symbol"] not in res][:60]}
    write_json(QA_F, qa, indent=1)
    con.close()


# ---------------------------------------------------------------- export
def fx_table(extra_ccys=()):
    """USD per unit: latest bonds raw pull 'fx', then the Cockpit's per-region fx, then TradingView FX."""
    fx = {"USD": 1.0}
    raws = sorted((DATA / "raw").glob("finra_*.json"))
    if raws:
        fx.update({k: v for k, v in ((read_json(raws[-1], {}) or {}).get("fx") or {}).items() if v})
    rot = (read_json(ROTATION_F, {}) or {}).get("fx") or {}
    for v in rot.values():
        if v.get("ccy") and v.get("per_usd") and v["ccy"] not in fx:
            fx[v["ccy"]] = 1.0 / v["per_usd"]
    fx["GBX"] = fx.get("GBP", 0) / 100 or None
    need = sorted({c for c in extra_ccys if c and c not in fx and re.match(r"^[A-Z]{3}$", c)})
    if need:
        pl = tv_post(TV_GLOBAL, {"symbols": {"tickers": [f"FX_IDC:USD{c}" for c in need]},
                                 "columns": ["name", "close"]})
        for r in (pl or {}).get("data", []):
            name, px = r["d"][0] or r["s"].split(":")[1], r["d"][1]
            if px and name.startswith("USD"):
                fx[name[3:]] = 1.0 / px
    return {k: v for k, v in fx.items() if v}


def _group_index(groups, res):
    """member LEI -> [(ck, how)] (a member can sit in several listed groups / several share lines)."""
    syms_by_lei = defaultdict(list)
    for sym, v in res.items():
        syms_by_lei[v["lei"]].append(sym)
    rank = {"self": 0, "direct": 1, "ultimate": 2, "desc": 3, "family": 4}
    idx = defaultdict(list)
    for glei, g in groups.items():
        for m, how in g.items():
            for sym in syms_by_lei.get(glei, ()):
                idx[m].append((sym, how))
    for m in idx:
        idx[m].sort(key=lambda x: (rank.get(x[1], 9), x[0]))
    return idx


def collect_candidates(con, member_leis):
    """ISINs touching a group LEI in either register (issuer or venue-row LEI)."""
    con.execute("DROP TABLE IF EXISTS temp.grp")
    con.execute("CREATE TEMP TABLE grp(lei TEXT PRIMARY KEY) WITHOUT ROWID")
    con.executemany("INSERT OR IGNORE INTO grp VALUES(?)", [(x,) for x in member_leis])
    isins = set()
    for src in ("esma", "fca"):
        isins |= {r[0] for r in con.execute(f"SELECT isin FROM inst_{src} WHERE lei IN (SELECT lei FROM grp)")}
        isins |= {r[0] for r in con.execute(f"SELECT DISTINCT isin FROM venue_{src} WHERE lei IN (SELECT lei FROM grp)")}
    return isins


def instrument(con, isin):
    """merged view of one ISIN across ESMA (first) and FCA: attributes + venue rows."""
    rec, venues, srcs = {}, [], []
    for src in ("esma", "fca"):
        r = con.execute(f"SELECT cfi,ccy,name,mat,cpn,frn,amt,amt_ccy,sen,lei FROM inst_{src} WHERE isin=?",
                        (isin,)).fetchone()
        if not r:
            continue
        srcs.append(src)
        for k, v in zip(("cfi", "ccy", "name", "mat", "cpn", "frn", "amt", "amt_ccy", "sen", "lei"), r):
            if rec.get(k) is None and v is not None:
                rec[k] = v
        venues += [(src,) + tuple(v) for v in con.execute(f"SELECT mic, lei, term FROM venue_{src} WHERE isin=?",
                                                          (isin,))]
    if rec.get("mat") and rec["mat"] >= "9000":     # 9999-12-31 = perpetual in some filings
        rec["mat"] = None
    if not rec.get("mat") and rec.get("name"):      # filing without a maturity: read it from the name
        m = mat_from_name(rec["name"])
        if m:
            rec["mat"], rec["mat_from_name"] = m, True
    rec["srcs"], rec["venues"] = srcs, venues
    return rec


def mat_from_name(name):
    """'PCG 6.05 03/01/34 BOND' -> 2034-03-01 (MM/DD/YY, or DD/MM when the first part > 12); None for perps,
    call/maturity ranges ('1/15/23-49') or anything ambiguous."""
    if re.search(r"\bperp", name, re.I):
        return None
    m = re.search(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?![\d/-])", name)
    if not m:
        return None
    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    mo, d = (b, a) if a > 12 else (a, b)
    y = y if y > 100 else 2000 + y
    try:
        return dt.date(y, mo, d).isoformat()
    except ValueError:
        return None


VENUE_NAME_RE = re.compile(r"marketaxess|tradeweb|tp icap|liquidnet|tradition|\bbgc\b|\bicap\b|bloomberg|"
                           r"stock exchange|b[oö]rse|\bexchange\b|\bmtf\b|broking|\bbrokers?\b|euronext|cboe|"
                           r"turquoise|aquis|virtu|instinet|tullett|\bgfi\b", re.I)


def first_token(name):
    """leading letters of an instrument name, 3 at most: 'KRU0627' / 'KRUKSA' -> 'KRU', 'CRWV 9 1/4' -> 'CRW'."""
    m = re.match(r"\s*([A-Za-z]+)", name or "")
    return m.group(1)[:3].upper() if m else ""


def misfilers(con, vmics):
    """LEIs that FIRDS venue records name as 'issuer' of other companies' bonds: a venue/broker entity (venue-like
    legal name) whose instrument names have no dominant prefix (< 50%), or any LEI with >= 10 bonds whose names
    are that diverse (< 15%): MarketAxess, Tradeweb, TP ICAP, Liquidnet, LSE ... (banks that also run systematic
    internalisers keep a dominant prefix, so they are not caught)."""
    toks = defaultdict(Counter)
    for src in ("esma", "fca"):
        try:
            for lei, name, _ in con.execute(
                    f"SELECT DISTINCT v.lei, i.name, v.isin FROM venue_{src} v JOIN inst_{src} i ON i.isin=v.isin "
                    f"WHERE substr(i.cfi,1,2) IN ('DB','DC','DT','DW') AND v.lei IS NOT NULL"):
                toks[lei][first_token(name)] += 1
        except sqlite3.OperationalError:
            pass
    lname = {}
    try:
        lname = {r[0]: r[1] or "" for r in con.execute("SELECT lei, name FROM gleif_name")}
    except sqlite3.OperationalError:
        pass
    out = {}
    for lei, c in toks.items():
        n = sum(c.values())
        share = c.most_common(1)[0][1] / n
        venueish = bool(VENUE_NAME_RE.search(lname.get(lei, "")))   # not vmics alone: banks run SIs too
        if (venueish and n >= 5 and share < 0.5) or (n >= 10 and share < 0.15):
            out[lei] = {"n": n, "share": round(share, 2), "name": lname.get(lei)}
    return out


def issuer_of(rec, vmics, bad=()):
    """issuer LEI = most common LEI over the venue rows, ignoring rows a venue operator filed under its own LEI
    for a MIC it operates and rows filed under a known misfiler LEI (a venue that does not know the issuer files
    itself: the FIRDS 'issuer' trap). Returns (lei, venue_filed_only).
    vmics = {venue-operator LEI: {MICs it operates}}; bad = misfiler LEIs (see misfilers())."""
    rows = [(v[1], v[2]) for v in rec["venues"] if v[2]]
    good = Counter(lei for mic, lei in rows if mic not in vmics.get(lei, ()) and lei not in bad)
    if good:
        ranked = sorted(good.items(), key=lambda kv: (kv[0] in vmics, -kv[1], kv[0]))
        return ranked[0][0], False
    if rows:
        return Counter(lei for _, lei in rows).most_common(1)[0][0], True
    lei = rec.get("lei")
    return (lei, lei in vmics or lei in bad) if lei else (None, False)


def floor_usd(amt, ccy, live_amt=None) -> float:
    """the export's size floor for a row: EXPORT_FLOOR x MIN_USD when the promoted file lists it with this very
    (amount, currency) - live_amt - else MIN_USD."""
    return EXPORT_FLOOR * MIN_USD if live_amt and amt and tuple(live_amt) == (amt, ccy) else MIN_USD


def classify(rec, issuer_is_venue, brand_ok, fx, today=TODAY, live_amt=None):
    """None when the row is kept, else the rule that drops it (rules applied in this order; the venue rule is
    last so its count is bonds that pass every other rule). live_amt = (amount, ccy) the promoted file shows."""
    cfi = (rec.get("cfi") or "")[:2]
    if cfi not in KEEP_CFI:
        return f"cfi_{cfi or 'none'}"
    if rec.get("mat") and rec["mat"] <= today:
        return "matured"
    terms = [v[3] for v in rec.get("venues", [])]
    if terms and all(t and t <= today for t in terms):
        return "terminated"
    usd = amount_usd(rec, fx)
    if usd is not None and usd < floor_usd(rec.get("amt"), rec.get("amt_ccy") or rec.get("ccy"), live_amt):
        return "small"
    if STRUCT_RE.search(rec.get("name") or ""):
        return "structured_name"
    if issuer_is_venue and not brand_ok:
        return "venue_lei"
    return None


def amount_usd(rec, fx):
    amt, ccy = rec.get("amt"), rec.get("amt_ccy") or rec.get("ccy")
    if not amt or amt <= 0 or not ccy or ccy not in fx:
        return None
    return amt * fx[ccy]


def flags_for(rec, isin):
    f = []
    nm = (rec.get("name") or "").upper()
    if re.search(r"144\s?A", nm):
        f.append("144A")
    if re.search(r"REG\.?\s?S\b|\bREGS\b|UREGS", nm) or is_cins(isin):
        f.append("RegS")
    cfi = rec.get("cfi") or ""
    if cfi[:2] == "DC":
        f.append("conv")
    if rec.get("frn") or cfi[2:3] == "V":
        f.append("FRN")
    if not rec.get("mat"):
        f.append("perp")
    if rec.get("mat_from_name"):
        f.append("mat_from_name")
    return f


def mark_144a_twins(rows):
    """a CUSIP (numeric) US ISIN with a CINS (Reg S) twin of the same issuer, coupon and maturity is the 144A line."""
    regs = {(r["issuer_key"], r["coupon"], r["maturity"]) for r in rows if "RegS" in r["flags"] and r["isin"][:2] == "US"}
    for r in rows:
        if r["isin"][:2] == "US" and not is_cins(r["isin"]) and "144A" not in r["flags"] \
                and (r["issuer_key"], r["coupon"], r["maturity"]) in regs:
            r["flags"].append("144A")


TV_COLS = ["isin", "current_coupon", "maturity_date", "fundamental_currency_code", "outstanding_amount",
           "description", "bond_issuer"]
# A universe pull is accepted only when it returns >= 80% of TradingView's own totalCount lines and >= TV_UNIVERSE_MIN
# ISINs (good pulls: 49,056 ISINs / 174,659 lines on 10-14, 39,498 / 169,556 on 11-08). Since 2026-11-19 the bond
# screener sits behind a paid plan and answers every request with a fixed 10-row teaser; on 12-12 that teaser
# (10 ISINs for totalCount 36,251) replaced the cached universe and the gap fill confirmed nothing (138 -> 0 rows).
TV_UNIVERSE_MIN = 20000
TV_STATE = {"universe": None}       # tv_confirm: True = fresh universe, False = pull failed/collapsed (fallback mode)
# Gap-fill confirmations age (12-18 audit: 123 ISINs rode on 10-15 screener confirmations that never expired). A gap row
# carries confirmed (the day a source last listed it) and confirmed_by (tv_screener | ibkr_crawl | ib_definition).
# bond_master.py drops one older than its GAP_CONFIRM_MAX_DAYS (90, reason confirm_expired, explained in bond_qa); this
# export stops carrying it after GAP_CARRY_MAX_DAYS. Re-confirm path while the TV bond screener is paid-only: an IB
# contract definition by ISIN (finra_ibkr.py resolve -> state/finra_ibkr/conids.json) for the ISINs this export lists
# in state/finra_ibkr/extra_isins.json (looked up only while finra_ibkr.GAP_RECONFIRM is True: owner opt-in).
GAP_CARRY_MAX_DAYS = 180
IB_CONIDS_F = ROOT / "state" / "finra_ibkr" / "conids.json"
IB_EXTRA_F = ROOT / "state" / "finra_ibkr" / "extra_isins.json"


def _tv_row(d):
    m = d.get("maturity_date")
    mat = f"{str(m)[:4]}-{str(m)[4:6]}-{str(m)[6:8]}" if m and len(str(m)) == 8 else None
    return (1, d.get("current_coupon"), mat, d.get("fundamental_currency_code"), d.get("outstanding_amount"),
            d.get("description"), d.get("bond_issuer"))


def tv_universe(con, max_age_days=6, page=50000):
    """every bond on TradingView's bond scanner (~175k rows, 4 calls of 50k) cached in tv_bond; returns
    False when the pull failed (callers fall back to isin in_range batches)."""
    at = meta_get(con, "tv_universe_at")
    cut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=max_age_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    n_cached = con.execute("SELECT COUNT(*) FROM tv_bond WHERE found=1").fetchone()[0]
    if at and at >= cut and n_cached >= TV_UNIVERSE_MIN:      # a collapsed cache (the 10-row teaser) is never fresh
        return True
    got, start, total, n_rows = {}, 0, None, 0
    while total is None or start < total:
        pl = tv_post(TV_BOND, {"columns": TV_COLS, "sort": {"sortBy": "name", "sortOrder": "asc"},
                               "range": [start, start + page]}, timeout=180)
        if not pl or not pl.get("data"):
            log("export: TradingView bond universe pull failed")
            return False
        total = pl.get("totalCount") or 0
        n_rows += len(pl["data"])
        for r in pl["data"]:
            d = dict(zip(TV_COLS, r["d"]))
            if d.get("isin") and d["isin"] not in got:
                got[d["isin"]] = _tv_row(d)
        start += page
    if n_rows < 0.8 * total or len(got) < TV_UNIVERSE_MIN:
        log(f"export: TradingView bond universe pull collapsed ({len(got):,} ISINs / {n_rows:,} rows for totalCount "
            f"{total:,}; gated screener) - cached universe kept")
        return False
    with con:
        con.execute("DELETE FROM tv_bond")
        con.executemany("INSERT OR REPLACE INTO tv_bond VALUES(?,?,?,?,?,?,?,?,?)",
                        [(k, *v, now_utc()) for k, v in got.items()])
        meta_set(con, "tv_universe_at", now_utc())
    log(f"export: TradingView bond universe {len(got):,} ISINs ({total:,} lines)")
    return True


def tv_confirm(con, isins, max_age_days=6, fallback_cap=20000):
    """TradingView bond scanner presence + terms for ISINs: local lookup in the cached scanner universe;
    if that pull fails, isin in_range batches of 500 (at most fallback_cap ISINs)."""
    isins = sorted(set(isins))
    TV_STATE["universe"] = tv_universe(con, max_age_days)
    if not TV_STATE["universe"]:
        todo = isins[:fallback_cap]
        rows = []
        for i in range(0, len(todo), 500):
            ch = todo[i:i + 500]
            asked = set(ch)
            pl = tv_post(TV_BOND, {"columns": TV_COLS, "range": [0, 5000],
                                   "filter": [{"left": "isin", "operation": "in_range", "right": ch}]})
            for r in (pl or {}).get("data", []):
                d = dict(zip(TV_COLS, r["d"]))
                if d.get("isin") in asked:          # the gated screener answers any filter with the same teaser
                    rows.append((d["isin"], *_tv_row(d), now_utc()))
        with con:
            con.executemany("INSERT OR REPLACE INTO tv_bond VALUES(?,?,?,?,?,?,?,?,?)", rows)
    out = {}
    for i in range(0, len(isins), 900):
        ch = isins[i:i + 900]
        for r in con.execute(f"SELECT * FROM tv_bond WHERE found=1 AND isin IN ({','.join('?' * len(ch))})", ch):
            out[r[0]] = {"cpn": r[2], "mat": r[3], "ccy": r[4], "amt": r[5], "descr": r[6], "issuer": r[7],
                         "at": str(r[8] or "")[:10] or None}
    return out


IBKR_META = {}      # ibkr_index(): the IBKR source file's meta (as_of = the day an IBKR gap confirmation carries)


def ibkr_index():
    d = read_json(IBKR_F, {}) or {}
    IBKR_META.clear()
    IBKR_META.update(d.get("meta") or {})
    out = {}
    for r in d.get("rows", []):
        if r.get("isin"):
            out.setdefault(r["isin"], r)
    return out


def ib_definitions(path=None) -> dict:
    """{isin: day} of the IB contract definitions finra_ibkr.py's resolve pass cached (s == 'ok', at = the lookup day):
    the gap-fill re-confirm source while the TradingView bond screener is paid-only."""
    d = (read_json(path or IB_CONIDS_F, {}) or {}).get("isins") or {}
    return {i: str(e["at"])[:10] for i, e in d.items() if isinstance(e, dict) and e.get("s") == "ok" and e.get("at")}


def gap_confirmation(day, by, ib_day=None):
    """(confirmed, confirmed_by) of a gap-fill row: its own source's day, or a newer IB contract definition."""
    if ib_day and (not day or ib_day > day):
        return ib_day, "ib_definition"
    return day, by


def days_old(day, today=None):
    try:
        return (dt.date.fromisoformat(today or TODAY) - dt.date.fromisoformat(str(day)[:10])).days
    except (TypeError, ValueError):
        return None


def carry_gap_rows(docs, gap, ib, have, fx, live_amt, ib_def, drop, today=None):
    """Gap ISINs TradingView confirmed on an earlier run (rows src gleif+tv of the promoted file, or of the staged file
    this run replaces), kept while GLEIF still maps them to a group LEI, FIRDS and IBKR still lack them, they have not
    matured and their last confirmation - TV's day (tv_confirmed) or a newer IB contract definition (ib_def) - is at
    most GAP_CARRY_MAX_DAYS old. Returns ([(isin, rec, issuer)], rows on the previous files); drop counts the rest."""
    today = today or TODAY
    prev = {}
    for doc in docs:
        day = str((doc.get("meta") or {}).get("generated") or "")[:10]
        for r in doc.get("rows") or []:
            if r.get("src") == "gleif+tv" and r.get("isin") and r["isin"] not in prev:
                prev[r["isin"]] = dict(r, tv_confirmed=r.get("tv_confirmed") or day)
    out = []
    for isin, r in sorted(prev.items()):
        if isin in have:
            continue
        if isin not in gap or isin in ib:
            drop["carry_not_gap" if isin not in gap else "carry_in_ibkr"] += 1
            continue
        if r.get("maturity") and str(r["maturity"])[:10] <= today:
            drop["carry_matured"] += 1
            continue
        usd = r["amount"] * fx[r["amount_ccy"]] if r.get("amount") and r.get("amount_ccy") in fx else None
        if usd is not None and usd < floor_usd(r.get("amount"), r.get("amount_ccy"), live_amt.get(isin)):
            drop["carry_small"] += 1
            continue
        conf, by = gap_confirmation(r.get("confirmed") or r["tv_confirmed"], r.get("confirmed_by") or "tv_screener",
                                    ib_def.get(isin))
        age = days_old(conf, today)
        if age is None or age > GAP_CARRY_MAX_DAYS:
            drop["carry_expired"] += 1
            continue
        leis = gap[isin]
        out.append((isin, {"cfi": None, "ccy": r.get("ccy"), "name": r.get("desc"), "mat": r.get("maturity"),
                           "cpn": r.get("coupon"), "frn": None, "amt": r.get("amount"), "amt_ccy": r.get("amount_ccy"),
                           "sen": None, "srcs": ["gleif+tv"], "venues": [], "tv_confirmed": r["tv_confirmed"],
                           "confirmed": conf, "confirmed_by": by},
                    r["issuer_key"] if r.get("issuer_key") in leis else sorted(leis)[0]))
    return out, len(prev)


def write_ib_extras(gap_rows, path=None) -> int:
    """state/finra_ibkr/extra_isins.json: the gap-fill ISINs no IBKR crawl confirms, for finra_ibkr.py's resolve pass
    to look up as IB contract definitions (definition only, never quoted; only while finra_ibkr.GAP_RECONFIRM)."""
    isins = sorted({isin for isin, rec, _ in gap_rows if rec.get("confirmed_by") != "ibkr_crawl"})
    write_json(path or IB_EXTRA_F, {"generated": now_utc(), "as_of": TODAY, "n": len(isins), "isins": isins,
                                    "note": "FIRDS gap-fill ISINs (GLEIF ISIN map) confirmed by TradingView or an IB "
                                            "contract definition: firds_bonds.py export writes it, finra_ibkr.py "
                                            "resolve reads it"})
    return len(isins)


def cmd_export(args):
    con = db_connect()
    res = read_json(COMPANY_LEI_F, {}) or {}
    groups = read_json(GROUP_F, {}) or {}
    out_f = Path(getattr(args, "out", None) or OUT_F)
    syms_by_lei = defaultdict(set)
    for s, v in res.items():
        syms_by_lei[v["lei"]].add(s)
    child_of = defaultdict(set)          # issuer LEI -> symbols of listed parents whose group excluded it
    for p, rm in ((read_json(listed_children_file(), {}) or {}).get("groups") or {}).items():
        for x in rm:
            child_of[x] |= syms_by_lei.get(p, set())
    if not res or not groups:
        raise SystemExit("export: run resolve first")
    comps = {c["symbol"]: c for c in load_cockpit()}
    vmics = venue_mics(con)
    bad = misfilers(con, vmics)
    log(f"export: {len(bad)} misfiler LEIs (venue/broker entities filed as issuer of others' bonds)")
    idx = _group_index(groups, res)
    members = set(idx)
    cand = collect_candidates(con, members)
    log(f"export: {len(members)} group LEIs touch {len(cand)} FIRDS debt ISINs")
    ccys = set()
    for src in ("esma", "fca"):
        ccys |= {x for r in con.execute(f"SELECT DISTINCT amt_ccy, ccy FROM inst_{src}") for x in r}
    fx = fx_table(ccys)
    drops = Counter()
    drops_by_ck = defaultdict(Counter)
    kept = []
    live_amt = {r["isin"]: (r["amount"], r.get("amount_ccy") or r.get("ccy"))
                for r in (read_json(PROMOTED_F, {}) or {}).get("rows") or [] if r.get("isin") and r.get("amount")}
    for k, isin in enumerate(sorted(cand)):
        if k and k % 100000 == 0:
            log(f"export: classified {k:,}/{len(cand):,}")
        rec = instrument(con, isin)
        issuer, is_venue = issuer_of(rec, vmics, bad)
        if issuer not in idx:
            # touched a group LEI only on some venue rows (another issuer is the majority / the real filer)
            drops["other_issuer"] += 1
            continue
        brand_ok = True
        if is_venue:
            nm = _norm(rec.get("name") or "")
            brand_ok = any((t := brand_tokens(comps.get(ck, {}).get("name") or "")) and t in nm.split()
                           for ck, _ in idx[issuer])
        why = classify(rec, is_venue, brand_ok, fx, live_amt=live_amt.get(isin))
        if why:
            drops[why] += 1
            for ck, _ in idx[issuer]:
                drops_by_ck[ck][why] += 1
            continue
        kept.append((isin, rec, issuer))
    # Register bonds the promoted file shows whose issuer LEI GLEIF no longer links to ANY listed group keep the
    # company the promoted file gave them, while that LEI sits in no group and reports no Level 2 parent at all: a
    # missing relationship is not a sale (12-12: GLEIF's file dropped illimity -> Banca Ifis and MasOrange's bond
    # vehicles -> Orange, and FIRDS re-filed Discover's 4.1% 2027 note under Discover's own LEI). A new parent,
    # another company's group, a venue issuer or any classify() rule still drops the bond. match = "carried".
    carry_cks, prev_day = defaultdict(list), ""
    if PROMOTED_F.exists():
        _, _, has_parent = load_rr_maps(con)
        have_isins = {isin for isin, _, _ in kept}
        pdoc = read_json(PROMOTED_F, {}) or {}
        prev_day = str((pdoc.get("meta") or {}).get("generated") or "")[:10]
        prev_rows = defaultdict(list)
        for r in pdoc.get("rows") or []:
            if r.get("isin") and r["isin"] not in have_isins and r.get("ck") in comps \
                    and "gleif" not in (r.get("src") or ""):
                prev_rows[r["isin"]].append(r["ck"])
        del pdoc
        for isin, cks in sorted(prev_rows.items()):
            rec = instrument(con, isin)
            if not rec["srcs"]:
                continue                       # off the register: redeemed / called (bond_qa names it)
            issuer, is_venue = issuer_of(rec, vmics, bad)
            if not issuer or is_venue or issuer in idx or issuer in has_parent:
                continue
            if classify(rec, False, True, fx, live_amt=live_amt.get(isin)):
                continue
            carry_cks[isin] = [(ck, "carried") for ck in dict.fromkeys(cks)]
            kept.append((isin, rec, issuer))
        log(f"export: carried {len(carry_cks)} register bonds whose issuer LEI GLEIF no longer links to any group "
            f"(company from the promoted file of {prev_day})")
    # GLEIF ISIN-map gap fill: ISINs of group LEIs that neither register lists, confirmed by TV or IBKR
    gap = defaultdict(set)
    known = cand
    eq_isins = {v.get("isin") for v in res.values()}
    try:
        for lei, isin in con.execute("SELECT g.lei, m.isin FROM isin_lei m JOIN grp g ON g.lei=m.lei"):
            if isin not in known and isin not in eq_isins:
                gap[isin].add(lei)
    except sqlite3.OperationalError:
        pass
    keys = sorted(gap)
    for src in ("esma", "fca"):   # anything either register knows (any class) is not a gap
        for i in range(0, len(keys), 900):
            ch = keys[i:i + 900]
            for r in con.execute(f"SELECT isin FROM inst_{src} WHERE isin IN ({','.join('?' * len(ch))})", ch):
                gap.pop(r[0], None)
    log(f"export: {len(gap)} GLEIF-map ISINs of group LEIs not in FIRDS -> confirming with IBKR + TradingView")
    ib = ibkr_index()
    ib_def = ib_definitions()
    tvc = tv_confirm(con, [i for i in gap if i not in ib]) if not args.no_tv else {}
    gap_rows, gap_drop = [], Counter()
    cks_of = {lei: {ck for ck, _ in idx[lei]} for lei in idx}
    for isin, leis in gap.items():
        src = "ibkr" if isin in ib else "tv" if isin in tvc else None
        if not src:
            gap_drop["unconfirmed"] += 1
            continue
        if src == "ibkr" and ib[isin].get("ck") and isin not in tvc \
                and ib[isin]["ck"] not in set().union(*(cks_of.get(x, set()) for x in leis)):
            gap_drop["ibkr_other_company"] += 1     # IBKR files it under another company: a contradiction, not a confirmation
            continue
        if src == "ibkr" and ib[isin].get("ck") in set().union(*(cks_of.get(x, set()) for x in leis)) \
                and isin not in tvc:
            gap_drop["already_in_ibkr_same_company"] += 1     # adds nothing over the IBKR source
            continue
        if NOT_BOND_RE.search((ib.get(isin) or {}).get("desc") or (tvc.get(isin) or {}).get("descr") or ""):
            gap_drop["not_a_bond"] += 1
            continue
        if src == "ibkr":
            b = ib[isin]
            g = {"cpn": b.get("coupon"), "mat": b.get("maturity"), "ccy": b.get("ccy"), "amt": b.get("amount"),
                 "descr": b.get("desc")}
        else:
            g = tvc[isin]
        if g.get("mat") and g["mat"] <= TODAY:
            gap_drop["matured"] += 1
            continue
        usd = g["amt"] * fx[g["ccy"]] if g.get("amt") and g.get("ccy") in fx else None
        if usd is not None and usd < floor_usd(g.get("amt"), g.get("ccy"), live_amt.get(isin)):
            gap_drop["small"] += 1
            continue
        issuer = sorted(leis)[0]
        day = str(IBKR_META.get("as_of") or TODAY)[:10] if src == "ibkr" else (g.get("at") or TODAY)
        conf, by = gap_confirmation(day, "ibkr_crawl" if src == "ibkr" else "tv_screener", ib_def.get(isin))
        gap_rows.append((isin, {"cfi": None, "ccy": g.get("ccy"), "name": g.get("descr"), "mat": g.get("mat"),
                                "cpn": g.get("cpn"), "frn": None, "amt": g.get("amt"), "amt_ccy": g.get("ccy"),
                                "sen": None, "srcs": [f"gleif+{src}"], "venues": [], "confirmed": conf,
                                "confirmed_by": by, **({"tv_confirmed": day} if src == "tv" else {})}, issuer))
    log(f"export: gap fill kept {len(gap_rows)} {dict(gap_drop)}")
    # TradingView cannot confirm this run (universe pull failed / collapsed): carry the gap ISINs it confirmed on an
    # earlier run while their last confirmation (TV's day, or a newer IB contract definition) is at most
    # GAP_CARRY_MAX_DAYS old - carry_gap_rows(). bond_master.py drops them from the site after GAP_CONFIRM_MAX_DAYS.
    carried, n_prev = 0, 0
    if not args.no_tv and TV_STATE.get("universe") is False:
        add, n_prev = carry_gap_rows([read_json(pf, {}) or {} for pf in (PROMOTED_F, out_f)], gap, ib,
                                     {isin for isin, _, _ in gap_rows}, fx, live_amt, ib_def, gap_drop)
        gap_rows += add
        carried = len(add)
        n_ib = sum(1 for _, rec, _ in add if rec.get("confirmed_by") == "ib_definition")
        log(f"export: TradingView cannot confirm (gated screener) - carried {carried} gap ISINs it confirmed earlier "
            f"({n_ib} re-confirmed by an IB contract definition; of {n_prev} on the previous files) {dict(gap_drop)}")
    if out_f == OUT_F:
        log(f"export: {write_ib_extras(gap_rows)} gap-fill ISINs listed for IB re-confirmation (state/finra_ibkr/extra_isins.json)")
    allk = kept + gap_rows
    names = gleif_names(con, {iss for _, _, iss in allk})
    rows = []
    for isin, rec, issuer in allk:
        usd = amount_usd(rec, fx)
        venues = sorted({v[1] for v in rec["venues"] if v[1]})
        base = {"isin": isin, "cusip": cusip_of(isin), "issuer": (names.get(issuer) or {}).get("name"),
                "issuer_key": issuer, "coupon": rec.get("cpn"), "maturity": rec.get("mat"), "ccy": rec.get("ccy"),
                "amount": rec.get("amt") if (rec.get("amt") or 0) > 0 else None,      # 0 = not reported
                "amount_ccy": rec.get("amt_ccy") or (rec.get("ccy") if rec.get("amt") else None),
                "amount_usd": round(usd) if usd else None, "type": rec.get("cfi"), "flags": flags_for(rec, isin),
                "desc": rec.get("name"), "venues": venues[:12], "n_venues": len(venues), "frn": rec.get("frn"),
                "seniority": rec.get("sen"), "src": "+".join(rec["srcs"]), "price": None}
        for k in ("tv_confirmed", "confirmed", "confirmed_by"):
            if rec.get(k):
                base[k] = rec[k]
        if isin in carry_cks:
            base["carried_from"] = prev_day
        seen = set()
        for ck, how in (carry_cks[isin] if isin in carry_cks else idx[issuer]):
            if ck in seen:
                continue
            seen.add(ck)
            row = dict(base, ck=ck, match=how)
            if child_of.get(issuer):
                row["child_of"] = sorted(child_of[issuer] - {ck})
            rows.append(row)
    # 144A twins per issuer
    mark_144a_twins(rows)
    rows.sort(key=lambda r: (r["ck"], r["maturity"] or "9999", r["isin"]))
    by_ck = Counter(r["ck"] for r in rows)
    meta = {"source": "firds", "files": {k: meta_get(con, k) for k in ("esma_files", "fca_files", "esma_deltas",
                                                                        "rr_file", "isin_lei_file", "mic_lei_file")},
            "generated": now_utc(), "as_of": TODAY,
            "esma_full_date": meta_get(con, "esma_full_date"), "fca_full_date": meta_get(con, "fca_full_date"),
            "n": len(rows), "n_isins": len({r["isin"] for r in rows}), "n_companies": len(by_ck),
            "n_gap_fill": len(gap_rows), "n_gap_carried": carried, "tv_universe": TV_STATE.get("universe"),
            "n_gap_ib_confirmed": sum(1 for _, rec, _ in gap_rows if rec.get("confirmed_by") == "ib_definition"),
            "gap_carry_max_days": GAP_CARRY_MAX_DAYS,
            "n_carried": len(carry_cks),
            "drops": dict(drops), "gap_drops": dict(gap_drop),
            "licence": "source: ESMA / FCA FIRDS; GLEIF CC0",
            "notes": ("Reference data only (price null). Size floor USD 50M at this file's FX; a bond the promoted file lists with the same amount stays down to 0.9 x USD 50M (bond_master.py applies the floor with the pack's daily FX). ESMA FIRDS FULINS_D weekly full + DLTINS deltas, FCA FIRDS "
                      "FULINS_D weekly full, deduped by ISIN (ESMA attributes first). Issuer = most common non-venue "
                      "issuer LEI over venue records. Company join: equity ISIN -> LEI (GLEIF map / FIRDS equity "
                      "record / GLEIF name) -> GLEIF Level 2 children (match: self/direct/ultimate/desc) + name-family "
                      "fallback (match: family); listed children (another Cockpit company's LEI) leave the parent's group with "
                      "their subtree, and their rows carry child_of = [the listed parents' symbols]. One row per (ISIN, "
                      "Cockpit symbol). Kept CFI DB/DC/DT/DW; live "
                      "(maturity > as_of or perpetual, not terminated on every venue); total issued nominal >= USD 50M "
                      "when known (issue size at admission, not outstanding). flags: 144A/RegS from the FIRDS name, "
                      "CINS ISINs and CUSIP/CINS twins; conv = DC; FRN = floating rate; perp = no maturity. Rows with "
                      "src gleif+tv / gleif+ibkr are GLEIF ISIN-map ISINs of group LEIs that FIRDS lacks, confirmed "
                      "and described by TradingView or IBKR (type null); while TradingView cannot confirm (gated "
                      "screener) earlier TradingView confirmations are carried (tv_confirmed = that day) while the "
                      "last confirmation (confirmed / confirmed_by: tv_screener, ibkr_crawl or ib_definition = an IB "
                      f"contract definition by ISIN) is at most {GAP_CARRY_MAX_DAYS} days old; bond_master.py drops a "
                      "gap row from the site once its confirmation is older than 90 days. match "
                      "carried = a register bond whose issuer LEI GLEIF no longer links to any listed group (no Level 2 "
                      "parent at all) keeps the company of the promoted file (carried_from = its day). amount_usd "
                      "via the bonds raw pull fx map, "
                      "Cockpit fx and TradingView FX.")}
    write_json(out_f, {"meta": meta, "rows": rows})
    log(f"export: {len(rows)} rows, {meta['n_isins']} ISINs, {len(by_ck)} companies; drops {dict(drops)} -> {out_f}")
    qa = read_json(QA_F, {}) or {}
    qa["export"] = qa_summary(rows, comps, drops, drops_by_ck, gap_drop)
    write_json(QA_F, qa, indent=1)
    progress("export", rows=len(rows), companies=len(by_ck), drops=dict(drops))
    con.close()


SPOT = ["CRWV", "F", "SIE.DE", "VOLV-A.ST", "HSBA.L", "SAN.MC", "ORCL", "2330.TW", "BMW.DE", "7203.T"]


def qa_summary(rows, comps, drops, drops_by_ck, gap_drop):
    base = (read_json(BASELINE_F, {}) or {}).get("rows", {})
    # baseline = TradingView-family rows (the 1,733 of BOND_COVERAGE_STATE.md); master = every source merged so far
    have_base = {s for s, v in base.items() if v.get("fam") and (v.get("n") or 0) > 0}
    have_master = {s for s, v in base.items() if (v.get("n_all") or v.get("n") or 0) > 0}
    by_ck = defaultdict(list)
    for r in rows:
        by_ck[r["ck"]].append(r)
    mk = defaultdict(lambda: {"companies": 0, "with_firds": 0, "gaining": 0, "rows": 0})
    for s, c in comps.items():
        m = mk[c["region"]]
        m["companies"] += 1
        if s in by_ck:
            m["with_firds"] += 1
            m["rows"] += len(by_ck[s])
            if s not in have_base:
                m["gaining"] += 1
    spot = {}
    for s in SPOT:
        rs = by_ck.get(s, [])
        spot[s] = {"n": len(rs), "baseline_n": (base.get(s) or {}).get("n"),
                   "by_match": dict(Counter(r["match"] for r in rs)),
                   "by_type": dict(Counter((r["type"] or "gap")[:2] for r in rs)),
                   "issuers": Counter(r["issuer"] for r in rs).most_common(6),
                   "drops": dict(drops_by_ck.get(s, {})),
                   "sample": [f"{r['isin']} {r['coupon']} {r['maturity']} {r['ccy']} {r['amount']} {r['flags']} "
                              f"{(r['desc'] or '')[:40]}" for r in rs[:40]]}
    return {"at": now_utc(), "rows": len(rows), "companies": len(by_ck),
            "gaining_vs_baseline": sum(1 for s in by_ck if s not in have_base),
            "baseline_companies": len(have_base),
            "gaining_vs_master": sum(1 for s in by_ck if s not in have_master),
            "master_companies": len(have_master), "drops": dict(drops), "gap_drops": dict(gap_drop),
            "no_coupon": sum(1 for r in rows if r["coupon"] is None and "FRN" not in r["flags"]
                             and not (r["type"] or "").startswith("DBZ")),
            "no_coupon_any": sum(1 for r in rows if r["coupon"] is None),
            "no_maturity": sum(1 for r in rows if not r["maturity"]),
            "no_amount": sum(1 for r in rows if not r["amount"]),
            "by_market": dict(sorted(mk.items())), "spot": spot}


# ---------------------------------------------------------------- status / run
def du(p):
    tot = 0
    for root, _, files in os.walk(p):
        for f in files:
            try:
                tot += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return tot


def cmd_status(args):
    m = load_manifest()
    print(f"as of {now_utc()}  work {du(WORK) / 1e6:.0f} MB  downloads {du(DL) / 1e6:.0f} MB  "
          f"free {shutil.disk_usage(DATA).free / 1e9:.1f} GB")
    for k, v in sorted(m["sets"].items()):
        size = sum(f.get("size") or 0 for f in v.get("files", {}).values())
        print(f"  {k:28s} {len(v.get('files', {}))} files {size / 1e6:7.1f} MB  parsed={bool(v.get('parsed'))} "
              f"deleted={bool(v.get('deleted'))}")
    if DB_F.exists():
        con = db_connect()
        for t in ("inst_esma", "venue_esma", "inst_fca", "venue_fca", "rr", "isin_lei", "venue_lei", "gleif_name",
                  "gleif_exc", "firds_eq", "name_search", "tv_eq", "tv_bond"):
            try:
                print(f"  table {t:12s} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>10,}")
            except sqlite3.OperationalError:
                print(f"  table {t:12s} -")
        print("  esma full", meta_get(con, "esma_full_date"), "deltas", meta_get(con, "esma_deltas"),
              "fca full", meta_get(con, "fca_full_date"))
        con.close()
    for f in (COMPANY_LEI_F, GROUP_F, OUT_F):
        print(f"  {f.relative_to(ROOT)}: {'%.1f MB' % (f.stat().st_size / 1e6) if f.exists() else 'missing'}")
    o = read_json(OUT_F, {}) or {}
    if o.get("meta"):
        mm = o["meta"]
        print(f"  firds.json: n={mm['n']} isins={mm.get('n_isins')} companies={mm['n_companies']} "
              f"generated={mm['generated']}")
    print("  progress:", json.dumps(read_json(PROGRESS_F, {}) or {})[:600])


def cmd_run(args):
    cmd_download(args)
    cmd_parse(args)
    todo = pending_deltas()
    if todo:     # a new weekly full reset deltas dated on/after it: fetch (if deleted) and apply them now
        log(f"run: second pass for {len(todo)} ESMA deltas dated on/after the full: {', '.join(todo)}")
        a2 = argparse.Namespace(**{**vars(args), "only": "esma_delta"})
        cmd_download(a2)
        cmd_parse(a2)
    cmd_resolve(args)
    cmd_export(args)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("download", "parse", "resolve", "export", "status", "run"):
        p = sub.add_parser(name)
        p.add_argument("--only", help="download: comma list of kinds (esma_full,esma_delta,fca_full,gleif_rr,"
                                      "gleif_isin_lei,gleif_mic_lei)")
        p.add_argument("--keep-zips", action="store_true", help="parse: keep the zips after parsing")
        p.add_argument("--name-budget", type=int, default=None, help="resolve: max GLEIF name searches")
        p.add_argument("--no-tv", action="store_true", help="export: skip TradingView confirmation calls")
        p.add_argument("--out", default=None, help="export: write firds.json here instead of data/bond_sources/ "
                                                    "(e.g. data/bond_sources_staged/firds.json)")
        p.add_argument("--staged", action="store_true", help="resolve/export/run/status: staged outputs in "
                                                             "data/bond_sources_staged/ (bond_promote.py gates them)")
    a = ap.parse_args(argv)
    if a.staged:
        use_staged()
        if a.cmd == "run" and a.name_budget is None:
            a.name_budget = 0          # weekly job: cached GLEIF name answers only, no new name searches
    {"download": cmd_download, "parse": cmd_parse, "resolve": cmd_resolve, "export": cmd_export,
     "status": cmd_status, "run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
