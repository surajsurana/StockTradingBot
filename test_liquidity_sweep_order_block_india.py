"""
Unit tests for swing_research/strategies/liquidity_sweep_order_block_india.py
-- hand-constructed synthetic series exercising the selection screen
(top-quintile 20-day-return percentile AND Close above the 50-day MA), the
liquidity-sweep detection, the order-block zone lookup, the bounded
5-trading-day pending-entry window, the stop/target construction, and the
15-trading-day (calendar-day-equivalent) time-stop exit. Also covers
swing_research/cross_sectional.py's new
compute_liquidity_sweep_order_block_percentile_ranks(). Run with:

    python test_liquidity_sweep_order_block_india.py
"""

import datetime
import unittest

import pandas as pd

from swing_research.base import OpenPosition, PositionUnit
from swing_research.strategies.liquidity_sweep_order_block_india import (
    ENTRY_WINDOW_TRADING_DAYS, MAX_REWARD_RISK_MULTIPLE, SELECTION_MA_PERIOD,
    SELECTION_RETURN_PERCENTILE_THRESHOLD, STOP_BUFFER_PCT, SWEEP_LOOKBACK_DAYS,
    TIME_STOP_CALENDAR_DAYS, LiquiditySweepOrderBlockIndiaStrategy,
)


def _base_series(n=90, start_price=100.0, uptrend_pct=0.004):
    """A steady uptrend, flat enough that later rows can be hand-edited to
    engineer a specific candle pattern without disturbing the rolling MA
    much."""
    idx = pd.date_range("2020-01-01", periods=n, freq="D")
    closes = [start_price * (1 + uptrend_pct) ** i for i in range(n)]
    opens = list(closes)
    highs = [c * 1.002 for c in closes]
    lows = [c * 0.998 for c in closes]
    return pd.DataFrame({"Open": opens, "High": highs, "Low": lows, "Close": closes,
                          "Volume": [1000] * n}, index=idx)


def _with_sweep_and_order_block(n=90):
    """Engineers, at the END of an uptrend series:
    -3: a down candle (Close < Open) -- becomes the order block.
    -2: an ordinary up day.
    -1: the liquidity sweep day -- Low dips below the prior-20-day low,
        Close reclaims back above it, and the selection screen passes
        (strong 20-day return + Close above the 50-day MA, both true by
        construction of the underlying uptrend).
    Returns (df, order_block_high, sweep_low).
    """
    df = _base_series(n=n)
    prior_low_est = df["Low"].iloc[-21:-1].min()

    # -3: a clean down candle near the prior swing low (the order block) --
    # anchored to prior_low_est, not the untouched trend level, so the zone
    # sits BELOW where price continues trading after the reclaim (a pullback
    # target, not an already-passed high). High == Open (the candle's own
    # top), so the engineered zone_high below can be compared exactly.
    ob_high = float(prior_low_est) * 1.002
    ob_low = float(prior_low_est) * 0.99
    df.iloc[-3, df.columns.get_loc("Open")] = ob_high
    df.iloc[-3, df.columns.get_loc("High")] = ob_high
    df.iloc[-3, df.columns.get_loc("Low")] = ob_low
    df.iloc[-3, df.columns.get_loc("Close")] = ob_low * 1.002  # Close < Open -> down candle

    # -1: the sweep day -- Open near the low (a gap/dip down), Close reclaiming
    # back above the prior low, i.e. an UP candle (Close > Open) so the sweep
    # day itself never becomes the order block.
    sweep_low = float(prior_low_est) * 0.98
    df.iloc[-1, df.columns.get_loc("Low")] = sweep_low
    df.iloc[-1, df.columns.get_loc("Open")] = sweep_low * 1.002
    df.iloc[-1, df.columns.get_loc("Close")] = float(prior_low_est) * 1.005  # reclaims above prior_low
    df.iloc[-1, df.columns.get_loc("High")] = float(prior_low_est) * 1.012

    return df, ob_high, sweep_low


def _inject_strong_selection(df):
    df = df.copy()
    df["lsob_return_percentile"] = 95.0  # top quintile, comfortably above the 80 threshold
    return df


