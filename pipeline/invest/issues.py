"""Individual government bonds and sovereign ratings (official, free, reference data only — prices are ours, estimated).

  US   Treasury Fiscal Data, Monthly Statement of the Public Debt table 3: every marketable note, bond, TIPS, FRN, bill
  SG   MAS auction records: Singapore Government Securities outstanding, plus the latest 6-month / 1-year T-bill cut-offs
  Ratings   Wikipedia "List of countries by credit rating" (S&P, Fitch, Moody's tables, each row dated and sourced there)

Yields are read off that day's benchmark curve at each bond's own maturity, so a price here is an ESTIMATE good to a few
hundredths of a point of yield, not a quote. The UK debt office answers scripts with a bot check, so gilts are not listed.
Every pull keeps the last good file on failure.
"""
import datetime as dt
import json
import re
import ssl
import urllib.request

import certifi

from . import maths as M
from . import series as S

CTX = ssl.create_default_context(cafile=certifi.where())
FD = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/debt/mspd/mspd_table_3_market"
MAS = "https://eservices.mas.gov.sg/statistics/api/v1/bondsandbills/m/listauctionbondsandbills?rows=6000"
WIKI = "https://en.wikipedia.org/w/index.php?title=List_of_countries_by_credit_rating&action=raw"
KIND = {"Notes": "Note", "Bonds": "Bond", "Inflation-Protected Securities": "Inflation-linked",
        "Floating Rate Notes": "Floating rate", "Bills Maturity Value": "Bill"}


def sgx_funds(_old):
    """Bond funds listed in Singapore, from TradingView's fund scanner: cost and size only. Its return fields are left out: for the
    funds that pay out (MBH, MMS) they track the price and miss the payouts, checked 2026-12-23."""
    cols = ["description", "currency", "expense_ratio", "aum", "asset_class.tr"]
    body = {"filter": [{"left": "type", "operation": "equal", "right": "fund"}], "markets": ["singapore"], "columns": cols, "range": [0, 400]}
    r = urllib.request.Request("https://scanner.tradingview.com/singapore/scan", data=json.dumps(body).encode(),
                               headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=45, context=CTX) as f:
        d = json.loads(f.read())["data"]
    rows = {x["s"].split(":")[1]: dict(zip(("n", "ccy", "er", "aum"), x["d"])) for x in d if x["d"][4] == "Fixed income"}
    if len(rows) < 5:
        raise ValueError(f"only {len(rows)} bond funds returned")
    return {"rows": rows}


