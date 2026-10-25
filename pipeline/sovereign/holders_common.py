#!/usr/bin/env python3
"""holders_common.py — parsers and small helpers shared by holders.py and bilateral.py (lane SOV_B).

Generic plumbing (raw cache, ISO maps, meta, atomic writes) comes from common.py (lane A); this module adds only what
the holder / who-owns-whom builds need, all pure functions so tests run on saved fixtures with no network:

    parse_mfh(text)            TIC "Major foreign holders" tables in all three layouts: the legacy fixed-width mfh.txt,
                               the tab-separated history file mfhhis01.txt (one block per year) and the current
                               slt_table5.txt (one header row of YYYY-MM).  -> {period "YYYY-MM": {label: $bn}}
    parse_tic_table3(text)     TIC SLT Table 3 (every country, monthly, $ millions) -> {name: {period: $bn}}, codes
    jsonstat_get(j, **sel)     Eurostat JSON-stat 2.0 value by dimension codes (row-major index arithmetic)
    sdmx_series(xml)           IMF SDMX 2.1 StructureSpecificData -> [(series attrs, [(period, value)])]
    boj_series(j)              Bank of Japan time-series API JSON -> {code: {"YYYYQn": value}}
    wb_rows(j)                 World Bank v2 "sources" API JSON -> [{country, series, time, counterpart, value}]
    cached_fetch(url, name)    like common.cached_get but gzip-aware (the BoJ API always gzips) and returns text
    FX                         local-currency-per-USD closes from the Cockpit FX store (TradingView), for $ conversion

Label map: TIC country spellings -> ISO3, the custodial centres (holdings there belong to investors elsewhere), and the
World Bank IDS creditor spellings -> ISO3.
"""
import bisect
import gzip
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from datetime import date

try:
    from . import common as C
except ImportError:  # run as a script: pipeline/sovereign is sys.path[0]
    import common as C

FX_PATH = os.path.join(C.SP_ROOT, "data", "fx_series.parquet")

# --------------------------------------------------------------------------------------------- TIC labels
# Every country line TIC prints (SLT Table 3, Table 5, mfhhis01, legacy mfh.txt).  Aggregates are listed separately.
TIC_ISO3 = {
    "Austria": "AUT", "Belgium": "BEL", "Cyprus": "CYP", "Denmark": "DNK", "Finland": "FIN", "France": "FRA",
    "Germany": "DEU", "Greece": "GRC", "Ireland": "IRL", "Italy": "ITA", "Luxembourg": "LUX", "Netherlands": "NLD",
    "Norway": "NOR", "Portugal": "PRT", "Spain": "ESP", "Sweden": "SWE", "Switzerland": "CHE", "Turkey": "TUR",
    "United Kingdom": "GBR", "Guernsey": "GGY", "Jersey": "JEY", "Serbia": "SRB", "Hungary": "HUN", "Poland": "POL",
    "Romania": "ROU", "Russia": "RUS", "Ukraine": "UKR", "Kazakhstan": "KAZ", "Canada": "CAN", "Argentina": "ARG",
    "Barbados": "BRB", "Anguilla": "AIA", "Brazil": "BRA", "Chile": "CHL", "Colombia": "COL", "Costa Rica": "CRI",
    "Ecuador": "ECU", "Guatemala": "GTM", "Jamaica": "JAM", "Mexico": "MEX", "Panama": "PAN", "Peru": "PER",
    "Trinidad and Tobago": "TTO", "Uruguay": "URY", "Venezuela": "VEN", "Aruba": "ABW", "Bahamas": "BHS",
    "Bermuda": "BMU", "British Virgin Islands": "VGB", "Cayman Islands": "CYM", "Curacao": "CUW",
    "Saint Kitts and Nevis": "KNA", "China, Mainland": "CHN", "China": "CHN", "Hong Kong": "HKG", "India": "IND",
    "Indonesia": "IDN", "Israel": "ISR", "Japan": "JPN", "Korea, South": "KOR", "Korea": "KOR", "Kuwait": "KWT",
    "Lebanon": "LBN", "Malaysia": "MYS", "Philippines": "PHL", "Saudi Arabia": "SAU", "Singapore": "SGP",
    "Syria": "SYR", "Taiwan": "TWN", "Thailand": "THA", "United Arab Emirates": "ARE", "Vietnam": "VNM",
    "Liberia": "LBR", "Mauritius": "MUS", "Morocco": "MAR", "South Africa": "ZAF", "Egypt": "EGY",
    "Australia": "AUS", "New Zealand": "NZL", "Iraq": "IRQ", "El Salvador": "SLV", "Oman": "OMN", "Qatar": "QAT",
    "Bahrain": "BHR", "Nigeria": "NGA", "Pakistan": "PAK", "Kenya": "KEN", "Algeria": "DZA", "Libya": "LBY",
    "Iran": "IRN", "Netherlands Antilles": "ANT", "Caribbean Banking Centers": "CBC", "Oil Exporters": "OEX",
}
TIC_IRO = "Total IROs"          # international + regional organisations, shown as one holder "IRO"
# Totals, memo lines and "of which" lines (never a holder).
TIC_AGGREGATES = {
    "Memo: Euro Area", "Memo: European Union", "Total Europe", "Total Caribbean", "Total Latin America",
    "Total Asia", "Total Africa", "Total Other", "All Countries", "International", "Total Regional Orgs.", "Total IROs",
    "Of Which: Foreign Official", "Of Which: Foreign Non-Official", "Grand Total", "All Other",
}
# Custody / fund-domicile centres: TIC attributes holdings to the custodian's country, not the beneficial owner.
CUSTODIAL = {"BEL", "LUX", "CYM", "IRL", "BMU", "BHS", "VGB", "GGY", "JEY", "CUW", "CBC"}
TIC_NAMES = {"CHN": "China, Mainland", "KOR": "Korea", "IRO": "International & regional orgs", "OTH": "All other"}

