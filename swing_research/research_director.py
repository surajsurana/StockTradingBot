"""
Swing Research Program's Research Director -- orchestrates one full
experiment, reusing every genuinely reusable piece of research_lab/ (none
of these are intraday-specific, confirmed by direct inspection during
planning):

    swing_research.published_research_analyst   [structured record, not Claude-generated]
    -> swing_research.backtesting_engine.simulate_portfolio()   [new, multi-day-capable]
    -> research_lab.backtesting_engineer.walk_forward_split()   [imported, pure date-slicer]
    -> swing_research.metrics.compute_metrics()                 [new, compounding equity]
    -> research_lab.statistical_auditor.audit()                 [imported, deterministic, FINAL]
    -> research_lab.performance_analyst.explain()                [imported, Claude narrative only]
    -> research_lab.experiment_manager.save_experiment()         [imported, swing-specific paths]
    -> research_lab.knowledge_base                               [imported, swing-specific paths]

GOVERNANCE (same as research_lab's): the Auditor's PASS/REJECT is computed
BEFORE the narrative, from swing_research.metrics.compute_metrics() output
only -- nothing any LLM call in this pipeline produces can change it. The
Auditor runs on the STRATEGY UNDER TEST ONLY -- MA Crossover, Mean
Reversion, Buy & Hold, and the Nifty 500 index are comparison numbers, not
experiments under audit.

Generalized 2026-08-03 (Minervini implementation) from what was originally
Turtle-specific code, so every future strategy in the roadmap reuses one
pipeline instead of duplicating it.
"""

import os
from datetime import date
from typing import Callable, Optional

from research_lab import backtesting_engineer, experiment_manager, performance_analyst, statistical_auditor
from research_lab.knowledge_base import KNOWLEDGE_BASE_PATH as INTRADAY_KB_PATH  # noqa: F401 (documents the split)

from swing_research import benchmarks
from swing_research.backtesting_engine import date_window, simulate_portfolio, simulate_portfolio_single_unit
from swing_research.base import Strategy
from swing_research.broker_costs import FLOOR_ROUND_UP_TOLERANCE, apply_broker_costs, min_viable_notional
from swing_research.evidence_quality import compute_evidence_quality
from swing_research.metrics import compute_holding_period_breakdown, compute_metrics
from swing_research.published_research_analyst import PublishedStrategy
from swing_research.universe import get_universe_metadata


def _sector_map_for_trades(bare_sector_map: dict) -> dict:
    """
    research_lab.performance_analyst.load_sector_map() returns
    {bare_symbol: sector} (e.g. "RELIANCE" -> "Oil Gas & Consumable
    Fuels"), but every Trade.symbol in this program carries the yfinance
    ".NS" suffix (e.g. "RELIANCE.NS") -- compute_sector_breakdown() does a
    direct dict lookup on t.symbol, so every trade was silently landing in
    "Unknown" (found during the 2026-08-03 Research Audit, confirmed via
    EXP-003's sector_breakdown showing 100% of P&L unattributed). Fixed
    here, entirely on the swing_research side -- research_lab's
    load_sector_map()/compute_sector_breakdown() are correct as written
    for research_lab's own (non-.NS-suffixed) symbol convention and are
    NOT modified.
    """
    return {f"{bare_symbol}.NS": sector for bare_symbol, sector in bare_sector_map.items()}


def _narrative_call_with_scope_disclosure(base_call_fn, published: PublishedStrategy):
    """
    Wraps whatever call_fn would otherwise go to
    research_lab.performance_analyst.explain() (real Claude call or a
    test's mock) so the actual narrative prompt -- built by
    build_narrative_prompt() from hypothesis_name + metrics alone, with no
    parameter for the fuller hypothesis/rules/scope-reduction text -- also
    carries this strategy's disclosed scope reductions and implementation
    assumptions. Without this, Claude has no way to know about any
    disclosed simplification and defaults to describing the textbook
    version from its own training knowledge -- confirmed as the actual
    root cause of an early Turtle narrative incorrectly claiming results
    reflected "both long and short breakouts" during the 2026-08-03
    Research Audit. research_lab.performance_analyst.explain() itself is
    not modified -- this only wraps the call_fn parameter it already accepts.
    """
    def wrapped(prompt: str) -> str:
        disclosed_prompt = (
            f"{prompt}\n\nIMPORTANT CONTEXT not otherwise conveyed by the metrics above -- "
            f"disclosed scope reductions: {published.scope_reductions}\n\n"
            f"Estimated impact of implementation assumptions on this result: {published.assumptions_impact}\n\n"
            f"Do not attribute results to anything outside these disclosed rules (e.g. short "
            f"positions, pyramiding, or any variant not explicitly described above)."
        )
        return base_call_fn(disclosed_prompt)

    return wrapped


SWING_EXPERIMENTS_DIR = os.path.join(os.path.dirname(__file__), "experiments")
SWING_KNOWLEDGE_BASE_PATH = os.path.join(os.path.dirname(__file__), "knowledge_base.jsonl")
SWING_CONCLUSIONS_PATH = os.path.join(os.path.dirname(__file__), "research_conclusions.jsonl")


def record_strategy_conclusion(conclusion_text: str, based_on_exp_ids: list,
                                path: str = SWING_CONCLUSIONS_PATH) -> None:
    """
    Records a synthesized, cross-experiment conclusion about a whole
    strategy (e.g. "Turtle showed historical strength but failed temporal
    robustness") -- distinct from the per-experiment verdicts
    save_experiment() already records automatically. Reuses
    research_lab.knowledge_base.record_conclusion() (imported, unmodified)
    pointed at this program's own conclusions file, exactly the same
    "generic function + swing-specific path" reuse pattern as every other
    research_lab import in this module.
    """
    from research_lab.knowledge_base import record_conclusion
    record_conclusion(conclusion_text, based_on_exp_ids, path=path)


# What an India research backtest starts with (run_swing_experiment.py). Rs2,00,000 from 2026-10-29,
# per Suraj -- see broker_costs.FLOOR_ROUND_UP_TOLERANCE for why Rs1,00,000 froze test windows.
SWING_RESEARCH_STARTING_CAPITAL = 200_000


def run_walk_forward_generic(strategy: Strategy, data: dict, starting_capital: float,
                              sector_map: dict, start_date: date, end_date: date,
                              n_walk_forward_windows: int = 3,
                              max_units_per_sector: int = 6, max_units_total: int = 10,
                              extra_columns_by_symbol: Optional[dict] = None,
                              min_trades_total: int = 15, min_out_of_sample_trades: int = 3,
                              min_consistent_window_fraction: float = 0.5,
                              charge_broker_costs: bool = True,
                              min_trade_notional: Optional[float] = None,
                              floor_round_up: float = FLOOR_ROUND_UP_TOLERANCE,
                              market: Optional[str] = None) -> dict:
    """
    Splits [start_date, end_date] into n_walk_forward_windows sequential
    windows via research_lab.backtesting_engineer.walk_forward_split()
    (imported, unmodified -- a pure date-range slicer with no intraday
    assumption). The LAST window is the true out-of-sample holdout.

    Default trade-count thresholds are lower than research_lab's intraday
    defaults (30/5) -- swing breakout/screen signals fire far less often
    than intraday setups, so each window needs enough calendar time to
    produce a meaningful trade count. Same deterministic Auditor function,
    different thresholds for a genuinely different trade-frequency regime.

    extra_columns_by_symbol: passed straight through to simulate_portfolio()
    for strategies needing a cross-sectional precomputed column (e.g.
    Minervini's RS percentile) -- sliced per-window by the caller if the
    underlying data itself is windowed (the columns must be recomputed or
    resliced consistently with `data`'s own windowing; see
    run_generic_swing_experiment()'s handling below).
    """
    windows = backtesting_engineer.walk_forward_split(start_date, end_date, n_walk_forward_windows)
    walk_forward_metrics = []
    all_trades_by_window = []
    broker_charges_total = 0.0
    # A trade too small to carry its own flat charges is skipped rather than taken at a loss it
    # cannot recover. Derived from the charge model, not chosen -- see broker_costs.py. Pass 0.0 to
    # reproduce a pre-2026-10-07 experiment, which took every signal at any size.
    # A US book pays IBKR's fees, not Indian STT/DP, and has no Indian DP-driven minimum trade. Until
    # 2026-10-29 every US backtest ran on the Indian charges and the Rs12,469 floor on a $ book.
    market = market or _market_of(data)
    if market == "us":
        from swing_research.us_equity_costs import apply_us_broker_costs
        charge_fn = apply_us_broker_costs
        default_floor = 0.0
    else:
        charge_fn, default_floor = apply_broker_costs, min_viable_notional()
    notional_floor = default_floor if min_trade_notional is None else float(min_trade_notional)

    for w_start, w_end in windows:
        windowed_data = {
            sym: date_window(df, w_start, w_end)
            for sym, df in data.items()
        }
        windowed_extra = None
        if extra_columns_by_symbol:
            windowed_extra = {
                sym: date_window(series, w_start, w_end)
                for sym, series in extra_columns_by_symbol.items()
            }
        result = simulate_portfolio(
            windowed_data, strategy, starting_capital, sector_map=sector_map,
            max_units_per_sector=max_units_per_sector, max_units_total=max_units_total,
            extra_columns_by_symbol=windowed_extra,
            min_trade_notional=notional_floor, floor_round_up=floor_round_up,
        )
        stalled = _stalled_on_floor(result, w_start, w_end)
        # Pay what a real contract note takes. Until 2026-10-07 this step did not exist: friction was
        # modelled only as a percentage (execution_realism_engine.py's 0.1% one way), so the flat
        # Rs13.5-per-scrip DP charge was invisible and the whole Indian book was accepted on
        # economics that do not exist -- live trades were paying 0.68% a round trip, not 0.2%.
        # charge_broker_costs=False restores the old, wrong numbers, for comparing against a
        # pre-2026-10-07 experiment and nothing else.
        if charge_broker_costs:
            result = charge_fn(result)
            broker_charges_total += result["broker_charges"]["total"]
        metrics = compute_metrics(result["trades"], starting_capital, result["trading_calendar"],
                                   daily_equity=result["daily_equity"])
        metrics["floor_skips"] = result.get("floor_skips", 0)
        metrics["stalled"] = stalled
        walk_forward_metrics.append(metrics)
        all_trades_by_window.append(result["trades"])

    out_of_sample_metrics = walk_forward_metrics[-1] if walk_forward_metrics else {}
    consistency_metrics = walk_forward_metrics[:-1]
    out_of_sample_trades = all_trades_by_window[-1] if all_trades_by_window else []
    all_trades = [t for trades in all_trades_by_window for t in trades]

    verdict = statistical_auditor.audit(
        consistency_metrics, out_of_sample_metrics,
        min_trades_total=min_trades_total, min_out_of_sample_trades=min_out_of_sample_trades,
        min_consistent_window_fraction=min_consistent_window_fraction,
    )

    return {
        "verdict": verdict, "walk_forward_metrics": consistency_metrics,
        "out_of_sample_metrics": out_of_sample_metrics, "out_of_sample_trades": out_of_sample_trades,
        "all_trades": all_trades, "windows": windows,
        "broker_charges_total": broker_charges_total, "broker_costs_charged": charge_broker_costs,
        "min_trade_notional": notional_floor, "floor_round_up": floor_round_up, "market": market,
    }


def _market_of(data: dict) -> str:
    """"us" when every symbol is in the frozen S&P 500 universe, else "india". Decided from the data
    rather than passed by each US runner, so a new US strategy written by the research routine gets
    US costs without anyone remembering to ask for them."""
    if not data:
        return "india"
    from swing_research.universe_us import get_swing_universe_us
    us = set(get_swing_universe_us())
    return "us" if all(sym in us for sym in data) else "india"


def _stalled_on_floor(result: dict, w_start: date, w_end: date) -> bool:
    """True when a window stopped trading because every entry fell under the minimum trade size --
    entries were refused for it, and none was taken in the second half of the window. Such a window
    is a book too small to trade, not evidence about the strategy (2026-10-29: three windows froze
    after ~8 losing trades and sat idle 3+ years, scored as losses)."""
    if not result.get("floor_skips"):
        return False
    halfway = w_start + (w_end - w_start) / 2
    entries = [t.entry_date for t in result.get("trades") or [] if getattr(t, "entry_date", None)]
    return not any(d >= halfway for d in entries)


