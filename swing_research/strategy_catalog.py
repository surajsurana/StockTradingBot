"""
Strategy Catalog -- the single place a strategy declares how it plugs into
the paper-trading factory (run_paper_trading.py) and/or the research CLI
(run_swing_experiment.py), so adding a future strategy means appending one
entry here instead of editing either of those two scripts directly.

Added as part of the "self-registering strategy architecture" (item A of
the continuous strategy pipeline, approved 2026-08-23). Deliberately an
EXPLICIT list, not a filesystem auto-scan of swing_research/strategies/ --
this program's own conventions (see deployment/base.py, capital_winddown.py)
favor explicit, disclosed wiring over implicit/magic discovery, and an
auto-scan would import whatever happens to be dropped into that directory,
including a strategy someone is still mid-edit on.

Named "catalog", not "registry", to avoid confusion with the UNRELATED
deployment/state/strategy_registry.json / deployment_manager.py registry,
which tracks each strategy's ResearchVerdict/DeploymentStatus. This file
has nothing to do with that -- it only wires up CODE (which class, which
column-computation function, which experiment runner), never a verdict or
a deployment status.

Two independent lists, because the two consumers need different things:
  - run_paper_trading.py needs a Strategy factory + (for cross-sectional
    strategies) a compute_extra_columns_fn -- see PAPER_TRADING_STRATEGY_SPECS.
  - run_swing_experiment.py needs a display variant string + the
    research_director.run_*_experiment function to call -- see
    RESEARCH_EXPERIMENT_SPECS.
A strategy that has reached PAPER_TRADING typically appears in both lists
(a promoted strategy) or research-only in just the second (still under
research). PEAD is deliberately ABSENT from PAPER_TRADING_STRATEGY_SPECS --
it is event-driven, not a cross-sectional swing_research.base.Strategy, and
stays special-cased directly in run_paper_trading.py exactly as it was
before this file existed. Forcing it into this shape would be exactly the
kind of invented-rule-to-fit-a-mold this program's conventions warn against.

Every entry below is moved VERBATIM from where it lived before this file
existed (run_paper_trading.py's _STRATEGY_FACTORIES /
run_swing_experiment.py's _STRATEGY_VARIANTS + if/elif) -- no behavior
change, only relocation. runner_getter is a zero-arg lambda that performs
the same local import run_swing_experiment.py did inline, kept lazy so
importing this catalog's paper-trading half never pulls in the heavier
research_director.py module (run_paper_trading.py has no need for it).
"""

from dataclasses import dataclass
from typing import Callable, Optional


def _renamed(extra: dict, column_name: str) -> dict:
    """compute_*_percentile_ranks() returns {symbol: Series} where each
    Series' own .name is the SYMBOL (an artifact of slicing a wide-format
    DataFrame column-wise), not the feature name each strategy's
    precompute() looks for. deployment/paper_trading_engine.py's
    df.join(extra_columns[symbol]) uses the Series' .name as the joined
    column's name, so without this rename it silently joins a column named
    after the symbol instead of e.g. "rs_percentile" -- precompute() then
    never finds its expected column, treats the percentile as always NaN,
    and entry_signal_at() can never signal. Moved here verbatim from
    run_paper_trading.py, 2026-08-23 -- see that module's git history for
    the original 2026-08-17 bug this guards against."""
    return {symbol: series.rename(column_name) for symbol, series in extra.items()}


@dataclass
class PaperTradingStrategySpec:
    strategy_key: str
    display_name: str
    strategy_factory: Callable                      # zero-arg -> a swing_research.base.Strategy instance
    compute_extra_columns_fn: Optional[Callable] = None   # data (dict) -> {symbol: Series}, or None
    execution_config_factory: Optional[Callable] = None   # zero-arg -> a
    # deployment.paper_trading_engine.ExecutionRealismConfig, lazy (same reason
    # strategy_factory/compute_extra_columns_fn are lazy: keeps this module's own import graph free
    # of deployment/ at load time) -- or None to use run_paper_trading.py's own
    # _DEFAULT_EXECUTION_CONFIG. Added 2026-09-06 for Overnight Return Anomaly's promotion: its
    # research verdict (EXP-078) was validated under fill_timing="close_to_next_open", NOT the
    # platform default "next_day_open", so live paper trading must use that SAME config or it would
    # silently re-run under the exact contamination (an extra intraday session on the exit leg)
    # that made the strategy's FIRST research run (EXP-076) REJECT -- "we must not play with
    # strategy rules" applies to this mismatch as much as it did to a missing target_price
    # mechanism. None (every other strategy) is a complete no-op -- byte-identical to before this
    # field existed.


