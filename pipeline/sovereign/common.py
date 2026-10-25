#!/usr/bin/env python3
"""common.py — shared plumbing for the Sovereign tab's data lanes (pipeline/sovereign/*).

Small, stable API (lane B imports it too — add, never rename):

    CORE                      the 22 Cockpit markets: [{iso2, iso3, name, region, ccy}] in display order
    CORE_ISO3, CORE_ISO2      sets;  ISO2_TO_ISO3 / ISO3_TO_ISO2  (core only, exact)
    iso_maps()                every country: {"iso3_to_iso2", "iso2_to_iso3", "name", "region" (one of REGIONS),
                              "wb_region"} (World Bank list +
                              IMF DataMapper countries + manual fixes: Taiwan, Kosovo; Eurostat EL/UK aliases)
    imf_countries()           {ISO3: name} from the IMF DataMapper `countries` endpoint (aggregates excluded)
    cached_get(url, name, ttl_days=1, fmt="json")
                              GET with a raw cache at data/sovereign/raw/<name>_<YYYY-MM-DD>.<ext>; a file younger
                              than ttl_days is reused; on a network error the newest cached file is used ("fallback");
                              set_offline(True) never touches the network.  fmt: "json" -> parsed, "text" -> str.
    source_status()           {name: {status: ok|cached|fallback|offline|failed, file, error}} for this process
    source(name, url, licence_key, retrieved=None)  -> one meta.sources entry
    meta(sources, notes, as_of=None, **extra)      -> the meta block every sovereign file carries
    write_json(obj, path)     atomic write, NaN-free
    LICENCES                  licence strings by source family

Rules (SOVEREIGN_DEBT_STATE.md): statistical sources only (free, no sign-up, attribution recorded); market data never
comes from here. Polite: one same-day raw file per pull, 30 s timeout, an honest User-Agent.
"""
import glob
import json
import math
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW_DIR = os.path.join(ROOT, "data", "sovereign", "raw")
OUT_DIR = os.path.join(ROOT, "web", "data", "sovereign")
SP_ROOT = os.path.normpath(os.path.join(ROOT, "..", "sp500-dashboard"))

TIMEOUT = 30
KEEP_RAW = 7                      # newest raw files kept per source name
USER_AGENT = "bonds-dashboard-sovereign/1.0 (public-statistics research dashboard; polite daily pull)"

LICENCES = {
    "imf": "IMF data: free with attribution (IMF copyright and usage terms)",
    "treasury": "US Treasury FiscalData: public domain (US government work)",
    "worldbank": "World Bank: CC BY 4.0",
    "eurostat": "Eurostat: CC BY 4.0 (Commission reuse policy)",
    "bis": "BIS statistics: free with attribution (BIS terms of use)",
    "nyfed": "Federal Reserve Bank of New York: public data, attribution",
    "tradingview": "TradingView closes via the Cockpit history store (internal market-data feed)",
}

# Region chips (4): World Bank regions folded -> Americas · Europe · Asia-Pacific · Middle East & Africa.
REGIONS = ["Americas", "Europe", "Asia-Pacific", "Middle East & Africa"]
_WB_REGION = {
    "North America": "Americas", "Latin America & Caribbean": "Americas",
    "Europe & Central Asia": "Europe",
    "East Asia & Pacific": "Asia-Pacific", "South Asia": "Asia-Pacific",
    "Middle East & North Africa": "Middle East & Africa", "Sub-Saharan Africa": "Middle East & Africa",
    "Middle East, North Africa, Afghanistan & Pakistan": "Middle East & Africa",
}
_REGION_FIX = {"AFG": "Asia-Pacific", "PAK": "Asia-Pacific"}      # the World Bank moved them into its MENA block


def fold_region(wb_region, iso3=None):
    if iso3 in _REGION_FIX:
        return _REGION_FIX[iso3]
    return _WB_REGION.get((wb_region or "").strip())