def run_generic_swing_experiment(strategy: Strategy, published: PublishedStrategy, data: dict,
                                  start_date: date, end_date: date, starting_capital: float = 1_000_000,
                                  n_walk_forward_windows: int = 3,
                                  extra_columns_by_symbol: Optional[dict] = None,
                                  narrative_api_key: str = "",
                                  narrative_call_fn: Optional[Callable[[str], str]] = None,
                                  experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                  knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                  skip_regime_breakdown: bool = False,
                                  extra_parameters: Optional[dict] = None,
                                  walk_forward_fn: Callable = None,
                                  full_period_trade_adjuster: Optional[Callable[[list, dict], list]] = None,
                                  annualization_days: int = 252) -> str:
    """
    Full pipeline for one experiment run, for ANY swing_research.base.Strategy:
    walk-forward + audit on the strategy under test, then MA Crossover /
    Mean Reversion / Buy & Hold / Nifty 500 index computed on the SAME
    data/period/universe for the comparison table, all saved into one
    permanent experiment record.

    data: {symbol: DataFrame of daily OHLCV bars} for the full universe
    (see swing_research/universe.py), already fetched by the caller via
    data/fetch_historical.fetch_all() (read-only reuse).
    extra_columns_by_symbol: for strategies needing a cross-sectional
    precomputed column (e.g. Minervini's RS percentile,
    swing_research/cross_sectional.py) -- None for strategies that don't.
    extra_parameters: strategy-specific values to fold into the saved
    experiment's parameters.json (e.g. Turtle's unit-cap values, Minervini's
    RS threshold) -- kept generic here so this function doesn't need to
    know about any one strategy's specific knobs.

    walk_forward_fn: defaults to run_walk_forward_generic (unchanged
    behavior for every strategy that doesn't pass this) -- ADDED 2026-08-16
    so Amihud (SW-010) can swap in
    swing_research.execution_realism_engine.run_walk_forward_execution_realistic
    (pre-bound via functools.partial with its own volume-cap/illiquidity-
    cost/fill-timing parameters) instead, making the ACCEPTANCE VERDICT
    itself reflect execution-realism adjustments rather than a zero-cost,
    same-day-close backtest. Purely additive -- every prior strategy's
    call site omits this parameter and gets IDENTICAL behavior to before
    this change (verified by re-running an existing strategy's smoke test
    and confirming byte-identical output).
    full_period_trade_adjuster: if provided, applied to the continuous
    full-period run's trades (via ADDED 2026-08-16 for the same reason as
    walk_forward_fn above) BEFORE computing the comparison-table's
    headline strategy_metrics -- the RAW (unadjusted) full-period metrics
    are then saved separately under a "diagnostic_zero_cost_baseline" key
    in the experiment's metrics, never used for the audit, purely for
    transparency (see execution_realism_framework_proposal.md).
    annualization_days: bars per year for every compute_metrics() call in
    this function -- 252 (NSE trading days, the default, unchanged for
    every equity strategy) or 365 for the crypto lane
    (swing_research/crypto_lane.py), where calendar days are bars.
    """
    from strategies.ma_crossover import MACrossoverStrategy
    from strategies.mean_reversion import MeanReversionStrategy
    from strategies.market_regime import build_regime_series
    from data.fetch_historical import fetch_nifty

    if walk_forward_fn is None:
        walk_forward_fn = run_walk_forward_generic

    sector_map = _sector_map_for_trades(performance_analyst.load_sector_map())

    # --- Strategy under test: walk-forward + audit ---
    result = walk_forward_fn(
        strategy, data, starting_capital, sector_map, start_date, end_date, n_walk_forward_windows,
        extra_columns_by_symbol=extra_columns_by_symbol,
    )
    verdict = result["verdict"]
    calendar_all = sorted({d for df in data.values() for d in df.index.date})

    # A SEPARATE, continuous (non-windowed) full-period run, used ONLY for
    # the comparison-table metrics and breakdowns -- NOT for the audit
    # (that stays strictly on the windowed walk-forward/OOS trades above,
    # unchanged). Genuinely necessary, not redundant: each walk-forward
    # window resets to starting_capital independently (by design, so the
    # Auditor can judge each window on its own footing), so concatenating
    # windowed trades can never produce one coherent equity curve. This
    # engine deliberately tracks REAL compounding equity (see
    # backtesting_engine.py's module docstring) rather than research_lab's
    # fixed-starting-capital simplification, so getting a meaningful
    # CAGR/Sharpe/Sortino/max-drawdown requires actually re-running the
    # strategy continuously across the full period once.
    full_result = simulate_portfolio(data, strategy, starting_capital, sector_map=sector_map,
                                      extra_columns_by_symbol=extra_columns_by_symbol)

    diagnostic_zero_cost_baseline = None
    full_trades = full_result["trades"]
    full_daily_equity = full_result["daily_equity"]
    if full_period_trade_adjuster is not None:
        diagnostic_zero_cost_baseline = compute_metrics(
            full_trades, starting_capital, full_result["trading_calendar"], daily_equity=full_daily_equity, annualization_days=annualization_days,
        )
        from swing_research.execution_realism_engine import build_approximate_daily_equity
        full_trades = full_period_trade_adjuster(full_trades, data)
        full_daily_equity = build_approximate_daily_equity(full_trades, starting_capital, full_result["trading_calendar"])

    strategy_metrics = compute_metrics(full_trades, starting_capital,
                                        full_result["trading_calendar"], daily_equity=full_daily_equity, annualization_days=annualization_days)
    strategy_sector_breakdown = performance_analyst.compute_sector_breakdown(full_trades, sector_map)
    strategy_holding_breakdown = compute_holding_period_breakdown(full_trades)

    # One Nifty fetch, reused for both the regime breakdown and the MA
    # Crossover benchmark's own regime gate -- avoids fetching the same
    # index history twice.
    nifty_regime = None
    if not skip_regime_breakdown:
        try:
            nifty = fetch_nifty(period="max")
            nifty_regime = build_regime_series(nifty)
        except Exception as e:
            print(f"WARNING: could not fetch Nifty regime series: {e}")

    regime_breakdown = {}
    if nifty_regime is not None:
        regime_breakdown = performance_analyst.compute_regime_breakdown(full_trades, nifty_regime)

    # --- Benchmarks: same data, same period, SAME STARTING CAPITAL POOL,
    # each under its own real, disclosed capital/portfolio discipline ---
    #
    # Research Audit fix (2026-08-03): MA Crossover and Mean Reversion each
    # get ONE shared starting_capital pool via simulate_portfolio_single_unit(),
    # sized under production's REAL RISK_PER_TRADE_PCT / MAX_OPEN_POSITIONS /
    # MAX_DEPLOYED_CAPITAL_PCT / MAX_CAPITAL_PER_TRADE_PCT /
    # DAILY_LOSS_CIRCUIT_BREAKER_PCT (config/settings.py values,
    # reimplemented read-only) -- not each independently given unlimited
    # aggregate capital, which was the original comparison-fairness bug.
    # The strategy under test keeps ITS OWN documented portfolio
    # discipline (that IS its published methodology) -- the fairness
    # principle is comparable rigor, not identical numeric caps.
    #
    # Buy & Hold stays capital-DIVIDED across the universe on purpose: a
    # real passive investor does split one fixed pool across many stocks
    # simultaneously, unlike the two active single-position-at-a-time
    # strategies above.
    buy_hold_capital_per_symbol = starting_capital / max(len(data), 1)

    ma_result = simulate_portfolio_single_unit(
        data, MACrossoverStrategy, starting_capital, regime_series=nifty_regime,
    )
    mr_result = simulate_portfolio_single_unit(
        data, MeanReversionStrategy, starting_capital, regime_series=None,
    )
    ma_metrics = compute_metrics(ma_result["trades"], starting_capital, ma_result["trading_calendar"],
                                  daily_equity=ma_result["daily_equity"], annualization_days=annualization_days)
    mr_metrics = compute_metrics(mr_result["trades"], starting_capital, mr_result["trading_calendar"],
                                  daily_equity=mr_result["daily_equity"], annualization_days=annualization_days)

    buy_hold_result = benchmarks.simulate_buy_and_hold(
        data, buy_hold_capital_per_symbol, fractional_quantities=getattr(strategy, "fractional_quantities", False),
    )
    buy_hold_metrics = compute_metrics(buy_hold_result["trades"], buy_hold_result["starting_capital"],
                                        buy_hold_result["trading_calendar"], daily_equity=buy_hold_result["daily_equity"], annualization_days=annualization_days)

    if skip_regime_breakdown:
        # Same "avoid a real network call" convention as skip_regime_breakdown
        # above -- reused for the index fetch rather than a second flag,
        # since both are "skip the real Nifty network dependency" for tests.
        index_ticker, index_metrics = "skipped", {"cagr": None, "sharpe_ratio": None,
                                                    "sortino_ratio": None, "max_drawdown_pct": None}
    else:
        index_ticker, index_df = benchmarks.get_index_benchmark_series(period="max")
        index_metrics = benchmarks.compute_index_benchmark_metrics(index_df)

    comparison = {
        published.name.lower().replace(" ", "_").replace("-", ""): strategy_metrics,
        "ma_crossover_production": ma_metrics,
        "mean_reversion_production": mr_metrics,
        "buy_and_hold": buy_hold_metrics,
        f"index_benchmark_{index_ticker}": index_metrics,
    }

    if narrative_call_fn is not None:
        base_call_fn = narrative_call_fn
    else:
        from news.news_agent import call_claude
        base_call_fn = lambda p: call_claude(p, narrative_api_key, max_tokens=2048)

    narrative = performance_analyst.explain(
        published.name, {"decision": verdict.decision, "reasoning": verdict.reasoning},
        strategy_metrics, strategy_sector_breakdown, {}, regime_breakdown,
        api_key=narrative_api_key,
        call_fn=_narrative_call_with_scope_disclosure(base_call_fn, published),
    )

    universe_meta = get_universe_metadata()

    # Evidence-quality (confidence) score -- added 2026-08-04, per explicit
    # direction immediately after Minervini's INCONCLUSIVE verdict.
    # Deliberately computed from the SAME trade counts the Statistical
    # Auditor's own decision used (verdict.checks), plus the actual
    # walk-forward window count and data coverage -- see
    # swing_research/evidence_quality.py's module docstring for why this
    # is kept strictly outcome-blind (never a function of the verdict
    # itself or the metrics' sign/magnitude). Supplements, does not
    # replace, the PASS/REJECT/INCONCLUSIVE decision below.
    evidence_quality = compute_evidence_quality(
        total_trades=verdict.checks.get("total_trades", 0),
        out_of_sample_trades=verdict.checks.get("out_of_sample_trades", 0),
        windows_used=n_walk_forward_windows,
        available_trading_days=len(calendar_all),
        min_lookback_days=getattr(strategy, "min_lookback_days", 0),
    )

    exp_id = experiment_manager.next_experiment_id(experiments_dir)
    experiment_manager.save_experiment(
        exp_id=exp_id,
        hypothesis={
            "name": published.name, "mechanism": published.mechanism,
            "rationale": f"{published.variant_chosen}\n\n{published.scope_reductions}",
            "rules": published.rules,
            "selection_reasoning": "User-selected from the published-swing-research candidate report.",
        },
        parameters={
            "starting_capital": starting_capital, "universe_version": universe_meta["version"],
            "universe_symbol_count": universe_meta["symbol_count"], "n_walk_forward_windows": n_walk_forward_windows,
            "benchmark_capital_model": (
                "MA Crossover / Mean Reversion: ONE shared starting_capital pool, sized under "
                "production's real RISK_PER_TRADE_PCT=0.01 / MAX_OPEN_POSITIONS=10 / "
                "MAX_DEPLOYED_CAPITAL_PCT=0.60 / MAX_CAPITAL_PER_TRADE_PCT=0.12 / "
                "DAILY_LOSS_CIRCUIT_BREAKER_PCT=0.03 (config/settings.py values, reimplemented "
                "read-only in simulate_portfolio_single_unit()). Buy & Hold: starting_capital "
                "divided equally across the universe (a real passive-investor allocation model)."
            ),
            "transaction_costs_modeled": False, "slippage_modeled": False,
            "assumptions_impact": published.assumptions_impact,
            **(extra_parameters or {}),
        },
        data_period=f"{start_date} to {end_date}",
        metrics={
            **strategy_metrics, "walk_forward_metrics": result["walk_forward_metrics"],
            "out_of_sample_metrics": result["out_of_sample_metrics"], "audit_checks": verdict.checks,
            "sector_breakdown": strategy_sector_breakdown, "holding_period_breakdown": strategy_holding_breakdown,
            "regime_breakdown": regime_breakdown, "comparison_vs_benchmarks": comparison,
            "evidence_quality": evidence_quality,
            # Only present when full_period_trade_adjuster was used (added
            # 2026-08-16 for Amihud/SW-010) -- the RAW, zero-cost,
            # same-day-close comparison, reported for transparency ONLY.
            # The verdict/audit above was never computed from this.
            **({"diagnostic_zero_cost_baseline": diagnostic_zero_cost_baseline}
               if diagnostic_zero_cost_baseline is not None else {}),
            **({"walk_forward_diagnostic_zero_cost_metrics": result["diagnostic_walk_forward_metrics_zero_cost"]}
               if "diagnostic_walk_forward_metrics_zero_cost" in result else {}),
        },
        observations=narrative,
        verdict={"decision": verdict.decision, "reasoning": verdict.reasoning},
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
    )
    return exp_id


def run_turtle_experiment(data: dict, start_date: date, end_date: date,
                          starting_capital: float = 1_000_000, n_walk_forward_windows: int = 3,
                          narrative_api_key: str = "", narrative_call_fn: Optional[Callable[[str], str]] = None,
                          experiments_dir: str = SWING_EXPERIMENTS_DIR,
                          knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                          skip_regime_breakdown: bool = False) -> str:
    """Thin wrapper over run_generic_swing_experiment() for Turtle System 2."""
    from swing_research.strategies.turtle_system2 import TurtleSystem2Strategy
    from swing_research.published_research_analyst import TURTLE_SYSTEM_2

    turtle = TurtleSystem2Strategy()
    return run_generic_swing_experiment(
        turtle, TURTLE_SYSTEM_2, data, start_date, end_date, starting_capital, n_walk_forward_windows,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "turtle_max_units_per_symbol": turtle.max_units, "turtle_risk_pct_per_unit": turtle.risk_pct_per_unit,
            "turtle_max_units_per_sector": 6, "turtle_max_units_total": 10,
        },
    )


