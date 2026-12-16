"""
Unit tests for swing_research/research_director.py's
run_earnings_announcement_premium_us_experiment() -- the US-market port of
the India earnings_announcement_premium strategy (us_earnings_announcement_premium).

The Strategy class itself (EarningsAnnouncementPremiumStrategy) and the
feature pipeline (swing_research/announcement_features.py) are unmodified
and already covered by test_earnings_announcement_premium.py's hand-built
fixtures -- these tests instead cover the two things genuinely new here:
(1) that the US wrapper wires the EXACT SAME class and feature pipeline to
the US published-strategy record, the same way
run_turn_of_month_us_experiment() et al. wire their own strategies, and
(2) that the PAPER_US_STRATEGIES entry uses the same class and the same
injected calendar convention as the India paper entry, just against
deployment/us_trading_calendar.py instead of deployment/nse_trading_calendar.py.
No network calls -- announcement_dates_by_symbol is always injected directly.
"""

import datetime
import unittest
from unittest.mock import patch

import pandas as pd

from swing_research.published_research_analyst import EARNINGS_ANNOUNCEMENT_PREMIUM_US
from swing_research.research_director import run_earnings_announcement_premium_us_experiment
from swing_research.strategies.earnings_announcement_premium import EarningsAnnouncementPremiumStrategy


def _bdays(start, end, volume=100):
    idx = pd.bdate_range(start, end)
    closes = [100.0 + i * 0.01 for i in range(len(idx))]
    return pd.DataFrame({"Open": closes, "High": closes, "Low": closes, "Close": closes,
                          "Volume": [volume] * len(idx)}, index=idx)


class TestRunEarningsAnnouncementPremiumUsExperiment(unittest.TestCase):
    def test_wires_the_unmodified_india_strategy_and_the_us_published_record(self):
        data = {"AAPL": _bdays("2020-01-02", "2024-03-28"), "MSFT": _bdays("2020-01-02", "2024-03-28", volume=200)}
        captured = {}

        def fake_generic(strategy, published, data_, start_date, end_date, starting_capital,
                          n_walk_forward_windows, extra_columns_by_symbol=None, **kwargs):
            captured["strategy"] = strategy
            captured["published"] = published
            captured["extra_columns_by_symbol"] = extra_columns_by_symbol
            captured["extra_parameters"] = kwargs.get("extra_parameters")
            return "EXP-999"

        with patch("swing_research.research_director.run_generic_swing_experiment", fake_generic):
            exp_id = run_earnings_announcement_premium_us_experiment(
                data=data, start_date=min(df.index.date.min() for df in data.values()),
                end_date=max(df.index.date.max() for df in data.values()),
                announcement_dates_by_symbol={"AAPL": [datetime.date(2023, 7, 15)]},
            )

        self.assertEqual(exp_id, "EXP-999")
        self.assertIsInstance(captured["strategy"], EarningsAnnouncementPremiumStrategy)
        self.assertIs(captured["published"], EARNINGS_ANNOUNCEMENT_PREMIUM_US)

    def test_the_extra_columns_are_the_real_feature_pipeline_with_the_injected_dates(self):
        # No network call: announcement_dates_by_symbol is passed directly, same as the India
        # wrapper's own test for get_announcement_date_history-free operation.
        data = {"AAPL": _bdays("2020-01-02", "2024-03-28")}
        captured = {}

        def fake_generic(strategy, published, data_, start_date, end_date, starting_capital,
                          n_walk_forward_windows, extra_columns_by_symbol=None, **kwargs):
            captured["extra_columns_by_symbol"] = extra_columns_by_symbol
            return "EXP-998"

        with patch("swing_research.research_director.run_generic_swing_experiment", fake_generic):
            run_earnings_announcement_premium_us_experiment(
                data=data, start_date=data["AAPL"].index.date.min(), end_date=data["AAPL"].index.date.max(),
                announcement_dates_by_symbol={"AAPL": [datetime.date(2023, 7, 15), datetime.date(2022, 7, 15),
                                                       datetime.date(2021, 7, 15), datetime.date(2020, 7, 15)]},
            )

        cols = captured["extra_columns_by_symbol"]
        self.assertEqual(set(cols), {"AAPL"})
        df = cols["AAPL"]
        for column in ("expected_announcer_next_month", "announcements_prior_12m", "volume_concentration_ratio"):
            self.assertIn(column, df.columns)
        # The July 2023 announcement makes AAPL an expected announcer for July 2024 from
        # end-June 2024 onward -- the series doesn't reach that far, but the June 2023 end-of-month
        # flag (expecting a July 2023 repeat, which this fixture's data doesn't cover) stays False,
        # confirming the real function ran rather than a stub always returning True.
        self.assertFalse(bool(df.loc["2020-06-30", "expected_announcer_next_month"]))

    def test_extra_parameters_match_the_documented_rules(self):
        data = {"AAPL": _bdays("2020-01-02", "2024-03-28")}
        captured = {}

        def fake_generic(strategy, published, data_, start_date, end_date, starting_capital,
                          n_walk_forward_windows, extra_columns_by_symbol=None, **kwargs):
            captured["extra_parameters"] = kwargs.get("extra_parameters")
            return "EXP-997"

        with patch("swing_research.research_director.run_generic_swing_experiment", fake_generic):
            run_earnings_announcement_premium_us_experiment(
                data=data, start_date=data["AAPL"].index.date.min(), end_date=data["AAPL"].index.date.max(),
                announcement_dates_by_symbol={},
            )

        params = captured["extra_parameters"]
        self.assertAlmostEqual(params["eap_stop_loss_pct"], 0.08)
        self.assertEqual(params["eap_required_prior_year_announcements"], 4)
        self.assertTrue(params["eap_long_only"])
        self.assertEqual(params["eap_market"], "US")
        self.assertEqual(params["eap_announcement_history_coverage"], "0/1")