PAPER_TRADING_STRATEGY_SPECS = [
    PaperTradingStrategySpec(
        strategy_key="fifty_two_week_high_momentum",
        display_name="52-Week High Momentum",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.fifty_two_week_high_momentum", fromlist=["FiftyTwoWeekHighMomentumStrategy"]
        ).FiftyTwoWeekHighMomentumStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_52w_high_nearness_percentile_ranks"]
        ).compute_52w_high_nearness_percentile_ranks(data), "nearness_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="short_term_reversal",
        display_name="Short-Term Reversal",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.short_term_reversal", fromlist=["ShortTermReversalStrategy"]
        ).ShortTermReversalStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_short_term_reversal_percentile_ranks"]
        ).compute_short_term_reversal_percentile_ranks(data), "reversal_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="minervini_trend_template_filter",
        display_name="Minervini Trend Template Filter",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.minervini_trend_template_filter", fromlist=["MinerviniTrendTemplateFilterStrategy"]
        ).MinerviniTrendTemplateFilterStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_rs_percentile_ranks"]
        ).compute_rs_percentile_ranks(data), "rs_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="cross_sectional_momentum",
        display_name="Cross-Sectional Momentum",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.cross_sectional_momentum", fromlist=["CrossSectionalMomentumStrategy"]
        ).CrossSectionalMomentumStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_momentum_percentile_ranks"]
        ).compute_momentum_percentile_ranks(data), "momentum_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="max_effect",
        display_name="MAX Effect (Lottery-Demand Anomaly)",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.max_effect", fromlist=["MaxEffectStrategy"]
        ).MaxEffectStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_max_effect_percentile_ranks"]
        ).compute_max_effect_percentile_ranks(data), "max_effect_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="turn_of_month",
        display_name="Turn-of-the-Month Effect",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.turn_of_month", fromlist=["TurnOfMonthStrategy"]
        ).TurnOfMonthStrategy(),
        # No compute_extra_columns_fn -- no natural cross-sectional ranking signal exists for
        # this strategy (date-driven, not percentile-driven); candidate_ranking.py's
        # date-seeded tie-break is the sole ordering mechanism, same as Turtle System 2.
    ),
    PaperTradingStrategySpec(
        strategy_key="day_of_week",
        display_name="Day-of-the-Week (Weekend) Effect",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.day_of_week", fromlist=["DayOfWeekStrategy"]
        ).DayOfWeekStrategy(),
        # Same per-day combined-rank eligibility column the research wrapper injects (see
        # run_day_of_week_experiment()) -- already correctly named "eligible_this_day" by
        # compute_daily_eligibility() itself, so no _renamed() wrapper needed (that helper is only
        # for percentile fns whose Series come back named after the symbol, not the feature).
        compute_extra_columns_fn=lambda data: __import__(
            "swing_research.strategies.day_of_week", fromlist=["compute_daily_eligibility"]
        ).compute_daily_eligibility(data),
    ),
    PaperTradingStrategySpec(
        strategy_key="turn_of_year",
        display_name="Turn-of-the-Year / January Effect",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.turn_of_year", fromlist=["TurnOfYearStrategy"]
        ).TurnOfYearStrategy(),
        # Same current-snapshot shares-outstanding fetch and bottom-decile market-cap percentile
        # as Size Premium / Banz's own research wrapper -- see run_turn_of_year_experiment().
        compute_extra_columns_fn=lambda data: _renamed(
            __import__("swing_research.cross_sectional", fromlist=["compute_market_cap_percentile_ranks"])
            .compute_market_cap_percentile_ranks(
                data,
                __import__("data.fetch_shares_outstanding", fromlist=["get_shares_outstanding"])
                .get_shares_outstanding(list(data.keys()), max_age_days=30),
            ),
            "market_cap_percentile",
        ),
    ),
    PaperTradingStrategySpec(
        strategy_key="ma_pullback",
        display_name="Moving Average Pullback",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.ma_pullback", fromlist=["MaPullbackStrategy"]
        ).MaPullbackStrategy(),
        # No compute_extra_columns_fn -- a per-symbol pattern signal (uptrend + pullback +
        # bullish reaction), not a cross-sectional decile sort; same "no natural ranking
        # measure" situation as Turtle System 2/Turn-of-the-Month.
    ),
    PaperTradingStrategySpec(
        strategy_key="volume_backed_breakout",
        display_name="Volume-Backed Breakout",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.volume_backed_breakout_pool_a", fromlist=["VolumeBackedBreakoutPoolAStrategy"]
        ).VolumeBackedBreakoutPoolAStrategy(),
        # No compute_extra_columns_fn -- a per-symbol pattern signal (new N-day high + volume
        # confirmation), not a cross-sectional decile sort; same "no natural ranking measure"
        # situation as Turtle System 2/Turn-of-the-Month.
    ),
    PaperTradingStrategySpec(
        strategy_key="overnight_return_anomaly",
        display_name="Overnight Return Anomaly",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.overnight_return_anomaly", fromlist=["OvernightReturnAnomalyStrategy"]
        ).OvernightReturnAnomalyStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_overnight_return_percentile_ranks"]
        ).compute_overnight_return_percentile_ranks(data), "overnight_percentile"),
        execution_config_factory=lambda: __import__(
            "deployment.paper_trading_engine", fromlist=["ExecutionRealismConfig"]
        ).ExecutionRealismConfig(fill_timing="close_to_next_open"),
        # See PaperTradingStrategySpec.execution_config_factory's own docstring above -- this MUST
        # match the fill timing EXP-078 (PASS) was actually validated under, or live paper trading
        # would silently re-run under EXP-076's REJECTed, contaminated mechanics.
    ),
    PaperTradingStrategySpec(
        strategy_key="high_volume_return_premium",
        display_name="High-Volume Return Premium",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.high_volume_return_premium", fromlist=["HighVolumeReturnPremiumStrategy"]
        ).HighVolumeReturnPremiumStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_volume_shock_percentile_ranks"]
        ).compute_volume_shock_percentile_ranks(data), "volume_shock_percentile"),
        # No execution_config_factory -- no fill-timing sensitivity was flagged for this strategy
        # (unlike Overnight Return Anomaly), so the platform default is the correct, validated basis
        # (EXP-080 was run with no execution-realism configuration, same as most other strategies).
    ),
    PaperTradingStrategySpec(
        strategy_key="earnings_announcement_premium",
        display_name="Earnings Announcement Premium",
        # Live construction differs from research in exactly one injected dependency: the NSE
        # holiday calendar, so "today is the month's last trading day" can be answered for the
        # final bar (see the strategy's IMPLEMENTATION ASSUMPTIONS item 5).
        strategy_factory=lambda: __import__(
            "swing_research.strategies.earnings_announcement_premium",
            fromlist=["EarningsAnnouncementPremiumStrategy"],
        ).EarningsAnnouncementPremiumStrategy(
            is_last_trading_day_fn=__import__(
                "deployment.nse_trading_calendar", fromlist=["is_last_trading_day_of_month"]
            ).is_last_trading_day_of_month,
        ),
        # Three feature columns per symbol (a DataFrame, joined like any Series) from the
        # announcement-date cache, refreshed in full once it is more than 30 days old so the
        # trailing-12-month announcement count keeps tracking newly-reported quarters.
        compute_extra_columns_fn=lambda data: __import__(
            "swing_research.announcement_features", fromlist=["compute_announcement_features_by_symbol"]
        ).compute_announcement_features_by_symbol(
            data,
            __import__("data.fetch_earnings_calendar", fromlist=["get_announcement_date_history"])
            .get_announcement_date_history(list(data.keys()), max_age_days=30),
        ),
        # No execution_config_factory: EXP-081 ran on the default same-day-close research engine,
        # so the platform default (next_day_open) applies live, same as High-Volume Return Premium.
    ),
    # --- The three INCONCLUSIVE strategies, moved to paper trading 2026-09-19 (per direction) as a
    # forward check on the research, NOT a promotion route: nothing here is promoted without >= 60
    # closed trades and a fresh walk-forward test. Rules are exactly the researched ones. ---
    PaperTradingStrategySpec(
        strategy_key="betting_against_beta",
        display_name="Betting Against Beta",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.betting_against_beta", fromlist=["BettingAgainstBetaStrategy"]
        ).BettingAgainstBetaStrategy(),
        # Needs the Nifty 50 series as the market, exactly as the research runner does (EXP-063).
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_shrunk_beta_percentile_ranks"]
        ).compute_shrunk_beta_percentile_ranks(
            data, __import__("data.fetch_historical", fromlist=["fetch_nifty"]).fetch_nifty(period="3y")["Close"]
        ), "beta_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="amihud_illiquidity",
        display_name="Amihud Illiquidity Premium",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.amihud_illiquidity", fromlist=["AmihudIlliquidityStrategy"]
        ).AmihudIlliquidityStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_amihud_illiq_percentile_ranks"]
        ).compute_amihud_illiq_percentile_ranks(data), "illiq_percentile"),
        # EXP-068's verdict was computed under execution realism (5% of average daily volume cap,
        # ILLIQ-derived cost, next-day-open fills), so live paper trading uses that SAME
        # configuration. illiq_cost_k is the value EXP-068 calibrated once and saved in its
        # parameters.json -- fixed here, never re-tuned.
        execution_config_factory=lambda: __import__(
            "deployment.paper_trading_engine", fromlist=["ExecutionRealismConfig"]
        ).ExecutionRealismConfig(fill_timing="next_day_open", max_participation_pct_of_adv=0.05,
                                 illiq_cost_k=203.42202795875735),
    ),
    PaperTradingStrategySpec(
        strategy_key="idiosyncratic_volatility",
        display_name="Idiosyncratic Volatility Anomaly",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.idiosyncratic_volatility", fromlist=["IdiosyncraticVolatilityStrategy"]
        ).IdiosyncraticVolatilityStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_idiosyncratic_volatility_percentile_ranks"]
        ).compute_idiosyncratic_volatility_percentile_ranks(
            data, __import__("data.fetch_historical", fromlist=["fetch_nifty"]).fetch_nifty(period="3y")["Close"]
        ), "idio_vol_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="industry_momentum",
        display_name="Industry Momentum",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.industry_momentum", fromlist=["IndustryMomentumStrategy"]
        ).IndustryMomentumStrategy(),
        # Each stock gets its OWN industry's percentile, from the same sector map research used
        # (run_industry_momentum_experiment), so paper trades exactly what EXP-103 passed on.
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_industry_momentum_percentile_ranks"]
        ).compute_industry_momentum_percentile_ranks(
            data, {f"{s}.NS": sector for s, sector in __import__(
                "research_lab.performance_analyst", fromlist=["load_sector_map"]).load_sector_map().items()}
        ), "industry_momentum_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="nifty_momentum_30_style",
        display_name="Risk-Adjusted Blended Momentum (Nifty200 Momentum 30 methodology)",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.nifty_momentum_30_style", fromlist=["NiftyMomentum30StyleStrategy"]
        ).NiftyMomentum30StyleStrategy(),
        # Same column research computed (run_nifty_momentum_30_style_experiment), wired before its
        # 2026-11-01 re-test so a PASS can be promoted.
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_nifty_momentum_30_percentile_ranks"]
        ).compute_nifty_momentum_30_percentile_ranks(data), "nifty_momentum_30_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="nifty_alpha_jensens",
        display_name="Jensen's Alpha Selection (Nifty Alpha 50 / Nifty200 Alpha 30 methodology)",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.nifty_alpha_jensens", fromlist=["NiftyAlphaJensensStrategy"]
        ).NiftyAlphaJensensStrategy(),
        # Needs the Nifty 50 series as the market, exactly as the research runner does -- same
        # convention as betting_against_beta's own paper wiring above.
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_nifty_alpha_jensens_percentile_ranks"]
        ).compute_nifty_alpha_jensens_percentile_ranks(
            data, __import__("data.fetch_historical", fromlist=["fetch_nifty"]).fetch_nifty(period="3y")["Close"]
        ), "nifty_alpha_jensens_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="nifty_alpha_low_volatility_30",
        display_name="Combined Alpha + Low-Volatility Screen (Nifty Alpha Low-Volatility 30 methodology)",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.nifty_alpha_low_volatility_30", fromlist=["NiftyAlphaLowVolatility30Strategy"]
        ).NiftyAlphaLowVolatility30Strategy(),
        # Needs the Nifty 50 series as the market for the Alpha leg, exactly as the research
        # runner does -- same convention as nifty_alpha_jensens's own paper wiring above.
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_nifty_alpha_low_volatility_30_percentile_ranks"]
        ).compute_nifty_alpha_low_volatility_30_percentile_ranks(
            data, __import__("data.fetch_historical", fromlist=["fetch_nifty"]).fetch_nifty(period="3y")["Close"]
        ), "nifty_alpha_low_volatility_30_percentile"),
    ),
    PaperTradingStrategySpec(
        strategy_key="volume_weighted_momentum_india",
        display_name="Volume-Weighted Momentum (India)",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.volume_weighted_momentum_india", fromlist=["VolumeWeightedMomentumIndiaStrategy"]
        ).VolumeWeightedMomentumIndiaStrategy(),
        # Returns {symbol: pd.DataFrame} (two named columns), not {symbol: pd.Series} -- no
        # _renamed() wrapper needed, unlike every single-leg strategy above: the DataFrame
        # already carries its own "vwm_momentum_percentile"/"vwm_volume_percentile" column
        # names, and deployment/paper_trading_engine.py's df.join() accepts a DataFrame
        # directly (same extra_columns_by_symbol contract as the backtest engine).
        compute_extra_columns_fn=lambda data: __import__(
            "swing_research.cross_sectional", fromlist=["compute_volume_weighted_momentum_percentile_ranks"]
        ).compute_volume_weighted_momentum_percentile_ranks(data),
    ),
    PaperTradingStrategySpec(
        strategy_key="liquidity_sweep_order_block_india",
        display_name="Liquidity Sweep + Order Block (Smart Money Concepts)",
        strategy_factory=lambda: __import__(
            "swing_research.strategies.liquidity_sweep_order_block_india",
            fromlist=["LiquiditySweepOrderBlockIndiaStrategy"]
        ).LiquiditySweepOrderBlockIndiaStrategy(),
        compute_extra_columns_fn=lambda data: _renamed(__import__(
            "swing_research.cross_sectional", fromlist=["compute_liquidity_sweep_order_block_percentile_ranks"]
        ).compute_liquidity_sweep_order_block_percentile_ranks(data), "lsob_return_percentile"),
    ),
]



