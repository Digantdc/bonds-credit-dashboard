"""day_curves.py - the government yield of a given day, so a bond's spread is taken on the bond's own price date.

A yield from one day against another day's curve shows a move in government bonds as a move in credit: on 2026-12-22 sterling
bonds still priced at 2026-11-11 looked 24 bp too wide, because gilt yields had fallen in between.

    dc = DayCurves(live, live_days, dated)
    dc.at("EUR", "2026-11-11", 7.4)      # the Bund yield at 7.4 years on that day, or None

Which curve answers
1. the live one, pulled together with the bond prices, for bonds priced on the day it stands for (it has 1, 3 and 6 month points);
2. any other day: the Cockpit's daily store of TradingView government yields (1 to 30 years, cleaned as for the Invest tab),
   the last close on or before the day and at most a week older;
3. no such close: the live curve while the price is not old, else None. No spread is better than one from the wrong day.
"""
import datetime as dt
import sys
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

ZONE = {"EUR": "Europe/Berlin", "GBP": "Europe/London", "CHF": "Europe/Zurich", "SEK": "Europe/Stockholm",
        "NOK": "Europe/Oslo", "DKK": "Europe/Copenhagen", "AUD": "Australia/Sydney", "CAD": "America/Toronto"}
OPEN = 8               # local hour from which a benchmark yield belongs to the new day
OLD_DAYS = 5           # a price more than this many days older than the newest US session is "old" (as invest/corp.py)
LONGEST = 30           # years: the longest government tenor; longer bonds are held against it


def old_before(as_of: str) -> str:
    """Prices from before this day are old."""
    return (dt.date.fromisoformat(as_of) - dt.timedelta(days=OLD_DAYS)).isoformat()


def live_days(pulled: str, us_session: str) -> dict:
    """{currency: the day the pulled curve stands for}. USD: the bond tape's session. Elsewhere: the local date at the time of
    the pull, or the last weekday before it when that market had not opened yet."""
    at = dt.datetime.fromisoformat(pulled)
    out = {"USD": us_session}
    for ccy, zone in ZONE.items():
        t = at.astimezone(ZoneInfo(zone))
        d = t.date() if t.hour >= OPEN else t.date() - dt.timedelta(days=1)
        while d.weekday() > 4:
            d -= dt.timedelta(days=1)
        out[ccy] = d.isoformat()
    return out


def dated_store(ccy_gov: dict) -> dict:
    """{country: {tenor years: daily closes}} from the Cockpit's yield store; {} with a WARN when it cannot be read."""
    try:
        import pandas as pd
        from invest import gov, series as S
        m = pd.read_parquet(S.MACRO, columns=["date", "symbol", "close"])
        m = m[m["symbol"].str.match(S.GOV_RE)]
        long = S.split(m.assign(date=pd.to_datetime(m["date"])))
        return {iso: gov.daily(iso, long) for iso in sorted(set(ccy_gov.values()))}
    except Exception as e:  # noqa: BLE001 - spreads then fall back to the live curve; the build must not stop for them
        print(f"WARN dated government curves unavailable ({type(e).__name__}: {e}); older prices keep no spread of their own")
        return {}


class DayCurves:
    def __init__(self, live: dict, days: dict, dated: dict | None = None, ccy_gov: dict | None = None):
        """live {currency: years -> yield}; days {currency: ISO day of that curve}; dated = dated_store(); ccy_gov
        {currency: country of its government curve}."""
        self.live, self.days, self.dated, self.ccy_gov = live, days, dated or {}, ccy_gov or {}
        self.cache, self.used = {}, Counter()

    def at(self, ccy: str, day: str | None, years: float | None) -> float | None:
        if ccy not in self.live or years is None or not day:
            return None
        years = min(years, LONGEST)
        if day == self.days.get(ccy):
            how, y = "live", self.live[ccy](years)
        else:
            how, y = self._dated(ccy, day, years)
        self.used[how if y is not None else "none"] += 1
        return y

    def _dated(self, ccy, day, years):
        if self.dated:
            from invest import corp, maths as M
            pts = corp.curves_on(self.dated, self.ccy_gov.get(ccy, ""), day, self.cache)
            if len(pts) > 1:
                return "dated", M.curve_at(pts, years)
        near = self.days.get(ccy) and abs((dt.date.fromisoformat(day) - dt.date.fromisoformat(self.days[ccy])).days) <= OLD_DAYS
        return ("near", self.live[ccy](years)) if near else ("none", None)
