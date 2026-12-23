"""European exchange-listed bonds for the cockpit's European issuers and, since 2026-09-23 (docs/COVERAGE_GAP.md
fix 3), for the European-venue Eurobonds of its Japanese / Chinese / Hong Kong / Australian / Canadian / Korean /
Indian / Singaporean / Taiwanese issuers.

Source: the same TradingView bond scanner, exchanges FWB / SWB / LUXSE / DUS / MUN / GETTEX / TRADEGATE / HAM / SIX /
EURONEXT / LSE / VIE (+ HAN / OTCB / EUROTLX / LSX / BX / LS) (one ISIN is quoted on several venues: keep the freshest
quote per ISIN). The screener stopped serving whole lists (the last one is from 2026-11-11), so this pull only matters if it
recovers: that list is carried and pipeline/eu_quotes.py prices it daily. No traded volume, so 1-day moves are
outstanding-weighted, not volume-weighted. The bond page's "primary symbol" for these listings is another bond venue,
not the stock, so issuers are joined to the cockpit universe (sp500-dashboard rotation.json + tv_symbol_map.json)
by NAME: every significant token of the company name must appear in the bond issuer's name (first token mandatory,
≥50% of tokens), best candidate = most tokens matched, then country agreement, then market cap. The 12 European
markets are matched first, the nine other markets only for issuers no European name takes, so no European join can
move. The same matcher (load_universe / make_index / match_issuer / match_ext) serves pipeline/build.py's
FINRA-family join (fixes 2 and 3(i)).
"""
import collections
import json
import re
import unicodedata
from pathlib import Path

import tv_bonds as TV

# 2026-09-23: HAN, OTCB, EUROTLX, LSX, BX, LS added after the coverage audit (docs/COVERAGE_GAP.md): the same kind of
# retail venue as FWB/SWB/GETTEX, ~$1.6T of bonds from issuers already in the 12 European markets. They rank LAST in
# VENUE_PREF so a same-day quote on an established venue still wins the ISIN dedupe.
EU_VENUES = ["FWB", "SWB", "LUXSE", "DUS", "MUN", "GETTEX", "TRADEGATE", "HAM", "SIX", "EURONEXT", "LSE", "VIE",
             "HAN", "OTCB", "EUROTLX", "LSX", "BX", "LS"]
VENUE_PREF = {v: i for i, v in enumerate(["SWB", "FWB", "LUXSE", "TRADEGATE", "GETTEX", "DUS", "MUN", "HAM", "SIX", "EURONEXT",
                                          "LSE", "VIE", "HAN", "EUROTLX", "OTCB", "LSX", "BX", "LS"])}
# cockpit region -> bond-scanner country
EU_REGIONS = {"UK": "United Kingdom", "Germany": "Germany", "France": "France", "Switzerland": "Switzerland",
              "Netherlands": "Netherlands", "Italy": "Italy", "Spain": "Spain", "Sweden": "Sweden", "Denmark": "Denmark",
              "Norway": "Norway", "Poland": "Poland", "Finland": "Finland"}
# 2026-09-23 fix 3: the cockpit's nine non-European markets. Matched only AFTER the European ones (see match order in
# fetch_eu_bonds), so an issuer that already joins a European name keeps it.
EXT_REGIONS = {"Japan": "Japan", "China": "China", "Hong Kong": "Hong Kong", "Australia": "Australia", "Canada": "Canada",
               "Korea": "South Korea", "India": "India", "Singapore": "Singapore", "Taiwan": "Taiwan"}
