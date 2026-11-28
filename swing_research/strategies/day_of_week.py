"""
Day-of-the-Week (Weekend) Effect -- tests whether NSE stocks' Close-to-
Close returns differ systematically by the weekday on which they land,
long-only, applied to every symbol in the universe uniformly. The second
pure CALENDAR/SEASONALITY mechanism in this program after Turn-of-the-
Month -- no per-symbol ranking criterion at all, since the original
finding is about WHICH DAY a return is earned on, not about selecting
specific stocks.

Source: French, K.R. (1980), "Stock Returns and the Weekend Effect,"
Journal of Financial Economics, Vol. 8, No. 1. French documents that the
average Monday return (Friday Close to Monday Close) is significantly
NEGATIVE, while every other weekday's return is on average positive --
one of the earliest documented market-efficiency anomalies, and, per the
roadmap candidate profile's own evidence_sufficiency_note, "the weakest
evidentiary case in this entire roadmap" (most modern replications find
the effect has largely decayed in liquid markets).

=========================== DOCUMENTED RULES ===========================

- The finding is a return-attribution-by-weekday pattern, computed over
  Close-to-Close returns: return_t = Close_t / Close_{t-1} - 1, attributed
  to the WEEKDAY OF t (the day the return is realized on, i.e. the exit
  day of a 1-trading-day hold from t-1 to t). French's own finding is that
  this return is significantly negative specifically when t is a Monday
  (equivalently: the Friday-Close-to-Monday-Close window), and positive
  on every other weekday on average.

===================== IMPLEMENTATION ASSUMPTIONS =====================
(see swing_research/published_research_analyst.py's DAY_OF_WEEK record
for the full disclosed reasoning behind each)

1. APPLIED PER-SYMBOL, UNIFORMLY, NOT AS A MARKET-INDEX TIMING SIGNAL.
   Same disclosed adaptation as Turn-of-the-Month -- the original paper
   tests the aggregate market (index) return; this platform's Strategy
   interface is per-symbol, so every symbol in the universe qualifies on
   the same calendar day (no ranking at all).
   Estimated impact: DIRECTIONALLY UNKNOWN, same reasoning as Turn-of-
   the-Month's identical adaptation.
2. "AVOID/SHORT-WINDOW AROUND SPECIFIC WEEKDAYS" (the roadmap candidate
   profile's own `direction` field) is implemented as a LONG-ONLY AVOID:
   this strategy enters a 1-trading-day long position at Close on every
   eligible trading day EXCEPT one whose very next trading day is a
   Monday -- i.e. it deliberately never holds a position whose exit lands
   on a Monday, the one day French's own finding says is bad. Checking
   "is the NEXT trading day a Monday" (not "is TODAY a Friday") makes the
   rule holiday-robust: whichever trading day actually precedes a Monday
   in a given week (Friday in the ordinary case, but Thursday if Friday
   is a market holiday) is the one that skips entry, without hard-coding
   weekday==Friday anywhere.
   Estimated impact: this is the central, deliberate test of the
   mechanism (not a simplification) -- a true short of the Monday window
   itself was not implemented because, like every other strategy in this
   program, there is no NSE cash SLB infrastructure here for a genuine
   short; avoiding exposure to the window is the long-only-compatible
   expression of "avoid" from the roadmap's own direction field.
3. DIVERSIFICATION FIX, same mechanism as Turn-of-the-Month's own
   "ATTEMPT 2" (see that strategy's module docstring for the full
   empirical account of why a naive universe-wide signal collapses onto
   the same ~10 alphabetically-early symbols under the shared engine's
   max_units_total=10 cap): a PER-DAY COMBINED RANK of (symbol, calendar
   date) -- see compute_daily_eligibility() below -- re-ranks the eligible
   pool by a deterministic hash of the symbol's own name mixed with that
   specific date, so which symbols are eligible genuinely reshuffles every
   trading day instead of repeating a fixed competitive landscape. Even
   more important here than for Turn-of-the-Month: this signal fires on
   nearly every trading day (not once a month), so an unfixed version
   would have the SAME ~10 symbols trade almost every single day of the
   backtest.
4. HOLDING PERIOD = exactly 1 trading day after entry (computed by ROW
   POSITION, same convention as Turn-of-the-Month/Turn-of-the-Year's own
   row-position exits, not the generic HOLDING_PERIOD_CALENDAR_DAYS
   approximation every longer-hold strategy uses) -- the roadmap candidate
   profile's own holding_days_min=1/holding_days_max=1 and
   typical_holding_period="Single day".
5. PROTECTIVE STOP-LOSS: 8% below entry, same convention as every prior
   strategy. NOT PART OF THE ORIGINAL METHODOLOGY AT ALL -- and, given the
   1-trading-day hold, expected to be a near-total no-op (an 8%
   single-session move is rare), same reasoning as Overnight Return
   Anomaly's identical disclosure.
6. POSITION SIZING: standard risk_pct_per_unit convention (1% of equity
   per unit) -- not documented in the source.
7. min_lookback_days = 1 -- this signal needs essentially no historical
   warm-up (no rolling window of any kind, purely calendar position plus
   the next trading day's own weekday), the same structural situation as
   Turn-of-the-Month.
8. TRANSACTION COSTS (disclosed, not corrected for): the roadmap
   candidate profile's own known_weaknesses flags that this platform's
   backtesting engine does not yet model transaction costs, and that a
   very small per-trade edge (the expected size of this effect, per the
   profile) would very plausibly be erased by them entirely. Not modeled
   here, same as every other strategy in this program.

Entry fires on every trading day whose own next trading day (by row
position, not calendar weekday) is NOT a Monday, restricted to whichever
symbols that day's per-day eligibility ranking selected. Because the hold
is exactly 1 trading day and the shared engine processes exits before
new entries on the same bar, a symbol can exit one day's trade and enter
a fresh one on the very same day it becomes flat again -- consistent with
the roadmap candidate profile's own "Very high (daily)" expected trade
frequency.
"""