# --- Paper wiring for the US and crypto pools (2026-10-30) ---
# A research PASS is only promoted to paper when a paper runner lists the strategy
# (deployment/auto_paper_promotion.py), and Industry Momentum's PASS (EXP-103) was refused because
# nothing did. India's list is PAPER_TRADING_STRATEGY_SPECS above; Pool I's and Pool E's own maps
# live in run_pool_i.py / run_pool_e.py, which the research merge gate forbids a research branch to
# touch. So research adds a strategy's paper wiring HERE, in the same PR as its backtest runner, and
# those runners read it. Each entry must be the research wrapper's own Strategy class and extra
# columns, unchanged -- paper trades exactly what was tested. test_strategy_catalog.py refuses a
# research runner with no paper wiring, so the merge gate holds such a branch with that reason.

def _ranked(module_fn: str, column: str):
    """data -> {symbol: Series named `column`}, from swing_research.cross_sectional.<module_fn>."""
    return lambda data: _renamed(getattr(__import__("swing_research.cross_sectional", fromlist=[module_fn]),
                                         module_fn)(data), column)


def _cls(module: str, name: str):
    """A zero-arg factory for swing_research.strategies.<module>.<name>, imported when called."""
    return lambda: getattr(__import__(f"swing_research.strategies.{module}", fromlist=[name]), name)()