# 2026-10-14: US-domiciled issuers too, matched LAST (match_rows). Bonds TradingView lists only on these venues - USD
# converts with no FINRA print (CoreWeave's two sit on FWB alone) and the EUR/GBP Eurobonds of Apple, Coca-Cola,
# Booking - never reached the cockpit, so a US issuer with no FINRA bonds showed an empty Company-view Bonds tab.
US_REGIONS = {"United States": "United States"}
ALL_REGIONS = {**EU_REGIONS, **EXT_REGIONS, **US_REGIONS}
COCKPIT = Path(__file__).resolve().parent.parent.parent / "sp500-dashboard"
ISSUER_MAP = Path(__file__).resolve().parent.parent / "data" / "issuer_map.json"   # pipeline/stock_map.py's cache
# legal-form / boilerplate words dropped from both names. 2026-09-23: "corporation", "company", "incorporated", "pte"
# added (Westpac Banking Corp. vs "Westpac Banking Corporation" used to disagree by one word and fail).
LEGAL = set("""ag se nv sa plc ltd limited inc corp co gmbh kgaa spa ab publ asa oyj oy bv sarl llc lp holding holdings group
international finance financial financieringsmaatschappij funding capital markets treasury services the of and class
shs registered adr sponsored ord npv sha reg ltd. co. inc. corp. l.p. s.a. n.v. b.v. p.l.c. société anonyme bearer
societe anonyme aktiengesellschaft naamloze vennootschap groep gruppe grupo groupe a/s as
corporation company incorporated pte hldgs intl int'l dac pty jsc sapi kk ltda u.s u.s.a""".split())
# short tokens kept by norm() (everything else needs 3+ letters). 2026-09-23: the two-letter group names Korean and
# Japanese companies lead with (HD Hyundai, SK Discovery, LG Chem, GE Power India, TV Asahi, Mitsubishi HC Capital, GS
# Retail, JD Health) are kept so "Hyundai Capital" no longer reduces to the same token as "HD Hyundai".
ALIAS = {"bmw": "bayerische motoren werke", "abb": "abb", "lvmh": "lvmh", "ing": "ing", "bp": "bp", "ubs": "ubs", "sap": "sap",
         "rwe": "rwe", "eon": "e.on", "vw": "volkswagen",
         "ge": "ge", "sk": "sk", "hd": "hd", "lg": "lg", "tv": "tv", "hc": "hc", "gs": "gs", "jd": "jd"}
# 2026-09-23: issuer-name prefixes no token rule can reach, each -> ONE unambiguous cockpit symbol. Keys are RAW
# word prefixes (lower-cased, accents and punctuation stripped, "&" = "and", legal words kept, so "softbank corp" and
# "softbank group" stay distinct). Tried after the European token pass and before the extended one, so an alias can
# add a join but never move one.
NAME_ALIAS = {
    "australia and new zealand banking": "ANZ.AX",   # cockpit name "ANZ Group Holdings Limited" reduces to the token "anz"
    "bmw": "BMW.DE",                                 # cockpit name "Bayerische Motoren Werke AG"
    "bhp billiton": "BHP.AX",                        # BHP's former name on its finance arm
    "softbank group": "9984.T",                      # SoftBank Group vs the listed telecom SoftBank Corp: same tokens
    "softbank corp": "9434.T",
    "sun hung kai properties": "0016.HK",            # cockpit name "SHK PPT"; Sun Hung Kai & Co (0086.HK) is a different company
    "clp power": "0002.HK",                          # CLP Holdings' operating company
    "apa infrastructure": "APA.AX",                  # APA Group's issuing entity
    "xiaomi best time": "1810.HK",                   # Xiaomi's offshore issuer
    "glencore": "GLEN.L",                            # Swiss-domiciled issuers, UK listing: the country rule would reject
    "experian": "EXPN.L",                            # Irish-domiciled finance arm, UK listing
    "goodman us finance": "GMG.AX",                  # US finance arm of the Australian REIT
}
NAME_ALIAS_TOKS = {tuple(k.split()): v for k, v in NAME_ALIAS.items()}
# words an issuer's name may carry BEYOND the company's (finance vehicles, branches, geography, numerals);
# any other extra word means a different entity (Sumitomo LIFE vs Sumitomo Corp, Adani CONTAINER TERMINAL vs Adani Power)
BOILER = set("""bank banking credit acceptance leasing finance financing financial funding funds capital treasury markets
issuer issuance emisiones holdco finco midco bidco topco opco mtn notes sukuk branch international global worldwide
investment investments management america american americas usa canada canadian australia australian europe european
asia asian ireland irish netherlands dutch luxembourg cayman islands bvi virgin jersey guernsey bermuda delaware hong
kong singapore japan china korea india taiwan kingdom united states york london sydney toronto zealand old new
north south east west northern southern eastern western central one two three four five six seven eight nine ten
series""".split())
NUM = re.compile(r"^(\d+|[ivxl]{1,5})$")
SAME_COUNTRY = [{"China", "Hong Kong"}]           # China-domiciled, Hong Kong-listed (Tencent, Xiaomi) count as one country


