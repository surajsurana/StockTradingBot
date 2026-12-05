"""
Unit tests for swing_research/strategies/volume_weighted_momentum_india.py --
hand-constructed synthetic series exercising the joint momentum-top-decile
AND volume-bottom-tercile qualification, the state-transition entry
trigger, the 63-trading-day (calendar-day-equivalent) time-stop exit, no
percentile-based early exit, and the two-column cross-sectional
computation in swing_research/cross_sectional.py. Run with:

    python test_volume_weighted_momentum_india.py
"""

import datetime
import unittest

import pandas as pd

from swing_research.base import OpenPosition, PositionUnit
from swing_research.strategies.volume_weighted_momentum_india import (
    HOLDING_PERIOD_CALENDAR_DAYS, LOW_VOLUME_PERCENTILE_THRESHOLD,
    MOMENTUM_PERCENTILE_THRESHOLD, STOP_LOSS_PCT,
    VolumeWeightedMomentumIndiaStrategy,
)


def _steady_series(n=270, start_price=100.0):
    idx = pd.date_range("2020-01-01", periods=n, freq="D")
    closes = [start_price * (1 + 0.001) ** i for i in range(n)]
    return pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                          "Volume": [1000] * n}, index=idx)


class TestPrecompute(unittest.TestCase):
    def test_qualifies_when_both_legs_cross_their_thresholds(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series()
        df["vwm_momentum_percentile"] = 95.0   # top decile
        df["vwm_volume_percentile"] = 20.0     # bottom tercile
        precomputed = strategy.precompute(df)
        self.assertTrue(bool(precomputed["qualifies"].iloc[-1]))

    def test_does_not_qualify_when_momentum_leg_fails(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series()
        df["vwm_momentum_percentile"] = 50.0   # below the top-decile cutoff
        df["vwm_volume_percentile"] = 20.0     # bottom tercile
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed["qualifies"].iloc[-1]))

    def test_does_not_qualify_when_volume_leg_fails(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series()
        df["vwm_momentum_percentile"] = 95.0   # top decile
        df["vwm_volume_percentile"] = 80.0     # high volume, fails the low-volume screen
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed["qualifies"].iloc[-1]))

    def test_missing_percentile_columns_default_to_disqualified(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series()  # no vwm_*_percentile columns at all
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed["qualifies"].iloc[-1]))

    def test_exactly_at_both_thresholds_qualifies(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series()
        df["vwm_momentum_percentile"] = MOMENTUM_PERCENTILE_THRESHOLD
        df["vwm_volume_percentile"] = LOW_VOLUME_PERCENTILE_THRESHOLD
        precomputed = strategy.precompute(df)
        self.assertTrue(bool(precomputed["qualifies"].iloc[-1]))


class TestEntrySignal(unittest.TestCase):
    def test_fires_only_on_the_joint_qualification_transition_day(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series()
        df["vwm_momentum_percentile"] = 95.0
        df["vwm_volume_percentile"] = 20.0
        precomputed = strategy.precompute(df)
        rows = list(precomputed.itertuples(index=False))

        pre_row = rows[-2]._replace(qualifies=False, qualifies_prev=False)
        self.assertIsNone(strategy.entry_signal_at(pre_row))

        transition_row = rows[-1]._replace(qualifies=True, qualifies_prev=False)
        signal = strategy.entry_signal_at(transition_row)
        self.assertIsNotNone(signal)
        self.assertEqual(signal.direction, "BUY")
        self.assertAlmostEqual(signal.stop_loss, signal.entry_price * (1 - STOP_LOSS_PCT))

    def test_no_signal_if_already_jointly_qualifying_yesterday(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series()
        df["vwm_momentum_percentile"] = 95.0
        df["vwm_volume_percentile"] = 20.0
        precomputed = strategy.precompute(df)
        row = list(precomputed.itertuples(index=False))[-1]._replace(qualifies=True, qualifies_prev=True)
        self.assertIsNone(strategy.entry_signal_at(row))

    def test_no_signal_when_only_one_leg_transitions(self):
        """Momentum alone crossing its threshold must not fire a signal -- both legs
        must be true on the SAME day (the joint-screen distinction from a single-leg
        momentum strategy like cross_sectional_momentum.py)."""
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series()
        df["vwm_momentum_percentile"] = 95.0
        df["vwm_volume_percentile"] = 80.0  # high volume -- fails the low-volume screen
        precomputed = strategy.precompute(df)
        row = list(precomputed.itertuples(index=False))[-1]._replace(qualifies=False, qualifies_prev=False)
        self.assertIsNone(strategy.entry_signal_at(row))

    def test_no_signal_when_indicators_not_yet_available(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        df = _steady_series(n=30)  # far short of the 126-day min_lookback_days
        df["vwm_momentum_percentile"] = 95.0
        df["vwm_volume_percentile"] = 20.0
        precomputed = strategy.precompute(df)
        last_row = list(precomputed.itertuples(index=False))[-1]
        self.assertIsNone(strategy.entry_signal_at(last_row))


class TestExitSignal(unittest.TestCase):
    def _position(self, entry_date):
        return OpenPosition(symbol="TEST", direction="BUY",
                             units=[PositionUnit(entry_price=100.0, entry_date=entry_date, quantity=10)],
                             stop_loss=92.0)

    def test_fires_at_or_past_the_holding_period_calendar_days(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        entry_date = datetime.date(2024, 1, 1)
        exit_date = entry_date + datetime.timedelta(days=HOLDING_PERIOD_CALENDAR_DAYS)

        class Row:
            date = exit_date
            Close = 105.0
        exit_price = strategy.exit_signal_at(Row(), self._position(entry_date))
        self.assertAlmostEqual(exit_price, 105.0)

    def test_no_exit_before_the_holding_period_elapses(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        entry_date = datetime.date(2024, 1, 1)
        near_date = entry_date + datetime.timedelta(days=HOLDING_PERIOD_CALENDAR_DAYS - 1)

        class Row:
            date = near_date
            Close = 105.0
        self.assertIsNone(strategy.exit_signal_at(Row(), self._position(entry_date)))

    def test_no_percentile_based_early_exit_exists(self):
        strategy = VolumeWeightedMomentumIndiaStrategy()
        entry_date = datetime.date(2024, 1, 1)
        near_date = entry_date + datetime.timedelta(days=5)

        class Row:
            date = near_date
            Close = 150.0
            vwm_momentum_percentile = 1.0  # now firmly disqualified -- should NOT trigger an exit
            vwm_volume_percentile = 99.0
        self.assertIsNone(strategy.exit_signal_at(Row(), self._position(entry_date)))


class TestConstants(unittest.TestCase):
    def test_documented_parameters_match_the_approved_plan(self):
        self.assertAlmostEqual(MOMENTUM_PERCENTILE_THRESHOLD, 90.0)
        self.assertAlmostEqual(LOW_VOLUME_PERCENTILE_THRESHOLD, 30.0)
        self.assertAlmostEqual(STOP_LOSS_PCT, 0.08)
        self.assertEqual(VolumeWeightedMomentumIndiaStrategy.max_units, 1)
        self.assertAlmostEqual(VolumeWeightedMomentumIndiaStrategy.risk_pct_per_unit, 0.01)
        self.assertEqual(VolumeWeightedMomentumIndiaStrategy.min_lookback_days, 126)


class TestVolumeWeightedMomentumScoreComputation(unittest.TestCase):
    """Covers swing_research/cross_sectional.py's new
    compute_volume_weighted_momentum_percentile_ranks()."""

    def test_returns_a_dataframe_with_both_percentile_columns(self):
        from swing_research.cross_sectional import compute_volume_weighted_momentum_percentile_ranks
        n = 270
        idx = pd.date_range("2020-01-01", periods=n, freq="D")
        closes = [100.0 * (1 + 0.002) ** i for i in range(n)]
        df = pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                            "Volume": [1000] * n}, index=idx)
        result = compute_volume_weighted_momentum_percentile_ranks({"ONLY": df})
        self.assertIn("ONLY", result)
        self.assertIsInstance(result["ONLY"], pd.DataFrame)
        self.assertEqual(set(result["ONLY"].columns), {"vwm_momentum_percentile", "vwm_volume_percentile"})

    def test_momentum_percentile_ranks_higher_formation_return_higher(self):
        from swing_research.cross_sectional import compute_volume_weighted_momentum_percentile_ranks
        n = 270
        idx = pd.date_range("2020-01-01", periods=n, freq="D")

        def make_df(growth_rate, volume=1000):
            closes = [100.0 * (1 + growth_rate) ** i for i in range(n)]
            return pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                                  "Volume": [volume] * n}, index=idx)

        data = {"WINNER": make_df(0.003), "LOSER": make_df(0.0001)}
        result = compute_volume_weighted_momentum_percentile_ranks(data)
        self.assertGreater(
            result["WINNER"]["vwm_momentum_percentile"].iloc[-1],
            result["LOSER"]["vwm_momentum_percentile"].iloc[-1],
        )

    def test_volume_percentile_ranks_higher_average_volume_higher(self):
        from swing_research.cross_sectional import compute_volume_weighted_momentum_percentile_ranks
        n = 270
        idx = pd.date_range("2020-01-01", periods=n, freq="D")

        def make_df(volume):
            closes = [100.0] * n
            return pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                                  "Volume": [volume] * n}, index=idx)

        data = {"HIGH_VOL": make_df(50000), "LOW_VOL": make_df(500)}
        result = compute_volume_weighted_momentum_percentile_ranks(data)
        self.assertGreater(
            result["HIGH_VOL"]["vwm_volume_percentile"].iloc[-1],
            result["LOW_VOL"]["vwm_volume_percentile"].iloc[-1],
        )

    def test_empty_data_returns_empty_dict(self):
        from swing_research.cross_sectional import compute_volume_weighted_momentum_percentile_ranks
        self.assertEqual(compute_volume_weighted_momentum_percentile_ranks({}), {})

    def test_nan_before_formation_window_is_full(self):
        from swing_research.cross_sectional import compute_volume_weighted_momentum_percentile_ranks
        n = 60  # well short of the 126-day formation window
        idx = pd.date_range("2020-01-01", periods=n, freq="D")
        closes = [100.0] * n
        df = pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                            "Volume": [1000] * n}, index=idx)
        result = compute_volume_weighted_momentum_percentile_ranks({"ONLY": df})
        self.assertTrue(pd.isna(result["ONLY"]["vwm_momentum_percentile"].iloc[-1]))
        self.assertTrue(pd.isna(result["ONLY"]["vwm_volume_percentile"].iloc[-1]))


if __name__ == "__main__":
    unittest.main()
