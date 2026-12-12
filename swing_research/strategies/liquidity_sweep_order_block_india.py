"""
Liquidity Sweep + Order Block (Smart Money Concepts) -- a popular
discretionary/practitioner trading method ("ICT"/"Smart Money Concepts"),
written down here as exact daily-bar rules so it can be backtested like
every other candidate in this program. Requested by Suraj 2026-12-12 from
an Instagram reel, "Stock Selection Process with Order Block and
Liquidity" -- NOT a peer-reviewed source; see
swing_research/research_roadmap.py's own CandidateProfile
(key="liquidity_sweep_order_block_india", academic_evidence_score=1) for
the full caveat. The backtest itself is the evidence, not any prior
literature.

===================== DOCUMENTED MECHANISM (candidate profile) =====================
(1) Selection: 20-day return in the top 20% of the universe AND close
    above the 50-day average -- only the STRONGEST stocks are considered.
(2) Liquidity sweep: a day whose LOW breaks below the lowest low of the
    previous 20 days (stops below the swing low are taken out) but which
    CLOSES back above that prior low.
(3) Order block: the last down candle (close < open) on or before the
    sweep day; its high-low range is the zone.
(4) Entry: buy at the zone's high if price trades back into the zone
    within the next 5 trading days (no fill -> no trade).
(5) Stop: just below the sweep day's low.
(6) Target: the highest high of the previous 20 days (the liquidity
    above), or 2x the risk if that is nearer; time stop after 15 trading
    days.

===================== IMPLEMENTATION ASSUMPTIONS (disclosed) =====================
1. SELECTION PERCENTILE: "top 20% of the universe" by 20-day return is
   operationalized as this program's own standard cross-sectional
   percentile-rank convention (see swing_research/cross_sectional.py's
   compute_liquidity_sweep_order_block_percentile_ranks() -- percentile
   >= 80 == top quintile), the same construction every other
   cross-sectional strategy in this program already uses for its own "top
   decile/tercile" language. Estimated impact: MINOR, a direct
   restatement.
2. SELECTION TIMING: the selection filter (top-quintile 20-day return AND
   Close above the 50-day MA) is required to hold ON THE SWEEP DAY
   ITSELF, not on the later entry day -- the profile's own ordering
   ("(1) Selection... (2) Liquidity sweep") reads as "among currently-
   qualifying stocks, watch for a sweep". Estimated impact: MINOR -- a
   genuinely strong stock rarely stops qualifying 1-5 days later anyway.
3. ORDER BLOCK WHEN NONE EXISTS YET: if no down candle has occurred
   anywhere in the symbol's history before a sweep day, there is no order
   block zone, and the setup silently produces no trade (rather than
   inventing a substitute zone). Estimated impact: MINOR -- any stock
   with 50+ days of history has almost certainly printed a down candle.
4. "JUST BELOW" THE SWEEP DAY'S LOW (stop): a fixed STOP_BUFFER_PCT
   (0.3%) below the sweep day's own Low -- the profile's own language
   ("just below") names no precise number, so this program's own
   small-buffer convention (see ma_pullback.py's ATR buffer) is used,
   simplified to a flat percentage since no ATR computation is otherwise
   needed by this strategy. Estimated impact: MINOR.
5. "WITHIN THE NEXT 5 TRADING DAYS" (entry window): implemented via a
   5-trading-day-limited forward-fill of the sweep day's own zone/stop/
   target values (pandas .ffill(limit=5)), with the sweep day itself
   EXCLUDED from firing an entry (a signal needs at least one full day to
   pass before the "pullback" entry can be considered a genuine re-entry
   into the zone, not a same-day coincidence) -- so entry can fire on
   trading days sweep_day+1 through sweep_day+5 inclusive. If a later day
   produces a NEW sweep for the same symbol while an older zone is still
   pending, the newer sweep's zone supersedes the older one (no
   simultaneous multi-zone tracking). Estimated impact: MINOR-to-
   MODERATE, DIRECTIONALLY UNKNOWN -- a reasonable, disclosed reading of
   the profile's own plain-English window.
6. ENTRY FILL: "buy at the zone's high" is read literally -- the signal's
   entry_price is always the order block's own High (a resting buy-limit
   level), triggered the first day the symbol's own Low trades down to or
   through it (Low <= zone_high), with NO price improvement even if the
   day gaps below the zone -- a faithful, literal restatement, not an
   invented improvement. Estimated impact: MINOR, DIRECTIONALLY UNKNOWN
   (this cannot make the modeled fill price better than the published
   rule, only worse on a gap day, which is conservative, not favorable).
7. TARGET CHOICE: "the highest high of the previous 20 days... or 2x the
   risk if that is nearer" is read as target_price = min(prior_20_high,
   entry + 2x risk) -- whichever is NEARER (smaller) to entry wins. If
   prior_20_high is at or below entry (no room), no trade is taken (same
   "no room left to the target" discipline as ma_pullback.py /
   volume_backed_breakout_pool_a.py). Estimated impact: MINOR, a direct
   restatement.
8. TIME STOP: 15 TRADING days is restated as a CALENDAR-day threshold
   (round(15/252*365.25) days) -- same convention, same reasoning, as
   every other single-vintage time-stop strategy in this program (see
   cross_sectional_momentum.py's own HOLDING_PERIOD_CALENDAR_DAYS).
   Target price and stop-loss are both checked MECHANICALLY by the
   engine (Signal.target_price / OpenPosition.stop_loss) before this
   time-stop is ever consulted, matching the profile's own "target, stop
   or 15-day time stop" ordering.
9. POSITION SIZING: reuses this program's standard risk_pct_per_unit
   convention (1% of equity per unit, max_units=1, no pyramiding) -- not
   part of the original Instagram-reel method at all (a discretionary
   method has no documented position-sizing rule), needed for the same
   reason as every other strategy in this program.
"""

