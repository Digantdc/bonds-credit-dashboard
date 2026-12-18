"""Lane S2: giant-shelf guard, Gateway guard, TV-first pricing and the computed yield (offline, no network)."""
import asyncio
import datetime as dt
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "probes"))

import ibkr_bonds as ib  # noqa: E402
from test_ibkr_bonds import FakeClient, TODAY  # noqa: E402

BANK_FAMILY = [[100 + i, f"US17327{i:05d}", None, f"C 5 01/01/{30 + i % 9}", "C"] for i in range(20)]


def run(coro):
    return asyncio.run(coro)


def bank_universe():
    rot = [
        {"symbol": "C", "region": "United States", "mcap": 1.5e11, "sector": "Financials", "name": "Citigroup"},
        {"symbol": "TD", "region": "United States", "mcap": 1.2e11, "sector": "Financials", "name": "TD Bank"},
        {"symbol": "BLK", "region": "United States", "mcap": 1.6e11, "sector": "Financials", "name": "BlackRock"},
        {"symbol": "SMBK", "region": "United States", "mcap": 8e9, "sector": "Financials", "name": "Small Bank"},
        {"symbol": "BIGF", "region": "United States", "mcap": 9e9, "sector": "Financials", "name": "Big Shelf"},
        {"symbol": "NEWG", "region": "United States", "mcap": 7e9, "sector": "Industrials", "name": "New Giant"},
        {"symbol": "ACME", "region": "United States", "mcap": 3e10, "sector": "Industrials", "name": "Acme"},
    ]
    ids = {s["symbol"]: {"isin": f"US{s['symbol']:0<6}0001", "cusip": None} for s in rot}
    ids["BLK"] = {"isin": "US09290D1019", "cusip": "09290D101"}
    ids["SMBK"] = {"isin": "US11111X1010", "cusip": "11111X101"}
    ids["ACME"] = {"isin": "US00099A1010", "cusip": "00099A101"}
    ids["BIGF"] = {"isin": "US22222X1010", "cusip": "22222X101"}
    ids["NEWG"] = {"isin": "US33333X1010", "cusip": "33333X101"}
    return ib.Universe(rot, {}, {"cols": [], "rows": []}, ids, {}, TODAY)


INDUSTRY = {"C": "Major Banks", "TD": "Major Banks", "BLK": "Investment Managers", "SMBK": "Regional Banks",
            "BIGF": "Investment Banks/Brokers", "NEWG": "Industrial Machinery", "ACME": "Industrial Machinery"}


def big(sym, c6, n):
    return [[10_000 + i, f"US{c6}{i:03d}0", None, f"{sym} 0 01/01/{30 + i % 9}", sym] for i in range(n)]