_MONTHS = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def tic_label(raw):
    """Normalise a TIC row label: quotes, whitespace and footnote marks ("United Kingdom 2/") stripped; the
    grand-total / foreign-official lines get fixed keys."""
    s = re.sub(r"\s+\d+/\s*$", "", raw.strip().strip('"').strip()).strip()
    low = s.lower().replace(":", "").replace(".", "").strip()
    if low == "grand total":
        return "GRAND_TOTAL"
    if low == "all other":
        return "ALL_OTHER"
    if low in ("for official", "of which foreign official", "foreign official"):
        return "FOREIGN_OFFICIAL"
    if low in ("treasury bills", "of which foreign official treasury bills"):
        return "FOREIGN_OFFICIAL_BILLS"
    if low in ("t-bonds & notes", "of which foreign official t-bonds & notes"):
        return "FOREIGN_OFFICIAL_BONDS"
    return s


_OFFICIAL_PARTS = ("FOREIGN_OFFICIAL_BILLS", "FOREIGN_OFFICIAL_BONDS")


def _num(tok):
    tok = tok.strip().strip('"').replace(",", "")
    if tok in ("", "n.a.", "na", "-", "*"):
        return None
    try:
        return float(tok)
    except ValueError:
        return None


def _put(out, period, label, v, min_period):
    if v is None or (min_period and period < min_period):
        return
    out.setdefault(period, {}).setdefault(label, v)   # keep the first: the newer series wins at a series break


def _parse_mfh_tab(lines, min_period):
    out, cols, months, in_off = {}, None, None, False
    for line in lines:
        cells = [c.strip().strip('"').strip() for c in line.split("\t")]
        if not any(cells):
            continue
        mon = {i: _MONTHS[c] for i, c in enumerate(cells) if c in _MONTHS}
        if len(mon) >= 6 and not cells[0]:
            months = mon                                   # month-name row (history file; columns by tab index)
            continue
        if cells[0] == "Country":
            ys = {i: c for i, c in enumerate(cells) if i > 0 and c}
            if ys and all(re.fullmatch(r"\d{4}-\d{2}", c) for c in ys.values()):
                cols = ys                                  # slt_table5: one header row of YYYY-MM
            elif months:
                cols = {i: f"{y}-{months[i]:02d}" for i, y in ys.items() if re.fullmatch(r"\d{4}", y) and i in months}
            in_off = False
            continue
        if cols is None:
            continue
        label = tic_label(cells[0])
        if label.lower().startswith("of which"):
            in_off = True
            continue
        if label == "FOREIGN_OFFICIAL":
            in_off = True
        if label in _OFFICIAL_PARTS and not in_off:
            continue
        for i, per in cols.items():
            if i < len(cells):
                _put(out, per, label, _num(cells[i]), min_period)
    return out


