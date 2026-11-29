"""
Unit tests for swing_research/strategies/day_of_week.py -- the
next-trading-day-is-Monday skip-entry check, the row-position-based
1-trading-day exit, the per-day combined-rank diversification fix, and
the absence of any percentile/state-transition machinery (this signal has
none). Run with:

    python test_day_of_week.py
"""

import unittest

import pandas as pd

from swing_research.base import OpenPosition, PositionUnit
from swing_research.strategies.day_of_week import (
    ELIGIBLE_PER_DAY, HOLD_TRADING_DAYS, STOP_LOSS_PCT,
    DayOfWeekStrategy, _symbol_day_priority_hash, compute_daily_eligibility,
)


def _steady_series(n=70, start_price=100.0, eligible=True):
    # 2024-01-01 is a Monday, so pd.bdate_range's ordinary Mon-Fri cadence
    # gives an unambiguous, holiday-free weekday pattern to test against.
    idx = pd.bdate_range("2024-01-01", periods=n)
    closes = [start_price] * n
    df = pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                        "Volume": [1000] * n}, index=idx)
    df["eligible_this_day"] = eligible
    return df


def _dummy_position():
    return OpenPosition(symbol="TEST", direction="BUY",
                         units=[PositionUnit(entry_price=100.0, entry_date=None, quantity=10)],
                         stop_loss=92.0)


class TestSymbolDayPriorityHash(unittest.TestCase):
    def test_deterministic_and_stable_across_calls(self):
        self.assertEqual(_symbol_day_priority_hash("RELIANCE.NS", 738886),
                          _symbol_day_priority_hash("RELIANCE.NS", 738886))

    def test_varies_by_day_for_the_same_symbol(self):
        hashes = {_symbol_day_priority_hash("RELIANCE.NS", d) for d in range(738886, 738898)}
        self.assertGreater(len(hashes), 1)

    def test_varies_by_symbol_for_the_same_day(self):
        hashes = {_symbol_day_priority_hash(s, 738886) for s in ["RELIANCE.NS", "TCS.NS", "INFY.NS", "ITC.NS"]}
        self.assertGreater(len(hashes), 1)


class TestComputeDailyEligibility(unittest.TestCase):
    def _synthetic_universe(self, n_symbols=50, n_days=60):
        idx = pd.bdate_range("2024-01-01", periods=n_days)
        closes = [100.0] * n_days
        data = {}
        for i in range(n_symbols):
            data[f"SYM{i}.NS"] = pd.DataFrame(
                {"Open": closes, "High": closes, "Low": closes, "Close": closes, "Volume": [1000] * n_days},
                index=idx,
            )
        return data

    def test_exactly_eligible_per_day_symbols_are_eligible_each_day(self):
        data = self._synthetic_universe(n_symbols=50)
        eligibility = compute_daily_eligibility(data, eligible_per_day=10)
        first_day = list(eligibility.values())[0].index[0]
        count = sum(1 for series in eligibility.values() if bool(series.loc[first_day]))
        self.assertEqual(count, 10)

    def test_a_symbols_eligibility_varies_across_days(self):
        data = self._synthetic_universe(n_symbols=50)
        eligibility = compute_daily_eligibility(data, eligible_per_day=10)
        series = eligibility["SYM0.NS"]
        # With only 10/50 eligible each day, a single symbol should not be
        # eligible on EVERY day across a ~60-trading-day synthetic window.
        self.assertFalse(series.all())

    def test_empty_data_returns_empty_dict(self):
        self.assertEqual(compute_daily_eligibility({}), {})