from typing import Optional
import pandas as pd

from swing_research.base import OpenPosition, Signal, Strategy

SELECTION_RETURN_PERCENTILE_THRESHOLD = 80.0  # top 20% ("top quintile") of 20-day return
SELECTION_MA_PERIOD = 50
SWEEP_LOOKBACK_DAYS = 20
ENTRY_WINDOW_TRADING_DAYS = 5
STOP_BUFFER_PCT = 0.003
MAX_REWARD_RISK_MULTIPLE = 2.0
TIME_STOP_TRADING_DAYS = 15
TIME_STOP_CALENDAR_DAYS = round(TIME_STOP_TRADING_DAYS / 252 * 365.25)


class LiquiditySweepOrderBlockIndiaStrategy(Strategy):
    name = "liquidity_sweep_order_block_india"
    max_units = 1
    risk_pct_per_unit = 0.01
    min_lookback_days = SELECTION_MA_PERIOD + 2

    def precompute(self, price_history: pd.DataFrame) -> pd.DataFrame:
        df = price_history.copy()

        # lsob_return_percentile is injected by the caller (research_director,
        # via simulate_portfolio()'s extra_columns_by_symbol) BEFORE
        # precompute() runs -- see swing_research/cross_sectional.py's
        # compute_liquidity_sweep_order_block_percentile_ranks(). If genuinely
        # absent (e.g. a unit test not exercising the cross-sectional wiring),
        # treat as "not in the top quintile" rather than crashing -- same
        # convention as cross_sectional_momentum.py.
        if "lsob_return_percentile" not in df.columns:
            df["lsob_return_percentile"] = float("nan")

        df["ma50"] = df["Close"].rolling(SELECTION_MA_PERIOD).mean()
        # Previous N days, excluding today itself -- today's own low/high can
        # never inflate its own sweep/target threshold (same shift(1)-before-
        # rolling() convention as volume_backed_breakout_pool_a.py's prior_high).
        df["prior_low"] = df["Low"].shift(1).rolling(SWEEP_LOOKBACK_DAYS).min()
        df["prior_high"] = df["High"].shift(1).rolling(SWEEP_LOOKBACK_DAYS).max()

        selection_qualifies = (
            (df["lsob_return_percentile"] >= SELECTION_RETURN_PERCENTILE_THRESHOLD)
            & (df["Close"] > df["ma50"])
        )
        sweep_day = (
            selection_qualifies
            & (df["Low"] < df["prior_low"])
            & (df["Close"] > df["prior_low"])
        )

        # The most recent down candle's own High/Low, known as of each day
        # (inclusive of today, if today itself is a down candle) -- a plain
        # forward-fill of "candle, only when down" is exactly "the last down
        # candle on or before this day" (assumption #3: NaN until the first
        # down candle in the symbol's history ever occurs).
        down_candle = df["Close"] < df["Open"]
        order_block_high = df["High"].where(down_candle).ffill()

        # Zone/stop/target values are set ONLY on a sweep day, then kept alive
        # for ENTRY_WINDOW_TRADING_DAYS further rows via a LIMITED forward-fill
        # -- see assumption #5 above for why this is the chosen reading of
        # "within the next 5 trading days".
        df["zone_high"] = order_block_high.where(sweep_day).ffill(limit=ENTRY_WINDOW_TRADING_DAYS)
        df["sweep_low"] = df["Low"].where(sweep_day).ffill(limit=ENTRY_WINDOW_TRADING_DAYS)
        df["sweep_target_high"] = df["prior_high"].where(sweep_day).ffill(limit=ENTRY_WINDOW_TRADING_DAYS)
        df["sweep_day"] = sweep_day.fillna(False)
        df["date"] = df.index.date
        return df

    def entry_signal_at(self, row) -> Optional[Signal]:
        if bool(row.sweep_day):
            return None  # the zone forms today -- entry only on a LATER day (assumption #5)
        if pd.isna(row.zone_high) or pd.isna(row.sweep_low) or pd.isna(row.sweep_target_high):
            return None  # no pending zone active (expired, or none ever formed)
        if not (float(row.Low) <= float(row.zone_high)):
            return None  # price never traded back down into the zone today

        entry_price = float(row.zone_high)
        stop_loss = float(row.sweep_low) * (1 - STOP_BUFFER_PCT)
        if stop_loss >= entry_price:
            return None
        risk = entry_price - stop_loss

        target_price = min(float(row.sweep_target_high), entry_price + MAX_REWARD_RISK_MULTIPLE * risk)
        if target_price <= entry_price:
            return None  # no room left to either target (assumption #7)

        return Signal(
            symbol="", direction="BUY", entry_price=entry_price, stop_loss=stop_loss,
            target_price=target_price,
            # confidence left at its default -- no natural cross-sectional ranking measure exists
            # for this per-symbol pattern signal, same convention as Turtle System 2, MA Pullback
            # and Volume-Backed Breakout.
            strategy_name=self.name,
            reason=(f"Price returned to the order block zone (high {row.zone_high:.2f}) "
                    f"after a liquidity sweep of the prior {SWEEP_LOOKBACK_DAYS}-day low"),
        )

    def exit_signal_at(self, row, open_position: OpenPosition) -> Optional[float]:
        # Target/stop are both engine-mechanical (Signal.target_price /
        # OpenPosition.stop_loss, checked before this is ever called) -- only
        # the 15-trading-day time stop (assumption #8) is this strategy's own
        # signal-based exit rule.
        entry_date = open_position.units[0].entry_date
        if entry_date is not None and (row.date - entry_date).days >= TIME_STOP_CALENDAR_DAYS:
            return float(row.Close)
        return None