def _parse_mfh_fixed(lines, min_period):
    out, periods, months, in_off = {}, None, None, False
    for line in lines:
        words = line.split()
        if len(words) >= 6 and all(w in _MONTHS for w in words):
            months = [_MONTHS[w] for w in words]
            continue
        if words and words[0] == "Country" and months:
            periods = [f"{y}-{m:02d}" for y, m in zip(words[1:], months) if re.fullmatch(r"\d{4}", y)]
            in_off = False
            continue
        if periods is None:
            continue
        m = re.match(r"^\s*(\S.*?)\s{2,}(-?[\d.,]+(?:\s+-?[\d.,]+)*)\s*$", line)
        if not m:
            if line.strip().lower().startswith("of which"):
                in_off = True
            continue
        label, vals = tic_label(m.group(1)), m.group(2).split()
        if len(vals) != len(periods):
            continue
        if label == "FOREIGN_OFFICIAL":
            in_off = True
        if label in _OFFICIAL_PARTS and not in_off:
            continue
        for per, tok in zip(periods, vals):
            _put(out, per, label, _num(tok), min_period)
    return out


def parse_mfh(text, min_period=None):
    """Any of the three "Major foreign holders" layouts -> {"YYYY-MM": {label: $bn}} (labels via tic_label()).

    Layouts: legacy fixed-width mfh.txt (month-name row + "Country <years>" row), the tab-separated history file
    mfhhis01.txt (one block per year, columns matched by tab index because pre-2012 blocks carry series-break columns),
    and slt_table5.txt (one "Country <YYYY-MM…>" row).  At a series break (two columns for one month) the first —
    the newer series — is kept.  min_period ("YYYY-MM") drops older months."""
    lines = text.splitlines()
    if any("\t" in ln for ln in lines[:60]):
        return _parse_mfh_tab(lines, min_period)
    return _parse_mfh_fixed(lines, min_period)


def parse_tic_table3(text):
    """SLT Table 3 (TSV; holdings in $ millions) -> ({name: {period: $bn total Treasuries}}, {name: code})."""
    vals, codes = {}, {}
    for line in text.splitlines():
        cells = line.split("\t")
        if len(cells) < 4 or not re.fullmatch(r"\d{4}-\d{2}", cells[2].strip()):
            continue
        name, code, period = cells[0].strip().strip('"'), cells[1].strip(), cells[2].strip()
        v = _num(cells[3])
        if v is None:
            continue
        vals.setdefault(name, {})[period] = round(v / 1000.0, 3)
        codes[name] = code
    return vals, codes


# --------------------------------------------------------------------------------------------- JSON-stat
def jsonstat_dims(j):
    ids = j["id"]
    size = j["size"]
    index = {}
    for k in ids:
        cat = j["dimension"][k]["category"]
        ix = cat.get("index")
        if isinstance(ix, list):
            ix = {code: i for i, code in enumerate(ix)}
        elif ix is None:                                  # a single-category dimension may omit the index
            ix = {code: 0 for code in cat.get("label", {})}
        index[k] = ix
    return ids, size, index


def jsonstat_pos(j, **sel):
    """Flat (row-major) position of one cell: pos = sum(i_k * prod(size_{k+1..n}))."""
    ids, size, index = jsonstat_dims(j)
    pos = 0
    for k, n in zip(ids, size):
        if k in sel:
            code = sel[k]
        elif n == 1:
            code = next(iter(index[k]))
        else:
            raise KeyError(f"dimension {k} needs a code")
        if code not in index[k]:
            return None
        pos = pos * n + index[k][code]
    return pos