def run_minervini_experiment(data: dict, start_date: date, end_date: date,
                              starting_capital: float = 1_000_000, n_walk_forward_windows: int = 3,
                              narrative_api_key: str = "", narrative_call_fn: Optional[Callable[[str], str]] = None,
                              experiments_dir: str = SWING_EXPERIMENTS_DIR,
                              knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                              skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Minervini
    Trend Template Filter -- the extra step vs. Turtle is computing the
    cross-sectional RS percentile ranks ONCE up front (they don't depend on
    the walk-forward windowing itself, only on the data available up to
    each date, so a single computation over the full `data` is correct and
    reused across every window by run_walk_forward_generic()'s own
    per-window slicing of extra_columns_by_symbol).
    """
    from swing_research.strategies.minervini_trend_template_filter import MinerviniTrendTemplateFilterStrategy
    from swing_research.published_research_analyst import MINERVINI_TREND_TEMPLATE_FILTER
    from swing_research.cross_sectional import compute_rs_percentile_ranks

    rs_percentiles = compute_rs_percentile_ranks(data)
    extra_columns = {symbol: series.rename("rs_percentile") for symbol, series in rs_percentiles.items()}

    minervini = MinerviniTrendTemplateFilterStrategy()
    return run_generic_swing_experiment(
        minervini, MINERVINI_TREND_TEMPLATE_FILTER, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "minervini_risk_pct_per_unit": minervini.risk_pct_per_unit,
            "minervini_stop_loss_pct": 0.08, "minervini_rs_percentile_threshold": 70.0,
            "minervini_pyramiding": False,
        },
    )


def run_52_week_high_momentum_experiment(data: dict, start_date: date, end_date: date,
                                          starting_capital: float = 1_000_000, n_walk_forward_windows: int = 3,
                                          narrative_api_key: str = "",
                                          narrative_call_fn: Optional[Callable[[str], str]] = None,
                                          experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                          knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                          skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for 52-Week High
    Momentum -- computes the 52-week-high nearness cross-sectional
    percentile ONCE up front (same pattern as Minervini's RS percentile),
    reused across every walk-forward window by run_walk_forward_generic()'s
    own per-window slicing of extra_columns_by_symbol.
    """
    from swing_research.strategies.fifty_two_week_high_momentum import FiftyTwoWeekHighMomentumStrategy
    from swing_research.published_research_analyst import FIFTY_TWO_WEEK_HIGH_MOMENTUM
    from swing_research.cross_sectional import compute_52w_high_nearness_percentile_ranks

    nearness_percentiles = compute_52w_high_nearness_percentile_ranks(data)
    extra_columns = {symbol: series.rename("nearness_percentile") for symbol, series in nearness_percentiles.items()}

    strategy = FiftyTwoWeekHighMomentumStrategy()
    return run_generic_swing_experiment(
        strategy, FIFTY_TWO_WEEK_HIGH_MOMENTUM, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "fifty_two_week_high_momentum_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "fifty_two_week_high_momentum_stop_loss_pct": 0.08,
            "fifty_two_week_high_momentum_nearness_percentile_threshold": 90.0,
            "fifty_two_week_high_momentum_holding_period_trading_days": 126,
            "fifty_two_week_high_momentum_single_vintage": True,
            "fifty_two_week_high_momentum_percentile_based_early_exit": False,
        },
    )


def run_cross_sectional_momentum_experiment(data: dict, start_date: date, end_date: date,
                                             starting_capital: float = 1_000_000,
                                             n_walk_forward_windows: int = 3,
                                             narrative_api_key: str = "",
                                             narrative_call_fn: Optional[Callable[[str], str]] = None,
                                             experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                             knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                             skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Cross-Sectional
    Momentum -- computes the J=6-month formation-return cross-sectional
    percentile ONCE up front (same pattern as Minervini's RS percentile
    and 52-Week High Momentum's nearness percentile), reused across every
    walk-forward window by run_walk_forward_generic()'s own per-window
    slicing of extra_columns_by_symbol.
    """
    from swing_research.strategies.cross_sectional_momentum import CrossSectionalMomentumStrategy
    from swing_research.published_research_analyst import CROSS_SECTIONAL_MOMENTUM
    from swing_research.cross_sectional import compute_momentum_percentile_ranks

    momentum_percentiles = compute_momentum_percentile_ranks(data)
    extra_columns = {symbol: series.rename("momentum_percentile") for symbol, series in momentum_percentiles.items()}

    strategy = CrossSectionalMomentumStrategy()
    return run_generic_swing_experiment(
        strategy, CROSS_SECTIONAL_MOMENTUM, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "cross_sectional_momentum_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "cross_sectional_momentum_stop_loss_pct": 0.08,
            "cross_sectional_momentum_percentile_threshold": 90.0,
            "cross_sectional_momentum_formation_days": 126,
            "cross_sectional_momentum_holding_period_trading_days": 126,
            "cross_sectional_momentum_single_vintage": True,
            "cross_sectional_momentum_skip_period": False,
            "cross_sectional_momentum_percentile_based_early_exit": False,
        },
    )


def run_industry_momentum_experiment(data: dict, start_date: date, end_date: date,
                                      starting_capital: float = 1_000_000,
                                      n_walk_forward_windows: int = 3,
                                      narrative_api_key: str = "",
                                      narrative_call_fn: Optional[Callable[[str], str]] = None,
                                      experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                      knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                      skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Industry Momentum
    -- computes each stock's OWN industry's J=6-month formation-return
    cross-sectional percentile ONCE up front (same pattern as Cross-
    Sectional Momentum's own stock-level percentile), reused across every
    walk-forward window by run_walk_forward_generic()'s own per-window
    slicing of extra_columns_by_symbol. Needs the same sector_map
    run_generic_swing_experiment() itself separately loads for position
    caps/sector-breakdown reporting -- loaded again here (read-only reuse
    of performance_analyst.load_sector_map()/_sector_map_for_trades())
    because the industry percentile must exist BEFORE
    run_generic_swing_experiment() is called at all.
    """
    from swing_research.strategies.industry_momentum import IndustryMomentumStrategy
    from swing_research.published_research_analyst import INDUSTRY_MOMENTUM
    from swing_research.cross_sectional import compute_industry_momentum_percentile_ranks

    sector_map = _sector_map_for_trades(performance_analyst.load_sector_map())
    industry_percentiles = compute_industry_momentum_percentile_ranks(data, sector_map)
    extra_columns = {symbol: series.rename("industry_momentum_percentile")
                     for symbol, series in industry_percentiles.items()}

    strategy = IndustryMomentumStrategy()
    return run_generic_swing_experiment(
        strategy, INDUSTRY_MOMENTUM, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "industry_momentum_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "industry_momentum_stop_loss_pct": 0.08,
            "industry_momentum_percentile_threshold": 90.0,
            "industry_momentum_formation_days": 126,
            "industry_momentum_holding_period_trading_days": 126,
            "industry_momentum_single_vintage": True,
            "industry_momentum_skip_period": False,
            "industry_momentum_percentile_based_early_exit": False,
            "industry_momentum_weighting": "equal_weighted_industry_portfolio",
        },
    )


def run_minervini_us_experiment(data: dict, start_date: date, end_date: date,
                                 starting_capital: float = 100_000, n_walk_forward_windows: int = 3,
                                 narrative_api_key: str = "", narrative_call_fn: Optional[Callable[[str], str]] = None,
                                 experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                 knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                 skip_regime_breakdown: bool = False) -> str:
    """
    US-market counterpart to run_minervini_experiment() (added 2026-09-30) -- the EXACT SAME
    Strategy class, unmodified, against US equity `data` (S&P 500 universe,
    swing_research/universe_us.py) instead of NSE data. Nothing about the strategy's code
    changes; only the data and universe passed in by the caller does. This is a genuinely new
    backtest, not a reuse of the India PASS/REJECT verdict -- see
    published_research_analyst.MINERVINI_TREND_TEMPLATE_FILTER_US's own docstring-equivalent
    (its `distinctiveness` field) for why.

    `starting_capital` defaults to 100,000 (US dollars, not rupees -- this is only the
    backtest's internal position-sizing capital, unrelated to whatever capital a later paper
    pool is actually seeded with).
    """
    from swing_research.strategies.minervini_trend_template_filter import MinerviniTrendTemplateFilterStrategy
    from swing_research.published_research_analyst import MINERVINI_TREND_TEMPLATE_FILTER_US
    from swing_research.cross_sectional import compute_rs_percentile_ranks

    rs_percentiles = compute_rs_percentile_ranks(data)
    extra_columns = {symbol: series.rename("rs_percentile") for symbol, series in rs_percentiles.items()}

    minervini = MinerviniTrendTemplateFilterStrategy()
    return run_generic_swing_experiment(
        minervini, MINERVINI_TREND_TEMPLATE_FILTER_US, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "minervini_risk_pct_per_unit": minervini.risk_pct_per_unit,
            "minervini_stop_loss_pct": 0.08, "minervini_rs_percentile_threshold": 70.0,
            "minervini_pyramiding": False, "minervini_market": "US",
        },
    )


def run_cross_sectional_momentum_us_experiment(data: dict, start_date: date, end_date: date,
                                                starting_capital: float = 100_000,
                                                n_walk_forward_windows: int = 3,
                                                narrative_api_key: str = "",
                                                narrative_call_fn: Optional[Callable[[str], str]] = None,
                                                experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                                knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                                skip_regime_breakdown: bool = False) -> str:
    """
    US-market counterpart to run_cross_sectional_momentum_experiment() (added 2026-09-30) --
    the EXACT SAME Strategy class, unmodified, against US equity `data` (S&P 500 universe,
    swing_research/universe_us.py) instead of NSE data. See run_minervini_us_experiment()'s
    own docstring for the full reasoning (identical pattern, different strategy).
    """
    from swing_research.strategies.cross_sectional_momentum import CrossSectionalMomentumStrategy
    from swing_research.published_research_analyst import CROSS_SECTIONAL_MOMENTUM_US
    from swing_research.cross_sectional import compute_momentum_percentile_ranks

    momentum_percentiles = compute_momentum_percentile_ranks(data)
    extra_columns = {symbol: series.rename("momentum_percentile") for symbol, series in momentum_percentiles.items()}

    strategy = CrossSectionalMomentumStrategy()
    return run_generic_swing_experiment(
        strategy, CROSS_SECTIONAL_MOMENTUM_US, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "cross_sectional_momentum_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "cross_sectional_momentum_stop_loss_pct": 0.08,
            "cross_sectional_momentum_percentile_threshold": 90.0,
            "cross_sectional_momentum_formation_days": 126,
            "cross_sectional_momentum_holding_period_trading_days": 126,
            "cross_sectional_momentum_single_vintage": True,
            "cross_sectional_momentum_skip_period": False,
            "cross_sectional_momentum_percentile_based_early_exit": False,
            "cross_sectional_momentum_market": "US",
        },
    )


def run_short_term_reversal_us_experiment(data: dict, start_date: date, end_date: date,
                                           starting_capital: float = 100_000,
                                           n_walk_forward_windows: int = 3,
                                           narrative_api_key: str = "",
                                           narrative_call_fn: Optional[Callable[[str], str]] = None,
                                           experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                           knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                           skip_regime_breakdown: bool = False) -> str:
    """
    US-market counterpart to the India Short-Term Reversal strategy -- the EXACT SAME
    Strategy class, unmodified, against US equity `data` (S&P 500 universe,
    swing_research/universe_us.py) instead of NSE data. See run_minervini_us_experiment()'s own
    docstring for the full reasoning (identical pattern, different strategy). Unlike the two
    existing Pool I ports, the roadmap rates this one's expected robustness LOW (3/10): short-term
    reversal is among the most heavily documented decayed anomalies in US large-cap equities
    post-2000 -- a REJECT here is an expected, useful result, not a surprise.
    """
    from swing_research.strategies.short_term_reversal import ShortTermReversalStrategy
    from swing_research.published_research_analyst import SHORT_TERM_REVERSAL_US
    from swing_research.cross_sectional import compute_short_term_reversal_percentile_ranks

    reversal_percentiles = compute_short_term_reversal_percentile_ranks(data)
    extra_columns = {symbol: series.rename("reversal_percentile") for symbol, series in reversal_percentiles.items()}

    strategy = ShortTermReversalStrategy()
    return run_generic_swing_experiment(
        strategy, SHORT_TERM_REVERSAL_US, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "short_term_reversal_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "short_term_reversal_stop_loss_pct": 0.08,
            "short_term_reversal_percentile_threshold": 10.0,
            "short_term_reversal_formation_days": 21,
            "short_term_reversal_holding_period_trading_days": 21,
            "short_term_reversal_single_vintage": True,
            "short_term_reversal_market": "US",
        },
    )


def run_high_volume_return_premium_us_experiment(data: dict, start_date: date, end_date: date,
                                                  starting_capital: float = 100_000,
                                                  n_walk_forward_windows: int = 3,
                                                  narrative_api_key: str = "",
                                                  narrative_call_fn: Optional[Callable[[str], str]] = None,
                                                  experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                                  knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                                  skip_regime_breakdown: bool = False) -> str:
    """
    US-market counterpart to run_high_volume_return_premium_experiment() -- the EXACT SAME
    Strategy class, unmodified, against US equity `data` (S&P 500 universe,
    swing_research/universe_us.py) instead of NSE data. See run_minervini_us_experiment()'s own
    docstring for the full reasoning (identical pattern, different strategy). Gervais, Kaniel &
    Mingelgrin (2001)'s own sample is US (NYSE), so this is closer to the paper's native market
    than the India application ever was -- but see
    published_research_analyst.HIGH_VOLUME_RETURN_PREMIUM_US's own distinctiveness note for the
    modern-market-structure caveat the roadmap flags for this candidate specifically.
    """
    from swing_research.strategies.high_volume_return_premium import HighVolumeReturnPremiumStrategy
    from swing_research.published_research_analyst import HIGH_VOLUME_RETURN_PREMIUM_US
    from swing_research.cross_sectional import compute_volume_shock_percentile_ranks

    volume_shock_percentiles = compute_volume_shock_percentile_ranks(data)
    extra_columns = {symbol: series.rename("volume_shock_percentile")
                     for symbol, series in volume_shock_percentiles.items()}

    strategy = HighVolumeReturnPremiumStrategy()
    return run_generic_swing_experiment(
        strategy, HIGH_VOLUME_RETURN_PREMIUM_US, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "high_volume_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "high_volume_stop_loss_pct": 0.08,
            "high_volume_percentile_threshold": 90.0,
            "high_volume_shock_recent_days": 5,
            "high_volume_shock_baseline_days": 252,
            "high_volume_holding_period_trading_days": 21,
            "high_volume_single_vintage": True,
            "high_volume_percentile_based_early_exit": False,
            "high_volume_market": "US",
        },
    )