class TestPrecomputeSweepAndOrderBlock(unittest.TestCase):
    def test_sweep_day_detected_with_order_block_zone(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        df, ob_high, sweep_low = _with_sweep_and_order_block()
        df = _inject_strong_selection(df)
        precomputed = strategy.precompute(df)
        rows = list(precomputed.itertuples(index=False))

        sweep_row = rows[-1]
        self.assertTrue(bool(sweep_row.sweep_day))
        self.assertAlmostEqual(float(sweep_row.zone_high), ob_high, places=6)
        self.assertAlmostEqual(float(sweep_row.sweep_low), sweep_low, places=6)

    def test_no_sweep_when_selection_screen_fails(self):
        """Even with the identical sweep candle pattern, a weak (not top-quintile)
        20-day return must block the sweep from ever being recognized."""
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        df, _, _ = _with_sweep_and_order_block()
        df["lsob_return_percentile"] = 10.0  # far below the 80 threshold
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed["sweep_day"].iloc[-1]))

    def test_no_sweep_when_close_does_not_reclaim(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        df, _, _ = _with_sweep_and_order_block()
        df = _inject_strong_selection(df)
        prior_low_est = df["Low"].iloc[-21:-1].min()
        # Close stays BELOW the prior low -- a breakdown, not a sweep-and-reclaim.
        df.iloc[-1, df.columns.get_loc("Close")] = float(prior_low_est) * 0.97
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed["sweep_day"].iloc[-1]))

    def test_missing_percentile_column_defaults_to_disqualified(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        df, _, _ = _with_sweep_and_order_block()  # no lsob_return_percentile column at all
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed["sweep_day"].iloc[-1]))


