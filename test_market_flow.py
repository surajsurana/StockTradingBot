"""Market Flow page: the pure payload builder and the only-while-watched background cache."""
import time
import unittest

import numpy as np
import pandas as pd

from dashboard.market_flow import MarketFlowCache, build_flow, market_open_now


def _closes():
    idx = (list(pd.date_range("2026-12-10 09:15", periods=3, freq="5min", tz="Asia/Kolkata"))
           + list(pd.date_range("2026-12-11 09:15", periods=4, freq="5min", tz="Asia/Kolkata")))
    return pd.DataFrame({
        "UP.NS":   [99, 99, 100, 101, 102, 103, 104],     # prev close 100 -> +4%
        "DOWN.NS": [50, 50, 50, 49, 48, np.nan, 47],      # prev close 50 -> -6%, a missing bar carried
        "NEW.NS":  [np.nan] * 3 + [10, 11, 12, 13],       # no previous session: left out, not a crash
    }, index=pd.DatetimeIndex(idx))


class TestBuildFlow(unittest.TestCase):
    def test_moves_are_measured_from_the_previous_sessions_last_close(self):
        d = build_flow(_closes(), {"UP": "Autos", "DOWN": "Banks"})
        self.assertTrue(d["ok"])
        self.assertEqual((d["session"], d["prev_session"]), ("2026-12-11", "2026-12-10"))
        self.assertEqual(d["times"], ["09:15", "09:20", "09:25", "09:30"])
        by = {s["s"]: s for s in d["stocks"]}
        self.assertEqual(set(by), {"UP", "DOWN"})
        self.assertEqual(by["UP"]["p"], [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(by["DOWN"]["p"], [-2.0, -4.0, -4.0, -6.0])
        self.assertEqual((d["up"], d["down"]), (1, 1))
        self.assertEqual([s["s"] for s in d["stocks"]], ["UP", "DOWN"])      # strongest first
        self.assertEqual(d["sectors"][0], {"name": "Autos", "pct": 4.0, "n": 1, "up": 1, "down": 0})

    def test_one_session_is_not_enough(self):
        c = _closes()
        self.assertFalse(build_flow(c[c.index.date == c.index[-1].date()], {})["ok"])
        self.assertFalse(build_flow(pd.DataFrame(), {})["ok"])

    def test_market_hours(self):
        from datetime import datetime
        from dashboard.market_flow import IST
        self.assertTrue(market_open_now(datetime(2026, 12, 14, 11, 0, tzinfo=IST)))     # Monday
        self.assertFalse(market_open_now(datetime(2026, 12, 12, 11, 0, tzinfo=IST)))    # Saturday
        self.assertFalse(market_open_now(datetime(2026, 12, 14, 16, 0, tzinfo=IST)))


class TestMarketFlowCache(unittest.TestCase):
    def test_first_request_says_loading_then_serves_the_build(self):
        cache = MarketFlowCache(build=lambda: {"ok": True, "stocks": [], "session": "x"})
        first = cache.get()
        for _ in range(50):
            if cache.get().get("ok"):
                break
            time.sleep(0.02)
        self.assertTrue(first.get("loading") or first.get("ok"))
        self.assertTrue(cache.get()["ok"])

    def test_a_failed_refresh_keeps_the_last_good_payload(self):
        calls = {"n": 0}

        def build():
            calls["n"] += 1
            if calls["n"] > 1:
                raise RuntimeError("Yahoo down")
            return {"ok": True, "session": "s"}
        cache = MarketFlowCache(build=build)
        cache._refresh_once(); cache._refresh_once()
        out = cache.get()
        self.assertTrue(out["ok"])
        self.assertIn("Yahoo down", out["stale_error"])


if __name__ == "__main__":
    unittest.main()