class PhaseClient(FakeClient):
    """Records the phase (timeout used) and the concurrency of every family request."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.timeouts = []
        self.live = 0
        self.live_peak_cautious = 0

    async def family(self, sym, ccy=None, timeout=30.0):
        self.live += 1
        if timeout == ib.CAUTIOUS_TIMEOUT:
            self.live_peak_cautious = max(self.live_peak_cautious, self.live)
        self.timeouts.append((sym, ccy, timeout))
        try:
            await asyncio.sleep(0.001)
            return await super().family(sym, ccy, timeout)
        finally:
            self.live -= 1


class GiantShelfGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (ib.STATE, ib.SRC_DIR)
        ib.STATE = Path(self.tmp.name) / "state"
        ib.SRC_DIR = Path(self.tmp.name) / "live"

    def tearDown(self):
        ib.STATE, ib.SRC_DIR = self.saved
        self.tmp.cleanup()

    def crawl(self, fams, slow=(), store=None, retry=(), max_age=6):
        uni = bank_universe()
        client = PhaseClient(fams, slow=slow)
        store = store or ib.Store(ib.STATE)
        cr = ib.Crawler(client, store, uni, ib.StopFlag(None), TODAY, tv_names=lambda isins: {},
                        industries=INDUSTRY, retry=retry, family_max_age=max_age)

        async def go():
            await cr.run(uni.order("all"), workers=6)
            await cr.run_giants()
        run(go())
        store.compact()
        return client, ib.Store(ib.STATE), cr

    def test_big_banks_and_giants_are_never_requested_whole(self):
        fams = {"C": BANK_FAMILY, "TD": BANK_FAMILY,
                "BLK": [[1, "US09290DAA81", "09290DAA8", "BLK 4 1/2 01/01/31", "BLK"]],
                "SMBK": [[2, "US11111XAA11", "11111XAA1", "SMBK 5 01/01/30", "SMBK"]],
                "BIGF": big("BIGF", "22222X", ib.GIANT_LINES + 1),
                "ACME": [[3, "US00099AAA11", "00099AAA1", "ACME 3 01/01/29", "ACME"]]}
        client, store, cr = self.crawl(fams)
        asked = {c[1] for c in client.calls if c[0] == "family"}
        self.assertNotIn("C", asked)                          # Major Banks >= USD 20B: not crawled at all
        self.assertNotIn("TD", asked)
        self.assertEqual(store.resolve["C"]["status"], "giant_skip")
        self.assertEqual(store.resolve["TD"]["status"], "giant_skip")
        self.assertEqual(store.resolve["BLK"]["status"], "ok")      # big non-bank Financial: cautious phase
        self.assertEqual(store.resolve["SMBK"]["status"], "ok")     # small bank: cautious phase
        self.assertIn(("BLK", None, ib.CAUTIOUS_TIMEOUT), client.timeouts)
        self.assertEqual(client.live_peak_cautious, 1)             # one request at a time
        self.assertIn(("ACME", None, ib.MAIN_TIMEOUT), client.timeouts)
        # a family with > GIANT_LINES lines is learnt and never refetched, not even when stale
        self.assertTrue(ib.learnt_giants()["BIGF"]["giant"])
        self.assertFalse([c for c in client.calls if c[0] == "family" and c[1] == "BIGF" and c[2]])  # no ccy pass
        self.assertTrue(store.families["BIGF"]["giant"])
        client2, store2, _ = self.crawl(fams, max_age=0, retry=("ok",))
        self.assertNotIn("BIGF", {c[1] for c in client2.calls if c[0] == "family"})
        self.assertEqual(store2.resolve["BIGF"]["status"], "ok")    # static snapshot reused

    def test_2026_10_14_timeouts_and_known_shelves_are_registered(self):
        store = ib.Store(ib.STATE)
        store.put_resolve("C", {"status": "error", "err": "Deferred: C", "checked": "2026-10-14"})
        store.put_family("ZZBANK", {"fetched": "2026-10-14", "n_lines": 50_000, "giant": True, "complete": True})
        reg = ib.giant_registry(store)
        for sym in ("C", "TD", "HSBC", "JPM", "GS", "ZZBANK"):
            self.assertIn(sym, reg)

    def test_financial_timeout_registers_giant_and_drains(self):
        fams = {"SMBK": [[2, "US11111XAA11", "11111XAA1", "SMBK 5 01/01/30", "SMBK"]]}
        client, store, _ = self.crawl(fams, slow={"SMBK"})
        self.assertEqual(store.resolve["SMBK"]["status"], "giant_skip")
        self.assertTrue(ib.learnt_giants()["SMBK"]["giant"])
        n = len([c for c in client.calls if c[0] == "family" and c[1] == "SMBK"])
        self.assertEqual(n, 1)                                     # one attempt, alone, then never again
        client2, _, _ = self.crawl(fams, retry=("giant_skip",))
        self.assertNotIn("SMBK", {c[1] for c in client2.calls if c[0] == "family"})


class NoLoss(unittest.TestCase):
    """A re-resolution never drops a family the promoted file gave a company (CYH, ROGS.OL on 10-15), and a
    new seed-path symbol for such a company needs the issuer-name check (LR.PA -> IFC.PR.M on 10-15)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (ib.STATE, ib.SRC_DIR)
        ib.STATE = Path(self.tmp.name) / "state"
        ib.SRC_DIR = Path(self.tmp.name) / "live"
        ib.SRC_DIR.mkdir()
        ib.atomic_write_json(ib.SRC_DIR / "ibkr.json", {"rows": [
            {"conid": 1, "ck": "LEG", "issuer_key": "LRFP"}, {"conid": 2, "ck": "CHS", "issuer_key": "CYH"}]})
        self.store = ib.Store(ib.STATE)
        self.store.put_family("LRFP", {"fetched": TODAY, "complete": True, "n_kept": 1},
                              [[1, "FR0000000011", None, "LRFP 1 01/01/30", "EUR"]])
        self.store.put_family("CYH", {"fetched": TODAY, "complete": True, "n_kept": 1},
                              [[2, "US12543DBA71", "12543DBA7", "CYH 5 01/01/30", "USD"]])

    def tearDown(self):
        ib.STATE, ib.SRC_DIR = self.saved
        self.tmp.cleanup()

    def uni(self):
        rot = [{"symbol": "LEG", "region": "France", "mcap": 3e10, "sector": "Industrials", "name": "Legrand SA"},
               {"symbol": "CHS", "region": "Germany", "mcap": 1e9, "sector": "Health Care",
                "name": "Community Health Systems Inc"}]
        return ib.Universe(rot, {}, {"cols": [], "rows": []}, {}, {"LEG": {"CA45823T7675"},
                                                                   "CHS": {"US20369EAE23"}}, TODAY)

    def test_prior_kept_and_stray_seed_rejected(self):
        fams = {"IFC.PR.M": [[7, "CA45823T7675", None, "IFC.PR.M 5 01/01/30", "IFC.PR.M"]],
                "COMHOS": [[8, "US20369EAE23", "20369EAE2", "COMHOS 6 01/01/31", "COMHOS"]]}
        names = {"CA45823T7675": "Intact Financial Corp", "US20369EAE23": "Community Health Systems, Inc."}
        cr = ib.Crawler(FakeClient(fams), self.store, self.uni(), ib.StopFlag(None), TODAY,
                        tv_names=lambda isins: {i: names[i] for i in isins if i in names})
        run(cr.run(["LEG", "CHS"]))
        self.assertEqual(self.store.resolve["LEG"]["syms"], ["LRFP"])           # stray seed rejected
        self.assertEqual(self.store.resolve["LEG"]["rejected"], ["IFC.PR.M"])
        self.assertEqual(set(self.store.resolve["CHS"]["syms"]), {"CYH", "COMHOS"})   # union, names agree

    def test_export_keeps_promoted_claims_unless_unclaimed(self):
        self.store.put_resolve("LEG", {"status": "no_seed"})                    # lost its seeds
        rows, _ = ib.export_rows(self.store, {"LEG": {"mcap": 1}}, {}, TODAY, {}, {}, ib.live_owners(),
                                 ib.live_claims())
        self.assertEqual({(r["ck"], r["issuer_key"]) for r in rows}, {("LEG", "LRFP"), ("CHS", "CYH")})
        rows, _ = ib.export_rows(self.store, {}, {}, TODAY, {}, {}, ib.live_owners(), ib.live_claims(),
                                 {"CHS": ["CYH"]})
        self.assertEqual({r["ck"] for r in rows}, {"LEG"})


