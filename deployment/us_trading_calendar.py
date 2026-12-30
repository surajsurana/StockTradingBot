"""
NYSE/Nasdaq equity trading calendar -- the US-lane counterpart to
deployment/nse_trading_calendar.py, same reason that module exists: the
Earnings Announcement Premium's entries and exits fire on a month's LAST
trading day, which a backtest can read off the next bar but a live run
(where today is always the final bar) cannot -- it has to be told whether
the next weekday is an exchange holiday. Added 2026-12-16 for the US
Earnings Announcement Premium's paper-trading wiring (swing_research/
strategy_catalog.py's PAPER_US_STRATEGIES["us_earnings_announcement_premium"]
) -- the first US-lane strategy that needs this kind of forward knowledge;
no prior US strategy in this lane trades on a month-end-detected final bar.

Holiday list source: NYSE's own published holiday table (nyse.com/trade/
hours-calendars), cross-checked against Kiplinger's 2026 stock-market-
holidays writeup and ICE's "NYSE Group Announces 2026, 2027 and 2028
Holiday and Early Closings Calendar" press release, both read 2026-12-16.
10 full-day closures per year -- early-close (1pm) days are NOT included
here, since this module only answers "is the exchange open at all", same
scope as NSE_TRADING_HOLIDAYS. Where a federal holiday falls on a weekend
it is observed on the nearest weekday (e.g. 2027 Independence Day, a
Sunday, observed Monday July 5) and that OBSERVED date is what's listed --
the weekend date itself is never a trading day anyway so it's omitted, same
convention as nse_trading_calendar.py.

COVERAGE FALLBACK (disclosed, same as NSE's module): a year with no entry
below is handled as weekdays-only, with a printed warning. The failure mode
is benign: if an unlisted holiday falls on a month's last weekday, the real
last trading day goes unrecognised and that month's entry is MISSED (and an
open position exits one month later) -- never a trade on a wrong day. Add
the next year's list once NYSE publishes it.
"""

from datetime import date, timedelta

US_TRADING_HOLIDAYS = {
    2026: {
        date(2026, 1, 1),    # New Year's Day
        date(2026, 1, 19),   # Martin Luther King, Jr. Day
        date(2026, 2, 16),   # Washington's Birthday (Presidents' Day)
        date(2026, 4, 3),    # Good Friday
        date(2026, 5, 25),   # Memorial Day
        date(2026, 6, 19),   # Juneteenth National Independence Day
        date(2026, 7, 3),    # Independence Day (observed -- July 4 is a Saturday)
        date(2026, 9, 7),    # Labor Day
        date(2026, 11, 26),  # Thanksgiving Day
        date(2026, 12, 25),  # Christmas Day
    },
    2027: {
        date(2027, 1, 1),    # New Year's Day
        date(2027, 1, 18),   # Martin Luther King, Jr. Day
        date(2027, 2, 15),   # Washington's Birthday (Presidents' Day)
        date(2027, 3, 26),   # Good Friday
        date(2027, 5, 31),   # Memorial Day
        date(2027, 6, 18),   # Juneteenth National Independence Day (observed -- June 19 is a Saturday)
        date(2027, 7, 5),    # Independence Day (observed -- July 4 is a Sunday)
        date(2027, 9, 6),    # Labor Day
        date(2027, 11, 25),  # Thanksgiving Day
        date(2027, 12, 24),  # Christmas Day (observed -- December 25 is a Saturday)
    },
}

_warned_years = set()


def has_holiday_coverage(year: int) -> bool:
    return year in US_TRADING_HOLIDAYS


def is_trading_day(d: date) -> bool:
    if d.weekday() >= 5:
        return False
    if not has_holiday_coverage(d.year):
        if d.year not in _warned_years:
            _warned_years.add(d.year)
            print(f"WARNING: no NYSE holiday list for {d.year} in deployment/us_trading_calendar.py -- "
                  f"treating every weekday as a trading day until it is added.")
        return True
    return d not in US_TRADING_HOLIDAYS[d.year]


def next_trading_day(d: date) -> date:
    candidate = d + timedelta(days=1)
    while not is_trading_day(candidate):
        candidate += timedelta(days=1)
    return candidate


def is_last_trading_day_of_month(d: date) -> bool:
    """True if no further trading day falls in d's calendar month. Does
    not check that d itself is a trading day -- the caller only ever asks
    about a day it has a completed candle for."""
    return next_trading_day(d).month != d.month