def run_max_effect_us_experiment(data: dict, start_date: date, end_date: date,
                                  starting_capital: float = 100_000,
                                  n_walk_forward_windows: int = 3,
                                  narrative_api_key: str = "",
                                  narrative_call_fn: Optional[Callable[[str], str]] = None,
                                  experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                  knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                  skip_regime_breakdown: bool = False) -> str:
    """
    US-market counterpart to run_max_effect_experiment() -- the EXACT SAME Strategy class,
    unmodified, against US equity `data` (S&P 500 universe, swing_research/universe_us.py)
    instead of NSE data. See run_minervini_us_experiment()'s own docstring for the full
    reasoning (identical pattern, different strategy). Bali, Cakici & Whitelaw (2011)'s own
    sample is US (CRSP), so this is closer to the paper's native market than the India
    application ever was -- but see published_research_analyst.MAX_EFFECT_US's own
    distinctiveness note for the large-cap/IVOL-attribution caveat the roadmap flags for this
    candidate specifically.
    """
    from swing_research.strategies.max_effect import MaxEffectStrategy
    from swing_research.published_research_analyst import MAX_EFFECT_US
    from swing_research.cross_sectional import compute_max_effect_percentile_ranks

    max_effect_percentiles = compute_max_effect_percentile_ranks(data)
    extra_columns = {symbol: series.rename("max_effect_percentile")
                     for symbol, series in max_effect_percentiles.items()}

    strategy = MaxEffectStrategy()
    return run_generic_swing_experiment(
        strategy, MAX_EFFECT_US, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "max_effect_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "max_effect_stop_loss_pct": 0.08,
            "max_effect_percentile_threshold": 10.0,
            "max_effect_formation_days": 21,
            "max_effect_holding_period_trading_days": 21,
            "max_effect_single_vintage": True,
            "max_effect_percentile_based_early_exit": False,
            "max_effect_variant": "MAX(1) -- single highest daily return in trailing month",
            "max_effect_market": "US",
        },
    )


def run_turn_of_month_us_experiment(data: dict, start_date: date, end_date: date,
                                     starting_capital: float = 100_000, n_walk_forward_windows: int = 3,
                                     narrative_api_key: str = "", narrative_call_fn: Optional[Callable[[str], str]] = None,
                                     experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                     knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                     skip_regime_breakdown: bool = False) -> str:
    """
    US-market counterpart to run_turn_of_month_experiment() -- the EXACT SAME Strategy class
    (TurnOfMonthStrategy) and the EXACT SAME per-month combined-rank diversification fix
    (compute_monthly_eligibility()), unmodified, against US equity `data` (S&P 500 universe,
    swing_research/universe_us.py) instead of NSE data. See run_minervini_us_experiment()'s own
    docstring for the full reasoning (identical pattern, different strategy). Ariel (1987)'s own
    sample is US, so this is closer to the paper's native market than the India application ever
    was -- but see published_research_analyst.TURN_OF_MONTH_US's own distinctiveness note for why
    that proximity doesn't raise this candidate's research value (the signal is a pure calendar
    date, not a mechanism that gains new information from being tested in a different market).

    `starting_capital` defaults to 100,000 (US dollars, not rupees -- this is only the backtest's
    internal position-sizing capital, unrelated to whatever capital a later paper pool is
    actually seeded with).
    """
    from swing_research.strategies.turn_of_month import (
        ELIGIBLE_PER_MONTH, TurnOfMonthStrategy, compute_monthly_eligibility,
    )
    from swing_research.published_research_analyst import TURN_OF_MONTH_US

    eligibility_columns = compute_monthly_eligibility(data)

    strategy = TurnOfMonthStrategy()
    return run_generic_swing_experiment(
        strategy, TURN_OF_MONTH_US, data, start_date, end_date, starting_capital, n_walk_forward_windows,
        extra_columns_by_symbol=eligibility_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "turn_of_month_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "turn_of_month_stop_loss_pct": 0.08,
            "turn_of_month_exit_lag_trading_days": 3,
            "turn_of_month_no_cross_sectional_selection": True,
            "turn_of_month_percentile_based_early_exit": False,
            "turn_of_month_eligible_per_month": ELIGIBLE_PER_MONTH,
            "turn_of_month_market": "US",
        },
    )


def run_overnight_return_us_experiment(data: dict, start_date: date, end_date: date,
                                        starting_capital: float = 100_000,
                                        n_walk_forward_windows: int = 3,
                                        narrative_api_key: str = "",
                                        narrative_call_fn: Optional[Callable[[str], str]] = None,
                                        experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                        knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                        skip_regime_breakdown: bool = False) -> str:
    """
    US-market counterpart to run_overnight_return_experiment() -- the EXACT SAME Strategy class
    (OvernightReturnAnomalyStrategy), unmodified, against US equity `data` (S&P 500 universe,
    swing_research/universe_us.py) instead of NSE data. See run_minervini_us_experiment()'s own
    docstring for the full reasoning (identical pattern, different strategy).

    CRITICAL, UNLIKE most other US ports: this strategy's entire edge IS the close-to-open gap, so
    it is exactly as sensitive to fill timing here as run_overnight_return_experiment() found for
    India (EXP-076 REJECT under next_day_open, re-run as EXP-078 under close_to_next_open -- see
    that function's own docstring and OVERNIGHT_RETURN_ANOMALY's module docstring for the full
    history). This wrapper therefore reuses the SAME walk_forward_fn=
    execution_realism_engine.run_walk_forward_execution_realistic / full_period_trade_adjuster
    pairing, pre-bound with fill_timing="close_to_next_open" ONLY -- not the platform default
    "next_day_open" a generic US port would otherwise get. Using next_day_open here would shift
    BOTH legs to an Open price (Open(t+1) to Open(t+2), a full extra intraday session the source
    papers say moves OPPOSITE the effect under test), silently producing a meaningless verdict --
    exactly the failure mode research_roadmap.CandidateProfile's own known_weaknesses note for
    this candidate warns must be checked before this backtest can be trusted. Lou, Polk & Skouras
    (2019) and Berkman et al. (2012) are themselves US-sample studies, so this is closer to the
    papers' own native market than the India application ever was.
    """
    from functools import partial

    from swing_research.strategies.overnight_return_anomaly import OvernightReturnAnomalyStrategy
    from swing_research.published_research_analyst import OVERNIGHT_RETURN_ANOMALY_US
    from swing_research.cross_sectional import compute_overnight_return_percentile_ranks
    from swing_research.execution_realism_engine import (
        apply_execution_realism, run_walk_forward_execution_realistic,
    )

    overnight_percentiles = compute_overnight_return_percentile_ranks(data)
    extra_columns = {symbol: series.rename("overnight_percentile") for symbol, series in overnight_percentiles.items()}

    execution_realism_kwargs = dict(fill_timing="close_to_next_open")
    walk_forward_fn = partial(run_walk_forward_execution_realistic, **execution_realism_kwargs)

    def full_period_trade_adjuster(trades: list, full_data: dict) -> list:
        return apply_execution_realism(trades, full_data, **execution_realism_kwargs)["trades"]

    strategy = OvernightReturnAnomalyStrategy()
    return run_generic_swing_experiment(
        strategy, OVERNIGHT_RETURN_ANOMALY_US, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        walk_forward_fn=walk_forward_fn, full_period_trade_adjuster=full_period_trade_adjuster,
        extra_parameters={
            "overnight_return_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "overnight_return_stop_loss_pct": 0.08,
            "overnight_return_percentile_threshold": 90.0,
            "overnight_return_formation_days": 21,
            "overnight_return_holding_period_trading_days": 1,
            "overnight_return_single_vintage": True,
            "overnight_return_percentile_based_early_exit": False,
            "overnight_return_market": "US",
            "transaction_costs_modeled": False, "slippage_modeled": False,
            "execution_realism_config": {
                "fill_timing": "close_to_next_open",
                "methodology_note": (
                    "Same fill-timing fix the India version needed (see "
                    "run_overnight_return_experiment()'s own docstring): next_day_open shifts BOTH "
                    "entry and exit to an Open price, spanning a full extra intraday session the "
                    "source papers say moves opposite the effect under test. close_to_next_open "
                    "leaves entry at that day's Close and substitutes only exit_date's own Open, "
                    "giving the pure Close(entry_date) -> Open(exit_date) overnight round trip the "
                    "papers describe. Applied from this strategy's FIRST US run -- there is no "
                    "contaminated prior US run to correct, unlike the India EXP-076 history."
                ),
            },
        },
    )


def run_downside_beta_us_experiment(data: dict, start_date: date, end_date: date,
                                    starting_capital: float = 100_000,
                                    n_walk_forward_windows: int = 3,
                                    narrative_api_key: str = "",
                                    narrative_call_fn: Optional[Callable[[str], str]] = None,
                                    experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                    knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                    skip_regime_breakdown: bool = False,
                                    market_close=None, warm_up_days: int = 365) -> str:
    """
    US-market counterpart to run_downside_beta_experiment() (added 2026-11-18) -- the EXACT SAME
    Strategy class (DownsideBetaStrategy), unmodified, against US equity `data` (S&P 500
    universe, swing_research/universe_us.py) instead of NSE data. See
    run_minervini_us_experiment()'s own docstring for the full reasoning (identical pattern,
    different strategy). Ang, Chen & Xing (2006)'s own sample IS US (CRSP) equities, so this is
    the factor's home market, not a transplant, unlike the India application -- see
    published_research_analyst.DOWNSIDE_BETA_US's own distinctiveness note.

    The only input that changes for this market: `market_close` defaults to the S&P 500 index
    (^GSPC, data.fetch_historical.fetch_sp500_index) in place of Nifty 50. Same warm-up-year
    convention as the India wrapper -- the estimator needs a full year of daily returns, so the
    walk-forward judgement starts `warm_up_days` after the data start.

    `starting_capital` defaults to 100,000 (US dollars, not rupees -- this is only the
    backtest's internal position-sizing capital, unrelated to whatever capital a later paper
    pool is actually seeded with).
    """
    from datetime import timedelta
    from swing_research.strategies.downside_beta import (
        DownsideBetaStrategy, DOWNSIDE_BETA_PERCENTILE_THRESHOLD, HOLDING_PERIOD_DAYS, STOP_LOSS_PCT,
    )
    from swing_research.published_research_analyst import DOWNSIDE_BETA_US
    from swing_research.cross_sectional import DOWNSIDE_BETA_LOOKBACK_DAYS, compute_downside_beta_percentile_ranks

    if market_close is None:
        from data.fetch_historical import fetch_sp500_index
        market_close = fetch_sp500_index(period="max")["Close"]
    percentiles = compute_downside_beta_percentile_ranks(data, market_close)
    extra_columns = {symbol: series.rename("downside_beta_percentile") for symbol, series in percentiles.items()}

    judged_start = start_date + timedelta(days=warm_up_days)
    if judged_start >= end_date:
        judged_start = start_date
    strategy = DownsideBetaStrategy()
    return run_generic_swing_experiment(
        strategy, DOWNSIDE_BETA_US, data, judged_start, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "downside_beta_lookback_days": DOWNSIDE_BETA_LOOKBACK_DAYS,
            "downside_beta_percentile_threshold": DOWNSIDE_BETA_PERCENTILE_THRESHOLD,
            "downside_beta_side": "TOP quintile (highest downside beta) -- the paper's premium side",
            "downside_beta_market": "S&P 500 index (^GSPC), aligned and forward-filled per stock",
            "downside_beta_holding_period_trading_days": HOLDING_PERIOD_DAYS,
            "downside_beta_stop_loss_pct": STOP_LOSS_PCT, "downside_beta_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "downside_beta_single_vintage": True,
            "data_start_with_warm_up": start_date.isoformat(), "walk_forward_judged_from": judged_start.isoformat(),
            "warm_up_days": warm_up_days,
        },
    )


def run_price_delay_factor_us_experiment(data: dict, start_date: date, end_date: date,
                                         starting_capital: float = 100_000,
                                         n_walk_forward_windows: int = 3,
                                         narrative_api_key: str = "",
                                         narrative_call_fn: Optional[Callable[[str], str]] = None,
                                         experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                         knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                         skip_regime_breakdown: bool = False,
                                         market_close=None, warm_up_days: int = 1095) -> str:
    """
    Hou & Moskowitz (2005) price delay (added 2026-11-25) -- the US lane's first GENUINELY NEW
    factor mechanism (no India sibling; see published_research_analyst.PRICE_DELAY_FACTOR_US's
    own distinctiveness note and this candidate's research_roadmap.py entry,
    key="us_price_delay_factor"). The percentile is computed ONCE on the full data (S&P 500
    index as the market, fetched here unless market_close is passed) and windowed by date like
    every other cross-sectional signal in this program.

    UNLIKE the warm_up_days=365 convention used by downside_beta (a 252-trading-day/1-year
    estimator), this estimator needs a rolling ~3-YEAR (156-week) window of weekly returns
    before a single delay value can even be formed -- so warm_up_days defaults to 1095 (~3
    years) here, not 365. Without this the first ~3 years of the walk-forward judgement would be
    blind, the same cold-start problem downside_beta's own warm_up_days fix (EXP-083) addressed
    for its shorter 1-year estimator. The full-period comparison run still uses all the data (it
    simply has no signals in the warm-up window).

    `starting_capital` defaults to 100,000 (US dollars -- this is only the backtest's internal
    position-sizing capital, unrelated to whatever capital a later paper pool is seeded with).
    """
    from datetime import timedelta
    from swing_research.strategies.price_delay_factor import (
        PriceDelayFactorStrategy, PRICE_DELAY_PERCENTILE_THRESHOLD, HOLDING_PERIOD_DAYS, STOP_LOSS_PCT,
    )
    from swing_research.published_research_analyst import PRICE_DELAY_FACTOR_US
    from swing_research.cross_sectional import (
        PRICE_DELAY_LOOKBACK_WEEKS, PRICE_DELAY_NUM_LAGS, compute_price_delay_percentile_ranks,
    )

    if market_close is None:
        from data.fetch_historical import fetch_sp500_index
        market_close = fetch_sp500_index(period="max")["Close"]
    percentiles = compute_price_delay_percentile_ranks(data, market_close)
    extra_columns = {symbol: series.rename("price_delay_percentile") for symbol, series in percentiles.items()}

    judged_start = start_date + timedelta(days=warm_up_days)
    if judged_start >= end_date:
        judged_start = start_date
    strategy = PriceDelayFactorStrategy()
    return run_generic_swing_experiment(
        strategy, PRICE_DELAY_FACTOR_US, data, judged_start, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "price_delay_lookback_weeks": PRICE_DELAY_LOOKBACK_WEEKS,
            "price_delay_num_lags": PRICE_DELAY_NUM_LAGS,
            "price_delay_percentile_threshold": PRICE_DELAY_PERCENTILE_THRESHOLD,
            "price_delay_side": "TOP decile (highest price delay) -- the paper's premium side",
            "price_delay_market": "S&P 500 index (^GSPC), aligned and forward-filled per stock",
            "price_delay_holding_period_trading_days": HOLDING_PERIOD_DAYS,
            "price_delay_stop_loss_pct": STOP_LOSS_PCT, "price_delay_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "price_delay_single_vintage": True,
            "data_start_with_warm_up": start_date.isoformat(), "walk_forward_judged_from": judged_start.isoformat(),
            "warm_up_days": warm_up_days,
        },
    )