class MasterPlacement(unittest.TestCase):
    def test_ibkr_never_refiles_or_merges_live_bonds(self):
        with tempfile.TemporaryDirectory() as d:
            store = ib.Store(Path(d))
            for ck in ("STLA", "STLAP.PA"):
                store.put_resolve(ck, {"status": "ok", "syms": ["STLA"]})
            store.put_family("STLA", {"fetched": TODAY, "complete": True},
                             [[1, "US85855CAA80", "85855CAA8", "STLA 1.711 01/29/27", "USD"],
                              [2, "USU85861AA75", None, "STLA 1.711 01/29/27", "USD"],
                              [3, "XS0000000001", None, "STLA 4 01/01/33", "EUR"],
                              [4, "CH1256367199", None, "STLA 2.35 05/02/33", "CHF"]])
            mown = {"US85855CAA80": "STLAP.PA", "USU85861AA75": "STLAP.PA", "CH1256367199": "CAT"}
            rows, _ = ib.export_rows(store, {"STLA": {"mcap": 9}, "STLAP.PA": {"mcap": 1}}, {}, TODAY, {}, {},
                                     {}, {}, {}, mown)
        by = {r["conid"]: r for r in rows}
        self.assertEqual(by[3]["ck"], "STLAP.PA")         # new bond follows the line holding the family
        self.assertEqual(by[4]["ck"], "CAT")              # placed elsewhere: IBKR does not re-file it
        self.assertEqual(by[4]["ck_ib"], "STLAP.PA")
        self.assertEqual(ib.hold_twins(rows, mown), 2)     # both twins already shown: no merge asserted
        self.assertEqual(by[1]["twin_held"], "USU85861AA75")
        self.assertNotIn("twin", by[1])


