"""
Volume-Weighted Momentum (India) -- tests whether past-return momentum
winners that ALSO trade at persistently LOW volume (relative to the rest
of the universe) show stronger, more reliable continuation than a
price-only momentum screen.

Source: Maheshwari, S. and Dhankar, R.S. (2017), "Profitability of
Volume-based Momentum and Contrarian Strategies in the Indian Stock
Market," SAGE journal (verified real via WebSearch 2026-08-15; see
research_roadmap.py's volume_weighted_momentum_india CandidateProfile).

Mechanism: forms momentum/contrarian portfolios using TRADING VOLUME as a
screen alongside past return, rather than a pure price-return formation
score -- a genuinely distinct signal CONSTRUCTION from every price-only
momentum/reversal strategy already in this program (cross_sectional_momentum,
short_term_reversal, industry_momentum), even though the broad economic
story (continuation/reversal) is related.

=========================== DOCUMENTED RULES ===========================

- The candidate profile's own mechanism field: "Forms momentum/contrarian
  portfolios using TRADING VOLUME as a screen or weighting input
  alongside past return, rather than a pure price-return formation
  score."
- direction: "Long-short in the original; long-only here, same disclosed
  reduction" (research_roadmap.py).
- typical_holding_period: "Not independently re-confirmed here (would
  need the full paper); assumed comparable to other Indian momentum
  studies (months, not years)" -- holding_days_min=30, holding_days_max=180.
- expected_trade_frequency: "Moderate".
- data_requirements: ["daily_ohlcv_history"] only -- no shares-outstanding
  series, unlike a true share-turnover sort.
- known_weaknesses (verbatim, research_roadmap.py): "the exact
  volume-weighting formula was not independently re-verified here beyond
  the paper's existence and abstract-level description -- would need the
  full paper before implementation." This is the single largest gap this
  implementation has to bridge with a disclosed, reasoned substitute (see
  below), not an invented refinement to make the strategy perform better.

===================== IMPLEMENTATION ASSUMPTIONS =====================
(new strategy, unresearched roadmap candidate, implemented per the
standing weekly research-queue process)

1. LONG ONLY. Same reason as every prior strategy in this program -- NSE
   cash equities lack the SLB infrastructure for a genuine multi-month
   short. Matches the candidate profile's own disclosed direction
   reduction.
   Estimated impact: DIRECTIONALLY UNKNOWN -- omits the short side
   entirely, doesn't bias the long side's own measured performance.
2. VOLUME-WEIGHTING SUBSTITUTE: since the paper's own precise
   volume-weighting formula is not independently reproduced here (the
   profile's own disclosed known_weaknesses), this uses the Lee &
   Swaminathan (2000) "momentum life cycle" finding -- the most robust,
   widely-replicated piece of the volume-conditioned-momentum literature
   -- as the concrete substitute: LOW-trading-volume past winners show
   the most persistent continuation. Trading volume is used as a SCREEN
   (not a weighting input), consistent with the "screen or weighting
   input" language in the candidate profile's own mechanism field.
   Estimated impact: MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- a
   genuinely different, disclosed choice of HOW volume conditions
   momentum (vs. a true replication of Maheshwari & Dhankar's own
   formula, which was not available here) could plausibly move both
   which stocks qualify and the measured effect size. This is the single
   biggest assumption in this implementation, not a minor restatement.
3. VOLUME MEASURE: a stock's own trailing 126-trading-day (J=6-month,
   same window as the momentum leg below) AVERAGE traded Volume,
   percentile-ranked cross-sectionally -- a raw volume LEVEL comparison,
   not a true share-turnover sort (volume / shares outstanding), since
   this candidate's own data_requirements list only daily_ohlcv_history,
   with no shares-outstanding series.
   Estimated impact: MINOR-to-MODERATE -- raw volume level is a
   reasonable proxy for RANKING relative volume within one universe
   snapshot, but not identical to a true turnover sort across stocks of
   very different float sizes.
4. MOMENTUM FORMATION: J=6 MONTHS (126 TRADING DAYS), reusing
   compute_momentum_score() UNCHANGED -- the same formation-period return
   already used by Cross-Sectional Momentum (this program's own existing
   price-only momentum candidate). This strategy's distinctiveness is the
   volume screen layered on top, not a different momentum formula.
   Estimated impact: MINOR -- a direct reuse of an already-approved
   formation-period convention in this program, not a new choice specific
   to this strategy.
5. JOINT SCREEN THRESHOLDS: momentum percentile >= 90 (top decile, this
   program's standard momentum-qualification convention) AND volume
   percentile <= 30 (bottom TERCILE, not decile). The bottom tercile
   (rather than the bottom decile every other strategy in this program
   uses for its own single-leg screen) is a disclosed, reasoned choice:
   two independent decile thresholds applied jointly would intersect on
   roughly 1% of the universe if the two legs were uncorrelated, far
   below the candidate profile's own "Moderate" expected trade frequency.
   Estimated impact: MODERATE, DIRECTIONALLY UNKNOWN -- a stricter
   (decile) or looser (quartile/median) volume cutoff would plausibly
   change both how often this strategy trades and which names qualify.
6. SINGLE-VINTAGE HOLDING, HOLDING PERIOD = 63 TRADING DAYS (~3 months,
   round(63/252*365.25) = 91 calendar days) -- this program's own
   reasoned pick, the midpoint of the candidate profile's own disclosed
   holding_days_min=30/holding_days_max=180 range, since the paper's own
   precise holding period was not independently re-confirmed (see
   DOCUMENTED RULES above). Entry fires only on the qualifying
   state-transition day (momentum and volume percentiles BOTH newly
   crossing their respective thresholds the same day), no pyramiding --
   same convention as every other cross-sectional strategy in this
   program.
   Estimated impact: MODERATE, DIRECTIONALLY UNKNOWN -- a direct
   restatement of the profile's own disclosed range's midpoint, not an
   independently-reproduced holding period from the source paper.
7. EXIT RULE: ONLY the 91-calendar-day time-stop above OR the synthetic
   protective stop below, whichever comes first. Deliberately NO
   percentile-based early exit -- same discipline established for every
   prior cross-sectional strategy in this program.
   Estimated impact: N/A for the time-stop itself (a direct analogue of
   the disclosed holding-period assumption above).
8. PROTECTIVE STOP-LOSS: 8% below entry, same convention as every prior
   strategy in this program. NOT PART OF THE ORIGINAL METHODOLOGY AT ALL
   -- the source paper is a factor-return study with zero position-level
   risk management, required to run this through this program's
   position-based backtesting engine at all.
   Estimated impact: MODERATE, one-directional -- can only reduce maximum
   single-position loss relative to "no stop at all," never increase it.
9. POSITION SIZING: reuses this program's standard risk_pct_per_unit
   convention (1% of equity per unit) -- not documented in the source (a
   factor portfolio has no per-position sizing rule), needed for the same
   reason as the protective stop.
   Estimated impact: MINOR -- standard convention already used elsewhere
   in this program.

Rebalance frequency: both percentiles are computed DAILY (the natural
output of the vectorized cross-sectional rank,
swing_research/cross_sectional.py's own
compute_volume_weighted_momentum_percentile_ranks()), but entries only
fire on the qualifying state-transition day, not every day a symbol
happens to already jointly qualify.
"""