COMMON = set("""deutsche standard national general first international european british royal united swiss nordic bank
group industries energy capital global holdings north south new american china fastighets banco banca credit societe
compagnie groupe industrial power oil gas telecom telekom telecommunications insurance assurance life pacific atlantic
central western eastern northern southern grand great real estate properties property investment investments
public auto""".split())


def raw_toks(name):
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ").replace("-", " ").replace("/", " ")
    return [t.strip(".,'()") for t in re.split(r"\s+", s) if t.strip(".,'()")]


def norm(name):
    return [t for t in raw_toks(name) if t not in LEGAL and (len(t) >= 3 or t in ALIAS)]


def same_country(a, b):
    return a == b or any(a in g and b in g for g in SAME_COUNTRY)


def load_universe(regions=EU_REGIONS):
    """cockpit rows of the given markets (region -> scanner country) -> [{sym, tv, name, region, country, mcap, toks}]"""
    rot = json.load(open(COCKPIT / "web" / "data" / "rotation.json"))
    tvmap = json.load(open(COCKPIT / "data" / "tv_symbol_map.json"))["map"]
    out = []
    for r in rot["rows"]:
        if r.get("region") not in regions:
            continue
        tv = tvmap.get(r["symbol"])
        if not tv:
            continue
        toks = norm(r.get("name"))
        if not toks:
            continue
        out.append({"sym": r["symbol"], "tv": tv, "name": r.get("name"), "region": r["region"],
                    "country": regions[r["region"]], "mcap": r.get("mcap") or 0, "toks": toks})
    return out


def make_index(universe):
    """companies by first token and, for generic first words (Banco, Groupe), by the second"""
    by_first = {}
    for c in universe:
        by_first.setdefault(c["toks"][0], []).append(c)
        if c["toks"][0] in COMMON and len(c["toks"]) >= 2:
            by_first.setdefault(c["toks"][1], []).append(c)
    return by_first


def match_issuer(issuer_name, country, universe, by_first):
    """Issuer names start with the parent's name ("Siemens Financieringsmaatschappij", "BP Capital Markets",
    "Novo Nordisk Finance"), so the issuer's first significant token must be the company's first token
    (or its second when the first is a generic word such as Banco/Groupe). Every unmatched company token
    must be generic, a partial match must agree on country, and a company made only of generic words
    ("VP Bank" once "VP" is dropped) never matches."""
    itoks = norm(issuer_name)
    if not itoks:
        return None
    iset, first = set(itoks), itoks[0]
    best, key = None, None
    for c in by_first.get(first, []):
        ctoks = c["toks"]
        if all(t in COMMON for t in ctoks):
            # "Deutsche Bank", "Deutsche Telekom": only an exact prefix of two or more words counts
            if len(ctoks) >= 2 and itoks[:len(ctoks)] == ctoks:
                k = (len(ctoks), 1.0, 1 if country == c["country"] else 0, c["mcap"])
                if key is None or k > key:
                    best, key = c, k
            continue
        if ctoks[0] != first and not (ctoks[0] in COMMON and len(ctoks) >= 2 and ctoks[1] == first):
            continue
        hit = sum(1 for t in ctoks if t in iset)
        frac = hit / len(ctoks)
        if frac < 0.5 or (ctoks[0] in COMMON and frac < 1.0):
            continue
        if any(t not in iset and t not in COMMON for t in ctoks):
            continue                                   # the missing part of the company name is distinctive
        if frac < 1.0 and (country or "?") != c["country"]:
            continue
        k = (hit, frac, 1 if country == c["country"] else 0, c["mcap"])
        if key is None or k > key:
            best, key = c, k
    return best