import zlib
from typing import Optional

import pandas as pd

from swing_research.base import OpenPosition, Signal, Strategy

HOLD_TRADING_DAYS = 1   # roadmap candidate profile's own holding_days_min=max=1
STOP_LOSS_PCT = 0.08
MONDAY_WEEKDAY = 0      # pandas/datetime convention: Monday == 0

# Disclosed diversification fix (see module docstring, point 3). Same
# magnitude as Turn-of-the-Month's ELIGIBLE_PER_MONTH, chosen for the same
# reasoning: a generous buffer over the shared engine's max_units_total=10
# cap, while being a small enough fraction of the ~457-symbol universe
# (~8.75%) that the top-N-by-hash genuinely reshuffles composition from
# day to day, rather than converging back toward "most of the universe,
# every time." Chosen for this reasoning BEFORE any backtest was run with
# it, not tuned on results.
ELIGIBLE_PER_DAY = 40


def _symbol_day_priority_hash(symbol: str, absolute_day_index: int) -> int:
    """
    Deterministic combined hash of a symbol and an absolute (ordinal)
    calendar-day index, via zlib.crc32 -- same standard, well-distributed,
    reproducible-across-runs stdlib checksum Turn-of-the-Month's own
    _symbol_month_priority_hash() uses, deliberately NOT Python's built-in
    hash() (salted per-process, non-reproducible run-to-run).
    """
    return zlib.crc32(f"{symbol}|{absolute_day_index}".encode())