from typing import Optional
import pandas as pd

from swing_research.base import OpenPosition, Signal, Strategy

MOMENTUM_FORMATION_DAYS = 126             # J=6 months -- see cross_sectional.compute_momentum_score
MOMENTUM_PERCENTILE_THRESHOLD = 90.0      # top decile, this program's standard momentum convention
LOW_VOLUME_PERCENTILE_THRESHOLD = 30.0    # bottom tercile -- see module docstring assumption #5
HOLDING_PERIOD_DAYS = 63                  # ~3 months -- midpoint of the CandidateProfile's own
                                           # holding_days_min=30/holding_days_max=180 range
HOLDING_PERIOD_CALENDAR_DAYS = round(HOLDING_PERIOD_DAYS / 252 * 365.25)
STOP_LOSS_PCT = 0.08


class VolumeWeightedMomentumIndiaStrategy(Strategy):
    name = "volume_weighted_momentum_india"
    max_units = 1                         # single-vintage, no pyramiding -- see module docstring
    risk_pct_per_unit = 0.01
    min_lookback_days = MOMENTUM_FORMATION_DAYS   # both legs share the same 126-day formation window

    def precompute(self, price_history: pd.DataFrame) -> pd.DataFrame:
        df = price_history.copy()

        # vwm_momentum_percentile/vwm_volume_percentile are injected by the
        # caller (research_director, via simulate_portfolio()'s
        # extra_columns_by_symbol) BEFORE precompute() runs -- see
        # swing_research/cross_sectional.py's
        # compute_volume_weighted_momentum_percentile_ranks(). If genuinely
        # absent (e.g. a unit test not exercising the cross-sectional
        # wiring), treat as "does not jointly qualify" rather than crashing.
        if "vwm_momentum_percentile" not in df.columns:
            df["vwm_momentum_percentile"] = float("nan")
        if "vwm_volume_percentile" not in df.columns:
            df["vwm_volume_percentile"] = float("nan")

        df["qualifies"] = (
            (df["vwm_momentum_percentile"] >= MOMENTUM_PERCENTILE_THRESHOLD)
            & (df["vwm_volume_percentile"] <= LOW_VOLUME_PERCENTILE_THRESHOLD)
        )
        df["qualifies_prev"] = df["qualifies"].shift(1).fillna(False)
        df["date"] = df.index.date

        return df

    def entry_signal_at(self, row) -> Optional[Signal]:
        if pd.isna(row.qualifies) or bool(row.qualifies_prev):
            return None  # either indicators not ready yet, or already qualifying yesterday (not a transition)
        if not bool(row.qualifies):
            return None
        entry_price = float(row.Close)
        stop_loss = entry_price * (1 - STOP_LOSS_PCT)
        return Signal(
            symbol="", direction="BUY", entry_price=entry_price, stop_loss=stop_loss,
            confidence=float(row.vwm_momentum_percentile),
            strategy_name=self.name,
            reason=(f"6-month formation return entered the top decile (percentile "
                    f"{row.vwm_momentum_percentile:.1f}) while trading volume stayed in the "
                    f"bottom tercile (percentile {row.vwm_volume_percentile:.1f}) today, "
                    f"did not jointly qualify yesterday"),
        )

    def exit_signal_at(self, row, open_position: OpenPosition) -> Optional[float]:
        entry_date = open_position.units[0].entry_date
        if entry_date is not None and (row.date - entry_date).days >= HOLDING_PERIOD_CALENDAR_DAYS:
            return float(row.Close)
        return None