def jsonstat_get(j, **sel):
    pos = jsonstat_pos(j, **sel)
    if pos is None:
        return None
    v = j.get("value")
    if isinstance(v, list):
        return v[pos] if pos < len(v) else None
    return (v or {}).get(str(pos))


def jsonstat_codes(j, dim):
    return list(jsonstat_dims(j)[2][dim].keys())


# --------------------------------------------------------------------------------------------- SDMX / BoJ / WB
def sdmx_series(xml_text):
    """IMF SDMX 2.1 StructureSpecificData -> [(attrs dict, [(period, float)])]; values are in units (not millions)."""
    out = []
    root = ET.fromstring(xml_text.encode("utf-8") if isinstance(xml_text, str) else xml_text)
    for el in root.iter():
        if not el.tag.endswith("Series"):
            continue
        attrs = dict(el.attrib)
        obs = []
        for o in el:
            if not o.tag.endswith("Obs"):
                continue
            t, v = o.attrib.get("TIME_PERIOD"), o.attrib.get("OBS_VALUE")
            try:
                obs.append((t, float(v)))
            except (TypeError, ValueError):
                continue
        out.append((attrs, obs))
    return out


def boj_series(j):
    """BoJ API getDataCode JSON -> {series code: {"YYYYQn": value}}; quarterly survey dates come as YYYY0n."""
    out = {}
    for r in (j or {}).get("RESULTSET") or []:
        code = r.get("SERIES_CODE")
        vv = r.get("VALUES") or {}
        dates, values = vv.get("SURVEY_DATES") or [], vv.get("VALUES") or []
        s = {}
        for d, v in zip(dates, values):
            if v is None:
                continue
            d = str(d)
            per = f"{d[:4]}Q{int(d[4:])}" if len(d) == 6 and (r.get("FREQUENCY") or "").upper().startswith("QUARTER") else d
            s[per] = float(v)
        out[code] = s
    return out


def wb_rows(j):
    """World Bank v2 'sources' API page -> flat rows (value None dropped)."""
    rows = []
    src = (j or {}).get("source") if isinstance(j, dict) else None
    data = (src.get("data") if isinstance(src, dict) else (src[0].get("data") if src else None)) or []
    for r in data:
        if r.get("value") is None:
            continue
        v = {x["concept"]: (x.get("id"), x.get("value")) for x in r.get("variable", [])}
        rows.append({"country": v.get("Country", (None, None)), "series": (v.get("Series") or (None,))[0],
                     "time": (v.get("Time") or (None,))[0], "counterpart": v.get("Counterpart-Area"),
                     "value": float(r["value"])})
    return rows


# --------------------------------------------------------------------------------------------- fetch (gzip-aware)
_STATUS = {}
_LAST_HIT = {}


def polite(host, gap=1.0):
    """At most one request per `gap` seconds to a host (brief: one request per second)."""
    t = _LAST_HIT.get(host)
    if t is not None:
        dt = time.time() - t
        if dt < gap:
            time.sleep(gap - dt)
    _LAST_HIT[host] = time.time()


def _host(url):
    m = re.match(r"https?://([^/]+)", url)
    return m.group(1) if m else url


def get(url, name, ttl_days=1, fmt="json"):
    """common.cached_get with the one-request-per-second rule applied when the network is actually hit."""
    files = C._cached_files(name, "json" if fmt == "json" else "txt")
    fresh = files and C._file_date(files[-1]) and (date.today() - C._file_date(files[-1])).days < max(ttl_days, 1)
    if not fresh and not C.is_offline():
        polite(_host(url))
    return C.cached_get(url, name, ttl_days=ttl_days, fmt=fmt)