def run_amihud_experiment(data: dict, start_date: date, end_date: date,
                          starting_capital: float = 1_000_000,
                          n_walk_forward_windows: int = 3,
                          narrative_api_key: str = "",
                          narrative_call_fn: Optional[Callable[[str], str]] = None,
                          experiments_dir: str = SWING_EXPERIMENTS_DIR,
                          knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                          skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Amihud
    Illiquidity Premium -- computes the 252-day ILLIQ cross-sectional
    percentile ONCE up front (same pattern as every prior cross-sectional
    strategy), reused across every walk-forward window.

    UNLIKE every prior strategy: passes walk_forward_fn=
    execution_realism_engine.run_walk_forward_execution_realistic (instead
    of the default run_walk_forward_generic) and a
    full_period_trade_adjuster, both pre-bound with the SAME fixed,
    pre-declared configuration (5% trailing-20-day-ADV position cap,
    ILLIQ-derived cost calibrated ONCE from this run's own data via
    execution_realism_engine.calibrate_illiq_cost_k()'s default anchor,
    next-day-open fills) -- so the ACCEPTANCE VERDICT and the headline
    comparison-table metrics both reflect execution-realism, not a
    zero-cost, same-day-close backtest. The raw zero-cost numbers are
    still computed and saved (see run_generic_swing_experiment()'s
    "diagnostic_zero_cost_baseline" / "walk_forward_diagnostic_zero_cost_metrics"
    keys) but are explicitly NOT used for the verdict. illiq_cost_k is
    calibrated once here and reused identically for every window and the
    full-period run -- never re-tuned based on any result.
    """
    from functools import partial

    from swing_research.strategies.amihud_illiquidity import AmihudIlliquidityStrategy
    from swing_research.published_research_analyst import AMIHUD_ILLIQUIDITY_PREMIUM
    from swing_research.cross_sectional import compute_amihud_illiq_percentile_ranks
    from swing_research.execution_realism_engine import (
        apply_execution_realism, calibrate_illiq_cost_k, run_walk_forward_execution_realistic,
    )

    illiq_percentiles = compute_amihud_illiq_percentile_ranks(data)
    extra_columns = {symbol: series.rename("illiq_percentile") for symbol, series in illiq_percentiles.items()}

    illiq_cost_k = calibrate_illiq_cost_k(data)
    execution_realism_kwargs = dict(max_participation_pct_of_adv=0.05, illiq_cost_k=illiq_cost_k,
                                     fill_timing="next_day_open")

    walk_forward_fn = partial(run_walk_forward_execution_realistic, **execution_realism_kwargs)

    def full_period_trade_adjuster(trades: list, full_data: dict) -> list:
        return apply_execution_realism(trades, full_data, **execution_realism_kwargs)["trades"]

    strategy = AmihudIlliquidityStrategy()
    return run_generic_swing_experiment(
        strategy, AMIHUD_ILLIQUIDITY_PREMIUM, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        walk_forward_fn=walk_forward_fn, full_period_trade_adjuster=full_period_trade_adjuster,
        extra_parameters={
            "amihud_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "amihud_stop_loss_pct": 0.08,
            "amihud_illiq_percentile_threshold": 90.0,
            "amihud_formation_days": 252,
            "amihud_holding_period_trading_days": 21,
            "amihud_single_vintage": True,
            "amihud_percentile_based_early_exit": False,
            "transaction_costs_modeled": True, "slippage_modeled": True,
            "execution_realism_config": {
                "max_participation_pct_of_adv": 0.05, "illiq_cost_k": illiq_cost_k,
                "illiq_cost_calibration_anchor": "10bps one-way at Rs.100,000 for a median-ILLIQ universe stock",
                "fill_timing": "next_day_open",
                "methodology_note": (
                    "See execution_realism_framework_proposal.md and execution_realism_engine.py. "
                    "Verdict and headline comparison-table metrics both reflect this configuration; "
                    "the zero-cost baseline is saved separately for transparency only, under "
                    "diagnostic_zero_cost_baseline / walk_forward_diagnostic_zero_cost_metrics."
                ),
            },
        },
    )


def run_betting_against_beta_experiment(data: dict, start_date: date, end_date: date,
                                         starting_capital: float = 1_000_000,
                                         n_walk_forward_windows: int = 3,
                                         narrative_api_key: str = "",
                                         narrative_call_fn: Optional[Callable[[str], str]] = None,
                                         experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                         knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                         skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Betting Against
    Beta -- computes the shrunk-beta cross-sectional percentile ONCE up
    front (same pattern as every prior cross-sectional strategy), reused
    across every walk-forward window by run_walk_forward_generic()'s own
    per-window slicing of extra_columns_by_symbol.

    First strategy in this program needing an EXTERNAL market-index series
    (Nifty 50) as an input to its own cross-sectional signal, not just each
    symbol's own price history -- fetched here via data.fetch_historical.fetch_nifty()
    (period="max", read-only reuse, same source already used for the regime
    gate/breakdown elsewhere in this function), independent of whatever
    period `data` itself covers (compute_shrunk_beta_percentile_ranks()
    reindexes the market series to each symbol's own dates, so a shorter
    `data` window -- e.g. the recent-period check's 3-year slice -- is
    handled correctly without a second, differently-windowed Nifty fetch).
    """
    from swing_research.strategies.betting_against_beta import BettingAgainstBetaStrategy
    from swing_research.published_research_analyst import BETTING_AGAINST_BETA
    from swing_research.cross_sectional import compute_shrunk_beta_percentile_ranks
    from data.fetch_historical import fetch_nifty

    nifty = fetch_nifty(period="max")
    beta_percentiles = compute_shrunk_beta_percentile_ranks(data, nifty["Close"])
    extra_columns = {symbol: series.rename("beta_percentile") for symbol, series in beta_percentiles.items()}

    strategy = BettingAgainstBetaStrategy()
    return run_generic_swing_experiment(
        strategy, BETTING_AGAINST_BETA, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "betting_against_beta_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "betting_against_beta_stop_loss_pct": 0.08,
            "betting_against_beta_percentile_threshold": 10.0,
            "betting_against_beta_lookback_days": 252,
            "betting_against_beta_correlation_return_lag_days": 3,
            "betting_against_beta_shrinkage_weight": 0.6,
            "betting_against_beta_holding_period_trading_days": 21,
            "betting_against_beta_single_vintage": True,
            "betting_against_beta_percentile_based_early_exit": False,
        },
    )


def run_nifty_alpha_jensens_experiment(data: dict, start_date: date, end_date: date,
                                        starting_capital: float = 1_000_000,
                                        n_walk_forward_windows: int = 3,
                                        narrative_api_key: str = "",
                                        narrative_call_fn: Optional[Callable[[str], str]] = None,
                                        experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                        knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                        skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Jensen's Alpha
    Selection -- computes the Jensen's-Alpha cross-sectional percentile
    ONCE up front (same pattern as every prior cross-sectional strategy),
    reused across every walk-forward window by run_walk_forward_generic()'s
    own per-window slicing of extra_columns_by_symbol.

    Same EXTERNAL market-index series (Nifty 50) dependency as
    run_betting_against_beta_experiment() -- fetched here via
    data.fetch_historical.fetch_nifty() (period="max", read-only reuse),
    independent of whatever period `data` itself covers.
    """
    from swing_research.strategies.nifty_alpha_jensens import NiftyAlphaJensensStrategy
    from swing_research.published_research_analyst import NIFTY_ALPHA_JENSENS
    from swing_research.cross_sectional import compute_nifty_alpha_jensens_percentile_ranks
    from data.fetch_historical import fetch_nifty

    nifty = fetch_nifty(period="max")
    alpha_percentiles = compute_nifty_alpha_jensens_percentile_ranks(data, nifty["Close"])
    extra_columns = {symbol: series.rename("nifty_alpha_jensens_percentile") for symbol, series in alpha_percentiles.items()}

    strategy = NiftyAlphaJensensStrategy()
    return run_generic_swing_experiment(
        strategy, NIFTY_ALPHA_JENSENS, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "nifty_alpha_jensens_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "nifty_alpha_jensens_stop_loss_pct": 0.08,
            "nifty_alpha_jensens_percentile_threshold": 90.0,
            "nifty_alpha_jensens_lookback_days": 252,
            "nifty_alpha_jensens_holding_period_trading_days": 126,
            "nifty_alpha_jensens_single_vintage": True,
            "nifty_alpha_jensens_percentile_based_early_exit": False,
        },
    )


def run_nifty_alpha_low_volatility_30_experiment(data: dict, start_date: date, end_date: date,
                                                  starting_capital: float = 1_000_000,
                                                  n_walk_forward_windows: int = 3,
                                                  narrative_api_key: str = "",
                                                  narrative_call_fn: Optional[Callable[[str], str]] = None,
                                                  experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                                  knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                                  skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Combined
    Alpha + Low-Volatility Screen (Nifty Alpha Low-Volatility 30
    methodology) -- computes the combined cross-sectional percentile ONCE
    up front (same pattern as every prior cross-sectional strategy),
    reused across every walk-forward window by run_walk_forward_generic()'s
    own per-window slicing of extra_columns_by_symbol.

    Same EXTERNAL market-index series (Nifty 50) dependency as
    run_nifty_alpha_jensens_experiment() -- the Alpha leg needs it, the
    Low-Volatility leg does not, so it is fetched here and threaded
    through unconditionally (same convention as every prior strategy
    needing a market-index series), fetched via
    data.fetch_historical.fetch_nifty() (period="max", read-only reuse),
    independent of whatever period `data` itself covers.
    """
    from swing_research.strategies.nifty_alpha_low_volatility_30 import NiftyAlphaLowVolatility30Strategy
    from swing_research.published_research_analyst import NIFTY_ALPHA_LOW_VOLATILITY_30
    from swing_research.cross_sectional import compute_nifty_alpha_low_volatility_30_percentile_ranks
    from data.fetch_historical import fetch_nifty

    nifty = fetch_nifty(period="max")
    combined_percentiles = compute_nifty_alpha_low_volatility_30_percentile_ranks(data, nifty["Close"])
    extra_columns = {
        symbol: series.rename("nifty_alpha_low_volatility_30_percentile")
        for symbol, series in combined_percentiles.items()
    }

    strategy = NiftyAlphaLowVolatility30Strategy()
    return run_generic_swing_experiment(
        strategy, NIFTY_ALPHA_LOW_VOLATILITY_30, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "nifty_alpha_low_volatility_30_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "nifty_alpha_low_volatility_30_stop_loss_pct": 0.08,
            "nifty_alpha_low_volatility_30_percentile_threshold": 90.0,
            "nifty_alpha_low_volatility_30_alpha_lookback_days": 252,
            "nifty_alpha_low_volatility_30_low_vol_lookback_days": 252,
            "nifty_alpha_low_volatility_30_holding_period_trading_days": 126,
            "nifty_alpha_low_volatility_30_single_vintage": True,
            "nifty_alpha_low_volatility_30_percentile_based_early_exit": False,
            "nifty_alpha_low_volatility_30_combination_method": "percentile-rank each leg, average 50/50, percentile-rank once more",
        },
    )


def run_short_term_reversal_experiment(data: dict, start_date: date, end_date: date,
                                        starting_capital: float = 1_000_000,
                                        n_walk_forward_windows: int = 3,
                                        narrative_api_key: str = "",
                                        narrative_call_fn: Optional[Callable[[str], str]] = None,
                                        experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                        knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                        skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Short-Term
    Reversal -- computes the 1-month formation-return cross-sectional
    percentile ONCE up front (same pattern as every prior cross-sectional
    strategy), reused across every walk-forward window by
    run_walk_forward_generic()'s own per-window slicing of
    extra_columns_by_symbol.
    """
    from swing_research.strategies.short_term_reversal import ShortTermReversalStrategy
    from swing_research.published_research_analyst import SHORT_TERM_REVERSAL
    from swing_research.cross_sectional import compute_short_term_reversal_percentile_ranks

    reversal_percentiles = compute_short_term_reversal_percentile_ranks(data)
    extra_columns = {symbol: series.rename("reversal_percentile") for symbol, series in reversal_percentiles.items()}

    strategy = ShortTermReversalStrategy()
    return run_generic_swing_experiment(
        strategy, SHORT_TERM_REVERSAL, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "short_term_reversal_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "short_term_reversal_stop_loss_pct": 0.08,
            "short_term_reversal_percentile_threshold": 10.0,
            "short_term_reversal_formation_days": 21,
            "short_term_reversal_holding_period_trading_days": 21,
            "short_term_reversal_single_vintage": True,
            "short_term_reversal_percentile_based_early_exit": False,
        },
    )


def run_max_effect_experiment(data: dict, start_date: date, end_date: date,
                               starting_capital: float = 1_000_000,
                               n_walk_forward_windows: int = 3,
                               narrative_api_key: str = "",
                               narrative_call_fn: Optional[Callable[[str], str]] = None,
                               experiments_dir: str = SWING_EXPERIMENTS_DIR,
                               knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                               skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for MAX Effect
    (Lottery-Demand Anomaly) -- computes the 1-month trailing MAX(1)
    cross-sectional percentile ONCE up front (same pattern as every prior
    cross-sectional strategy), reused across every walk-forward window by
    run_walk_forward_generic()'s own per-window slicing of
    extra_columns_by_symbol.
    """
    from swing_research.strategies.max_effect import MaxEffectStrategy
    from swing_research.published_research_analyst import MAX_EFFECT
    from swing_research.cross_sectional import compute_max_effect_percentile_ranks

    max_effect_percentiles = compute_max_effect_percentile_ranks(data)
    extra_columns = {symbol: series.rename("max_effect_percentile") for symbol, series in max_effect_percentiles.items()}

    strategy = MaxEffectStrategy()
    return run_generic_swing_experiment(
        strategy, MAX_EFFECT, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "max_effect_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "max_effect_stop_loss_pct": 0.08,
            "max_effect_percentile_threshold": 10.0,
            "max_effect_formation_days": 21,
            "max_effect_holding_period_trading_days": 21,
            "max_effect_single_vintage": True,
            "max_effect_percentile_based_early_exit": False,
            "max_effect_variant": "MAX(1) -- single highest daily return in trailing month",
        },
    )