# The 22 Cockpit markets, in the Cockpit's own order. Region = one of REGIONS.
CORE = [
    {"iso2": "US", "iso3": "USA", "name": "United States", "region": "Americas", "ccy": "USD"},
    {"iso2": "IN", "iso3": "IND", "name": "India", "region": "Asia-Pacific", "ccy": "INR"},
    {"iso2": "JP", "iso3": "JPN", "name": "Japan", "region": "Asia-Pacific", "ccy": "JPY"},
    {"iso2": "KR", "iso3": "KOR", "name": "Korea", "region": "Asia-Pacific", "ccy": "KRW"},
    {"iso2": "HK", "iso3": "HKG", "name": "Hong Kong", "region": "Asia-Pacific", "ccy": "HKD"},
    {"iso2": "TW", "iso3": "TWN", "name": "Taiwan", "region": "Asia-Pacific", "ccy": "TWD"},
    {"iso2": "CA", "iso3": "CAN", "name": "Canada", "region": "Americas", "ccy": "CAD"},
    {"iso2": "SG", "iso3": "SGP", "name": "Singapore", "region": "Asia-Pacific", "ccy": "SGD"},
    {"iso2": "GB", "iso3": "GBR", "name": "United Kingdom", "region": "Europe", "ccy": "GBP"},
    {"iso2": "DE", "iso3": "DEU", "name": "Germany", "region": "Europe", "ccy": "EUR"},
    {"iso2": "FR", "iso3": "FRA", "name": "France", "region": "Europe", "ccy": "EUR"},
    {"iso2": "CH", "iso3": "CHE", "name": "Switzerland", "region": "Europe", "ccy": "CHF"},
    {"iso2": "NL", "iso3": "NLD", "name": "Netherlands", "region": "Europe", "ccy": "EUR"},
    {"iso2": "IT", "iso3": "ITA", "name": "Italy", "region": "Europe", "ccy": "EUR"},
    {"iso2": "ES", "iso3": "ESP", "name": "Spain", "region": "Europe", "ccy": "EUR"},
    {"iso2": "SE", "iso3": "SWE", "name": "Sweden", "region": "Europe", "ccy": "SEK"},
    {"iso2": "DK", "iso3": "DNK", "name": "Denmark", "region": "Europe", "ccy": "DKK"},
    {"iso2": "NO", "iso3": "NOR", "name": "Norway", "region": "Europe", "ccy": "NOK"},
    {"iso2": "PL", "iso3": "POL", "name": "Poland", "region": "Europe", "ccy": "PLN"},
    {"iso2": "FI", "iso3": "FIN", "name": "Finland", "region": "Europe", "ccy": "EUR"},
    {"iso2": "AU", "iso3": "AUS", "name": "Australia", "region": "Asia-Pacific", "ccy": "AUD"},
    {"iso2": "CN", "iso3": "CHN", "name": "China", "region": "Asia-Pacific", "ccy": "CNY"},
]
CORE_ISO3 = {c["iso3"] for c in CORE}
CORE_ISO2 = {c["iso2"] for c in CORE}
ISO2_TO_ISO3 = {c["iso2"]: c["iso3"] for c in CORE}
ISO3_TO_ISO2 = {c["iso3"]: c["iso2"] for c in CORE}
CORE_BY_ISO3 = {c["iso3"]: c for c in CORE}

# Codes the World Bank list lacks or spells differently from the IMF / Eurostat.
_MANUAL = {
    "TWN": ("TW", "Taiwan", "Asia-Pacific"),
    "UVK": ("XK", "Kosovo", "Europe"),     # IMF spelling; World Bank uses XKX
}
EUROSTAT_ALIASES = {"EL": "GR", "UK": "GB"}               # Eurostat geo -> ISO2

IMF_DM = "https://www.imf.org/external/datamapper/api/v1"
WB_COUNTRIES = "https://api.worldbank.org/v2/country?format=json&per_page=400"

_OFFLINE = False
_STATUS = {}


def set_offline(flag=True):
    """Offline mode: cached_get only reads data/sovereign/raw (newest file per name), never the network."""
    global _OFFLINE
    _OFFLINE = bool(flag)


def is_offline():
    return _OFFLINE


def source_status():
    return dict(_STATUS)


def _ssl_ctx():
    try:
        import certifi  # the Cockpit's TLS fix on this Mac's python.org build
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _safe(name):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)


def _cached_files(name, ext):
    pat = os.path.join(RAW_DIR, f"{_safe(name)}_????-??-??.{ext}")
    return sorted(glob.glob(pat))              # date in the name -> lexical order is age order


def _file_date(path):
    m = re.search(r"_(\d{4}-\d{2}-\d{2})\.[a-z]+$", path)
    return date.fromisoformat(m.group(1)) if m else None


def _read(path, fmt):
    with open(path, encoding="utf-8") as f:
        return json.load(f) if fmt == "json" else f.read()


def _prune(name, ext, keep=KEEP_RAW):
    files = _cached_files(name, ext)
    for p in files[:-keep]:
        try:
            os.remove(p)
        except OSError:
            pass


def http_get(url, timeout=TIMEOUT, retries=2):
    """Plain GET (URL must be pre-encoded: FiscalData's literal brackets go in as %5B %5D). Returns bytes."""
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout, context=_ssl_ctx()) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404):
                break                           # not transient
        except Exception as e:  # timeouts, resets
            last = e
        time.sleep(1.5 * (i + 1))
    raise last