# strategy_key -> (strategy factory, extra-columns fn) -- run_pool_i.py's POOL_I_STRATEGIES shape.
# A US strategy whose research verdict was validated under a fill timing other than Pool I's default
# next_day_open. Paper must trade it the SAME way or the book re-runs a mechanism the backtest never
# tested -- the US twin of PaperTradingStrategySpec.execution_config_factory (India). Overnight
# Return Anomaly's whole edge is the close-to-open gap: buy at the close, sell at the next open.
US_FILL_TIMING = {
    "us_overnight_return_anomaly": "close_to_next_open",
}

PAPER_US_STRATEGIES = {
    "us_high_volume_return_premium": (_cls("high_volume_return_premium", "HighVolumeReturnPremiumStrategy"),
                                      _ranked("compute_volume_shock_percentile_ranks", "volume_shock_percentile")),
    "us_max_effect": (_cls("max_effect", "MaxEffectStrategy"),
                      _ranked("compute_max_effect_percentile_ranks", "max_effect_percentile")),
    # The India class and percentile, unmodified, as the research wrapper uses them. It trades
    # close_to_next_open in paper too -- see US_FILL_TIMING on main.
    "us_overnight_return_anomaly": (_cls("overnight_return_anomaly", "OvernightReturnAnomalyStrategy"),
                                    _ranked("compute_overnight_return_percentile_ranks", "overnight_percentile")),
    # Unlike every other entry here, this strategy has no cross-sectional percentile at all -- the
    # extra-columns fn is the SAME compute_monthly_eligibility() the research wrapper
    # (run_turn_of_month_us_experiment) passes to the backtest, not a renamed percentile, per-month
    # eligibility column, same column name ("eligible_this_month"), required because this dict's own
    # shape (unlike PAPER_TRADING_STRATEGY_SPECS's Optional compute_extra_columns_fn) always needs a
    # callable -- see test_strategy_catalog.py's test_us_and_crypto_paper_entries_build_and_reach_their_pools.
    "us_turn_of_month": (_cls("turn_of_month", "TurnOfMonthStrategy"),
                        lambda data: __import__(
                            "swing_research.strategies.turn_of_month", fromlist=["compute_monthly_eligibility"]
                        ).compute_monthly_eligibility(data)),
    # Unlike every other entry here, this strategy's extra-columns fn needs a market series as well
    # as `data` -- compute_downside_beta_percentile_ranks() conditions on the S&P 500 index (^GSPC),
    # fetched fresh here the same way run_downside_beta_us_experiment() fetches it for research, so
    # _ranked() (which only ever passes `data`) doesn't fit. Same rename-to-column-name step _ranked
    # performs via _renamed(), done explicitly instead.
    "us_downside_beta": (_cls("downside_beta", "DownsideBetaStrategy"),
                        lambda data: _renamed(
                            __import__("swing_research.cross_sectional", fromlist=["compute_downside_beta_percentile_ranks"])
                            .compute_downside_beta_percentile_ranks(
                                data,
                                __import__("data.fetch_historical", fromlist=["fetch_sp500_index"])
                                .fetch_sp500_index(period="max")["Close"],
                            ),
                            "downside_beta_percentile",
                        )),
    # Added 2026-11-25. Same shape as us_downside_beta just above (a market series is needed, so
    # _ranked() doesn't fit) -- see that entry's own comment for why.
    "us_price_delay_factor": (_cls("price_delay_factor", "PriceDelayFactorStrategy"),
                              lambda data: _renamed(
                                  __import__("swing_research.cross_sectional", fromlist=["compute_price_delay_percentile_ranks"])
                                  .compute_price_delay_percentile_ranks(
                                      data,
                                      __import__("data.fetch_historical", fromlist=["fetch_sp500_index"])
                                      .fetch_sp500_index(period="max")["Close"],
                                  ),
                                  "price_delay_percentile",
                              )),
    # Added 2026-12-16. Live construction differs from research in exactly one injected
    # dependency, same reason as the India entry above: a holiday calendar so "today is the
    # month's last trading day" can be answered for the final bar. The India entry uses NSE's
    # calendar; this one uses deployment/us_trading_calendar.py (NYSE/Nasdaq holidays), added in
    # this same PR since no US-market trading calendar existed yet. The extra-columns fn is the
    # SAME compute_announcement_features_by_symbol() the research wrapper
    # (run_earnings_announcement_premium_us_experiment) passes to the backtest -- a DataFrame of
    # three named columns per symbol, not a percentile Series, so no _renamed()/_ranked() wrapper
    # fits here either (same shape as us_turn_of_month's entry above).
    "us_earnings_announcement_premium": (
        lambda: __import__(
            "swing_research.strategies.earnings_announcement_premium",
            fromlist=["EarningsAnnouncementPremiumStrategy"],
        ).EarningsAnnouncementPremiumStrategy(
            is_last_trading_day_fn=__import__(
                "deployment.us_trading_calendar", fromlist=["is_last_trading_day_of_month"]
            ).is_last_trading_day_of_month,
        ),
        lambda data: __import__(
            "swing_research.announcement_features", fromlist=["compute_announcement_features_by_symbol"]
        ).compute_announcement_features_by_symbol(
            data,
            __import__("data.fetch_earnings_calendar", fromlist=["get_announcement_date_history"])
            .get_announcement_date_history(list(data.keys()), max_age_days=30),
        ),
    ),
}