def run_turnover_liquidity_experiment(data: dict, start_date: date, end_date: date,
                                       starting_capital: float = 1_000_000,
                                       n_walk_forward_windows: int = 3,
                                       narrative_api_key: str = "",
                                       narrative_call_fn: Optional[Callable[[str], str]] = None,
                                       experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                       knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                       skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Turnover /
    Liquidity Anomaly -- computes the 1-month trailing average-turnover
    cross-sectional percentile ONCE up front (same pattern as every prior
    cross-sectional strategy), reused across every walk-forward window by
    run_walk_forward_generic()'s own per-window slicing of
    extra_columns_by_symbol. The one addition versus every prior
    cross-sectional strategy: a shares-outstanding SNAPSHOT fetch (see
    data/fetch_shares_outstanding.py's module docstring for the disclosed
    historical-series limitation this implies).
    """
    from swing_research.strategies.turnover_liquidity import TurnoverLiquidityStrategy
    from swing_research.published_research_analyst import TURNOVER_LIQUIDITY
    from swing_research.cross_sectional import compute_turnover_percentile_ranks
    from data.fetch_shares_outstanding import get_shares_outstanding

    shares_outstanding = get_shares_outstanding(list(data.keys()), max_age_days=30)
    turnover_percentiles = compute_turnover_percentile_ranks(data, shares_outstanding)
    extra_columns = {symbol: series.rename("turnover_percentile") for symbol, series in turnover_percentiles.items()}

    strategy = TurnoverLiquidityStrategy()
    return run_generic_swing_experiment(
        strategy, TURNOVER_LIQUIDITY, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "turnover_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "turnover_stop_loss_pct": 0.08,
            "turnover_percentile_threshold": 10.0,
            "turnover_formation_days": 21,
            "turnover_holding_period_trading_days": 21,
            "turnover_single_vintage": True,
            "turnover_percentile_based_early_exit": False,
            "shares_outstanding_symbols_found": len(shares_outstanding),
            "shares_outstanding_symbols_requested": len(data),
        },
    )


def run_size_premium_banz_experiment(data: dict, start_date: date, end_date: date,
                                      starting_capital: float = 1_000_000,
                                      n_walk_forward_windows: int = 3,
                                      narrative_api_key: str = "",
                                      narrative_call_fn: Optional[Callable[[str], str]] = None,
                                      experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                      knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                      skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Size Premium /
    Banz (1981) -- computes the point-in-time market-capitalization
    cross-sectional percentile ONCE up front (same pattern as Turnover /
    Liquidity), reused across every walk-forward window by
    run_walk_forward_generic()'s own per-window slicing of
    extra_columns_by_symbol. No formation-window averaging and no warm-up
    delay are needed (unlike this program's other long-holding-period
    strategies, e.g. Realized Low Volatility): market cap is a point-in-
    time figure, valid from the very first bar that has both a Close and a
    shares-outstanding snapshot. Same shares-outstanding snapshot fetch as
    Turnover / Liquidity (see data/fetch_shares_outstanding.py's module
    docstring for the disclosed historical-series limitation this implies).
    """
    from swing_research.strategies.size_premium_banz import SizePremiumBanzStrategy
    from swing_research.published_research_analyst import SIZE_PREMIUM_BANZ
    from swing_research.cross_sectional import compute_market_cap_percentile_ranks
    from data.fetch_shares_outstanding import get_shares_outstanding

    shares_outstanding = get_shares_outstanding(list(data.keys()), max_age_days=30)
    market_cap_percentiles = compute_market_cap_percentile_ranks(data, shares_outstanding)
    extra_columns = {symbol: series.rename("market_cap_percentile")
                     for symbol, series in market_cap_percentiles.items()}

    strategy = SizePremiumBanzStrategy()
    return run_generic_swing_experiment(
        strategy, SIZE_PREMIUM_BANZ, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "size_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "size_stop_loss_pct": 0.08,
            "size_percentile_threshold": 10.0,
            "size_formation_window": "point-in-time (no averaging) -- see module docstring",
            "size_holding_period_trading_days": 252,
            "size_single_vintage": True,
            "size_percentile_based_early_exit": False,
            "shares_outstanding_symbols_found": len(shares_outstanding),
            "shares_outstanding_symbols_requested": len(data),
        },
    )


def run_idiosyncratic_volatility_experiment(data: dict, start_date: date, end_date: date,
                                             starting_capital: float = 1_000_000,
                                             n_walk_forward_windows: int = 3,
                                             narrative_api_key: str = "",
                                             narrative_call_fn: Optional[Callable[[str], str]] = None,
                                             experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                             knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                             skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Idiosyncratic
    Volatility Anomaly -- computes the 1-month trailing single-factor
    residual-volatility cross-sectional percentile ONCE up front (same
    pattern as every prior cross-sectional strategy), reused across every
    walk-forward window by run_walk_forward_generic()'s own per-window
    slicing of extra_columns_by_symbol.

    Second strategy in this program (after Betting Against Beta) needing an
    EXTERNAL market-index series (Nifty 50) as an input to its own
    cross-sectional signal -- fetched here via
    data.fetch_historical.fetch_nifty() (period="max", read-only reuse,
    same source already used for the regime gate/breakdown and for Betting
    Against Beta elsewhere in this module), independent of whatever period
    `data` itself covers (compute_idiosyncratic_volatility_percentile_ranks()
    reindexes the market series to each symbol's own dates, so a shorter
    `data` window -- e.g. the recent-period check's 3-year slice -- is
    handled correctly without a second, differently-windowed Nifty fetch).
    """
    from swing_research.strategies.idiosyncratic_volatility import IdiosyncraticVolatilityStrategy
    from swing_research.published_research_analyst import IDIOSYNCRATIC_VOLATILITY_ANOMALY
    from swing_research.cross_sectional import compute_idiosyncratic_volatility_percentile_ranks
    from data.fetch_historical import fetch_nifty

    nifty = fetch_nifty(period="max")
    idio_vol_percentiles = compute_idiosyncratic_volatility_percentile_ranks(data, nifty["Close"])
    extra_columns = {symbol: series.rename("idio_vol_percentile") for symbol, series in idio_vol_percentiles.items()}

    strategy = IdiosyncraticVolatilityStrategy()
    return run_generic_swing_experiment(
        strategy, IDIOSYNCRATIC_VOLATILITY_ANOMALY, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "idiosyncratic_volatility_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "idiosyncratic_volatility_stop_loss_pct": 0.08,
            "idiosyncratic_volatility_percentile_threshold": 10.0,
            "idiosyncratic_volatility_formation_days": 21,
            "idiosyncratic_volatility_holding_period_trading_days": 21,
            "idiosyncratic_volatility_single_vintage": True,
            "idiosyncratic_volatility_percentile_based_early_exit": False,
            "idiosyncratic_volatility_factor_model": "single-factor (CAPM/market-model) residual, "
                                                       "not the paper's primary 3-factor construction",
        },
    )


def run_turn_of_month_experiment(data: dict, start_date: date, end_date: date,
                                  starting_capital: float = 1_000_000, n_walk_forward_windows: int = 3,
                                  narrative_api_key: str = "", narrative_call_fn: Optional[Callable[[str], str]] = None,
                                  experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                  knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                  skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Turn-of-the-
    Month Effect -- unlike every prior strategy, no cross-sectional
    percentile is computed up front, since this signal has no per-symbol
    RANKING at all (every symbol is equally eligible from a pure calendar
    standpoint). Instead, a PER-MONTH ELIGIBILITY column (varying by date,
    not a per-symbol constant) is computed via compute_monthly_eligibility()
    and injected the same way every prior strategy injects its own
    cross-sectional column, via extra_columns_by_symbol -- see
    TurnOfMonthStrategy's module docstring ("DIVERSIFICATION FIX -- TWO
    ATTEMPTS") for the full account of why a first, STATIC rotation-bucket
    attempt was found insufficient (persistent, verified exclusion of
    specific symbols) and replaced with this per-month combined-rank
    version.
    """
    from swing_research.strategies.turn_of_month import (
        ELIGIBLE_PER_MONTH, TurnOfMonthStrategy, compute_monthly_eligibility,
    )
    from swing_research.published_research_analyst import TURN_OF_MONTH

    eligibility_columns = compute_monthly_eligibility(data)

    strategy = TurnOfMonthStrategy()
    return run_generic_swing_experiment(
        strategy, TURN_OF_MONTH, data, start_date, end_date, starting_capital, n_walk_forward_windows,
        extra_columns_by_symbol=eligibility_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "turn_of_month_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "turn_of_month_stop_loss_pct": 0.08,
            "turn_of_month_exit_lag_trading_days": 3,
            "turn_of_month_no_cross_sectional_selection": True,
            "turn_of_month_percentile_based_early_exit": False,
            "turn_of_month_eligible_per_month": ELIGIBLE_PER_MONTH,
        },
    )


def run_day_of_week_experiment(data: dict, start_date: date, end_date: date,
                                starting_capital: float = 1_000_000, n_walk_forward_windows: int = 3,
                                narrative_api_key: str = "", narrative_call_fn: Optional[Callable[[str], str]] = None,
                                experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Day-of-the-
    Week (Weekend) Effect -- same "no cross-sectional ranking at all"
    situation as Turn-of-the-Month (every symbol is equally eligible from
    a pure calendar standpoint), so a PER-DAY ELIGIBILITY column (varying
    by date, not a per-symbol constant) is computed via
    compute_daily_eligibility() and injected the same way Turn-of-the-
    Month injects its own per-month version, via extra_columns_by_symbol
    -- see DayOfWeekStrategy's module docstring for the full account of
    why this diversification fix matters even more here, since this
    signal fires on nearly every trading day rather than once a month.
    """
    from swing_research.strategies.day_of_week import (
        ELIGIBLE_PER_DAY, DayOfWeekStrategy, compute_daily_eligibility,
    )
    from swing_research.published_research_analyst import DAY_OF_WEEK

    eligibility_columns = compute_daily_eligibility(data)

    strategy = DayOfWeekStrategy()
    return run_generic_swing_experiment(
        strategy, DAY_OF_WEEK, data, start_date, end_date, starting_capital, n_walk_forward_windows,
        extra_columns_by_symbol=eligibility_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "day_of_week_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "day_of_week_stop_loss_pct": 0.08,
            "day_of_week_hold_trading_days": 1,
            "day_of_week_no_cross_sectional_selection": True,
            "day_of_week_percentile_based_early_exit": False,
            "day_of_week_eligible_per_day": ELIGIBLE_PER_DAY,
            "day_of_week_avoided_weekday": "Monday",
        },
    )


def run_turn_of_year_experiment(data: dict, start_date: date, end_date: date,
                                 starting_capital: float = 1_000_000,
                                 n_walk_forward_windows: int = 3,
                                 narrative_api_key: str = "",
                                 narrative_call_fn: Optional[Callable[[str], str]] = None,
                                 experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                 knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                 skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Turn-of-the-
    Year / January Effect (Keim, 1983) -- combines Turn-of-the-Month's
    calendar-window mechanism (entry/exit by trading-day ROW POSITION
    around a specific calendar event, computed directly in
    TurnOfYearStrategy.precompute() from the price history's own index, no
    injected eligibility column needed) with Size Premium / Banz's
    point-in-time market-cap cross-sectional percentile (same
    compute_market_cap_percentile_ranks() function, same current-snapshot
    shares-outstanding fetch, same bottom-decile cut) -- because the
    published mechanism is explicitly small-cap-concentrated, unlike
    Turn-of-the-Month's universe-wide application.
    """
    from swing_research.strategies.turn_of_year import TurnOfYearStrategy
    from swing_research.published_research_analyst import TURN_OF_YEAR
    from swing_research.cross_sectional import compute_market_cap_percentile_ranks
    from data.fetch_shares_outstanding import get_shares_outstanding

    shares_outstanding = get_shares_outstanding(list(data.keys()), max_age_days=30)
    market_cap_percentiles = compute_market_cap_percentile_ranks(data, shares_outstanding)
    extra_columns = {symbol: series.rename("market_cap_percentile")
                     for symbol, series in market_cap_percentiles.items()}

    strategy = TurnOfYearStrategy()
    return run_generic_swing_experiment(
        strategy, TURN_OF_YEAR, data, start_date, end_date, starting_capital, n_walk_forward_windows,
        extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "turn_of_year_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "turn_of_year_stop_loss_pct": 0.08,
            "turn_of_year_hold_trading_days": 5,
            "turn_of_year_small_cap_percentile_threshold": 10.0,
            "turn_of_year_single_vintage": True,
            "turn_of_year_percentile_based_early_exit": False,
            "shares_outstanding_symbols_found": len(shares_outstanding),
            "shares_outstanding_symbols_requested": len(data),
        },
    )