def cached_get(url, name, ttl_days=1, fmt="json"):
    """Fetch `url` once per ttl_days, caching the raw body at data/sovereign/raw/<name>_<YYYY-MM-DD>.<ext>.

    Order: a cached file younger than ttl_days -> the network -> (on error) the newest cached file of any age.
    Offline: the newest cached file of any age, or FileNotFoundError. The outcome is recorded in source_status()."""
    ext = "json" if fmt == "json" else "txt"
    files = _cached_files(name, ext)
    today = date.today()
    if _OFFLINE:
        if not files:
            _STATUS[name] = {"status": "failed", "file": None, "error": "offline and no cached raw file"}
            raise FileNotFoundError(f"{name}: offline and no cached raw file")
        _STATUS[name] = {"status": "offline", "file": os.path.basename(files[-1]), "error": None}
        return _read(files[-1], fmt)
    if files:
        d = _file_date(files[-1])
        if d is not None and (today - d).days < max(ttl_days, 1):
            try:
                obj = _read(files[-1], fmt)
                _STATUS[name] = {"status": "cached", "file": os.path.basename(files[-1]), "error": None}
                return obj
            except Exception:
                pass                            # corrupt cache: refetch
    try:
        body = http_get(url)
        text = body.decode("utf-8")
        obj = json.loads(text) if fmt == "json" else text
        os.makedirs(RAW_DIR, exist_ok=True)
        path = os.path.join(RAW_DIR, f"{_safe(name)}_{today.isoformat()}.{ext}")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
        _prune(name, ext)
        _STATUS[name] = {"status": "ok", "file": os.path.basename(path), "error": None}
        return obj
    except Exception as e:
        err = f"{type(e).__name__}: {e}"[:300]
        if files:
            _STATUS[name] = {"status": "fallback", "file": os.path.basename(files[-1]), "error": err}
            return _read(files[-1], fmt)
        _STATUS[name] = {"status": "failed", "file": None, "error": err}
        raise


def retrieved_date(name):
    """The date of the raw file a source was read from (for meta.sources[].retrieved)."""
    st = _STATUS.get(name) or {}
    f = st.get("file")
    d = _file_date(f) if f else None
    return d.isoformat() if d else None


def imf_countries():
    """{ISO3: label} — the IMF DataMapper's own country list (aggregates such as WEOWORLD are not in it)."""
    j = cached_get(f"{IMF_DM}/countries", "imf_countries", ttl_days=7)
    return {k: (v or {}).get("label") or k for k, v in (j.get("countries") or {}).items() if re.fullmatch(r"[A-Z]{3}", k)}


_MAPS = None


def iso_maps():
    """Every country we may show: iso3<->iso2, display name, World Bank region. Cached per process."""
    global _MAPS
    if _MAPS is not None:
        return _MAPS
    i32, i23, name, region, wbr = {}, {}, {}, {}, {}
    try:
        j = cached_get(WB_COUNTRIES, "wb_countries", ttl_days=30)
        for c in (j[1] if isinstance(j, list) and len(j) > 1 else []):
            reg = ((c.get("region") or {}).get("value") or "").strip()
            if not reg or reg == "Aggregates":
                continue
            i3, i2 = c.get("id"), c.get("iso2Code")
            if not (i3 and i2 and re.fullmatch(r"[A-Z]{3}", i3)):
                continue
            i32[i3], i23[i2], name[i3], wbr[i3] = i2, i3, c.get("name") or i3, reg
            region[i3] = fold_region(reg, i3)
    except Exception:
        pass                                    # core rows below still carry everything the tab needs
    for i3, (i2, nm, reg) in _MANUAL.items():
        i32.setdefault(i3, i2)
        i23.setdefault(i2, i3)
        name.setdefault(i3, nm)
        region.setdefault(i3, reg)
    for c in CORE:                              # core names/regions win (short display names)
        i32[c["iso3"]], i23[c["iso2"]] = c["iso2"], c["iso3"]
        name[c["iso3"]], region[c["iso3"]] = c["name"], c["region"]
    for eu, iso2 in EUROSTAT_ALIASES.items():
        if iso2 in i23:
            i23.setdefault(eu, i23[iso2])
    _MAPS = {"iso3_to_iso2": i32, "iso2_to_iso3": i23, "name": name, "region": region, "wb_region": wbr}
    return _MAPS


def source(name, url, licence_key, retrieved=None):
    return {"name": name, "url": url, "retrieved": retrieved or date.today().isoformat(),
            "licence": LICENCES.get(licence_key, licence_key)}


def meta(sources, notes, as_of=None, **extra):
    m = {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "as_of": as_of,
         "sources": list(sources), "notes": list(notes)}
    m.update(extra)
    return m


def clean(v, nd=3):
    """JSON-safe number: None for NaN/inf/None, rounded otherwise."""
    if v is None:
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, nd)


def write_json(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, separators=(",", ":"), allow_nan=False, ensure_ascii=False)
    os.replace(tmp, path)


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None