class GuardClient:
    """Minimal IBClient stand-in for the Gateway guard."""

    def __init__(self, ping_ok=True, ping_secs=0.0):
        self.in_flight = 0
        self.n_requests = 0
        self.held = False
        self.gate = asyncio.Event()
        self.gate.set()
        self.ping_ok = ping_ok
        self.ping_secs = ping_secs
        self.pings = 0
        self.is_connected = True

    def hold(self):
        self.held = True
        self.gate.clear()

    def release(self):
        self.held = False
        self.gate.set()

    def connected(self):
        return self.is_connected

    async def ping(self, timeout=10.0):
        self.pings += 1
        await asyncio.sleep(self.ping_secs)
        return self.ping_ok


class GatewayGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = ib.STATE
        ib.STATE = Path(self.tmp.name)

    def tearDown(self):
        ib.STATE = self.saved
        self.tmp.cleanup()

    def guard(self, client=None, proc=None, **kw):
        stop = ib.StopFlag(None)
        g = ib.GatewayGuard(client or GuardClient(), stop, proc_stats=proc or (lambda: {"rss_mb": 500, "cpu": 5.0}),
                            **kw)
        return g, stop

    def test_consecutive_timeouts_trip_and_block_next_start(self):
        g, stop = self.guard()
        g.note("timeout", "a")
        g.note(None, "b")                                  # an answer resets the count
        g.note("timeout", "c")
        g.note("timeout", "d")
        self.assertIsNone(g.tripped)
        g.note("timeout", "e")
        self.assertIn("3 consecutive timeouts", g.tripped)
        self.assertTrue(stop.check().startswith("gateway distress"))
        rec = json.loads((ib.STATE / "guard.json").read_text())
        self.assertEqual(rec["mode"], "crawl")
        self.assertIsNotNone(ib.recent_trip())             # the next scheduled run refuses to start
        self.assertIsNone(ib.recent_trip(hours=0))

    def test_collateral_timeouts_while_draining_do_not_count(self):
        c = GuardClient()
        g, _ = self.guard(c)
        g.note("timeout", "giant")
        c.hold()
        for _ in range(5):
            g.note("timeout", "queued behind it")
        self.assertIsNone(g.tripped)

    def test_drain_holds_until_answered_then_heartbeat(self):
        c = GuardClient()
        g, _ = self.guard(c, poll=0.01)

        async def go():
            c.in_flight = 2

            async def answer():
                await asyncio.sleep(0.05)
                c.in_flight = 0
            t = asyncio.ensure_future(answer())
            ok = await g.drain("test")
            await t
            return ok
        self.assertTrue(run(go()))
        self.assertFalse(c.held)
        self.assertEqual(c.pings, 1)

    def test_drain_trips_when_gateway_never_answers(self):
        c = GuardClient()
        g, _ = self.guard(c, poll=0.01, drain_max=0.05)
        c.in_flight = 1
        self.assertFalse(run(g.drain("stuck")))
        self.assertIn("still outstanding", g.tripped)
        self.assertTrue(c.held)                            # nothing more is sent after a trip

    def test_heap_cpu_heartbeat_and_connection(self):
        g, _ = self.guard(proc=lambda: {"rss_mb": ib.RSS_ABORT_MB + 1, "cpu": 50.0})
        self.assertFalse(g.proc_ok())
        self.assertIn("RSS", g.tripped)
        g2, _ = self.guard(proc=lambda: {"rss_mb": 900, "cpu": 480.0})
        self.assertTrue(g2.proc_ok())                      # one hot sample is not enough
        self.assertFalse(g2.proc_ok())
        g3, _ = self.guard(GuardClient(ping_ok=False))
        self.assertFalse(run(g3.check()))
        self.assertIn("heartbeat failed twice", g3.tripped)
        c4 = GuardClient()
        c4.is_connected = False
        g4, _ = self.guard(c4)
        self.assertFalse(run(g4.heartbeat()))
        self.assertIn("connection lost", g4.tripped)

    def test_rss_limits_follow_the_gateway_heap(self):
        """G2 (12-18): start below -Xmx - 400 MB, trip at -Xmx + 600 MB; the fixed 3,000 / 3,600 MB without -Xmx"""
        self.assertEqual(ib.gateway_xmx_mb("/Applications/IB Gateway 10.30/jre/bin/java -Xms512m -Xmx4096m -cp a"), 4096)
        self.assertEqual(ib.gateway_xmx_mb("java -Xmx4g ibgateway"), 4096)
        self.assertEqual(ib.gateway_xmx_mb("java -Xmx768m -jar x"), 768)
        self.assertIsNone(ib.gateway_xmx_mb("java -Xms512m -XmxBAD"))
        self.assertEqual(ib.rss_limits({"rss_mb": 1, "xmx_mb": 4096}), (3696, 4696, "-Xmx4096m"))
        self.assertEqual(ib.rss_limits({"rss_mb": 1}), (ib.RSS_START_MAX_MB, ib.RSS_ABORT_MB, "no -Xmx seen"))
        g, _ = self.guard(proc=lambda: {"rss_mb": 4550, "cpu": 50.0, "xmx_mb": 4096})
        self.assertTrue(g.proc_ok())                       # 12-12's 4,550 MB is under the 4,696 MB trip
        g2, _ = self.guard(proc=lambda: {"rss_mb": 4696, "cpu": 50.0, "xmx_mb": 4096})
        self.assertFalse(g2.proc_ok())
        self.assertIn("4696 MB", g2.tripped)

    def test_preflight_rss_start_limit(self):
        names = ("blackout_reason", "options_running", "recent_trip", "cockpit_status_lines", "port_open",
                 "gateway_proc_stats", "gateway_watch_verdict")
        saved = {k: getattr(ib, k) for k in names}
        try:
            ib.blackout_reason = lambda at=None, margin_min=0: None
            ib.options_running = lambda ps_out=None: None
            ib.recent_trip = lambda hours=0: None
            ib.cockpit_status_lines = lambda: []
            ib.port_open = lambda host=None, port=None: True
            ib.gateway_watch_verdict = lambda tries=2, wait=20.0: (True, "GATEWAY OK")
            for rss, xmx, want in ((3500, 4096, None), (3696, 4096, "3696 MB (-Xmx4096m"), (3100, None, "3000 MB"),
                                   (900, 768, "368 MB (-Xmx768m")):
                ib.gateway_proc_stats = lambda r=rss, x=xmx: {"pid": 1, "rss_mb": r, "cpu": 1.0, "xmx_mb": x}
                why = ib.preflight()
                if want is None:
                    self.assertIsNone(why)
                else:
                    self.assertIn(want, why or "")
        finally:
            for k, v in saved.items():
                setattr(ib, k, v)

    def test_overlapping_heartbeats_are_serialised(self):
        class OneAtATime(GuardClient):            # ib_async keeps one future per 'currentTime': overlap = lost reply
            async def ping(self, timeout=10.0):
                self.pings += 1
                self.live = getattr(self, "live", 0) + 1
                await asyncio.sleep(0.01)
                ok = self.live == 1
                self.live -= 1
                return ok
        c = OneAtATime()
        g, _ = self.guard(c)

        async def go():
            return await asyncio.gather(g.heartbeat(), g.heartbeat(), g.check())
        self.assertEqual(run(go()), [True, True, True])
        self.assertIsNone(g.tripped)
        self.assertEqual(c.pings, 1)                       # later callers reuse a beat < 2 s old

    def test_one_lost_heartbeat_is_retried(self):
        class Flaky(GuardClient):
            async def ping(self, timeout=10.0):
                self.pings += 1
                return self.pings > 1
        c = Flaky()
        g, _ = self.guard(c)
        self.assertTrue(run(g.heartbeat()))
        self.assertEqual((c.pings, g.failed_beats), (2, 1))

    def test_options_detection_ignores_probes(self):
        ps = "\n".join(["101 /bin/bash /x/sp500-dashboard/run_options.sh",
                         "102 pgrep -f run_options", "103 grep run_options log"])
        self.assertIn("run_options", ib.options_running(ps))
        self.assertIsNone(ib.options_running("102 pgrep -f run_options\n103 /bin/zsh -c pgrep -f run_options"))
        self.assertIn("engine_options_ibkr", ib.options_running("7 /usr/bin/python3 pipeline/engine_options_ibkr.py --walk"))
        self.assertIsNone(ib.options_running("8 /usr/bin/python3 pipeline/engine_options_tv.py"))

    def test_concurrent_process_trip_is_seen(self):
        g, _ = self.guard()
        ib.atomic_write_json(ib.STATE / "guard.json", {"tripped_at": (ib.now_sgt() + dt.timedelta(seconds=1)).isoformat(),
                                                       "reason": "x", "mode": "price", "pid": -1})
        self.assertTrue(g.other_tripped())
        self.assertIn("concurrent price", g.tripped)

    def test_tripped_client_sends_nothing(self):
        class C(ib.IBClient):
            def __init__(self):                            # no ib_async session needed
                self.sem = asyncio.Semaphore(1)
                self.gate = asyncio.Event()
                self.gate.set()
                self.rate, self._next, self.in_flight, self.n_requests, self.peak = 5.0, 0.0, 0, 0, 0
                self.guard = None
        c = C()
        g, _ = self.guard(c)
        c.guard = g
        g.trip("test")
        calls = []
        res = run(c._call(lambda: calls.append(1), 1.0))
        self.assertEqual(res[2], "guard tripped")
        self.assertEqual(calls, [])