def cached_fetch(url, name, ttl_days=1, fmt="json"):
    """Same cache contract as common.cached_get (data/sovereign/raw/<name>_<date>.<ext>), but gunzips bodies whose
    server compresses regardless of Accept-Encoding (the BoJ API).  Status lands in status() under `name`."""
    ext = "json" if fmt == "json" else "txt"
    files = C._cached_files(name, ext)
    today = date.today()

    def read(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f) if fmt == "json" else f.read()

    if C.is_offline():
        if not files:
            _STATUS[name] = {"status": "failed", "file": None, "error": "offline and no cached raw file"}
            raise FileNotFoundError(name)
        _STATUS[name] = {"status": "offline", "file": os.path.basename(files[-1]), "error": None}
        return read(files[-1])
    if files and C._file_date(files[-1]) and (today - C._file_date(files[-1])).days < max(ttl_days, 1):
        _STATUS[name] = {"status": "cached", "file": os.path.basename(files[-1]), "error": None}
        return read(files[-1])
    try:
        polite(_host(url))
        body = C.http_get(url)
        if body[:2] == b"\x1f\x8b":
            body = gzip.decompress(body)
        text = body.decode("utf-8")
        obj = json.loads(text) if fmt == "json" else text
        os.makedirs(C.RAW_DIR, exist_ok=True)
        path = os.path.join(C.RAW_DIR, f"{C._safe(name)}_{today.isoformat()}.{ext}")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(path + ".tmp", path)
        C._prune(name, ext)
        _STATUS[name] = {"status": "ok", "file": os.path.basename(path), "error": None}
        return obj
    except Exception as e:
        err = f"{type(e).__name__}: {e}"[:300]
        if files:
            _STATUS[name] = {"status": "fallback", "file": os.path.basename(files[-1]), "error": err}
            return read(files[-1])
        _STATUS[name] = {"status": "failed", "file": None, "error": err}
        raise


def status():
    """common.source_status() merged with this module's own fetches."""
    s = C.source_status()
    s.update(_STATUS)
    return s


def retrieved(name):
    st = status().get(name) or {}
    d = C._file_date(st["file"]) if st.get("file") else None
    return d.isoformat() if d else None


def mark_failed(name, err):
    _STATUS[name] = {"status": "failed", "file": None, "error": str(err)[:300]}


# --------------------------------------------------------------------------------------------- FX ($ conversion)
class FX:
    """Local currency per USD from the Cockpit's TradingView FX store (daily closes since mid-2019).  Used only to
    express holder stocks in $; a date before the store starts returns None (the % shares still ship)."""

    def __init__(self, path=FX_PATH, frame=None):
        self.s = {}
        try:
            if frame is None:
                import pandas as pd
                frame = pd.read_parquet(path)
            for sym, g in frame.sort_values("date").groupby("symbol"):
                ds = [str(d)[:10] for d in g["date"]]
                self.s[sym] = (ds, [float(v) for v in g["value"]])
        except Exception:
            self.s = {}

    def per_usd(self, ccy, on, max_gap_days=12):
        """Last close on or before `on` (YYYY-MM-DD), within max_gap_days; USD -> 1.0."""
        if ccy == "USD":
            return 1.0
        if ccy not in self.s:
            return None
        ds, vs = self.s[ccy]
        i = bisect.bisect_right(ds, on) - 1
        if i < 0:
            return None
        if (date.fromisoformat(on) - date.fromisoformat(ds[i])).days > max_gap_days:
            return None
        return vs[i]

    def to_usd_bn(self, amount_lcu, ccy, on, scale=1e9):
        r = self.per_usd(ccy, on)
        if r is None or amount_lcu is None:
            return None
        return amount_lcu / r / scale


def period_end(period):
    """'2026Q2' -> '2026-06-30', '2025' -> '2025-12-31', '2026-08' -> '2026-08-31'."""
    import calendar
    m = re.fullmatch(r"(\d{4})Q([1-4])", period)
    if m:
        y, mo = int(m.group(1)), int(m.group(2)) * 3
    elif re.fullmatch(r"\d{4}", period):
        y, mo = int(period), 12
    else:
        m = re.fullmatch(r"(\d{4})-(\d{2})", period)
        y, mo = int(m.group(1)), int(m.group(2))
    return f"{y:04d}-{mo:02d}-{calendar.monthrange(y, mo)[1]:02d}"