_COCKPIT_BY_SYM = {}


def cockpit_entry(sym):
    """one cockpit row (any market) by symbol, for NAME_ALIAS targets"""
    if not _COCKPIT_BY_SYM:
        _COCKPIT_BY_SYM.update({c["sym"]: c for c in load_universe(ALL_REGIONS)})
    return _COCKPIT_BY_SYM.get(sym)


def match_alias(issuer_name, regions=None):
    """the NAME_ALIAS entry whose raw-word prefix the issuer name starts with (only targets in `regions` when given)"""
    rt = raw_toks(issuer_name)
    for pre, sym in NAME_ALIAS_TOKS.items():
        if tuple(rt[:len(pre)]) == pre:
            c = cockpit_entry(sym)
            return c if c and (regions is None or c["region"] in regions) else None
    return None


def universe_stats(universe):
    """per market: how many distinct companies lead with each first token, and share each whole token set"""
    first, tokset = collections.defaultdict(set), collections.defaultdict(set)
    for c in universe:
        nm = (c["name"] or "").strip().lower()
        first[(c["region"], c["toks"][0])].add(nm)
        tokset[(c["region"], tuple(c["toks"]))].add(nm)
    return {"first": {k: len(v) for k, v in first.items()}, "tokset": {k: len(v) for k, v in tokset.items()}}


def match_strict(issuer_name, country, universe, by_first, stats, regions=None):
    """(company or None, rejection reason or None): the token match plus the safeguards the FINRA-family and
    non-European passes need, because FINRA issuers are global and one shared word is not a company:
      extra_tokens                every issuer word beyond the company's must be BOILER or a numeral
      ambiguous_name              two distinct cockpit companies reduce to the same tokens (SoftBank Group / SoftBank Corp)
      cross_country_single_token  a one-word company name only matches an issuer of the same country (Mars, Continental)
      group_name                  a one-word name that starts 3+ companies of its market (Mitsubishi, Sumitomo, Hanwha)
                                  only takes an issuer with no extra words at all
      generic_cross_country       an all-generic name (Industrial Bank) only matches an issuer of the same country
    NAME_ALIAS entries bypass the rules. The rejected candidate is returned with its reason for the review list."""
    c = match_alias(issuer_name, regions)
    if c:
        return c, None
    c = match_issuer(issuer_name, country, universe, by_first)
    if not c:
        return None, None
    itoks, ctoks = norm(issuer_name), c["toks"]
    extras = [t for t in itoks if t not in ctoks]
    if any(t not in BOILER and not NUM.match(t) for t in extras):
        return c, "extra_tokens"
    if stats["tokset"].get((c["region"], tuple(ctoks)), 1) > 1:
        return c, "ambiguous_name"
    if len(set(ctoks)) == 1:
        if not same_country(country, c["country"]):
            return c, "cross_country_single_token"
        if extras and stats["first"].get((c["region"], ctoks[0]), 1) >= 3:
            return c, "group_name"
    elif all(t in COMMON for t in ctoks) and not same_country(country, c["country"]):
        return c, "generic_cross_country"
    return c, None