class CrawlWeek(unittest.TestCase):
    """S1 (12-18): the retry slots (Sat 16:00 / 18:30, Sun 12:30 / 16:00) do nothing once a full crawl completed this
    week, and never probe the Gateway to find that out."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = ib.STATE
        ib.STATE = Path(self.tmp.name)

    def tearDown(self):
        ib.STATE = self.saved
        self.tmp.cleanup()

    def test_week_start(self):
        self.assertEqual(ib.week_start("2026-12-19"), "2026-12-19")       # Saturday
        self.assertEqual(ib.week_start("2026-12-20"), "2026-12-19")       # Sunday retry slots
        self.assertEqual(ib.week_start("2026-12-25"), "2026-12-19")       # Friday
        self.assertEqual(ib.week_start("2026-12-26"), "2026-12-26")

    def test_done_this_week(self):
        self.assertIsNone(ib.crawl_done_this_week("2026-12-19"))
        (ib.STATE / ib.CRAWL_OK_F).write_text(json.dumps({"date": "2026-12-19"}))
        self.assertEqual(ib.crawl_done_this_week("2026-12-19"), "2026-12-19")
        self.assertEqual(ib.crawl_done_this_week("2026-12-20"), "2026-12-19")
        self.assertIsNone(ib.crawl_done_this_week("2026-12-26"))          # the next Saturday crawls again

    def test_only_a_complete_full_crawl_counts(self):
        a = types.SimpleNamespace(scope="all", retry=None, only=None, limit=0)
        self.assertTrue(ib.full_crawl(a, True, None, None))
        self.assertFalse(ib.full_crawl(a, False, None, None))                         # never connected
        self.assertFalse(ib.full_crawl(a, True, "stop-at 18:00 SGT reached", None))   # cut short: the next slot resumes
        self.assertFalse(ib.full_crawl(a, True, None, "Gateway RSS 4700 MB >= 4696 MB"))
        for k, v in (("scope", "us"), ("retry", "unverified"), ("only", "NVDA"), ("limit", 5)):
            self.assertFalse(ib.full_crawl(types.SimpleNamespace(**{**vars(a), k: v}), True, None, None), k)

    def test_retry_slot_skips_before_any_gateway_probe(self):
        (ib.STATE / ib.CRAWL_OK_F).write_text(json.dumps({"date": ib.week_start(ib.today_iso())}))
        saved = ib.preflight
        ib.preflight = lambda force=False, watch=True: self.fail("preflight probed the Gateway")
        try:
            args = types.SimpleNamespace(dry_run=False, once_a_week=True, force=False)
            self.assertEqual(asyncio.run(ib.cmd_crawl(args)), 0)
        finally:
            ib.preflight = saved


class PricingS2(unittest.TestCase):
    def test_ytm(self):
        self.assertAlmostEqual(ib.bond_ytm(100, 5, "2036-10-15", "2026-10-15", 2), 5.0, places=3)
        self.assertAlmostEqual(ib.bond_ytm(100, 4, "2031-06-15", "2026-10-15", 1), 4.0, places=2)   # mid-period
        y = ib.bond_ytm(95, 5, "2036-10-15", "2026-10-15", 2)
        self.assertTrue(5.6 < y < 5.75, y)                 # 10y 5% at 95 -> about 5.66%
        self.assertAlmostEqual(ib.bond_ytm(90, 0, "2028-10-15", "2026-10-15", 2), 5.31, places=1)
        self.assertIsNone(ib.bond_ytm(100, 5, "2026-10-18", "2026-10-15"))   # < 1 week left
        self.assertIsNone(ib.bond_ytm(None, 5, "2030-01-01", "2026-10-15"))
        self.assertEqual(ib.coupon_freq("EUR", None), 1)
        self.assertEqual(ib.coupon_freq("USD", "XS123"), 2)

    def test_tv_prices_newest_listing_and_batches(self):
        calls = []
        t_new = dt.datetime(2026, 10, 14, tzinfo=dt.timezone.utc).timestamp()
        t_old = dt.datetime(2026, 9, 1, tzinfo=dt.timezone.utc).timestamp()

        def post(payload):
            calls.append(len(payload["filter"][0]["right"]))
            data = []
            for isin in payload["filter"][0]["right"]:
                if isin.endswith("1"):
                    data.append({"s": "FWB:x", "d": [isin, 97.0, None, None, t_old, "FWB"]})
                    data.append({"s": "FINRA:x", "d": [isin, 98.5, 6.1, 6.2, t_new, "FINRA"]})
                if isin.endswith("2"):
                    data.append({"s": "X:x", "d": [isin, None, None, None, t_new, "X"]})   # no close
            return {"totalCount": len(data), "data": data}
        isins = [f"US{i:09d}{i % 3}" for i in range(1203)]
        px = ib.tv_prices(isins, post=post, batch=500)
        self.assertEqual(calls, [500, 500, 203])
        one = next(i for i in isins if i.endswith("1"))
        self.assertEqual(px[one], {"px": 98.5, "ytw": 6.1, "date": "2026-10-14", "venue": "FINRA"})
        self.assertFalse(any(i.endswith("2") for i in px))
        stale = ib.fresh_tv_prices({"prices": {"A": {"px": 1, "date": "2026-08-01"}, "B": {"px": 1, "date": TODAY}}},
                                   TODAY)
        self.assertEqual(set(stale), {"B"})

    def test_export_prefers_newer_tv_price_and_keeps_ibkr(self):
        with tempfile.TemporaryDirectory() as d:
            store = ib.Store(Path(d))
            store.put_resolve("ACME", {"status": "ok", "syms": ["ACME"]})
            store.put_family("ACME", {"fetched": TODAY, "complete": True, "n_lines": 2},
                             [[1, "US00099AAA11", "00099AAA1", "ACME 3 01/01/29", "USD"],
                              [2, "US00099AAB11", "00099AAB1", "ACME 4 01/01/31", "USD"]])
            prices = {"1": {"px": 97.0, "ytw": 4.4, "date": "2026-10-10", "ytw_calc": True},
                      "2": {"px": 99.0, "ytw": 4.2, "date": "2026-10-13", "ytw_calc": True}}
            tvp = {"US00099AAA11": {"px": 97.5, "ytw": 4.3, "date": "2026-10-13", "venue": "FINRA"}}
            rows, _ = ib.export_rows(store, {"ACME": {"mcap": 1}}, prices, TODAY, {}, tvp)
        by = {r["conid"]: r["price"] for r in rows}
        self.assertEqual(by[1]["src"], "tv")
        self.assertEqual(by[1]["px"], 97.5)
        self.assertEqual(by[2]["src"], "ibkr")
        self.assertTrue(by[2]["ytw_calc"])

    def test_dual_line_owner_is_stable(self):
        with tempfile.TemporaryDirectory() as d:
            store = ib.Store(Path(d))
            for ck in ("CVE", "CVE.TO"):
                store.put_resolve(ck, {"status": "ok", "syms": ["CVECN"]})
            mc = {"CVE": {"mcap": 60.2e9}, "CVE.TO": {"mcap": 60.5e9}}
            self.assertEqual(ib.claimants(store, mc)["CVECN"][0], "CVE.TO")              # biggest line
            self.assertEqual(ib.claimants(store, mc, {"CVECN": "CVE"})["CVECN"], ["CVE", "CVE.TO"])  # live owner kept
            store.put_resolve("GFR", {"status": "ok", "syms": ["GFR"]})
            store.put_resolve("GFR.TO", {"status": "ok", "syms": ["GFR"]})
            self.assertEqual(ib.claimants(store, {"GFR": {"mcap": 1}, "GFR.TO": {"mcap": 2}})["GFR"][0], "GFR")

    def test_staged_write_holds_lock_for_both_files(self):
        with tempfile.TemporaryDirectory() as d:
            saved = (ib.OUT, ib.GIANTS_OUT, ib.STATE)
            ib.OUT, ib.GIANTS_OUT, ib.STATE = Path(d) / "st" / "ibkr.json", Path(d) / "st" / "ibkr_giants.json", Path(d)
            try:
                lk = ib.OUT.parent / ".lock_ibkr"
                with ib.staged_write_lock():
                    self.assertTrue(lk.exists())
                    ib.atomic_write_json(ib.OUT, {"rows": []})
                    self.assertTrue(lk.exists())
                self.assertFalse(lk.exists())
                lk.write_text("99999 stale")                # killed run: taken over, then removed
                with ib.staged_write_lock():
                    pass
                self.assertFalse(lk.exists())
            finally:
                ib.OUT, ib.GIANTS_OUT, ib.STATE = saved

    def test_size_priority_within_company(self):
        mk = lambda conid, isin: {"conid": conid, "isin": isin, "cusip": isin[2:11], "ck": "F",  # noqa: E731
                                  "issuer_key": "F", "coupon": conid, "type": "fixed", "maturity": "2030-01-01",
                                  "ccy": "USD", "price": None}
        rows = [mk(1, "US000000AA11"), mk(2, "US000000AB11"), mk(3, "US000000AC11")]
        picked = ib.select_for_pricing(rows, {}, set(), {"F": 1}, cap=3, per_company=3, today=TODAY,
                                       size={"US000000AA11": 2e9})
        self.assertEqual([r["conid"] for r in picked], [1, 3, 2])   # biggest first, then newest conId

    def test_hmds_smoke_stops_pass(self):
        class Slow(FakeClient):
            async def bars(self, con_id, what, duration="2 W", timeout=45.0):
                self.calls.append(("bars", con_id, what))
                return [], timeout, "timeout"
        with tempfile.TemporaryDirectory() as d:
            saved = ib.STATE
            ib.STATE = Path(d)
            try:
                client = Slow({})
                stop = ib.StopFlag(None)
                picked = [{"conid": i, "isin": f"X{i}", "type": "fixed"} for i in range(1, 30)]
                pacing = run(ib.price_pass(client, picked, {}, stop))
            finally:
                ib.STATE = saved
        self.assertEqual(len(client.calls), 3)             # smoke test only, then stop
        self.assertIn("HMDS smoke", stop.reason)
        self.assertEqual(pacing["stats"]["timeout"], 3)
        self.assertTrue(all(c[2] == "BID" for c in client.calls))   # one request per bond


if __name__ == "__main__":
    unittest.main()