def compute_daily_eligibility(data: dict, eligible_per_day: int = ELIGIBLE_PER_DAY) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    For every calendar date present anywhere in `data`, ranks every symbol
    that has a bar on that date by _symbol_day_priority_hash(symbol, date)
    and marks the top eligible_per_day as eligible for that date -- a
    genuinely ROTATING front-of-queue whose composition changes every
    trading day (see module docstring's diversification-fix point for why
    this matters even more here than for Turn-of-the-Month, since this
    signal fires on nearly every trading day rather than once a month).

    Returns {symbol: pd.Series of bool, indexed by that symbol's own
    dates} -- True on every day this symbol ranked in the top
    eligible_per_day for that date -- for injection via
    extra_columns_by_symbol (see
    research_director.run_day_of_week_experiment()).
    """
    dates_by_symbol = {}
    symbols_by_date = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        sorted_dates = df.sort_index().index
        dates_by_symbol[symbol] = sorted_dates
        for day in sorted_dates:
            symbols_by_date.setdefault(day, []).append(symbol)

    eligible_dates_by_symbol = {symbol: set() for symbol in dates_by_symbol}
    for day, candidates in symbols_by_date.items():
        absolute_day_index = day.toordinal()
        ranked = sorted(candidates, key=lambda s: _symbol_day_priority_hash(s, absolute_day_index))
        for symbol in ranked[:eligible_per_day]:
            eligible_dates_by_symbol[symbol].add(day)

    result = {}
    for symbol, dates in dates_by_symbol.items():
        eligible_dates = eligible_dates_by_symbol[symbol]
        values = [day in eligible_dates for day in dates]
        result[symbol] = pd.Series(values, index=dates, name="eligible_this_day")
    return result


class DayOfWeekStrategy(Strategy):
    name = "day_of_week"
    max_units = 1
    risk_pct_per_unit = 0.01
    min_lookback_days = 1

    def precompute(self, price_history: pd.DataFrame) -> pd.DataFrame:
        df = price_history.copy()
        df["date"] = df.index.date

        # next_trading_day_is_monday looks at the NEXT ROW's own weekday
        # (shift(-1) pulls the following row's value back to this row),
        # not today's weekday -- see module docstring point 2 for why this
        # is holiday-robust. The very last row has no next row at all
        # (shift(-1) leaves NaN); fillna(False) treats that as "not about
        # to hold into a Monday" -- harmless, since a strategy is free to
        # enter at the dataset's last observed bar, and the backtesting
        # engine's own stop-loss/time-stop handling, not this flag, governs
        # what happens if there is in fact no further data to exit on.
        df["next_trading_day_is_monday"] = (
            df.index.to_series().shift(-1).dt.dayofweek.eq(MONDAY_WEEKDAY).fillna(False)
        )

        # eligible_this_day is injected by the caller (research_director,
        # via simulate_portfolio()'s extra_columns_by_symbol) BEFORE
        # precompute() runs -- see compute_daily_eligibility() above and
        # run_day_of_week_experiment() in research_director.py. If
        # genuinely absent (e.g. a unit test not exercising the
        # eligibility wiring), treat as "not eligible" -- same "absent
        # column means don't qualify" convention as Turn-of-the-Month's
        # own missing-column fallback.
        if "eligible_this_day" not in df.columns:
            df["eligible_this_day"] = False
        df["qualifies_for_entry"] = (
            (~df["next_trading_day_is_monday"]) & df["eligible_this_day"].fillna(False)
        )

        # Exit day = exactly HOLD_TRADING_DAYS trading-day ROWS after a
        # qualifies_for_entry row -- a row-position shift, not a
        # calendar-day approximation, same convention as Turn-of-the-Month
        # and Turn-of-the-Year's own exits. NaN-safe: shift() naturally
        # leaves the last row False (nothing to compare).
        df["is_exit_day"] = df["qualifies_for_entry"].shift(HOLD_TRADING_DAYS).fillna(False)

        return df

    def entry_signal_at(self, row) -> Optional[Signal]:
        if not bool(row.qualifies_for_entry):
            return None
        entry_price = float(row.Close)
        stop_loss = entry_price * (1 - STOP_LOSS_PCT)
        return Signal(
            symbol="", direction="BUY", entry_price=entry_price, stop_loss=stop_loss,
            strategy_name=self.name,
            reason=("Symbol ranked in today's eligible cohort and the next trading day is not a "
                    "Monday -- entering today's Close-to-Close window, avoiding the weekend/Monday "
                    "effect window"),
        )

    def exit_signal_at(self, row, open_position: OpenPosition) -> Optional[float]:
        if bool(row.is_exit_day):
            return float(row.Close)
        return None