# strategy_key -> (strategy factory, symbols getter, extra-columns fn) -- run_pool_e.py's shape, with
# the symbol list behind a zero-arg getter so this module imports nothing from data/ at load time.
# The symbols must be the ones run_crypto_experiment.py's RUNNERS backtests the strategy on.
PAPER_CRYPTO_STRATEGIES = {
    "crypto_short_term_reversal": (
        _cls("crypto_short_term_reversal", "CryptoShortTermReversalStrategy"),
        lambda: __import__("data.fetch_crypto", fromlist=["CRYPTO_UNIVERSE"]).CRYPTO_UNIVERSE,
        _ranked("compute_crypto_short_term_reversal_percentile_ranks", "crypto_short_reversal_percentile"),
    ),
    "crypto_max_effect": (
        _cls("crypto_max_effect", "CryptoMaxEffectStrategy"),
        lambda: __import__("data.fetch_crypto", fromlist=["CRYPTO_UNIVERSE"]).CRYPTO_UNIVERSE,
        _ranked("compute_crypto_max_effect_percentile_ranks", "crypto_max_effect_percentile"),
    ),
}

# Research runners with no paper wiring, frozen as of 2026-10-30: every one was rejected or retired
# before this rule existed (52_week_high_momentum trades in paper under the key
# fifty_two_week_high_momentum). Never add to this -- a new strategy gets wiring instead. Re-testing
# one of these means wiring it first and removing it from here.
RESEARCH_ONLY_LEGACY = {
    "52_week_high_momentum", "downside_beta", "nifty_low_volatility_30", "size_premium_banz",
    "turnover_liquidity", "turtle_system2",
    "crypto_idiosyncratic_volatility", "crypto_illiquidity_premium", "crypto_long_horizon_reversal",
    "crypto_vol_managed", "crypto_xs_momentum",
}