def period_back(period, years=1):
    """Same period one year earlier, for any of the three period spellings."""
    m = re.fullmatch(r"(\d{4})(Q[1-4]|-\d{2})?", period)
    return f"{int(m.group(1)) - years}{m.group(2) or ''}"


# Currency by ISO3 for the countries the FX store carries (core + the EM names in it).
CCY = {c["iso3"]: c["ccy"] for c in C.CORE}
CCY.update({"BRA": "BRL", "IDN": "IDR", "MEX": "MXN", "MYS": "MYR", "PHL": "PHP", "PAK": "PKR", "THA": "THB",
            "VNM": "VND", "NZL": "NZD", "AUT": "EUR", "BEL": "EUR", "IRL": "EUR", "PRT": "EUR", "GRC": "EUR",
            "LUX": "EUR", "SVK": "EUR", "SVN": "EUR", "EST": "EUR", "LVA": "EUR", "LTU": "EUR", "CYP": "EUR",
            "MLT": "EUR", "HRV": "EUR"})

# --------------------------------------------------------------------------------------------- IDS creditor names
IDS_CREDITOR_ALIASES = {
    "Germany, Fed. Rep. of": "DEU", "Korea, Republic of": "KOR", "Russian Federation": "RUS", "China": "CHN",
    "Iran, Islamic Rep. of": "IRN", "Venezuela, Rep. Bol.": "VEN", "Egypt, Arab Rep. of": "EGY",
    "United States": "USA", "United Kingdom": "GBR", "Japan": "JPN", "France": "FRA", "Italy": "ITA",
    "Spain": "ESP", "Netherlands": "NLD", "Belgium": "BEL", "Austria": "AUT", "Denmark": "DNK", "Norway": "NOR",
    "Sweden": "SWE", "Finland": "FIN", "Switzerland": "CHE", "Canada": "CAN", "Australia": "AUS",
    "Saudi Arabia": "SAU", "Kuwait": "KWT", "United Arab Emirates": "ARE", "Qatar": "QAT", "India": "IND",
    "Brazil": "BRA", "Turkiye": "TUR", "Turkey": "TUR", "Israel": "ISR", "Libya": "LBY", "Iraq": "IRQ",
    "Algeria": "DZA", "Portugal": "PRT", "Poland": "POL", "Czech Republic": "CZE", "Czechia": "CZE",
    "Hungary": "HUN", "Romania": "ROU", "Bulgaria": "BGR", "South Africa": "ZAF", "Nigeria": "NGA",
    "Indonesia": "IDN", "Malaysia": "MYS", "Singapore": "SGP", "Thailand": "THA", "Argentina": "ARG",
    "Mexico": "MEX", "Chile": "CHL", "Colombia": "COL", "Oman": "OMN", "Pakistan": "PAK", "Ireland": "IRL",
    "Luxembourg": "LUX", "Greece": "GRC", "New Zealand": "NZL", "Hong Kong SAR, China": "HKG",
    "Taiwan, China": "TWN", "Bahrain": "BHR", "Morocco": "MAR", "Tunisia": "TUN", "Kazakhstan": "KAZ",
    "Venezuela, R.B.": "VEN", "Iran, Islamic Rep.": "IRN", "Korea, Rep.": "KOR", "Egypt, Arab Rep.": "EGY",
    "Egypt": "EGY", "Iran, Islamic Republic Of": "IRN", "Korea, D.P.R. of": "PRK",
}


def ids_creditor_iso3(code, name, maps=None):
    """IDS counterpart (numeric code, name) -> ISO3, or None for aggregates/unmapped (e.g. 'World', multilaterals)."""
    if not name:
        return None
    if name in IDS_CREDITOR_ALIASES:
        return IDS_CREDITOR_ALIASES[name]
    if code and re.fullmatch(r"[A-Z]{3}", code) and maps and code in maps.get("iso3_to_iso2", {}):
        return code
    if maps:
        rev = {v.lower(): k for k, v in maps.get("name", {}).items()}
        return rev.get(name.lower())
    return None