class TestEntrySignal(unittest.TestCase):
    def test_no_entry_on_the_sweep_day_itself(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        df, _, _ = _with_sweep_and_order_block()
        df = _inject_strong_selection(df)
        precomputed = strategy.precompute(df)
        sweep_row = list(precomputed.itertuples(index=False))[-1]
        self.assertTrue(bool(sweep_row.sweep_day))
        self.assertIsNone(strategy.entry_signal_at(sweep_row))

    def test_entry_fires_when_price_returns_to_the_zone_within_the_window(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        df, ob_high, sweep_low = _with_sweep_and_order_block()
        df = _inject_strong_selection(df)

        # Append two more days after the sweep: day+1 rallies well clear above
        # the zone (no fill), day+2 pulls back down through the zone's high.
        extra_idx = pd.date_range(df.index[-1] + pd.Timedelta(days=1), periods=2, freq="D")
        extra = pd.DataFrame({
            "Open": [ob_high * 1.06, ob_high * 1.05],
            "High": [ob_high * 1.08, ob_high * 1.06],
            "Low": [ob_high * 1.05, ob_high * 0.995],   # day+2's Low <= zone_high
            "Close": [ob_high * 1.07, ob_high * 1.01],
            "Volume": [1000, 1000],
        }, index=extra_idx)
        df = pd.concat([df, extra])
        df["lsob_return_percentile"] = df["lsob_return_percentile"].fillna(95.0)

        precomputed = strategy.precompute(df)
        rows = list(precomputed.itertuples(index=False))

        day_plus_1 = rows[-2]
        self.assertIsNone(strategy.entry_signal_at(day_plus_1))  # never touched the zone

        day_plus_2 = rows[-1]
        signal = strategy.entry_signal_at(day_plus_2)
        self.assertIsNotNone(signal)
        self.assertEqual(signal.direction, "BUY")
        self.assertAlmostEqual(signal.entry_price, ob_high, places=6)
        self.assertAlmostEqual(signal.stop_loss, sweep_low * (1 - STOP_BUFFER_PCT), places=6)
        self.assertGreater(signal.target_price, signal.entry_price)

    def test_no_entry_once_the_entry_window_has_expired(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        df, ob_high, _ = _with_sweep_and_order_block()
        df = _inject_strong_selection(df)

        # Add ENTRY_WINDOW_TRADING_DAYS + 1 days that never touch the zone
        # (price rallies well clear above it), then a final day whose Low
        # does reach the zone -- by then the pending window has already
        # expired, so no signal should fire.
        n_extra = ENTRY_WINDOW_TRADING_DAYS + 1
        extra_idx = pd.date_range(df.index[-1] + pd.Timedelta(days=1), periods=n_extra, freq="D")
        opens = [ob_high * 1.06] * n_extra
        highs = [ob_high * 1.08] * n_extra
        lows = [ob_high * 1.05] * (n_extra - 1) + [ob_high * 0.99]  # last day dips into the zone
        closes = [ob_high * 1.07] * n_extra
        extra = pd.DataFrame({"Open": opens, "High": highs, "Low": lows, "Close": closes,
                              "Volume": [1000] * n_extra}, index=extra_idx)
        df = pd.concat([df, extra])
        df["lsob_return_percentile"] = df["lsob_return_percentile"].fillna(95.0)

        precomputed = strategy.precompute(df)
        last_row = list(precomputed.itertuples(index=False))[-1]
        self.assertTrue(pd.isna(last_row.zone_high))  # the pending zone has expired
        self.assertIsNone(strategy.entry_signal_at(last_row))

    def test_no_entry_when_no_pending_zone_exists(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        df = _inject_strong_selection(_base_series())
        precomputed = strategy.precompute(df)
        last_row = list(precomputed.itertuples(index=False))[-1]
        self.assertFalse(bool(last_row.sweep_day))
        self.assertIsNone(strategy.entry_signal_at(last_row))

    def test_no_entry_when_target_leaves_no_room(self):
        """If the prior-20-day high sits at or below the entry price and the
        2x-risk fallback also doesn't clear entry, no trade is taken."""
        strategy = LiquiditySweepOrderBlockIndiaStrategy()

        class Row:
            sweep_day = False
            zone_high = 100.0
            sweep_low = 99.0
            sweep_target_high = 100.0  # no room at all above entry
            Low = 99.5
        self.assertIsNone(strategy.entry_signal_at(Row()))


class TestExitSignal(unittest.TestCase):
    def _position(self, entry_date):
        return OpenPosition(symbol="TEST", direction="BUY",
                             units=[PositionUnit(entry_price=100.0, entry_date=entry_date, quantity=10)],
                             stop_loss=92.0)

    def test_fires_at_or_past_the_time_stop_calendar_days(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        entry_date = datetime.date(2024, 1, 1)
        exit_date = entry_date + datetime.timedelta(days=TIME_STOP_CALENDAR_DAYS)

        class Row:
            date = exit_date
            Close = 105.0
        exit_price = strategy.exit_signal_at(Row(), self._position(entry_date))
        self.assertAlmostEqual(exit_price, 105.0)

    def test_no_exit_before_the_time_stop_elapses(self):
        strategy = LiquiditySweepOrderBlockIndiaStrategy()
        entry_date = datetime.date(2024, 1, 1)
        near_date = entry_date + datetime.timedelta(days=TIME_STOP_CALENDAR_DAYS - 1)

        class Row:
            date = near_date
            Close = 105.0
        self.assertIsNone(strategy.exit_signal_at(Row(), self._position(entry_date)))


class TestConstants(unittest.TestCase):
    def test_documented_parameters(self):
        self.assertAlmostEqual(SELECTION_RETURN_PERCENTILE_THRESHOLD, 80.0)
        self.assertEqual(SELECTION_MA_PERIOD, 50)
        self.assertEqual(SWEEP_LOOKBACK_DAYS, 20)
        self.assertEqual(ENTRY_WINDOW_TRADING_DAYS, 5)
        self.assertAlmostEqual(STOP_BUFFER_PCT, 0.003)
        self.assertAlmostEqual(MAX_REWARD_RISK_MULTIPLE, 2.0)
        self.assertEqual(LiquiditySweepOrderBlockIndiaStrategy.max_units, 1)
        self.assertAlmostEqual(LiquiditySweepOrderBlockIndiaStrategy.risk_pct_per_unit, 0.01)
        self.assertEqual(LiquiditySweepOrderBlockIndiaStrategy.min_lookback_days, 52)


class TestPercentileComputation(unittest.TestCase):
    """Covers swing_research/cross_sectional.py's new
    compute_liquidity_sweep_order_block_percentile_ranks()."""

    def test_higher_20_day_return_ranks_higher(self):
        from swing_research.cross_sectional import compute_liquidity_sweep_order_block_percentile_ranks
        n = 60
        idx = pd.date_range("2020-01-01", periods=n, freq="D")

        def make_df(growth_rate):
            closes = [100.0 * (1 + growth_rate) ** i for i in range(n)]
            return pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                                  "Volume": [1000] * n}, index=idx)

        data = {"WINNER": make_df(0.01), "LOSER": make_df(0.0001)}
        result = compute_liquidity_sweep_order_block_percentile_ranks(data)
        self.assertGreater(result["WINNER"].iloc[-1], result["LOSER"].iloc[-1])

    def test_empty_data_returns_empty_dict(self):
        from swing_research.cross_sectional import compute_liquidity_sweep_order_block_percentile_ranks
        self.assertEqual(compute_liquidity_sweep_order_block_percentile_ranks({}), {})

    def test_nan_before_formation_window_is_full(self):
        from swing_research.cross_sectional import compute_liquidity_sweep_order_block_percentile_ranks
        n = 10  # well short of the 20-day formation window
        idx = pd.date_range("2020-01-01", periods=n, freq="D")
        closes = [100.0] * n
        df = pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                            "Volume": [1000] * n}, index=idx)
        result = compute_liquidity_sweep_order_block_percentile_ranks({"ONLY": df})
        self.assertTrue(pd.isna(result["ONLY"].iloc[-1]))


if __name__ == "__main__":
    unittest.main()
