"""
Unit tests for deployment/us_trading_calendar.py. Run with:

    python test_us_trading_calendar.py
"""

import unittest
from datetime import date
from unittest.mock import patch

from deployment.us_trading_calendar import (
    US_TRADING_HOLIDAYS, has_holiday_coverage, is_last_trading_day_of_month, is_trading_day, next_trading_day,
)


class TestTradingDay(unittest.TestCase):
    def test_weekends_and_listed_holidays_are_not_trading_days(self):
        self.assertFalse(is_trading_day(date(2026, 11, 7)))    # Saturday
        self.assertFalse(is_trading_day(date(2026, 11, 8)))    # Sunday
        self.assertFalse(is_trading_day(date(2026, 11, 26)))   # Thanksgiving
        self.assertTrue(is_trading_day(date(2026, 11, 27)))

    def test_next_trading_day_skips_weekend_and_holiday_runs(self):
        self.assertEqual(next_trading_day(date(2026, 11, 25)), date(2026, 11, 27))   # Wed -> Thanksgiving Thu -> Fri
        self.assertEqual(next_trading_day(date(2026, 12, 24)), date(2026, 12, 28))   # Christmas Fri + weekend

    def test_2026_list_has_ten_weekday_holidays(self):
        self.assertEqual(len(US_TRADING_HOLIDAYS[2026]), 10)
        self.assertTrue(all(d.weekday() < 5 for d in US_TRADING_HOLIDAYS[2026]))


class TestLastTradingDayOfMonth(unittest.TestCase):
    def test_plain_month_end(self):
        self.assertTrue(is_last_trading_day_of_month(date(2026, 9, 30)))    # Wednesday
        self.assertFalse(is_last_trading_day_of_month(date(2026, 9, 29)))

    def test_month_end_on_a_weekend_moves_to_the_friday(self):
        self.assertTrue(is_last_trading_day_of_month(date(2026, 10, 30)))   # Oct 31 is a Saturday
        self.assertFalse(is_last_trading_day_of_month(date(2026, 10, 29)))

    def test_month_end_holiday_moves_to_the_previous_trading_day(self):
        # Neither 2026 nor 2027's real NYSE holidays fall on a month's actual last calendar day,
        # so this patches in a synthetic one to exercise that branch directly: Sep 30, 2099 (a
        # Wednesday) made a holiday -> Sep 29 becomes the month's last trading day.
        with patch.dict(US_TRADING_HOLIDAYS, {2099: {date(2099, 9, 30)}}):
            self.assertTrue(is_last_trading_day_of_month(date(2099, 9, 29)))
            self.assertFalse(is_last_trading_day_of_month(date(2099, 9, 28)))

    def test_uncovered_year_falls_back_to_weekdays_only(self):
        self.assertFalse(has_holiday_coverage(2031))
        self.assertTrue(is_last_trading_day_of_month(date(2031, 1, 31)))    # a Friday
        self.assertFalse(is_last_trading_day_of_month(date(2031, 1, 30)))


if __name__ == "__main__":
    unittest.main()