def select_rows(rows, finra_isins):
    """{isin: (rank, row)}: corporate, not already on FINRA, ≥50M, freshest quote per ISIN (venue order breaks ties)"""
    best = {}
    for r in rows:
        isin = r.get("isin") or r.get("name")
        if not isin or "corporate" not in (r.get("typespecs") or []):
            continue
        if isin in finra_isins:
            continue
        if r.get("outstanding_amount") is not None and (r.get("outstanding_amount") or 0) < 5e7:
            continue                                   # retail-size MTN tranches: noise, not a credit signal
        k = ((r.get("time") or 0), -VENUE_PREF.get(r.get("exchange"), 99))
        if isin not in best or k > best[isin][0]:
            best[isin] = (k, r)
    return best


def load_issuer_links():
    """bond issuer name -> listed stock tv symbol: pipeline/stock_map.py's cache of each TradingView bond page's
    primary symbol (exact, so "Verizon Communications, Inc." reaches the cockpit's "Verizon" with no name rule)"""
    try:
        m = json.load(open(ISSUER_MAP))
    except Exception:
        return {}
    return {k: v["sym"] for k, v in m.items() if v and v.get("type") == "stock" and v.get("sym")}


def match_rows(best, log=print):
    """[scanner rows] of the ISINs whose issuer joins a cockpit company: the 12 European markets first (the original
    rules), then the alias table and the strict rules against the nine other markets, then (US-domiciled issuers
    only) TradingView's own issuer -> stock link and the strict rules against the US market."""
    uni_eu, uni_x, uni_us = load_universe(EU_REGIONS), load_universe(EXT_REGIONS), load_universe(US_REGIONS)
    ix_eu, ix_x, ix_us = make_index(uni_eu), make_index(uni_x), make_index(uni_us)
    st_x, st_us = universe_stats(uni_x), universe_stats(uni_us)
    us_by_tv, links = {c["tv"]: c for c in uni_us}, load_issuer_links()
    cache, matched = {}, []
    for isin, (_, r) in best.items():
        iss = r.get("bond_issuer") or ""
        if iss not in cache:
            c = match_issuer(iss, r.get("country"), uni_eu, ix_eu)
            if not c:
                c, why = match_strict(iss, r.get("country"), uni_x, ix_x, st_x, EXT_REGIONS)
                c = None if why else c
            if not c and r.get("country") == "United States":
                c = us_by_tv.get(links.get(iss))
                if not c:
                    c, why = match_strict(iss, r.get("country"), uni_us, ix_us, st_us, US_REGIONS)
                    c = None if why else c
            cache[iss] = c
        c = cache[iss]
        if not c:
            continue
        r = dict(r)
        r["_stock_tv"], r["_stock_sym"], r["_stock_name"], r["_region"] = c["tv"], c["sym"], c["name"], c["region"]
        matched.append(r)
    n_iss = len({r["bond_issuer"] for r in matched})
    n_co = len({r["_stock_tv"] for r in matched})
    ext = [r for r in matched if r["_region"] in EXT_REGIONS]
    us = [r for r in matched if r["_region"] in US_REGIONS]
    log(f"eu bonds: {len(best)} distinct ISINs, {len(matched)} bonds of {n_iss} issuers matched to {n_co} cockpit companies "
        f"(universe {len(uni_eu)} European + {len(uni_x)} other + {len(uni_us)} US names); {len(ext)} bonds / "
        f"{len({r['_stock_tv'] for r in ext})} companies on the nine non-European markets; {len(us)} bonds / "
        f"{len({r['_stock_tv'] for r in us})} US companies")
    return matched


def fetch_eu_bonds(finra_isins, log=print):
    """[scanner rows] for bonds of cockpit issuers on the European venues, one row per ISIN, USD bonds already on FINRA skipped."""
    rows, total = TV.fetch_bonds_multi(EU_VENUES)
    log(f"eu bonds: {len(rows)} venue rows across {len(EU_VENUES)} venues")
    return match_rows(select_rows(rows, finra_isins), log)