class TestUsEarningsAnnouncementPremiumPaperWiring(unittest.TestCase):
    """us_earnings_announcement_premium's PAPER_US_STRATEGIES entry must use the SAME Strategy
    class and the SAME feature pipeline the research wrapper above passes to the backtest --
    paper must trade exactly what was tested -- with the US holiday calendar
    (deployment/us_trading_calendar.py) in place of NSE's, the only live-construction input that
    is market-specific (see the India paper entry's own comment in strategy_catalog.py)."""

    def test_paper_entry_uses_the_same_strategy_class_and_the_us_calendar(self):
        from deployment.us_trading_calendar import is_last_trading_day_of_month
        from swing_research.strategy_catalog import PAPER_US_STRATEGIES

        self.assertIn("us_earnings_announcement_premium", PAPER_US_STRATEGIES)
        factory, extra_fn = PAPER_US_STRATEGIES["us_earnings_announcement_premium"]
        strategy = factory()
        self.assertIsInstance(strategy, EarningsAnnouncementPremiumStrategy)
        self.assertIs(strategy.is_last_trading_day_fn, is_last_trading_day_of_month)

    def test_paper_entry_extra_columns_are_the_real_feature_pipeline(self):
        from swing_research.strategy_catalog import PAPER_US_STRATEGIES

        _, extra_fn = PAPER_US_STRATEGIES["us_earnings_announcement_premium"]
        data = {"AAPL": _bdays("2020-01-02", "2020-03-31")}
        with patch("data.fetch_earnings_calendar.get_announcement_date_history", return_value={}):
            cols = extra_fn(data)
        self.assertEqual(set(cols), {"AAPL"})
        for column in ("expected_announcer_next_month", "announcements_prior_12m", "volume_concentration_ratio"):
            self.assertIn(column, cols["AAPL"].columns)


if __name__ == "__main__":
    unittest.main()