def run_overnight_return_experiment(data: dict, start_date: date, end_date: date,
                                     starting_capital: float = 1_000_000,
                                     n_walk_forward_windows: int = 3,
                                     narrative_api_key: str = "",
                                     narrative_call_fn: Optional[Callable[[str], str]] = None,
                                     experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                     knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                     skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Overnight
    Return Anomaly -- computes the 21-day cumulative overnight-return
    cross-sectional percentile ONCE up front (same pattern as every prior
    cross-sectional strategy), reused across every walk-forward window.

    UNLIKE most prior strategies but LIKE Amihud (SW-010): passes
    walk_forward_fn=execution_realism_engine.run_walk_forward_execution_realistic
    and a full_period_trade_adjuster, both pre-bound with fill timing ONLY
    (no ADV participation cap, no ILLIQ-derived cost -- this strategy's
    own disclosed methodological tension is specifically about FILL
    TIMING, not trading cost/liquidity, so only that one execution-realism
    dimension is turned on).

    RE-RUN 2026-09-06 (the original 2026-09-05 run, EXP-076, REJECTed
    under contaminated conditions): uses fill_timing="close_to_next_open"
    (added 2026-09-06), NOT "next_day_open". next_day_open shifts BOTH
    the entry and exit to an Open price, which for a 1-trading-day hold
    means the realized round trip spans Open(t+1) to Open(t+2) -- a full
    EXTRA intraday session on top of the overnight gap this strategy
    means to isolate, which the source papers' own "tug of war" finding
    says moves in the OPPOSITE direction from the effect under test. This
    was EXP-076's central, disclosed flaw. close_to_next_open leaves
    entry_price alone (already that day's Close -- correct) and only
    substitutes exit_price with exit_date's OWN Open (not the day after)
    -- since the strategy's 1-trading-day hold already makes exit_date
    the very next trading day after entry, this now gives EXACTLY
    Close(entry_date) -> Open(exit_date), the pure overnight round trip
    the paper actually describes. See OvernightReturnAnomalyStrategy's
    and OVERNIGHT_RETURN_ANOMALY's own module docstrings (updated
    alongside this fix) and execution_realism_engine.py's own
    close_to_next_open branch for the full explanation.
    """
    from functools import partial

    from swing_research.strategies.overnight_return_anomaly import OvernightReturnAnomalyStrategy
    from swing_research.published_research_analyst import OVERNIGHT_RETURN_ANOMALY
    from swing_research.cross_sectional import compute_overnight_return_percentile_ranks
    from swing_research.execution_realism_engine import (
        apply_execution_realism, run_walk_forward_execution_realistic,
    )

    overnight_percentiles = compute_overnight_return_percentile_ranks(data)
    extra_columns = {symbol: series.rename("overnight_percentile") for symbol, series in overnight_percentiles.items()}

    execution_realism_kwargs = dict(fill_timing="close_to_next_open")
    walk_forward_fn = partial(run_walk_forward_execution_realistic, **execution_realism_kwargs)

    def full_period_trade_adjuster(trades: list, full_data: dict) -> list:
        return apply_execution_realism(trades, full_data, **execution_realism_kwargs)["trades"]

    strategy = OvernightReturnAnomalyStrategy()
    return run_generic_swing_experiment(
        strategy, OVERNIGHT_RETURN_ANOMALY, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        walk_forward_fn=walk_forward_fn, full_period_trade_adjuster=full_period_trade_adjuster,
        extra_parameters={
            "overnight_return_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "overnight_return_stop_loss_pct": 0.08,
            "overnight_return_percentile_threshold": 90.0,
            "overnight_return_formation_days": 21,
            "overnight_return_holding_period_trading_days": 1,
            "overnight_return_single_vintage": True,
            "overnight_return_percentile_based_early_exit": False,
            "transaction_costs_modeled": False, "slippage_modeled": False,
            "execution_realism_config": {
                "fill_timing": "close_to_next_open",
                "methodology_note": (
                    "Re-run 2026-09-06 (see OvernightReturnAnomalyStrategy's and "
                    "OVERNIGHT_RETURN_ANOMALY's own module docstrings): the original 2026-09-05 run "
                    "(EXP-076) used next_day_open, which shifts BOTH entry and exit to an Open price, "
                    "spanning a full extra intraday session the source papers say moves opposite the "
                    "effect under test -- REJECTed under that contaminated condition. "
                    "close_to_next_open (execution_realism_engine.py, added 2026-09-06) leaves entry "
                    "at that day's Close and substitutes only exit_date's own Open, giving the pure "
                    "Close(entry_date) -> Open(exit_date) overnight round trip the paper describes. "
                    "The zero-cost/same-day-close baseline is saved separately for transparency only, "
                    "under diagnostic_zero_cost_baseline / walk_forward_diagnostic_zero_cost_metrics, "
                    "and is explicitly NOT used for the verdict."
                ),
            },
        },
    )


def run_high_volume_return_premium_experiment(data: dict, start_date: date, end_date: date,
                                               starting_capital: float = 1_000_000,
                                               n_walk_forward_windows: int = 3,
                                               narrative_api_key: str = "",
                                               narrative_call_fn: Optional[Callable[[str], str]] = None,
                                               experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                               knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                               skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the High-Volume
    Return Premium -- computes the volume-shock cross-sectional
    percentile ONCE up front (same pattern as every prior cross-sectional
    strategy), reused across every walk-forward window. No execution-
    realism configuration needed (unlike Amihud/Overnight Return
    Anomaly) -- this strategy has no documented fill-timing or
    liquidity-cost sensitivity of its own, so the default same-day-close,
    zero-cost backtest is the appropriate baseline, same as most other
    strategies in this program.
    """
    from swing_research.strategies.high_volume_return_premium import HighVolumeReturnPremiumStrategy
    from swing_research.published_research_analyst import HIGH_VOLUME_RETURN_PREMIUM
    from swing_research.cross_sectional import compute_volume_shock_percentile_ranks

    volume_shock_percentiles = compute_volume_shock_percentile_ranks(data)
    extra_columns = {symbol: series.rename("volume_shock_percentile")
                     for symbol, series in volume_shock_percentiles.items()}

    strategy = HighVolumeReturnPremiumStrategy()
    return run_generic_swing_experiment(
        strategy, HIGH_VOLUME_RETURN_PREMIUM, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "high_volume_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "high_volume_stop_loss_pct": 0.08,
            "high_volume_percentile_threshold": 90.0,
            "high_volume_shock_recent_days": 5,
            "high_volume_shock_baseline_days": 252,
            "high_volume_holding_period_trading_days": 21,
            "high_volume_single_vintage": True,
            "high_volume_percentile_based_early_exit": False,
        },
    )