class TestPrecompute(unittest.TestCase):
    def test_friday_before_an_ordinary_monday_is_flagged(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        precomputed = strategy.precompute(df)
        # 2024-01-05 is a Friday, 2024-01-08 (its next business day) is a Monday.
        self.assertTrue(bool(precomputed.loc[pd.Timestamp("2024-01-05"), "next_trading_day_is_monday"]))

    def test_thursday_is_not_flagged(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed.loc[pd.Timestamp("2024-01-04"), "next_trading_day_is_monday"]))

    def test_monday_itself_is_not_flagged(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed.loc[pd.Timestamp("2024-01-08"), "next_trading_day_is_monday"]))

    def test_eligible_non_friday_day_qualifies(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series(eligible=True)
        precomputed = strategy.precompute(df)
        self.assertTrue(bool(precomputed.loc[pd.Timestamp("2024-01-04"), "qualifies_for_entry"]))

    def test_eligible_friday_does_not_qualify(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series(eligible=True)
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed.loc[pd.Timestamp("2024-01-05"), "qualifies_for_entry"]))

    def test_ineligible_non_friday_day_does_not_qualify(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series(eligible=False)
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed.loc[pd.Timestamp("2024-01-04"), "qualifies_for_entry"]))

    def test_missing_eligibility_column_defaults_to_disqualified(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        df = df.drop(columns=["eligible_this_day"])
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed.loc[pd.Timestamp("2024-01-04"), "qualifies_for_entry"]))

    def test_exit_day_is_exactly_hold_trading_days_after_entry_day(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        precomputed = strategy.precompute(df)
        entry_pos = precomputed.index.get_loc(pd.Timestamp("2024-01-04"))
        expected_exit_date = precomputed.index[entry_pos + HOLD_TRADING_DAYS]
        self.assertTrue(bool(precomputed.loc[expected_exit_date, "is_exit_day"]))

    def test_monday_is_never_an_exit_day(self):
        # is_exit_day on Monday depends on whether the PRECEDING trading day
        # (Friday) qualified for entry -- and Friday never qualifies (its own
        # next trading day is always a Monday), so Monday can never be an
        # exit day regardless of eligibility.
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        precomputed = strategy.precompute(df)
        self.assertFalse(bool(precomputed.loc[pd.Timestamp("2024-01-08"), "is_exit_day"]))


class TestEntrySignal(unittest.TestCase):
    def test_fires_on_an_eligible_non_friday_day(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series(eligible=True)
        precomputed = strategy.precompute(df)
        row = precomputed.loc[[pd.Timestamp("2024-01-04")]].itertuples(index=False)
        signal = strategy.entry_signal_at(next(row))
        self.assertIsNotNone(signal)
        self.assertEqual(signal.direction, "BUY")
        self.assertAlmostEqual(signal.stop_loss, signal.entry_price * (1 - STOP_LOSS_PCT))

    def test_no_signal_on_friday_even_when_eligible(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series(eligible=True)
        precomputed = strategy.precompute(df)
        row = precomputed.loc[[pd.Timestamp("2024-01-05")]].itertuples(index=False)
        self.assertIsNone(strategy.entry_signal_at(next(row)))

    def test_no_signal_when_not_eligible(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series(eligible=False)
        precomputed = strategy.precompute(df)
        row = precomputed.loc[[pd.Timestamp("2024-01-04")]].itertuples(index=False)
        self.assertIsNone(strategy.entry_signal_at(next(row)))


class TestExitSignal(unittest.TestCase):
    def test_fires_on_the_exit_day(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        precomputed = strategy.precompute(df)
        entry_pos = precomputed.index.get_loc(pd.Timestamp("2024-01-04"))
        exit_date = precomputed.index[entry_pos + HOLD_TRADING_DAYS]
        row = next(precomputed.loc[[exit_date]].itertuples(index=False))
        exit_price = strategy.exit_signal_at(row, _dummy_position())
        self.assertAlmostEqual(exit_price, float(row.Close))

    def test_no_exit_on_a_monday(self):
        # Same reasoning as TestPrecompute.test_monday_is_never_an_exit_day:
        # Friday (the preceding trading day) never qualifies for entry, so a
        # Monday is never flagged as an exit day.
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        precomputed = strategy.precompute(df)
        row = next(precomputed.loc[[pd.Timestamp("2024-01-08")]].itertuples(index=False))
        self.assertIsNone(strategy.exit_signal_at(row, _dummy_position()))

    def test_no_exit_the_day_after_the_exit_day(self):
        strategy = DayOfWeekStrategy()
        df = _steady_series()
        precomputed = strategy.precompute(df)
        entry_pos = precomputed.index.get_loc(pd.Timestamp("2024-01-04"))
        day_after_exit = precomputed.index[entry_pos + HOLD_TRADING_DAYS + 1]
        row = next(precomputed.loc[[day_after_exit]].itertuples(index=False))
        self.assertIsNone(strategy.exit_signal_at(row, _dummy_position()))


class TestConstants(unittest.TestCase):
    def test_documented_parameters_match_the_approved_plan(self):
        self.assertEqual(HOLD_TRADING_DAYS, 1)
        self.assertAlmostEqual(STOP_LOSS_PCT, 0.08)
        self.assertEqual(ELIGIBLE_PER_DAY, 40)
        self.assertEqual(DayOfWeekStrategy.max_units, 1)
        self.assertAlmostEqual(DayOfWeekStrategy.risk_pct_per_unit, 0.01)
        self.assertEqual(DayOfWeekStrategy.min_lookback_days, 1)


if __name__ == "__main__":
    unittest.main()