def get(url, timeout=45):
    r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (bond reference reader)", "Accept": "*/*"})
    with urllib.request.urlopen(r, timeout=timeout, context=CTX) as f:
        return f.read().decode("utf-8", "replace")


def cached(name, fetch, max_age_days, offline=False):
    """JSON cache in data/invest/; refreshed when older than max_age_days; a failed refresh serves the old file."""
    p = S.DIR / name
    old = json.loads(p.read_text()) if p.exists() else None
    if old and (offline or (dt.date.today() - dt.date.fromisoformat(old["fetched"])).days < max_age_days):
        return old
    if offline:
        return None
    try:
        new = {"fetched": dt.date.today().isoformat(), **fetch(old)}
        p.write_text(json.dumps(new, separators=(",", ":"), ensure_ascii=False))
        return new
    except Exception as e:                       # noqa: BLE001 - reference data is never fatal
        print(f"invest issues: {name} refresh failed ({type(e).__name__}: {e}); last good file kept")
        return old


num = lambda v: None if v in (None, "", "null") else float(v)


def us(_old):
    last = json.loads(get(FD + "?sort=-record_date&page%5Bsize%5D=1"))["data"][0]["record_date"]
    rows = json.loads(get(f"{FD}?filter=record_date:eq:{last}&page%5Bsize%5D=3000"))["data"]
    by = {}
    for r in rows:
        k = KIND.get(r["security_class1_desc"])
        if not k or r["maturity_date"] in (None, "null"):
            continue
        b = by.setdefault(r["security_class2_desc"], {"id": r["security_class2_desc"], "kind": k, "mat": r["maturity_date"],
                          "cpn": num(r["interest_rate_pct"]), "iss": r["issue_date"], "out": 0.0})
        b["iss"] = min(b["iss"], r["issue_date"])
        b["out"] = max(b["out"], num(r["outstanding_amt"]) or 0.0)            # US$ million; one row per CUSIP carries it
    if len(by) < 250:
        raise ValueError(f"only {len(by)} Treasuries")
    return {"as_of": last, "rows": list(by.values())}


def sg(_old):
    recs = json.loads(get(MAS))["result"]["records"]
    by, bills, today = {}, {}, dt.date.today().isoformat()
    for r in recs:
        if (r["maturity_date"] or "") <= today:
            continue
        if r["bill_bond_ind"] == "bond":
            b = by.setdefault(r["issue_code"], {"id": r["isin_code"], "code": r["issue_code"], "mat": r["maturity_date"],
                              "cpn": num(r["rate"]), "iss": r["first_issue_date"], "out": 0.0,
                              "kind": "Green bond" if "Green" in r["sgs_type"] else "Bond"})
            b["out"] += num(r["total_amt_allot"]) or 0.0
        elif r["product_type"] == "B" and (num(r["cutoff_yield"]) or 0) > 0:
            t = str(r["auction_tenor"])
            if t not in bills or r["issue_date"] > bills[t]["date"]:
                bills[t] = {"date": r["issue_date"], "y": num(r["cutoff_yield"])}
    if len(by) < 12:
        raise ValueError(f"only {len(by)} SGS")
    return {"as_of": today, "rows": list(by.values()), "bills": bills}


FLAG = {"KR": "South Korea", "GB": "United Kingdom", "US": "United States"}


def ratings(old):
    from . import gov as G
    t = get(WIKI)
    cut = [t.index(h) for h in ("==Standard & Poor's==", "==Fitch==", "==Moody's==", "==Others==")]
    sec = {"snp": t[cut[0]:cut[1]], "fitch": t[cut[1]:cut[2]], "moodys": t[cut[2]:cut[3]]}
    out = {}
    for iso, (name, _, _) in G.MK.items():
        for ag, s in sec.items():
            ln = [x for x in s.split("\n") if re.search(r"\{\{flag(?:country)?\|" + re.escape(FLAG.get(iso, name)) + r"[|}]", x)]
            m = ln and re.search(r"\{\{Percentage bar\|\d+\|c=[^|]*\|([^|]+)\|", ln[0])
            if not m:
                continue
            o = re.search(r"\b(Stable|Positive|Negative|Developing)\b", ln[0])
            d = re.search(r"\|\|\s*(\d{1,2} [A-Z][a-z]+ \d{4})", ln[0])
            out.setdefault(iso, {})[ag] = {"r": m.group(1).strip().replace("−", "-"), "o": o and o.group(1),
                                           "d": d and dt.datetime.strptime(d.group(1), "%d %B %Y").date().isoformat()}
    n = sum(len(v) for v in out.values())
    if n < 60:
        raise ValueError(f"only {n} of 66 ratings parsed")
    moved = [f"{i} {a} {(old['by'].get(i) or {}).get(a, {}).get('r')}->{v['r']}" for i, x in out.items() for a, v in x.items()
             if old and (old["by"].get(i) or {}).get(a, {}).get("r") not in (None, v["r"])]
    if moved:
        print("invest ratings changed:", ", ".join(moved))
    return {"by": out, "moved": moved}


def price(rows, pts, asof, f=2):
    """Adds years, estimated yield / price / durations. Inflation-linked and floating bonds get none (a nominal curve does
    not price them)."""
    out = []
    for r in rows:
        yrs = (dt.date.fromisoformat(r["mat"]) - dt.date.fromisoformat(asof)).days / 365.25
        if yrs <= 0.02:
            continue
        b = {**r, "yrs": round(yrs, 3)}
        if r["kind"] in ("Note", "Bond", "Green bond", "Bill"):
            y, c = M.curve_at(pts, yrs), (r["cpn"] or 0.0)
            k = M.risk(c, yrs, y, f)
            b.update(y=round(y, 3), px=round(M.clean(c, yrs, y, f) if c else M.dirty(0.0, yrs, y, f), 3),
                     mac=round(k["mac"], 3), mod=round(k["mod"], 3), cvx=round(k["cvx"], 2))
        out.append(b)
    return sorted(out, key=lambda b: b["mat"])