def run_earnings_announcement_premium_experiment(data: dict, start_date: date, end_date: date,
                                                  starting_capital: float = 1_000_000,
                                                  n_walk_forward_windows: int = 3,
                                                  narrative_api_key: str = "",
                                                  narrative_call_fn: Optional[Callable[[str], str]] = None,
                                                  experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                                  knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                                  skip_regime_breakdown: bool = False,
                                                  announcement_dates_by_symbol: Optional[dict] = None) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for the Earnings
    Announcement Premium. The one thing it adds: per-symbol announcement
    DATE history (data/fetch_earnings_calendar.get_announcement_date_history,
    cache-first -- the first full-universe fetch is minutes of yfinance
    calls, later runs read data/announcement_dates_cache.json), turned
    into the three per-day feature columns by
    swing_research/announcement_features.py and joined through
    extra_columns_by_symbol exactly like every cross-sectional signal.
    announcement_dates_by_symbol is injectable so tests never touch the
    network. Default same-day-close, zero-cost engine, same as most
    strategies here -- no fill-timing sensitivity was flagged (entries and
    exits are both at a month-end close, nothing overnight-specific).
    """
    from swing_research.strategies.earnings_announcement_premium import (
        EarningsAnnouncementPremiumStrategy, REQUIRED_PRIOR_YEAR_ANNOUNCEMENTS, STOP_LOSS_PCT,
    )
    from swing_research.published_research_analyst import EARNINGS_ANNOUNCEMENT_PREMIUM
    from swing_research.announcement_features import (
        VCR_LAG_MONTHS, VCR_MIN_ANNOUNCEMENT_MONTHS, VCR_MIN_MONTHS, VCR_WINDOW_MONTHS,
        compute_announcement_features_by_symbol,
    )

    if announcement_dates_by_symbol is None:
        from data.fetch_earnings_calendar import get_announcement_date_history
        announcement_dates_by_symbol = get_announcement_date_history(list(data.keys()))
    covered = sum(1 for symbol in data if announcement_dates_by_symbol.get(symbol))
    print(f"Announcement-date history available for {covered}/{len(data)} symbol(s)")
    extra_columns = compute_announcement_features_by_symbol(data, announcement_dates_by_symbol)

    strategy = EarningsAnnouncementPremiumStrategy()
    return run_generic_swing_experiment(
        strategy, EARNINGS_ANNOUNCEMENT_PREMIUM, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "eap_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "eap_stop_loss_pct": STOP_LOSS_PCT,
            "eap_required_prior_year_announcements": REQUIRED_PRIOR_YEAR_ANNOUNCEMENTS,
            "eap_entry_exit": "last trading day of month t-1 close -> last trading day of month t close",
            "eap_ranking": "volume concentration ratio (Signal.confidence), NaN ranks last",
            "eap_vcr_window_months": VCR_WINDOW_MONTHS,
            "eap_vcr_lag_months": VCR_LAG_MONTHS,
            "eap_vcr_min_months": VCR_MIN_MONTHS,
            "eap_vcr_min_announcement_months": VCR_MIN_ANNOUNCEMENT_MONTHS,
            "eap_announcement_history_coverage": f"{covered}/{len(data)}",
            "eap_long_only": True,
        },
    )


def run_earnings_announcement_premium_us_experiment(data: dict, start_date: date, end_date: date,
                                                     starting_capital: float = 100_000,
                                                     n_walk_forward_windows: int = 3,
                                                     narrative_api_key: str = "",
                                                     narrative_call_fn: Optional[Callable[[str], str]] = None,
                                                     experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                                     knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                                     skip_regime_breakdown: bool = False,
                                                     announcement_dates_by_symbol: Optional[dict] = None) -> str:
    """
    US-market counterpart to run_earnings_announcement_premium_experiment() -- the EXACT SAME
    Strategy class, unmodified, against US equity `data` (S&P 500 universe,
    swing_research/universe_us.py) instead of NSE data. See run_minervini_us_experiment()'s own
    docstring for the full reasoning (identical pattern, different strategy).

    The one input that genuinely needed review for this port (per this candidate's own
    research_roadmap.py entry -- "the one port where the India class may genuinely need
    US-specific review rather than straight reuse"): announcement DATES. They come from
    data/fetch_earnings_calendar.get_announcement_date_history(), which is already
    market-agnostic -- it wraps yfinance's Ticker.get_earnings_dates(), takes bare symbols
    exactly as it does NSE's ".NS"-suffixed ones, and the disk cache is keyed by symbol, so bare
    US tickers and ".NS" India tickers never collide in the same cache file. Nothing in
    swing_research/announcement_features.py (the feature computation itself) is NSE-specific
    either. So this wrapper needed NO changes to either module -- only the universe and price
    data passed in differ, same as every other US port.

    `starting_capital` defaults to 100,000 (US dollars, not rupees -- this is only the
    backtest's internal position-sizing capital, unrelated to whatever capital a later paper
    pool is actually seeded with). `announcement_dates_by_symbol` is injectable for tests, same
    reason as the India wrapper.
    """
    from swing_research.strategies.earnings_announcement_premium import (
        EarningsAnnouncementPremiumStrategy, REQUIRED_PRIOR_YEAR_ANNOUNCEMENTS, STOP_LOSS_PCT,
    )
    from swing_research.published_research_analyst import EARNINGS_ANNOUNCEMENT_PREMIUM_US
    from swing_research.announcement_features import (
        VCR_LAG_MONTHS, VCR_MIN_ANNOUNCEMENT_MONTHS, VCR_MIN_MONTHS, VCR_WINDOW_MONTHS,
        compute_announcement_features_by_symbol,
    )

    if announcement_dates_by_symbol is None:
        from data.fetch_earnings_calendar import get_announcement_date_history
        announcement_dates_by_symbol = get_announcement_date_history(list(data.keys()))
    covered = sum(1 for symbol in data if announcement_dates_by_symbol.get(symbol))
    print(f"Announcement-date history available for {covered}/{len(data)} symbol(s)")
    extra_columns = compute_announcement_features_by_symbol(data, announcement_dates_by_symbol)

    strategy = EarningsAnnouncementPremiumStrategy()
    return run_generic_swing_experiment(
        strategy, EARNINGS_ANNOUNCEMENT_PREMIUM_US, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "eap_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "eap_stop_loss_pct": STOP_LOSS_PCT,
            "eap_required_prior_year_announcements": REQUIRED_PRIOR_YEAR_ANNOUNCEMENTS,
            "eap_entry_exit": "last trading day of month t-1 close -> last trading day of month t close",
            "eap_ranking": "volume concentration ratio (Signal.confidence), NaN ranks last",
            "eap_vcr_window_months": VCR_WINDOW_MONTHS,
            "eap_vcr_lag_months": VCR_LAG_MONTHS,
            "eap_vcr_min_months": VCR_MIN_MONTHS,
            "eap_vcr_min_announcement_months": VCR_MIN_ANNOUNCEMENT_MONTHS,
            "eap_announcement_history_coverage": f"{covered}/{len(data)}",
            "eap_long_only": True,
            "eap_market": "US",
        },
    )


def run_downside_beta_experiment(data: dict, start_date: date, end_date: date,
                                 starting_capital: float = 1_000_000,
                                 n_walk_forward_windows: int = 3,
                                 narrative_api_key: str = "",
                                 narrative_call_fn: Optional[Callable[[str], str]] = None,
                                 experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                 knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                 skip_regime_breakdown: bool = False,
                                 market_close=None, warm_up_days: int = 365) -> str:
    """
    Ang, Chen & Xing (2006) downside beta (2026-09-14). The percentile is
    computed ONCE on the full data (Nifty 50 as the market, fetched here
    unless market_close is passed) and windowed by date like every other
    cross-sectional signal. NEW: the walk-forward judgement starts
    `warm_up_days` after the data start, because the estimator needs a
    full year of returns -- without this the first window is blind (the
    cold start EXP-083 documented). The full-period comparison run still
    uses all the data (it simply has no signals in the warm-up year).
    """
    from datetime import timedelta
    from swing_research.strategies.downside_beta import (
        DownsideBetaStrategy, DOWNSIDE_BETA_PERCENTILE_THRESHOLD, HOLDING_PERIOD_DAYS, STOP_LOSS_PCT,
    )
    from swing_research.published_research_analyst import DOWNSIDE_BETA
    from swing_research.cross_sectional import DOWNSIDE_BETA_LOOKBACK_DAYS, compute_downside_beta_percentile_ranks

    if market_close is None:
        from data.fetch_historical import fetch_nifty
        market_close = fetch_nifty(period="max")["Close"]
    percentiles = compute_downside_beta_percentile_ranks(data, market_close)
    extra_columns = {symbol: series.rename("downside_beta_percentile") for symbol, series in percentiles.items()}

    judged_start = start_date + timedelta(days=warm_up_days)
    if judged_start >= end_date:
        judged_start = start_date
    strategy = DownsideBetaStrategy()
    return run_generic_swing_experiment(
        strategy, DOWNSIDE_BETA, data, judged_start, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "downside_beta_lookback_days": DOWNSIDE_BETA_LOOKBACK_DAYS,
            "downside_beta_percentile_threshold": DOWNSIDE_BETA_PERCENTILE_THRESHOLD,
            "downside_beta_side": "TOP quintile (highest downside beta) -- the paper's premium side",
            "downside_beta_market": "Nifty 50 (^NSEI), aligned and forward-filled per stock",
            "downside_beta_holding_period_trading_days": HOLDING_PERIOD_DAYS,
            "downside_beta_stop_loss_pct": STOP_LOSS_PCT, "downside_beta_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "downside_beta_single_vintage": True,
            "data_start_with_warm_up": start_date.isoformat(), "walk_forward_judged_from": judged_start.isoformat(),
            "warm_up_days": warm_up_days,
        },
    )


def run_realized_low_volatility_experiment(data: dict, start_date: date, end_date: date,
                                           starting_capital: float = 1_000_000,
                                           n_walk_forward_windows: int = 3,
                                           narrative_api_key: str = "",
                                           narrative_call_fn: Optional[Callable[[str], str]] = None,
                                           experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                           knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                           skip_regime_breakdown: bool = False,
                                           warm_up_days: int = 365) -> str:
    """Nifty100 Low Volatility 30 methodology as a strategy (2026-09-14):
    percentile computed once on full history; the walk-forward judgement
    starts warm_up_days after the data start (the downside_beta
    convention) because the estimator needs a full year of returns."""
    from datetime import timedelta
    from swing_research.strategies.realized_low_volatility import (
        RealizedLowVolatilityStrategy, HOLDING_PERIOD_DAYS, LOW_VOL_PERCENTILE_THRESHOLD, STOP_LOSS_PCT,
    )
    from swing_research.published_research_analyst import REALIZED_LOW_VOLATILITY
    from swing_research.cross_sectional import (
        REALIZED_VOL_LOOKBACK_DAYS, compute_realized_volatility_percentile_ranks,
    )

    percentiles = compute_realized_volatility_percentile_ranks(data)
    extra_columns = {symbol: series.rename("realized_vol_percentile") for symbol, series in percentiles.items()}
    judged_start = start_date + timedelta(days=warm_up_days)
    if judged_start >= end_date:
        judged_start = start_date
    strategy = RealizedLowVolatilityStrategy()
    return run_generic_swing_experiment(
        strategy, REALIZED_LOW_VOLATILITY, data, judged_start, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "low_vol_lookback_days": REALIZED_VOL_LOOKBACK_DAYS,
            "low_vol_percentile_threshold": LOW_VOL_PERCENTILE_THRESHOLD,
            "low_vol_side": "BOTTOM decile (lowest realized volatility)",
            "low_vol_holding_period_trading_days": HOLDING_PERIOD_DAYS, "low_vol_stop_loss_pct": STOP_LOSS_PCT,
            "low_vol_risk_pct_per_unit": strategy.risk_pct_per_unit, "low_vol_inverse_vol_weighting": False,
            "data_start_with_warm_up": start_date.isoformat(), "walk_forward_judged_from": judged_start.isoformat(),
            "warm_up_days": warm_up_days,
        },
    )


def run_ma_pullback_experiment(data: dict, start_date: date, end_date: date, starting_capital: float = 1_000_000,
                               n_walk_forward_windows: int = 3, narrative_api_key: str = "",
                               narrative_call_fn: Optional[Callable[[str], str]] = None,
                               experiments_dir: str = SWING_EXPERIMENTS_DIR,
                               knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                               skip_regime_breakdown: bool = False) -> str:
    """First walk-forward evaluation of the ported MA Pullback (SW-014), 2026-09-16 --
    the research engine's new fixed-target check makes the backtest match the paper book."""
    from swing_research.strategies.ma_pullback import MaPullbackStrategy
    from swing_research.published_research_analyst import MA_PULLBACK
    strategy = MaPullbackStrategy()
    return run_generic_swing_experiment(
        strategy, MA_PULLBACK, data, start_date, end_date, starting_capital, n_walk_forward_windows,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={"ma_pullback_fast_ma": 20, "ma_pullback_slow_ma": 50, "ma_pullback_band_pct": 0.015,
                          "ma_pullback_target_lookback_days": 20, "ma_pullback_min_reward_risk": 1.8,
                          "ma_pullback_risk_pct_per_unit": strategy.risk_pct_per_unit, "fixed_target_checked_by_engine": True},
    )


def run_volume_backed_breakout_experiment(data: dict, start_date: date, end_date: date, starting_capital: float = 1_000_000,
                                          n_walk_forward_windows: int = 3, narrative_api_key: str = "",
                                          narrative_call_fn: Optional[Callable[[str], str]] = None,
                                          experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                          knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                          skip_regime_breakdown: bool = False) -> str:
    """First walk-forward evaluation of the ported Volume-Backed Breakout (SW-015), 2026-09-16."""
    from swing_research.strategies.volume_backed_breakout_pool_a import VolumeBackedBreakoutPoolAStrategy
    from swing_research.published_research_analyst import VOLUME_BACKED_BREAKOUT
    strategy = VolumeBackedBreakoutPoolAStrategy()
    return run_generic_swing_experiment(
        strategy, VOLUME_BACKED_BREAKOUT, data, start_date, end_date, starting_capital, n_walk_forward_windows,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={"vbb_breakout_lookback_days": 20, "vbb_volume_multiple": 1.5, "vbb_stop_atr_multiple": 1.5,
                          "vbb_reward_risk_multiple": 2.0, "vbb_risk_pct_per_unit": strategy.risk_pct_per_unit,
                          "fixed_target_checked_by_engine": True},
    )


def run_nifty_momentum_30_style_experiment(data: dict, start_date: date, end_date: date,
                                            starting_capital: float = 1_000_000,
                                            n_walk_forward_windows: int = 3,
                                            narrative_api_key: str = "",
                                            narrative_call_fn: Optional[Callable[[str], str]] = None,
                                            experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                            knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                            skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Risk-Adjusted
    Blended Momentum (Nifty200 Momentum 30 methodology) -- computes the
    blended 6-month/12-month risk-adjusted momentum cross-sectional
    percentile ONCE up front (same pattern as every other cross-sectional
    strategy in this program), reused across every walk-forward window by
    run_walk_forward_generic()'s own per-window slicing of
    extra_columns_by_symbol.
    """
    from swing_research.strategies.nifty_momentum_30_style import NiftyMomentum30StyleStrategy
    from swing_research.published_research_analyst import NIFTY_MOMENTUM_30_STYLE
    from swing_research.cross_sectional import compute_nifty_momentum_30_percentile_ranks

    momentum_30_percentiles = compute_nifty_momentum_30_percentile_ranks(data)
    extra_columns = {symbol: series.rename("nifty_momentum_30_percentile")
                     for symbol, series in momentum_30_percentiles.items()}

    strategy = NiftyMomentum30StyleStrategy()
    return run_generic_swing_experiment(
        strategy, NIFTY_MOMENTUM_30_STYLE, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "nifty_momentum_30_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "nifty_momentum_30_stop_loss_pct": 0.08,
            "nifty_momentum_30_percentile_threshold": 90.0,
            "nifty_momentum_30_formation_days_6m": 126,
            "nifty_momentum_30_formation_days_12m": 252,
            "nifty_momentum_30_volatility_lookback_days": 252,
            "nifty_momentum_30_holding_period_trading_days": 126,
            "nifty_momentum_30_single_vintage": True,
            "nifty_momentum_30_percentile_based_early_exit": False,
        },
    )


def run_volume_weighted_momentum_india_experiment(data: dict, start_date: date, end_date: date,
                                                   starting_capital: float = 1_000_000,
                                                   n_walk_forward_windows: int = 3,
                                                   narrative_api_key: str = "",
                                                   narrative_call_fn: Optional[Callable[[str], str]] = None,
                                                   experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                                   knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                                   skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Volume-Weighted
    Momentum (India) -- computes BOTH the momentum and volume-level
    cross-sectional percentiles ONCE up front (same pattern as every
    other cross-sectional strategy in this program), reused across every
    walk-forward window by run_walk_forward_generic()'s own per-window
    slicing of extra_columns_by_symbol. Unlike every prior wrapper in this
    module, extra_columns_by_symbol here is {symbol: pd.DataFrame} (two
    named columns), not {symbol: pd.Series} -- see
    compute_volume_weighted_momentum_percentile_ranks()'s own docstring
    for why this strategy needs both percentiles simultaneously for its
    joint screen, so no column rename is needed (the DataFrame already
    carries its own column names).
    """
    from swing_research.strategies.volume_weighted_momentum_india import VolumeWeightedMomentumIndiaStrategy
    from swing_research.published_research_analyst import VOLUME_WEIGHTED_MOMENTUM_INDIA
    from swing_research.cross_sectional import compute_volume_weighted_momentum_percentile_ranks

    extra_columns = compute_volume_weighted_momentum_percentile_ranks(data)

    strategy = VolumeWeightedMomentumIndiaStrategy()
    return run_generic_swing_experiment(
        strategy, VOLUME_WEIGHTED_MOMENTUM_INDIA, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "volume_weighted_momentum_india_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "volume_weighted_momentum_india_stop_loss_pct": 0.08,
            "volume_weighted_momentum_india_momentum_percentile_threshold": 90.0,
            "volume_weighted_momentum_india_low_volume_percentile_threshold": 30.0,
            "volume_weighted_momentum_india_momentum_formation_days": 126,
            "volume_weighted_momentum_india_volume_formation_days": 126,
            "volume_weighted_momentum_india_holding_period_trading_days": 63,
            "volume_weighted_momentum_india_single_vintage": True,
            "volume_weighted_momentum_india_percentile_based_early_exit": False,
        },
    )


def run_liquidity_sweep_order_block_india_experiment(data: dict, start_date: date, end_date: date,
                                                      starting_capital: float = 1_000_000,
                                                      n_walk_forward_windows: int = 3,
                                                      narrative_api_key: str = "",
                                                      narrative_call_fn: Optional[Callable[[str], str]] = None,
                                                      experiments_dir: str = SWING_EXPERIMENTS_DIR,
                                                      knowledge_base_path: str = SWING_KNOWLEDGE_BASE_PATH,
                                                      skip_regime_breakdown: bool = False) -> str:
    """
    Thin wrapper over run_generic_swing_experiment() for Liquidity Sweep +
    Order Block (Smart Money Concepts) -- computes the candidate's own
    20-day-return cross-sectional percentile ONCE up front (same pattern
    as Cross-Sectional Momentum's own single-leg percentile), reused
    across every walk-forward window by run_walk_forward_generic()'s own
    per-window slicing of extra_columns_by_symbol. The strategy's own
    second selection leg (Close above its own 50-day average) and the
    entire liquidity-sweep/order-block/entry-window mechanism are
    per-symbol and computed inside the strategy's own precompute(), not
    here -- see swing_research/strategies/liquidity_sweep_order_block_india.py.
    """
    from swing_research.strategies.liquidity_sweep_order_block_india import LiquiditySweepOrderBlockIndiaStrategy
    from swing_research.published_research_analyst import LIQUIDITY_SWEEP_ORDER_BLOCK_INDIA
    from swing_research.cross_sectional import compute_liquidity_sweep_order_block_percentile_ranks

    lsob_percentiles = compute_liquidity_sweep_order_block_percentile_ranks(data)
    extra_columns = {symbol: series.rename("lsob_return_percentile") for symbol, series in lsob_percentiles.items()}

    strategy = LiquiditySweepOrderBlockIndiaStrategy()
    return run_generic_swing_experiment(
        strategy, LIQUIDITY_SWEEP_ORDER_BLOCK_INDIA, data, start_date, end_date, starting_capital,
        n_walk_forward_windows, extra_columns_by_symbol=extra_columns,
        narrative_api_key=narrative_api_key, narrative_call_fn=narrative_call_fn,
        experiments_dir=experiments_dir, knowledge_base_path=knowledge_base_path,
        skip_regime_breakdown=skip_regime_breakdown,
        extra_parameters={
            "liquidity_sweep_order_block_india_risk_pct_per_unit": strategy.risk_pct_per_unit,
            "liquidity_sweep_order_block_india_selection_return_percentile_threshold": 80.0,
            "liquidity_sweep_order_block_india_selection_ma_period": 50,
            "liquidity_sweep_order_block_india_sweep_lookback_days": 20,
            "liquidity_sweep_order_block_india_entry_window_trading_days": 5,
            "liquidity_sweep_order_block_india_stop_buffer_pct": 0.003,
            "liquidity_sweep_order_block_india_max_reward_risk_multiple": 2.0,
            "liquidity_sweep_order_block_india_time_stop_trading_days": 15,
            "liquidity_sweep_order_block_india_single_vintage": True,
            "liquidity_sweep_order_block_india_percentile_based_early_exit": False,
        },
    )