@dataclass
class ResearchExperimentSpec:
    strategy_key: str
    variant_description: str
    runner_getter: Callable   # zero-arg -> the research_director.run_*_experiment function (not called here)


RESEARCH_EXPERIMENT_SPECS = [
    ResearchExperimentSpec(
        strategy_key="turtle_system2",
        variant_description="System 2 (55-day entry / 20-day exit, long-only)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_turtle_experiment"]
        ).run_turtle_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="minervini_trend_template_filter",
        variant_description="Trend Template Filter (8-criterion screen, disclosed mechanical entry trigger, no pyramiding)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_minervini_experiment"]
        ).run_minervini_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="52_week_high_momentum",
        variant_description="52-Week High Momentum (top-decile nearness percentile, K=6mo single-vintage, no percentile-based early exit)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_52_week_high_momentum_experiment"]
        ).run_52_week_high_momentum_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="cross_sectional_momentum",
        variant_description="Cross-Sectional Momentum (J=6mo formation, top-decile percentile, K=6mo single-vintage, no percentile-based early exit)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_cross_sectional_momentum_experiment"]
        ).run_cross_sectional_momentum_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="short_term_reversal",
        variant_description="Short-Term Reversal (1mo formation, bottom-decile percentile, 1mo single-vintage, no percentile-based early exit)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_short_term_reversal_experiment"]
        ).run_short_term_reversal_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="industry_momentum",
        variant_description=("Industry Momentum (J=6mo industry-level formation, equal-weighted coarse "
                             "NSE-sector industry portfolios, top-decile percentile, K=6mo single-vintage, "
                             "no percentile-based early exit)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_industry_momentum_experiment"]
        ).run_industry_momentum_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="betting_against_beta",
        variant_description="Betting Against Beta (Frazzini-Pedersen shrunk beta, 1yr lookback, bottom-decile percentile, 1mo single-vintage, long-only unlevered)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_betting_against_beta_experiment"]
        ).run_betting_against_beta_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="nifty_alpha_jensens",
        variant_description="Jensen's Alpha Selection (plain OLS market-model intercept, 1yr lookback, top-decile percentile, 6mo single-vintage, long-only)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_nifty_alpha_jensens_experiment"]
        ).run_nifty_alpha_jensens_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="amihud_illiquidity",
        variant_description="Amihud Illiquidity Premium (252d ILLIQ formation, top-decile percentile, 1mo single-vintage, EXECUTION-REALISTIC verdict: 5% ADV cap + ILLIQ-derived cost + next-day-open fills)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_amihud_experiment"]
        ).run_amihud_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="max_effect",
        variant_description="MAX Effect / Lottery-Demand Anomaly (MAX(1) trailing 1mo formation, bottom-decile percentile, 1mo single-vintage, no percentile-based early exit)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_max_effect_experiment"]
        ).run_max_effect_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="idiosyncratic_volatility",
        variant_description="Idiosyncratic Volatility Anomaly (single-factor market-model residual vol, 1mo formation, bottom-decile percentile, 1mo single-vintage, long-only)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_idiosyncratic_volatility_experiment"]
        ).run_idiosyncratic_volatility_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="turnover_liquidity",
        variant_description="Turnover / Liquidity Anomaly (trailing 1mo average Volume/shares-outstanding, bottom-decile percentile, 1mo single-vintage, current-snapshot shares outstanding)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_turnover_liquidity_experiment"]
        ).run_turnover_liquidity_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="turn_of_month",
        variant_description="Turn-of-the-Month Effect (last trading day of month entry, 3-trading-day hold, applied per-symbol universe-wide, no cross-sectional selection)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_turn_of_month_experiment"]
        ).run_turn_of_month_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="day_of_week",
        variant_description=("Day-of-the-Week (Weekend) Effect (avoid entering whenever the next "
                             "trading day is a Monday, 1-trading-day hold, applied per-symbol "
                             "universe-wide, no cross-sectional selection)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_day_of_week_experiment"]
        ).run_day_of_week_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="turn_of_year",
        variant_description=("Turn-of-the-Year / January Effect (last trading day of December entry, "
                             "5-trading-day hold, bottom-decile market-cap percentile filter)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_turn_of_year_experiment"]
        ).run_turn_of_year_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="overnight_return_anomaly",
        variant_description="Overnight Return Anomaly (21-day cumulative Close-to-Open return, top-decile percentile, 1-trading-day single-vintage hold, close-to-next-open fills)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_overnight_return_experiment"]
        ).run_overnight_return_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="high_volume_return_premium",
        variant_description="High-Volume Return Premium (5-day recent / 252-day baseline volume shock, top-decile percentile, 1-month single-vintage hold)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_high_volume_return_premium_experiment"]
        ).run_high_volume_return_premium_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="downside_beta",
        variant_description=("Downside Beta (Ang-Chen-Xing 2006: 252-day daily-return beta on market-down days, "
                             "top-quintile percentile, 21-trading-day single-vintage hold; walk-forward judged "
                             "from one year after the data start)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_downside_beta_experiment"]
        ).run_downside_beta_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="nifty_low_volatility_30",
        variant_description=("Realized Low Volatility (Nifty100 Low Vol 30 methodology: 1-year daily log-return "
                             "std, bottom-decile percentile, 126-trading-day single-vintage hold; walk-forward "
                             "judged from one year after the data start)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_realized_low_volatility_experiment"]
        ).run_realized_low_volatility_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="ma_pullback",
        variant_description="Moving Average Pullback (ported prototype: 20/50-day MA uptrend, 1.5% pullback band, green reaction candle, pattern stop, 20-day-high target at >= 1.8x reward:risk)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_ma_pullback_experiment"]
        ).run_ma_pullback_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="volume_backed_breakout",
        variant_description="Volume-Backed Breakout (ported prototype: close above prior 20-day high on >= 1.5x average volume, ATR stop, 2x reward:risk target)",
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_volume_backed_breakout_experiment"]
        ).run_volume_backed_breakout_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="earnings_announcement_premium",
        variant_description=("Earnings Announcement Premium (Frazzini-Lamont: buy expected announcers at the prior "
                             "month-end close, hold to month-end; ranked by 4-year volume concentration ratio, "
                             "lagged 3 months; long only)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_earnings_announcement_premium_experiment"]
        ).run_earnings_announcement_premium_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="size_premium_banz",
        variant_description=("Size Premium / Banz 1981 (point-in-time market cap = Close x shares outstanding, "
                             "bottom-decile percentile, 252-trading-day single-vintage hold, current-snapshot "
                             "shares outstanding)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_size_premium_banz_experiment"]
        ).run_size_premium_banz_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="nifty_momentum_30_style",
        variant_description=("Risk-Adjusted Blended Momentum / Nifty200 Momentum 30 methodology (6mo+12mo "
                             "returns each divided by trailing 12mo daily-return volatility, blended 50/50, "
                             "top-decile percentile, 126-trading-day single-vintage hold, no percentile-based "
                             "early exit)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_nifty_momentum_30_style_experiment"]
        ).run_nifty_momentum_30_style_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="nifty_alpha_low_volatility_30",
        variant_description=("Combined Alpha + Low-Volatility Screen / Nifty Alpha Low-Volatility 30 "
                             "methodology (Jensen's Alpha leg + 1yr realized-volatility leg, each "
                             "percentile-ranked then averaged 50/50 then percentile-ranked once more, "
                             "top-decile percentile, 126-trading-day single-vintage hold, long-only, no "
                             "percentile-based early exit)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_nifty_alpha_low_volatility_30_experiment"]
        ).run_nifty_alpha_low_volatility_30_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="volume_weighted_momentum_india",
        variant_description=("Volume-Weighted Momentum / Maheshwari & Dhankar 2017 (J=6mo momentum top-decile "
                             "percentile AND 126-day-average-Volume bottom-tercile percentile joint screen, "
                             "63-trading-day single-vintage hold, long-only, no percentile-based early exit)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_volume_weighted_momentum_india_experiment"]
        ).run_volume_weighted_momentum_india_experiment,
    ),
    ResearchExperimentSpec(
        strategy_key="liquidity_sweep_order_block_india",
        variant_description=("Liquidity Sweep + Order Block / Smart Money Concepts (practitioner method, top-"
                             "quintile 20-day-return cross-sectional percentile AND Close above 50-day MA "
                             "selection, stop-run-and-reclaim liquidity sweep of the prior 20-day low, order-"
                             "block zone entry within a 5-trading-day window, fixed target/stop, 15-trading-day "
                             "time stop, long-only)"),
        runner_getter=lambda: __import__(
            "swing_research.research_director", fromlist=["run_liquidity_sweep_order_block_india_experiment"]
        ).run_liquidity_sweep_order_block_india_experiment,
    ),
]
