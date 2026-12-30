"""
Published Research Analyst -- the Swing Research Program's replacement for
research_lab/quant_researcher.py's role. Where the Quant Researcher asks
Claude to INVENT hypotheses, the Published Research Analyst's job is to
find, study, and faithfully RECORD an already-published, credible
methodology -- no generation, no invention.

Scope for this first experiment: a structured, source-cited record of
Turtle Trading (the strategy already selected by the user from the
published-research candidate report), saved into the Knowledge Base the
same way a Hypothesis would be -- establishing the pattern for future
strategies. Full Claude-automated "search for the next candidate" tooling
(mirroring quant_researcher.propose_hypotheses()) is a natural fast-follow
once this first faithful implementation is validated -- explicitly not
built here, since it isn't needed to complete Turtle Trading and the user
already did the candidate search/selection for this round via the report
this program's earlier research produced.
"""

from dataclasses import dataclass


@dataclass
class PublishedStrategy:
    name: str
    source_citation: str       # book/paper, author(s), year
    mechanism: str              # plain-language description of the causal/behavioral story
    rules: str                  # the complete, faithfully-documented trading rules
    variant_chosen: str         # which documented variant, and why (if multiple exist)
    scope_reductions: str       # any DISCLOSED adaptation from the original (e.g. long-only)
    distinctiveness: str = ""   # vs. anything already tried in this program or research_lab
    assumptions_impact: str = ""  # per-assumption estimate of how much each undocumented-rule
                                   # substitution could move the result, and in which direction
                                   # (required for every strategy since 2026-08-03, per the
                                   # Minervini implementation approval -- "explicitly distinguish
                                   # documented rules from implementation assumptions and estimate
                                   # the potential impact of those assumptions on the final results")


TURTLE_SYSTEM_2 = PublishedStrategy(
    name="Turtle Trading -- System 2 (Donchian Channel Breakout, long-term)",
    source_citation=(
        "Richard Dennis / William Eckhardt's 1983-84 trading program, documented by "
        "Curtis Faith in \"Way of the Turtle\" (2007) and the publicly-archived original "
        "Turtle Rules."
    ),
    mechanism=(
        "Pure trend-following: markets trend more often and longer than a random walk "
        "would predict. Volatility-normalized position sizing (via N, the 20-day Wilder-"
        "smoothed True Range) keeps risk constant per unit regardless of how volatile a "
        "given instrument currently is."
    ),
    rules=(
        "Entry: Close breaks above the highest High of the prior 55 days. "
        "Exit: Close breaks below the lowest Low of the prior 20 days. "
        "Stop-loss: 2N below the most recent unit's entry price, whole-position stop rises "
        "with each pyramid unit, never lowered. "
        "Position sizing: 1 Unit = floor(equity x 1% / N) shares (dollar-value-per-point=1 "
        "for cash equities, vs. a futures contract multiplier in the original). "
        "Pyramiding: add 1 unit per +0.5N favorable move from the last unit's entry, up to "
        "4 units per symbol. "
        "Portfolio limits: max 4 units/symbol, 6 units per correlated group (sector proxy "
        "for NSE equities), 10 units total (long-only collapses the original's separate "
        "10/12 caps into one)."
    ),
    variant_chosen=(
        "System 2 (55-day entry / 20-day exit, no whipsaw filter) over System 1 (20-day "
        "entry / 10-day exit, skips a signal if the prior signal in that market won). "
        "System 1's filter requires tracking each symbol's own prior-signal outcome across "
        "the whole backtest -- more state, more implementation-risk surface. System 2 is "
        "purely mechanical per-signal. Recommended and approved as the first, cleaner test; "
        "System 1 documented in the implementation plan as a fast-follow, not started."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed) -- NSE cash equities lack the SLB infrastructure "
        "for a genuine multi-week short. Single asset class (NSE cash equities only) vs. "
        "the original's ~20+ diversified, historically low-correlated futures markets -- "
        "this is the transferability question the experiment exists to answer, not a gap "
        "being patched."
    ),
    distinctiveness=(
        "First strategy in the Swing Research Program; no prior swing-horizon experiments "
        "exist to overlap with. Distinct from every research_lab intraday strategy tried so "
        "far (all EOD-square-off, none breakout-with-pyramiding)."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact -- omits the short side "
        "entirely rather than biasing the long side's own measured performance; the real "
        "question (does the short side also work on NSE) is simply untested, not answered. "
        "Single-asset-class universe (vs. original's ~20+ diversified futures markets): "
        "LIKELY UNDERSTATES real-world risk-adjusted performance, since the original edge "
        "partly depends on cross-market diversification this NSE-only test can't capture -- "
        "confirmed material by the robustness analysis's own recent-period REJECT. Sector-"
        "as-correlation-group proxy (vs. futures asset-class grouping): MINOR, a reasonable "
        "structural analogue, not expected to materially change results either direction."
    ),
)


MINERVINI_TREND_TEMPLATE_FILTER = PublishedStrategy(
    name="Minervini Trend Template Filter",
    source_citation=(
        "Mark Minervini, \"Trade Like a Stock Market Wizard\" (2013) and \"Think & Trade Like "
        "a Champion\" (2016)."
    ),
    mechanism=(
        "Trend + relative-strength screening as a proxy for institutional accumulation "
        "already underway: a stock satisfying all 8 Trend Template criteria simultaneously "
        "(price/moving-average alignment, proximity to 52-week high, distance from 52-week "
        "low, top-30% relative strength vs. the universe) is in a confirmed, broad-based "
        "uptrend rather than a speculative or lagging one."
    ),
    rules=(
        "8 criteria, ALL must pass: (1) price above both 150-day and 200-day MA; (2) 150-day "
        "MA above 200-day MA; (3) 200-day MA trending up >=1 month; (4) 50-day MA above both "
        "150-day and 200-day MA; (5) price above 50-day MA; (6) price >=30% above 52-week low; "
        "(7) price within 25% of 52-week high; (8) Relative Strength ranking >=70th percentile "
        "vs. the universe. Stop-loss: 7-8% max from entry. Position sizing: 1.25-2.5% of "
        "equity at risk per trade. Pyramids into confirmed winners (trigger undocumented)."
    ),
    variant_chosen=(
        "Named 'Trend Template Filter', deliberately NOT 'SEPA' or 'VCP breakout' (per "
        "explicit approval 2026-08-03) -- this tests the 8-criterion screen exactly as "
        "documented, with a disclosed mechanical entry trigger standing in for Minervini's "
        "real VCP base/pivot selection, which has no publicly documented canonical numeric "
        "form. See assumptions_impact below and swing_research/strategy_library/ for the "
        "full documented-rules-vs-assumptions breakdown."
    ),
    scope_reductions=(
        "No pyramiding this round (undocumented trigger/sizing -- inventing one would violate "
        "the no-invented-hybrid-rules mandate). Entry trigger is a state-transition proxy for "
        "VCP breakout selection. Exit rule (50-day MA violation) is our own interpretation, "
        "the least-documented part of the source material in every version found. Relative "
        "Strength uses an open academic approximation, not IBD's proprietary formula."
    ),
    distinctiveness=(
        "First strategy in this program requiring a genuinely CROSS-SECTIONAL computation "
        "(RS percentile vs. the whole universe, swing_research/cross_sectional.py) rather "
        "than a per-symbol-independent one -- Turtle's portfolio caps were cross-sectional in "
        "effect (unit limits) but its signal generation was still purely per-symbol."
    ),
    assumptions_impact=(
        "Entry trigger (Template-qualification transition vs. real VCP pivot breakout): "
        "LIKELY MATERIAL, probably UNDERSTATES real SEPA -- a raw qualification day is likely "
        "noisier/earlier than a properly-formed VCP pivot breakout, so a weak or REJECT result "
        "here should be read as inconclusive about real SEPA, not a refutation of it. "
        "Exit rule (50-day MA close-below): MODERATE impact on holding period/win rate, "
        "directionally unverified against Minervini's own (undocumented) practice. "
        "Stop-loss (8% vs. documented 7-8% range): MINOR, within the documented range. "
        "No pyramiding: MODERATE, ONE-DIRECTIONAL -- can only understate real returns "
        "(the source explicitly adds to winners), never overstate them. "
        "Relative Strength substitute (open 3/6/9/12-month blend vs. IBD's proprietary "
        "formula): LIKELY MATERIAL, DIRECTIONALLY UNKNOWN -- the single biggest fidelity gap; "
        "criterion 8 may admit a meaningfully different symbol set than the real IBD screen."
    ),
)


FIFTY_TWO_WEEK_HIGH_MOMENTUM = PublishedStrategy(
    name="52-Week High Momentum",
    source_citation=(
        "George, T.J. and Hwang, C-Y. (2004), \"The 52-Week High and Momentum Investing,\" "
        "The Journal of Finance, Vol. 59, No. 5."
    ),
    mechanism=(
        "A stock's nearness to its own 52-week high, cross-sectionally ranked against the "
        "universe, is a better predictor of future returns than standard past-return "
        "(Jegadeesh-Titman) momentum -- stocks near their 52-week high continue to outperform, "
        "stocks far from it continue to underperform, an anchoring/reference-point effect "
        "distinct from pure trend-following."
    ),
    rules=(
        "Nearness ratio, each formation date: ratio = Price / 52-week-high price. "
        "Cross-sectional decile sort by nearness ratio at each formation date. "
        "Long the top decile (nearest to the 52-week high); the paper's factor construction "
        "shorts the bottom decile. "
        "Holding period K, tested at K=3,6,9,12 months in the paper; K=6 months is the most "
        "commonly cited/replicated specification. "
        "Standard Jegadeesh-Titman overlapping-portfolio construction: a new K-month position "
        "initiated every month, K simultaneous 1/K-weighted vintages held at any time, realized "
        "return = equal-weighted average across active vintages."
    ),
    variant_chosen=(
        "K=6 months (the most commonly cited/replicated specification), top decile = nearness "
        "percentile >= 90 (a direct restatement of 'top decile' in this program's existing "
        "0-100 percentile convention, already used by Minervini's RS percentile). Single-"
        "vintage holding, not the paper's overlapping-portfolio construction -- see "
        "scope_reductions and assumptions_impact below for why, and the magnitude of the "
        "resulting deviation."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as Turtle -- no NSE SLB infrastructure "
        "for a genuine multi-month short). SINGLE-VINTAGE HOLDING instead of the paper's "
        "overlapping-portfolio construction (a new K-month position every month, K simultaneous "
        "vintages) -- the single largest structural deviation from the source methodology in "
        "this experiment, approved 2026-08-04. EXIT RULE is ONLY the 126-trading-day time-stop "
        "(the direct single-vintage analogue of the K=6-month holding period) or the synthetic "
        "protective stop -- deliberately NO percentile-based early exit, which was in an "
        "earlier draft of the implementation plan and was explicitly removed before "
        "implementation began, since it would have been an invented rule with no basis in the "
        "source paper. A percentile-based-exit variant is reserved for a future, separately "
        "labeled research iteration, never folded into this baseline. PROTECTIVE STOP-LOSS "
        "(8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE ORIGINAL METHODOLOGY "
        "AT ALL -- the source paper is a factor-return study with no position-level risk "
        "management whatsoever; both are required to run this through this program's "
        "position-based backtesting engine at all."
    ),
    distinctiveness=(
        "Second strategy in this program (after Minervini) requiring a genuinely "
        "cross-sectional computation -- reuses swing_research/cross_sectional.py's existing "
        "vectorized .rank(pct=True, axis=1) pattern via a new "
        "compute_52w_high_nearness_percentile_ranks() function, not a framework change. "
        "Mechanistically distinct from Minervini (a single cross-sectional signal driving "
        "entry directly, vs. Minervini's 8-criterion filter where RS percentile is only one "
        "of 8 gates) and from Turtle (no volatility-normalized sizing, no pyramiding, no "
        "portfolio-level correlation-group caps)."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact -- omits the short side "
        "entirely, doesn't bias the long side's own measured performance. "
        "Single-vintage holding (vs. the paper's overlapping-portfolio construction): "
        "MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- a single-vintage system realizes ONE "
        "entry point's path per qualifying episode, with materially higher variance than the "
        "paper's smoothed multi-vintage average; could realize a better OR worse outcome than "
        "the academic average on any given episode. This is the single largest structural "
        "deviation from the source methodology in this experiment -- any REJECT or weak result "
        "should be read with this in mind, not as a refutation of the underlying 52-week-high "
        "effect itself. "
        "Exit rule (126-trading-day time-stop only, no percentile-based early exit): N/A for "
        "the time-stop itself (direct analogue of the documented K=6-month holding period); "
        "the ABSENCE of an early-exit rule means positions ride the full holding period "
        "regardless of interim nearness-percentile deterioration, a deliberate choice to avoid "
        "hybridizing the baseline with an invented rule. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves "
        "(standard conventions already used elsewhere in this program), but structurally "
        "significant in that NEITHER exists in the source paper at all -- the original is a "
        "factor-return study, not a trading system, and has zero position-level risk "
        "management; this is the most significant 'not really in the source material' "
        "addition of any strategy in this program so far."
    ),
)


CROSS_SECTIONAL_MOMENTUM = PublishedStrategy(
    name="Cross-Sectional Momentum",
    source_citation=(
        "Jegadeesh, N. and Titman, S. (1993), \"Returns to Buying Winners and Selling Losers: "
        "Implications for Stock Market Efficiency,\" The Journal of Finance, Vol. 48, No. 1."
    ),
    mechanism=(
        "Stocks with the highest returns over a J-month formation period continue to "
        "outperform over a subsequent K-month holding period -- the foundational cross-"
        "sectional momentum anomaly, the origin of the 'momentum' factor itself, and the "
        "paper 52-Week High Momentum's own source (George & Hwang 2004) explicitly built on "
        "and partly subsumed."
    ),
    rules=(
        "Formation-period return: cumulative return over the prior J months (J=3,6,9,12 "
        "tested). Cross-sectional decile sort by formation-period return at each formation "
        "date. Long the top decile (past winners); the paper's zero-cost portfolio shorts the "
        "bottom decile (past losers). Holding period K months (K=3,6,9,12 tested); J=6,K=6 is "
        "the specification the paper highlights as generating the strongest, most-cited "
        "result. Standard overlapping-portfolio construction: a new K-month portfolio formed "
        "every month, K simultaneous vintages held at once. The paper notes a 1-week skip "
        "between formation and holding as a refinement that avoids some short-term bid-ask/"
        "reversal contamination -- not part of the headline J=6/K=6 result."
    ),
    variant_chosen=(
        "J=6 months formation, K=6 months holding -- the paper's own most-cited "
        "specification. Single-vintage holding, not the paper's overlapping-portfolio "
        "construction -- identical structural adaptation to 52-Week High Momentum, approved "
        "2026-08-04 for the identical underlying reason (see scope_reductions below)."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy -- no NSE SLB "
        "infrastructure for a genuine multi-month short). SINGLE-VINTAGE HOLDING instead of "
        "the paper's overlapping-portfolio construction (a new K-month position every month, "
        "K simultaneous vintages) -- mirrors 52-Week High Momentum's own approved deviation "
        "exactly, for the same reason: full overlapping-portfolio construction is an academic "
        "factor-fund construction, not a swing-trader's position rule. NO SKIP PERIOD between "
        "formation and holding -- the paper's own headline J=6/K=6 result doesn't require one; "
        "it's a secondary refinement, not the primary specification. EXIT RULE is ONLY the "
        "126-trading-day time-stop or the synthetic protective stop -- deliberately no "
        "percentile-based early exit, same discipline established for 52-Week High Momentum. "
        "PROTECTIVE STOP-LOSS (8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE "
        "ORIGINAL METHODOLOGY AT ALL -- the source paper is a factor-return study with no "
        "position-level risk management whatsoever."
    ),
    distinctiveness=(
        "Third strategy in this program requiring a genuinely cross-sectional computation "
        "(after Minervini's RS percentile and 52-Week High Momentum's nearness percentile) -- "
        "reuses swing_research/cross_sectional.py's existing vectorized "
        ".rank(pct=True, axis=1) pattern via a new compute_momentum_percentile_ranks() "
        "function (a SINGLE J=6-month formation return, distinct from Minervini's multi-"
        "horizon 3/6/9/12-month blended RS-Rating substitute -- a different signal for a "
        "different, faithfully-replicated paper). Structurally the closest strategy in this "
        "program to 52-Week High Momentum -- both are academic decile-sort factor studies "
        "from the same research lineage, sharing the identical single-vintage/no-skip-exit "
        "adaptation pattern; see the Strategy Library entry for an explicit diversification "
        "comparison between the two."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact -- omits the short side "
        "entirely, doesn't bias the long side's own measured performance. "
        "J=6-month formation: MINOR, a direct restatement of the paper's own most-cited "
        "specification. "
        "Single-vintage holding (vs. the paper's overlapping-portfolio construction): "
        "MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical reasoning to 52-Week High "
        "Momentum's own single-vintage deviation; a single-vintage system realizes ONE entry "
        "point's path per qualifying episode, with materially higher variance than the "
        "paper's smoothed multi-vintage average. "
        "No skip period between formation and holding: MINOR-to-MODERATE, DIRECTIONALLY "
        "UNKNOWN -- the paper suggests a skip period reduces short-term reversal "
        "contamination, so omitting it could slightly understate net momentum performance, "
        "but this is a secondary refinement in the source material, not the headline result. "
        "Exit rule (126-trading-day time-stop only, no percentile-based early exit): N/A for "
        "the time-stop itself (direct analogue of the documented K=6-month holding period). "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, "
        "but structurally significant in that NEITHER exists in the source paper at all -- "
        "the original is a factor-return study with zero position-level risk management."
    ),
)


# ---------------------------------------------------------------------------
# US-market variants (added 2026-09-30, per explicit direction): same strategy code,
# same documented rules, same published source -- a genuinely NEW backtest against US
# equity data, not a reuse of the India evidence above. Both source papers (Minervini's
# own trading, Jegadeesh-Titman 1993) were originally studied/practiced on US markets in
# the first place, so if anything this US test is CLOSER to the papers' own home market
# than the India application was -- worth noting, not something to lean on as a reason
# to skip the real backtest.
# ---------------------------------------------------------------------------

MINERVINI_TREND_TEMPLATE_FILTER_US = PublishedStrategy(
    name="Minervini Trend Template Filter (US)",
    source_citation=MINERVINI_TREND_TEMPLATE_FILTER.source_citation,
    mechanism=MINERVINI_TREND_TEMPLATE_FILTER.mechanism,
    rules=MINERVINI_TREND_TEMPLATE_FILTER.rules,
    variant_chosen=MINERVINI_TREND_TEMPLATE_FILTER.variant_chosen,
    scope_reductions=(
        "Same 8-criterion screen, same entry-trigger/exit-rule/RS-percentile-substitute "
        "adaptations as the India version (see MINERVINI_TREND_TEMPLATE_FILTER above for the "
        "full reasoning) -- unchanged, since none of that is India-specific. No pyramiding, "
        "for the same reason as before (undocumented trigger/sizing). Long-only: this "
        "codebase has no short-selling infrastructure for ANY market yet (not an NSE-specific "
        "gap the way it was described in the India version -- the constraint is this "
        "codebase's own execution layer, not the exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India PASS/REJECT verdict. Minervini's own trading and "
        "track record are US-market in the first place, so this test is arguably closer to "
        "the source material's native context than the India application was; a different "
        "result here (either direction) is real information, not noise."
    ),
    assumptions_impact=(
        MINERVINI_TREND_TEMPLATE_FILTER.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
        "market -- every estimate above was already about the STRATEGY's own documented-rules "
        "gaps, not about India specifically, so it applies unchanged here."
    ),
)


CROSS_SECTIONAL_MOMENTUM_US = PublishedStrategy(
    name="Cross-Sectional Momentum (US)",
    source_citation=CROSS_SECTIONAL_MOMENTUM.source_citation,
    mechanism=CROSS_SECTIONAL_MOMENTUM.mechanism,
    rules=CROSS_SECTIONAL_MOMENTUM.rules,
    variant_chosen=CROSS_SECTIONAL_MOMENTUM.variant_chosen,
    scope_reductions=(
        "Same J=6/K=6, single-vintage, no-skip-period adaptations as the India version (see "
        "CROSS_SECTIONAL_MOMENTUM above for the full reasoning) -- unchanged, none of it is "
        "India-specific. Long-only: this codebase has no short-selling infrastructure for ANY "
        "market yet (not an NSE-specific gap -- the constraint is this codebase's own "
        "execution layer, not the exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India PASS/REJECT verdict. Jegadeesh-Titman (1993) is "
        "itself a US-equity study, so this test is arguably closer to the paper's own native "
        "market than the India application was; a different result here (either direction) "
        "is real information, not noise."
    ),
    assumptions_impact=(
        CROSS_SECTIONAL_MOMENTUM.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
        "market -- every estimate above was already about the STRATEGY's own documented-rules "
        "gaps, not about India specifically, so it applies unchanged here."
    ),
)


AMIHUD_ILLIQUIDITY_PREMIUM = PublishedStrategy(
    name="Amihud Illiquidity Premium",
    source_citation=(
        "Amihud, Y. (2002), \"Illiquidity and Stock Returns: Cross-Section and Time-Series Effects,\" "
        "Journal of Financial Markets, Vol. 5, No. 1."
    ),
    mechanism=(
        "Investors demand compensation for holding hard-to-trade (price-impact-sensitive) stocks. "
        "The ILLIQ ratio -- average |daily return| / daily rupee volume -- proxies this directly from "
        "price and volume alone. Second risk/friction-based (not price-pattern-based) mechanism in "
        "this program, after Betting Against Beta (SW-009, REJECT) -- but a genuinely different "
        "friction: BAB prices SYSTEMATIC RISK (covariance with the market), this prices TRADING COST "
        "ITSELF (how much a given trade moves the price)."
    ),
    rules=(
        "ILLIQ_i = (1/D) x sum_t |R_i,t| / VOLD_i,t, averaged over a formation period (the paper's "
        "headline measure uses the PRIOR YEAR, re-estimated annually). Cross-sectional decile sort "
        "by ILLIQ at each formation date. Long the TOP decile (most illiquid) -- the paper's own "
        "long-side framing of the premium, not a long-short zero-cost construction the way BAB's "
        "own factor is (Amihud's headline test is a cross-sectional/Fama-MacBeth REGRESSION of returns "
        "on lagged ILLIQ, not a literal decile-sort trading rule -- translating it into one is itself "
        "an interpretive step, consistent with the pattern the follow-on tradeable-portfolio "
        "literature, e.g. Amihud/Hameed/Kang/Zhang's emerging-market extensions, already uses)."
    ),
    variant_chosen=(
        "252-trading-day (~1 year) ILLIQ formation window -- the paper's OWN preferred window, "
        "UNCHANGED (unlike Betting Against Beta's beta lookback, this window fits comfortably within "
        "the frozen 3-year recent-period check without shortening -- see "
        "swing_research/cross_sectional.py's AMIHUD_ILLIQ_FORMATION_DAYS). Monthly single-vintage "
        "reformation (21 trading days) -- matches how the follow-on tradeable-portfolio literature "
        "operationalizes the paper's annual measure into an actual rebalanced portfolio, since Amihud's "
        "own test re-estimates the cross-section monthly even though each ILLIQ value looks back a "
        "full year. Rupee volume proxied as Close x Volume (no intraday VWAP available -- standard "
        "practice in the empirical liquidity literature itself, not a platform-specific approximation)."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy). ZERO-VOLUME DAYS "
        "excluded from the trailing ILLIQ average (not treated as infinite illiquidity) -- a "
        "necessary, disclosed implementation detail for thinly-traded days, not a rule change. "
        "SINGLE-VINTAGE HOLDING instead of a rolling monthly regression -- same disclosed structural "
        "deviation as every cross-sectional strategy in this program. TOP-DECILE THRESHOLD "
        "(percentile >=90, most illiquid) with an 8% protective stop-loss and 1% risk-per-unit sizing, "
        "NOT PART OF THE ORIGINAL METHODOLOGY AT ALL -- same disclosed pattern as every other strategy. "
        "EXECUTION-REALISM CONFIGURATION (approved 2026-08-16, the central methodological difference "
        "from every prior strategy in this program): this is the FIRST strategy whose ACCEPTANCE "
        "VERDICT is computed from execution-realism-adjusted trades, not a zero-cost, same-day-close "
        "backtest -- a 5% trailing-20-day-ADV position-sizing cap, an ILLIQ-derived slippage cost "
        "(calibrated ONCE via a disclosed anchor -- 10bps one-way for a median-ILLIQ universe stock at "
        "a representative Rs.100,000 trade -- never tuned to this strategy's own results), and "
        "next-day-open fill timing (see swing_research/execution_realism_engine.py and "
        "execution_realism_framework_proposal.md). The RAW, zero-cost comparison is still computed and "
        "saved for transparency, but explicitly NOT used for the verdict -- see this strategy's "
        "Strategy Library entry for both sets of numbers side by side."
    ),
    distinctiveness=(
        "First strategy in this program selecting on TRADING-COST/LIQUIDITY-RISK rather than either a "
        "price pattern (every strategy except BAB) or systematic risk covariance (BAB specifically) -- "
        "a third, structurally distinct signal family. Also the first strategy whose own backtest "
        "models the execution friction its signal is theorized to be compensation for, rather than "
        "assuming a frictionless fill -- a fidelity improvement uniquely relevant to THIS strategy, "
        "since every prior strategy's edge doesn't structurally depend on the thing the zero-cost "
        "assumption hides."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. "
        "252-day formation: MINOR, a direct restatement of the paper's own preferred window. "
        "Close x Volume rupee-volume proxy: MINOR, standard practice in the literature itself. "
        "Single-vintage holding: MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN, same reasoning as every "
        "prior cross-sectional strategy. "
        "Regression-to-decile-sort translation: a genuine interpretive step beyond the paper's own "
        "literal test design -- MODERATE, DIRECTIONALLY UNKNOWN, disclosed as a bigger fidelity gap "
        "than a strategy whose source paper already IS a decile-sort/portfolio-construction design "
        "(e.g. every Jegadeesh-family strategy already in this program). "
        "Execution-realism configuration: by design, LIKELY UNDERSTATES the zero-cost backtest's own "
        "apparent edge (that is the entire point) -- the SW-003/SW-008 validation found the "
        "illiquidity-cost component specifically can be large for a strategy trading less-liquid names "
        "even when that strategy wasn't designed to select on liquidity at all; Amihud selects on "
        "liquidity DIRECTLY, so this effect is expected to be at least as large, plausibly larger. "
        "This is treated as a FIDELITY IMPROVEMENT relative to every prior strategy's zero-cost "
        "backtest, not an additional disclosed weakness -- the zero-cost number was the less faithful "
        "one for this specific strategy."
    ),
)


BETTING_AGAINST_BETA = PublishedStrategy(
    name="Betting Against Beta (Low-Beta Anomaly)",
    source_citation=(
        "Frazzini, A. and Pedersen, L.H. (2014), \"Betting Against Beta,\" "
        "The Journal of Financial Economics, Vol. 111, No. 1."
    ),
    mechanism=(
        "Leverage-constrained investors overpay for high-beta stocks to get leveraged-like market "
        "exposure without borrowing, compressing high-beta expected returns and leaving low-beta "
        "stocks underpriced relative to their risk -- a risk-based, not momentum-based, story. "
        "First risk-based (as opposed to price-pattern-based) mechanism in this program."
    ),
    rules=(
        "The BAB factor is a beta-neutral long-short construction: long (1/beta_L) x [low-beta "
        "portfolio], short (1/beta_H) x [high-beta portfolio], each leg rescaled so its OWN beta "
        "is exactly 1 at formation (long leg levered up, short leg de-levered), funded/financed at "
        "the risk-free rate. "
        "Beta estimation (the paper's own specific estimator, distinct from a plain OLS regression "
        "beta): beta_hat = rho_hat x (sigma_hat_i / sigma_hat_m), where rho_hat (correlation) is "
        "estimated from OVERLAPPING 3-DAY LOG RETURNS over a trailing 1-year window (deliberately "
        "using multi-day overlapping returns to correct for non-synchronous/thin-trading understatement "
        "of correlation), and sigma_hat (volatility, for both the stock and the market) is estimated "
        "from 1-day log returns over a trailing 5-year window (the paper's own stated minimum is 3 "
        "years for stocks with a shorter history). The raw estimate is then SHRUNK toward the "
        "cross-sectional mean of 1.0: beta = 0.6 x beta_hat + 0.4 x 1 -- a fixed 0.6/0.4 weighting "
        "the paper states explicitly. Rebalanced monthly."
    ),
    variant_chosen=(
        "Long-only, unlevered, bottom-decile (lowest shrunk beta) selection -- see scope_reductions "
        "below for why the leverage-scaled, beta-neutral long-short construction itself is not "
        "attempted. Beta ESTIMATOR kept faithful to the paper's specific rho x (sigma_i/sigma_m), "
        "0.6/0.4-shrunk construction -- not simplified to a plain OLS regression beta. Correlation "
        "estimation kept faithful to the paper's overlapping-3-day-log-return method (approved "
        "2026-08-15, over a simpler plain-daily-return alternative) specifically because NSE's Nifty "
        "500 spans a wide liquidity range where the paper's own thin-trading correction is relevant, "
        "not a formality."
    ),
    scope_reductions=(
        "LONG ONLY, UNLEVERED (approved, disclosed) -- no margin/leverage infrastructure anywhere in "
        "this platform and no NSE SLB infrastructure for a genuine short (same reason as every prior "
        "strategy). This is a LARGER interpretive gap than every prior strategy's long-only reduction: "
        "we capture only the long, unlevered, low-beta STOCK-SELECTION half of the paper's construction, "
        "not the leverage-scaled, beta-neutral, zero-cost factor itself -- the backtest answers 'do "
        "low-beta NSE stocks outperform?' rather than the paper's own headline claim ('does a "
        "leverage-scaled bet against beta earn a return?'), a related but distinct question. "
        "VOLATILITY (and, to keep both windows consistent, CORRELATION) LOOKBACK SHORTENED FROM THE "
        "PAPER'S 5-YEAR (MINIMUM 3-YEAR) WINDOW TO 1 YEAR (approved 2026-08-15) -- the paper's own "
        "preferred sigma-estimation window is structurally incompatible with this program's frozen "
        "3-year recent-period check (swing_research/acceptance_criteria.py, RECENT_PERIOD_YEARS=3, "
        "never modified): a 5-year (or even the paper's stated 3-year minimum) warm-up requirement "
        "would consume the ENTIRE 3-year recent-period slice with zero days left to trade, guaranteeing "
        "an uninformative empty/REJECT result regardless of whether the strategy actually works. "
        "Shortening to 1 year (matching rho's own window) is the only choice compatible with the "
        "existing frozen _feasible_window_count machinery producing a meaningful recent-period result "
        "at all -- a real, disclosed deviation from the paper's preferred window, made specifically to "
        "fit this platform's mandatory recency gate, not an arbitrary simplification. "
        "RAW DAILY RETURNS used in place of returns in excess of a risk-free rate for beta estimation "
        "(no risk-free-rate time series is integrated anywhere in this platform) -- standard, "
        "negligible-impact simplification at daily frequency. "
        "SINGLE-VINTAGE HOLDING instead of continuous monthly rebalancing into overlapping positions "
        "-- mirrors every prior cross-sectional strategy's own approved deviation. PROTECTIVE "
        "STOP-LOSS (8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE ORIGINAL "
        "METHODOLOGY AT ALL -- the source paper is a return-predictability/factor-construction study "
        "with no position-level risk management whatsoever."
    ),
    distinctiveness=(
        "First RISK-BASED (not price-pattern-based) mechanism in this program -- every prior strategy "
        "(Turtle, Minervini, 52-Week High, Cross-Sectional Momentum, Short-Term Reversal) selects on "
        "some function of past price/return; this selects on estimated systematic risk (beta) itself, "
        "a structurally different signal family with no overlap in EXISTING deployment-registry tags "
        "(risk_based vs. trend_following/momentum_cross_sectional/reversal_short_horizon/earnings_drift). "
        "Reuses swing_research/cross_sectional.py's established vectorized .rank(pct=True, axis=1) "
        "percentile pattern via a new compute_shrunk_beta_percentile_ranks() function, but is the "
        "first strategy in this program needing an EXTERNAL market-index series (Nifty 50 daily "
        "closes, via data/fetch_historical.fetch_nifty(), already reused elsewhere for the regime "
        "gate/breakdown) as an input to its own cross-sectional signal, not just each symbol's own "
        "price history."
    ),
    assumptions_impact=(
        "Long-only, unlevered (no beta-neutral long-short construction): LIKELY UNDERSTATES the "
        "paper's own headline factor return -- the original edge is specifically largest for the "
        "LEVERED low-beta + DE-LEVERED high-beta PAIR; this measures only the long, unlevered "
        "low-beta leg's own stock-selection return, which the paper itself would predict to be a "
        "smaller, one-sided fraction of the full documented spread, not the spread itself. "
        "Volatility/correlation lookback shortened from 5yr(paper)/3yr(paper minimum) to 1yr: "
        "MODERATE, DIRECTIONALLY UNKNOWN -- a shorter window makes the beta estimate noisier "
        "(more sensitive to a single volatile year) and more reactive to recent regime shifts than "
        "the paper's own preferred longer, more stable estimate; this is a genuine fidelity cost "
        "accepted specifically to make the strategy testable under this platform's frozen recency "
        "gate, disclosed here rather than silently absorbed. "
        "Overlapping-3-day-return correlation (kept faithful, not simplified): MINOR positive -- "
        "preserves the paper's own thin-trading correction, plausibly more accurate for NSE's wide "
        "liquidity range than a plain daily-return correlation would be. "
        "Raw returns vs. excess-of-risk-free returns: NEGLIGIBLE at daily frequency, standard "
        "simplification. "
        "Single-vintage holding: MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical reasoning "
        "to every prior cross-sectional strategy's own single-vintage deviation. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that NEITHER exists in the source paper at all."
    ),
)


TURN_OF_MONTH = PublishedStrategy(
    name="Turn-of-the-Month Effect",
    source_citation=(
        "Ariel, R.A. (1987), \"A Monthly Effect in Stock Returns,\" Journal of Financial "
        "Economics, Vol. 18, No. 1."
    ),
    mechanism=(
        "Returns are disproportionately concentrated in the few trading days around each "
        "month's turn (the last trading day of the month through the first few days of the "
        "next) -- originally linked to institutional cash-flow/payroll-driven buying patterns "
        "concentrating around month-end/month-start. First pure CALENDAR/SEASONALITY mechanism "
        "in this program -- every prior strategy selects cross-sectionally against the "
        "universe; this one has no per-symbol selection criterion at all."
    ),
    rules=(
        "Turn-of-month window: the LAST trading day of the month through the THIRD trading day "
        "of the following month (a 4-trading-day window, the paper's own '-1 to +3' "
        "definition). The paper's finding is that essentially ALL of the market's cumulative "
        "return over its sample period is concentrated in this window; the remainder of the "
        "month is flat on average."
    ),
    variant_chosen=(
        "Long-only, applied per-symbol to every stock in the universe uniformly (see "
        "scope_reductions below for why) -- enter at Close on the last trading day of the "
        "month, exit exactly 3 trading days later (computed by row position, not a calendar-day "
        "approximation)."
    ),
    scope_reductions=(
        "APPLIED PER-SYMBOL, UNIFORMLY, NOT AS A MARKET-INDEX TIMING SIGNAL (disclosed) -- the "
        "original paper tests the aggregate market (index) return; this platform's Strategy "
        "interface is per-symbol, so every symbol in the universe qualifies on the SAME "
        "calendar day, a first for this program (every prior strategy narrows to a "
        "cross-sectional decile before the shared engine's own max_units_total=10 cap applies). "
        "Here that same, UNCHANGED cap applies across the ENTIRE undifferentiated universe "
        "instead of a pre-selected subset. "
        "DIVERSIFICATION FIX -- TWO ATTEMPTS, both disclosed (before any promotion decision): "
        "ATTEMPT 1 (discarded): a first backtest with NO tie-breaker confirmed EMPIRICALLY that "
        "this collapses onto the same alphabetically-early ~10 symbols (the frozen universe's "
        "own ticker order, zero economic meaning) filling every month for the entire 10-year "
        "history, touching only 10 of ~20 sectors. A fix restricting entry ELIGIBILITY to a "
        "STATIC rotating ~1/4 slice of the universe (a fixed per-symbol bucket, unchanging every "
        "time that quarter came due) improved coverage to 17/~20, but a follow-up check found "
        "this was NOT a full fix: every symbol from the 3 sectors still missing had 12-125 OTHER "
        "symbols in its SAME static bucket that came alphabetically before it, EVERY SINGLE TIME "
        "that bucket was active -- a persistent, near-permanent structural exclusion, not "
        "residual noise, since the underlying engine's fixed alphabetical iteration order was "
        "never actually touched, only the size of the pool competing within it. "
        "ATTEMPT 2 (current): replaces the static per-symbol bucket with a PER-MONTH COMBINED "
        "RANK of (symbol, absolute month index) -- every calendar month, all currently-tradeable "
        "symbols are ranked afresh by a deterministic hash mixing the symbol's own name with "
        "that specific month, and only the top ELIGIBLE_PER_MONTH (40) are eligible. Because the "
        "hash mixes in the month itself, both WHICH symbols are eligible and each eligible "
        "symbol's own alphabetical standing relative to that month's specific cohort genuinely "
        "reshuffle every month, instead of repeating the same fixed competitive landscape "
        "forever -- giving a previously-excluded symbol periodic access to a favorable draw "
        "roughly as often as any other symbol. Both attempts inject their column via "
        "extra_columns_by_symbol, the same mechanism every prior strategy already uses for its "
        "own cross-sectional signal -- NEITHER changes the shared backtesting engine or any "
        "other strategy's own frozen results. "
        "HOLDING PERIOD computed by ROW POSITION (exactly 3 trading days after entry), not the "
        "generic trading-day-to-calendar-day approximation every other strategy in this program "
        "uses -- that approximation is reasonable for 21+ trading day holds but would be "
        "unreliable at this strategy's much shorter, weekend-sensitive horizon. "
        "PROTECTIVE STOP-LOSS (8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE "
        "ORIGINAL METHODOLOGY AT ALL -- the source paper is a market-return-pattern study with "
        "no position-level risk management whatsoever."
    ),
    distinctiveness=(
        "First pure calendar/seasonality mechanism in this program -- no percentile ranking, no "
        "external market-index series, no rolling-window formation period of any kind. Every "
        "prior strategy's edge comes from a computed indicator selecting a subset of the "
        "universe; this one's entry condition is calendar date alone, identical for every "
        "symbol (narrowed only by the disclosed per-month eligibility fix above, not by any "
        "ranking of the underlying signal itself). Needs essentially no historical warm-up "
        "(min_lookback_days=1), the "
        "opposite structural situation from Long-Term Reversal's multi-year-formation problem -- "
        "this strategy should get many feasible walk-forward windows in the mandatory "
        "recent-period check rather than being structurally starved of them."
    ),
    assumptions_impact=(
        "Per-symbol application instead of an index-level timing signal: DIRECTIONALLY UNKNOWN "
        "-- a real implementation might reasonably use an index proxy instead; this backtest "
        "instead tells us whether the effect shows up in individual NSE stocks, a related but "
        "distinct question from the paper's own index-return finding. "
        "Per-month combined-rank diversification fix (Attempt 2): MODERATE, LIKELY POSITIVE for "
        "external validity -- verified to close the persistent, structural exclusion Attempt 1 "
        "left behind (the specific symbols/sectors previously locked out by a fixed 12-125-symbol "
        "same-bucket alphabetical disadvantage now have a genuinely reshuffling monthly draw). "
        "The shared engine's own iteration-order artifact still applies WITHIN any single month's "
        "eligible cohort, but that cohort's composition (and each symbol's standing within it) "
        "now changes every month rather than being fixed forever -- a genuine improvement in what "
        "the backtest is actually testing, not a parameter tuned to change the verdict (both the "
        "eligible-per-month count, 40, and the combined-rank design itself were chosen for "
        "coverage-breadth reasoning before any backtest was re-run with them, not selected after "
        "seeing results). "
        "Row-position-based 3-trading-day exit (kept faithful, not approximated): NEGLIGIBLE "
        "incremental risk -- this is more precise than the generic calendar-day approximation "
        "used elsewhere, not less. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that NEITHER exists in the source paper at all -- and at "
        "only a 3-trading-day hold, the 8% stop is far less likely to bind than in any other "
        "strategy in this program, so its practical impact here is likely smaller than usual."
    ),
)


TURN_OF_MONTH_US = PublishedStrategy(
    name="Turn-of-the-Month Effect (US)",
    source_citation=TURN_OF_MONTH.source_citation,
    mechanism=TURN_OF_MONTH.mechanism,
    rules=TURN_OF_MONTH.rules,
    variant_chosen=TURN_OF_MONTH.variant_chosen,
    scope_reductions=(
        "Same per-symbol application, same per-month combined-rank diversification fix "
        "(ELIGIBLE_PER_MONTH=40), same row-position-based 3-trading-day exit, same protective "
        "stop-loss (8%) and position sizing (1% risk/unit) as the India version (see "
        "TURN_OF_MONTH above for the full reasoning) -- unchanged, none of it is India-specific. "
        "Long-only: this codebase has no short-selling infrastructure for ANY market yet (not an "
        "NSE-specific gap -- the constraint is this codebase's own execution layer, not the "
        "exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India PASS/paper-trading verdict. Ariel (1987)'s own "
        "sample is US, so this test is arguably closer to the paper's own native market than the "
        "India application ever was -- but UNLIKE the Minervini and Cross-Sectional Momentum US "
        "ports, that proximity doesn't raise this candidate's research value: the signal is a "
        "pure calendar date with no per-symbol selection criterion at all, so a US result mostly "
        "confirms or denies post-publication decay rather than teaching this program anything "
        "mechanistically new -- exactly why the roadmap's own research_value_score for this "
        "candidate (6) is the lowest of the six despite its operational_simplicity_score (9) "
        "being the highest. A REJECT here (US calendar anomalies are the canonical "
        "data-mining concern in this literature, and this one has been publicly known and "
        "tradeable for nearly four decades) would be an expected, useful result, not a surprise."
    ),
    assumptions_impact=(
        TURN_OF_MONTH.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
        "market -- every estimate above was already about the STRATEGY's own documented-rules "
        "gaps, not about India specifically, so it applies unchanged here."
    ),
)


IDIOSYNCRATIC_VOLATILITY_ANOMALY = PublishedStrategy(
    name="Idiosyncratic Volatility Anomaly",
    source_citation=(
        "Ang, A., Hodrick, R.J., Xing, Y. and Zhang, X. (2006), \"The Cross-Section of "
        "Volatility and Expected Returns,\" The Journal of Finance, Vol. 61, No. 1."
    ),
    mechanism=(
        "Stocks with high idiosyncratic (residual, market-model-adjusted) volatility earn "
        "anomalously LOW subsequent returns -- the opposite of what a risk premium would "
        "predict -- attributed to lottery-preference/limits-to-arbitrage effects that keep "
        "high-idio-vol stocks persistently overpriced. Same RISK-BASED family as Betting "
        "Against Beta (SW-009), but a structurally distinct signal: residual (stock-specific) "
        "volatility after removing market-wide moves, not estimated systematic risk (beta)."
    ),
    rules=(
        "Idiosyncratic volatility = standard deviation of the residuals from a regression of "
        "daily stock returns on a factor model, estimated over the trailing month. The paper's "
        "PRIMARY, headline specification regresses on the FAMA-FRENCH 3-FACTOR model (market, "
        "SMB size factor, HML value factor). Stocks are quintile-sorted on this measure monthly; "
        "the paper longs the LOWEST-idio-vol quintile and shorts the HIGHEST, rebalanced monthly."
    ),
    variant_chosen=(
        "Long-only, bottom-decile (lowest idiosyncratic volatility) selection, using a "
        "SINGLE-FACTOR (CAPM/market-model) residual volatility in place of the paper's primary "
        "3-factor construction -- see scope_reductions below for why. Formation window kept "
        "faithful to the paper's own trailing-1-month (21 trading day) re-formation, not "
        "shortened or lengthened."
    ),
    scope_reductions=(
        "SINGLE-FACTOR (CAPM/market-model) RESIDUAL VOLATILITY INSTEAD OF THE PAPER'S PRIMARY "
        "3-FACTOR (MARKET+SMB+HML) CONSTRUCTION (disclosed) -- SMB and HML require point-in-time "
        "market-capitalization and book-to-market data, which this platform has already confirmed "
        "unavailable (research_roadmap.py's DATA_CAPABILITIES: point_in_time_fundamentals_history "
        "is a confirmed gap). This is NOT an invented substitute: the paper's own robustness "
        "section reports that results are qualitatively unchanged using a single-factor "
        "market-model residual in place of the 3-factor residual, so this is a faithful, "
        "disclosed alternative specification drawn from the paper itself. It is nonetheless a "
        "LARGER fidelity gap than most prior adaptations in this program, since it drops two of "
        "the three regressors behind the paper's own headline result, not merely a window length "
        "or a risk-free-rate simplification. "
        "LONG ONLY (approved, disclosed) -- no NSE SLB infrastructure for a genuine short (same "
        "reason as every prior strategy). We capture only the long, low-idio-vol STOCK-SELECTION "
        "leg, not the paper's own long-short spread. "
        "SINGLE-VINTAGE HOLDING instead of continuous monthly rebalancing into overlapping "
        "positions -- mirrors every prior cross-sectional strategy's own approved deviation. "
        "PROTECTIVE STOP-LOSS (8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE "
        "ORIGINAL METHODOLOGY AT ALL -- the source paper is a return-predictability/factor-"
        "construction study with no position-level risk management whatsoever. "
        "KNOWN INTERACTION RISK, DISCLOSED NOT CONTROLLED FOR: the idiosyncratic-volatility "
        "measure is documented in the literature to interact with short-term reversal if not "
        "separately controlled for -- this platform does not attempt that control (no existing "
        "orthogonalization machinery), so any observed edge should be read with that caveat."
    ),
    distinctiveness=(
        "Second RISK-BASED strategy in this program, after Betting Against Beta (SW-009, "
        "REJECTED -- base PASS, recent-period REJECT, robustness REJECT, genuine regime decay). "
        "Structurally distinct signal within the same factor family: RESIDUAL (stock-specific) "
        "volatility after removing the market-wide component, not estimated systematic risk "
        "(beta) itself -- a stock can have low beta and high idiosyncratic volatility, or vice "
        "versa, so the two rankings are not a relabeling of the same underlying quantity. Reuses "
        "swing_research/cross_sectional.py's established vectorized .rank(pct=True, axis=1) "
        "percentile pattern via compute_idiosyncratic_volatility_percentile_ranks(), and reuses "
        "the same 'needs an EXTERNAL market-index series' pattern Betting Against Beta "
        "established (data/fetch_historical.fetch_nifty()), applied here via a closed-form "
        "single-factor residual-variance identity (sigma_stock x sqrt(1-rho^2)) rather than "
        "Betting Against Beta's own beta_hat = rho x (sigma_i/sigma_m) formula."
    ),
    assumptions_impact=(
        "Single-factor residual volatility vs. the paper's primary 3-factor residual: "
        "MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- disclosed as the largest fidelity gap in "
        "this implementation. The paper's own robustness checks suggest the anomaly survives "
        "under a single-factor construction, but 'qualitatively unchanged' in a US large-cap "
        "sample is not a guarantee of the same magnitude on NSE's cross-section. "
        "Long-only (no long-short spread): measures only the long, low-idio-vol leg's own "
        "stock-selection return, a related but distinct question from the paper's own long-short "
        "factor return -- same reasoning as Betting Against Beta's identical long-only reduction. "
        "Formation window (kept faithful, not shortened): NEGLIGIBLE incremental risk beyond the "
        "single-factor substitution above -- this is the one dimension where fidelity to the "
        "paper is NOT reduced. "
        "Single-vintage holding: MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical "
        "reasoning to every prior cross-sectional strategy's own single-vintage deviation. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that NEITHER exists in the source paper at all. "
        "Uncontrolled short-term-reversal interaction: DIRECTIONALLY UNKNOWN, disclosed as a "
        "genuine, un-mitigated risk rather than a theoretical footnote -- if this platform's own "
        "Short-Term Reversal strategy (SW-006) and this one show materially overlapping entries "
        "in the backtest, that would be direct empirical evidence the interaction is live here, "
        "not just in the literature."
    ),
)


POST_EARNINGS_ANNOUNCEMENT_DRIFT = PublishedStrategy(
    name="Post-Earnings Announcement Drift (PEAD) -- Forward Evidence Experiment",
    source_citation=(
        "Bernard, V. and Thomas, J. (1989), \"Post-Earnings-Announcement Drift: Delayed Price Response or "
        "Risk Premium?\", Journal of Accounting Research; Bernard and Thomas (1990), \"Evidence That Stock "
        "Prices Do Not Fully Reflect The Implications Of Current Earnings For Future Earnings\", Journal of "
        "Accounting and Economics. Original Standardized Unexpected Earnings (SUE) construction: Foster, "
        "Olsen and Shevlin (1984)."
    ),
    mechanism=(
        "Stock prices underreact to earnings surprises -- a large positive earnings surprise (high SUE) "
        "predicts continued positive drift over the following quarter, as the market only gradually "
        "incorporates the full information content of the announcement."
    ),
    rules=(
        "SUE_q = (EPS_q - EPS_q-4) / sigma, sigma = std dev of the trailing 8 quarters' own YoY EPS "
        "differences (the ORIGINAL Foster/Olsen/Shevlin 1984 seasonal-random-walk construction, not an "
        "analyst-estimate-based surprise). Cross-sectional decile sort at each formation date in the "
        "original literature; long the top decile (highest SUE), ~60-trading-day holding period "
        "(approximately one quarter)."
    ),
    variant_chosen=(
        "*** NO HISTORICAL BACKTEST EXISTS FOR THIS STRATEGY -- Research Verdict remains "
        "NOT_YET_EVALUATED, unchanged by this record's existence. *** Deferred 2026-08-05 "
        "(swing_research/strategy_library/pead.md): no usable multi-year historical earnings-surprise "
        "dataset was found via any integrated source at that time. This record exists ONLY to document the "
        "rules governing a FORWARD-ONLY, real-time paper-trading pipeline (deployment/pead_forward_engine.py) "
        "collecting NEW evidence going forward from 2026-08-17 -- explicitly distinguished from a "
        "historically-validated strategy. See deployment/pead_signal.py for the exact SUE formula and "
        "threshold used. Absolute SUE threshold (+2.0) used in place of cross-sectional decile ranking -- a "
        "disclosed adaptation for a live, incrementally-arriving event stream (see pead_signal.py's own "
        "docstring for the full reasoning), not a cross-sectional sort like every other strategy in this "
        "program. 60-trading-day single-vintage holding, 8% protective stop-loss, 1% risk-per-unit sizing -- "
        "same disclosed patterns as every other strategy (not part of the original methodology)."
    ),
    scope_reductions=(
        "NO BACKTEST: this program has never run PEAD through the frozen acceptance framework "
        "(acceptance_criteria.py) at all -- there is no base run, no recent-period check, no evidence "
        "quality score, and none is claimed. LONG ONLY (standard, disclosed reduction, same as every "
        "strategy). SEASONAL-RANDOM-WALK SUE (not analyst-estimate-based): a faithful restatement of the "
        "ORIGINAL SUE construction, chosen specifically because it needs only historical ACTUAL EPS (already "
        "confirmed available going forward via yfinance's get_earnings_dates(), 2026-08-17), not analyst "
        "estimates (confirmed UNAVAILABLE via any source during the original 2026-08-05 investigation). "
        "ABSOLUTE THRESHOLD instead of cross-sectional decile rank: disclosed adaptation for a live event "
        "stream, see pead_signal.py. CONSERVATIVE ENTRY TIMING: an announcement is never acted on the same "
        "calendar day it is first detected -- entry waits until at least the following trading day, "
        "regardless of the announcement's true before/after-market timing (which yfinance's own timestamp is "
        "not trusted to reliably indicate) -- see deployment/pead_forward_engine.py's own docstring."
    ),
    distinctiveness=(
        "First EVENT-DRIVEN (not daily-bar-driven) strategy in this program -- entries are triggered by a "
        "real-world earnings announcement, detected via a NEW forward-data pipeline "
        "(data/fetch_earnings_calendar.py), not by any technical or cross-sectional condition on a price "
        "bar. Reuses swing_research/strategies/pead.py's exit-side Strategy shim so the EXIT half (holding-"
        "period time-stop + protective stop) still runs through deployment/paper_trading_engine.py's "
        "existing, unmodified exit machinery."
    ),
    assumptions_impact=(
        "No backtest: the conceptual status of any observation from this pipeline is FORWARD EVIDENCE, not "
        "a validated research finding -- explicitly not comparable in confidence to any PASS/REJECT/"
        "INCONCLUSIVE verdict elsewhere in this program until/unless a real historical evaluation becomes "
        "possible and is separately, explicitly undertaken. "
        "Absolute SUE threshold vs. cross-sectional rank: DIRECTIONALLY UNKNOWN -- could over- or under-"
        "select relative to what a true decile sort would produce in any given reporting season. "
        "Conservative entry timing (never same-day): LIKELY UNDERSTATES the documented drift somewhat (real "
        "PEAD studies typically capture drift beginning very close to the announcement itself), a deliberate "
        "trade-off explicitly made to avoid lookahead given unverified announcement-timing data, not an "
        "oversight."
    ),
)


SHORT_TERM_REVERSAL = PublishedStrategy(
    name="Short-Term Reversal",
    source_citation=(
        "Jegadeesh, N. (1990), \"Evidence of Predictable Behavior of Security Returns,\" "
        "The Journal of Finance, Vol. 45, No. 3."
    ),
    mechanism=(
        "Significant NEGATIVE autocorrelation in individual stock returns at short "
        "(weekly-to-monthly) lags -- the opposite sign from the 3-12 month momentum effect "
        "(Jegadeesh & Titman 1993). Stocks with the worst returns over the prior month "
        "subsequently outperform, and vice versa -- the mirror image of every momentum "
        "strategy already tested in this program."
    ),
    rules=(
        "Formation period: prior ONE MONTH return (the paper's headline, most-replicated "
        "lag; other lags examined but 1-month is primary). Cross-sectional decile sort by "
        "formation-period return at each formation date. Long the BOTTOM decile (worst "
        "performers / 'losers'); the paper's zero-cost portfolio shorts the top decile "
        "(best performers / 'winners'). Holding period: one month, standard Jegadeesh-style "
        "overlapping-portfolio construction (new position formed every month)."
    ),
    variant_chosen=(
        "1-month formation / 1-month holding -- the paper's own headline, most-cited "
        "specification. Single-vintage holding, not the paper's overlapping-portfolio "
        "construction -- identical structural adaptation to every prior cross-sectional "
        "strategy in this program, approved 2026-08-05, polarity reversed and horizon "
        "shortened vs. the momentum strategies."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy -- no NSE SLB "
        "infrastructure for a genuine short). SINGLE-VINTAGE HOLDING instead of the paper's "
        "overlapping-portfolio construction -- mirrors every prior cross-sectional "
        "strategy's own approved deviation. EXIT RULE is ONLY the 21-trading-day time-stop "
        "or the synthetic protective stop -- deliberately no percentile-based early exit, "
        "same discipline established for every prior strategy. PROTECTIVE STOP-LOSS (8%) "
        "and POSITION SIZING (1% risk per unit) are NOT PART OF THE ORIGINAL METHODOLOGY AT "
        "ALL -- the source paper is a factor-return study with no position-level risk "
        "management whatsoever. NAMING: explicitly distinguished from the unrelated "
        "existing production strategy strategies/mean_reversion.py (an RSI/Bollinger-based "
        "per-symbol technical signal, a completely different mechanism) -- this strategy's "
        "key is short_term_reversal, never mean_reversion, to avoid any confusion between "
        "the two."
    ),
    distinctiveness=(
        "Fourth strategy in this program requiring a genuinely cross-sectional computation "
        "-- reuses swing_research/cross_sectional.py's existing vectorized "
        ".rank(pct=True, axis=1) pattern via a new compute_short_term_reversal_percentile_ranks() "
        "function (a 21-day single-period formation return, distinct from Cross-Sectional "
        "Momentum's 126-day version and Minervini's multi-horizon blend). Mechanistically "
        "the OPPOSITE of every momentum strategy already tested in this program -- buys "
        "recent losers (bottom decile, percentile <=10) rather than recent winners, over a "
        "much shorter horizon (1 month vs. 6 months) -- the strongest genuine-diversification "
        "candidate available from price data alone. See the Strategy Library entry for the "
        "full comparison against every strategy researched so far and the Portfolio Impact "
        "Analysis."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact. "
        "1-month formation period: MINOR, a direct restatement of the paper's own headline "
        "specification. "
        "Single-vintage holding (vs. the paper's overlapping-portfolio construction): "
        "MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical reasoning to every prior "
        "cross-sectional strategy's own single-vintage deviation; note the much shorter "
        "holding period (1 month vs. 6 months) means meaningfully more trade turnover than "
        "the momentum strategies, a genuine behavioral difference worth weighing in the "
        "eventual portfolio-impact analysis, not just a weaker/stronger version of the same "
        "mechanism. "
        "Exit rule (21-trading-day time-stop only, no percentile-based early exit): N/A for "
        "the time-stop itself. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, "
        "but structurally significant in that NEITHER exists in the source paper at all -- "
        "worth noting that buying stocks which just fell sharply places entries inherently "
        "closer (in percentage terms) to a plausible further-decline scenario than a "
        "momentum strategy's entries, though the SAME 8% convention is used regardless, "
        "disclosed as a point of interpretive difference, not a rule change."
    ),
)


MAX_EFFECT = PublishedStrategy(
    name="MAX Effect (Lottery-Demand Anomaly)",
    source_citation=(
        "Bali, T.G., Cakici, N. and Whitelaw, R.F. (2011), \"Maxing Out: Stocks as Lotteries and "
        "the Cross-Section of Expected Returns,\" Journal of Financial Economics, Vol. 99, No. 2."
    ),
    mechanism=(
        "Stocks with an extreme maximum single-day return within the recent month get bid up by "
        "investors with a preference for lottery-like payoffs (skewness-seeking demand), then "
        "underperform as that demand fades. Documented as surviving controls for size, "
        "book-to-market, momentum, and short-term reversal -- a genuinely distinct behavioral "
        "mechanism from every strategy already tested in this program, though highly correlated "
        "with idiosyncratic volatility (a separate, not-yet-implemented roadmap candidate)."
    ),
    rules=(
        "MAX, each formation date: the single HIGHEST daily return within the trailing ONE MONTH "
        "(the paper's primary MAX(1) specification; MAX(5), the average of the 5 highest days, is "
        "a disclosed robustness variant, not the headline result). Cross-sectional decile sort by "
        "MAX at each formation date. Long the BOTTOM decile (lowest MAX -- calmest stocks); the "
        "paper's zero-cost portfolio shorts the top decile (highest MAX -- most lottery-like "
        "stocks). Holding period: one month, standard monthly-rebalance construction."
    ),
    variant_chosen=(
        "MAX(1), single highest daily return in the trailing month -- the paper's own headline, "
        "most-cited specification (not MAX(5), the paper's own secondary robustness check). "
        "1-month formation / 1-month holding. Single-vintage holding, not the paper's "
        "overlapping-portfolio construction -- identical structural adaptation to every prior "
        "cross-sectional strategy in this program."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy -- no NSE SLB "
        "infrastructure for a genuine short). MAX(1) ONLY, not the paper's MAX(5) robustness "
        "variant -- MAX(1) is itself the paper's primary specification, not a weaker substitute. "
        "SINGLE-VINTAGE HOLDING instead of the paper's overlapping-portfolio construction -- "
        "mirrors every prior cross-sectional strategy's own approved deviation. EXIT RULE is ONLY "
        "the 21-trading-day time-stop or the synthetic protective stop -- deliberately no "
        "percentile-based early exit, same discipline established for every prior strategy. "
        "PROTECTIVE STOP-LOSS (8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE "
        "ORIGINAL METHODOLOGY AT ALL -- the source paper is a factor-return study with no "
        "position-level risk management whatsoever."
    ),
    distinctiveness=(
        "Ninth strategy in this program, and the first BEHAVIORAL (lottery/gambling-preference) "
        "mechanism tested -- every prior strategy is either trend-following, cross-sectional "
        "momentum, short-horizon reversal, event-driven (earnings), or risk-based (beta/"
        "liquidity). Zero factor-tag overlap with anything currently researched or paper-trading "
        "(see swing_research/research_roadmap.py's EXISTING_STRATEGY_TAGS) -- the strongest "
        "diversification candidate available from price data alone at the time this strategy was "
        "selected. Reuses swing_research/cross_sectional.py's existing vectorized "
        ".rank(pct=True, axis=1) pattern via a new compute_max_effect_percentile_ranks() function. "
        "Known future overlap risk (disclosed, not a concern for this strategy alone): highly "
        "correlated with Idiosyncratic Volatility Anomaly, a separate, not-yet-implemented "
        "roadmap candidate -- if both are ever implemented, their overlap should be disclosed "
        "together, not treated as two fully independent diversification wins."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact. "
        "MAX(1) vs. MAX(5): MINOR -- MAX(1) is the paper's own primary, most-cited specification. "
        "1-month formation period: MINOR, a direct restatement of the paper's own headline window. "
        "Single-vintage holding (vs. the paper's overlapping-portfolio construction): "
        "MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical reasoning to every prior "
        "cross-sectional strategy's own single-vintage deviation. "
        "Exit rule (21-trading-day time-stop only, no percentile-based early exit): N/A for the "
        "time-stop itself. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that NEITHER exists in the source paper at all."
    ),
)


MAX_EFFECT_US = PublishedStrategy(
    name="MAX Effect (Lottery-Demand Anomaly) (US)",
    source_citation=MAX_EFFECT.source_citation,
    mechanism=MAX_EFFECT.mechanism,
    rules=MAX_EFFECT.rules,
    variant_chosen=MAX_EFFECT.variant_chosen,
    scope_reductions=(
        "Same MAX(1) construction, 1-month formation/holding, single-vintage holding, exit rule, "
        "protective stop and position sizing adaptations as the India version (see MAX_EFFECT "
        "above for the full reasoning) -- unchanged, none of it is India-specific. Long-only: this "
        "codebase has no short-selling infrastructure for ANY market yet (not an NSE-specific gap "
        "-- the constraint is this codebase's own execution layer, not the exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India PASS verdict (max_effect, SW-011, EXP-052/EXP-053, "
        "live in paper trading). Bali, Cakici & Whitelaw (2011)'s own sample IS US (CRSP) data, so "
        "this test is closer to the paper's own native market than the India application ever "
        "was -- but unlike Minervini and Cross-Sectional Momentum US, this candidate carries a "
        "real open question the roadmap itself flags: the lottery-demand effect is documented as "
        "strongest in small, cheap, retail-held stocks, and the S&P 500 is the large-cap, "
        "institution-dominated end of exactly that spectrum, where the effect is weakest; several "
        "post-2011 studies also attribute much of MAX's power to its correlation with "
        "idiosyncratic volatility (a separate roadmap candidate, INCONCLUSIVE for India) rather "
        "than to lottery demand as a distinct channel. A REJECT here is a genuinely informative, "
        "cost-and-universe-informed result, not a wasted cycle -- see the candidate's own "
        "evidence_sufficiency_note in research_roadmap.py."
    ),
    assumptions_impact=(
        MAX_EFFECT.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
        "market -- every estimate above was already about the STRATEGY's own documented-rules "
        "gaps, not about India specifically, so it applies unchanged here. One market-specific "
        "addition: the S&P 500 large-cap, institutionally-dominated universe is, per the "
        "literature, where the lottery-demand effect is weakest and the IVOL-attribution critique "
        "strongest -- a structural headwind this program's cross-sectional MAX percentile has no "
        "way to correct for -- see this variant's own distinctiveness note above."
    ),
)


OVERNIGHT_RETURN_ANOMALY = PublishedStrategy(
    name="Overnight Return Anomaly",
    source_citation=(
        "Lou, D., Polk, C. and Skouras, S. (2019), \"A Tug of War: Overnight Versus Intraday "
        "Expected Returns,\" Journal of Financial Economics, Vol. 134, No. 1 (see also Berkman, "
        "D., Koch, P.D., Tuttle, L. and Zhang, S.J. (2012), \"Paying Attention: Overnight Returns "
        "and the Cross-Section of Stock Returns,\" Journal of Finance, Vol. 67, No. 5)."
    ),
    mechanism=(
        "A stock's TOTAL (Close-to-Close) return decomposes into an overnight (Close-to-Open) "
        "component and an intraday (Open-to-Close) component. The paper's central finding is a "
        "genuine 'tug of war': the overnight component PERSISTS (high past cumulative overnight "
        "return predicts high future overnight return -- attributed to sustained institutional/"
        "attention-driven buying pressure that clears mostly at the open), while the intraday "
        "component REVERSES over the same horizon -- two halves of the same total return moving in "
        "OPPOSITE directions. First strategy in this program built on a return COMPONENT rather "
        "than total return."
    ),
    rules=(
        "Daily overnight return_t = Open_t / Close_{t-1} - 1. Formation-period signal = cumulative "
        "(compounded) overnight return over a trailing formation window. Cross-sectional decile "
        "sort by this figure at each formation date. Long the TOP decile (strongest cumulative "
        "overnight return) -- the paper's own long-side persistence finding."
    ),
    variant_chosen=(
        "21-trading-day (1-month) formation window -- this program's own established convention "
        "for a short-horizon anomaly (identical choice to Short-Term Reversal, SW-008), not one "
        "single window uniquely prescribed by the source papers, which examine several horizons. "
        "See swing_research/cross_sectional.py's OVERNIGHT_RETURN_FORMATION_DAYS."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy). SINGLE-VINTAGE "
        "HOLDING with an 8% protective stop-loss and 1% risk-per-unit sizing, NOT PART OF THE "
        "ORIGINAL METHODOLOGY AT ALL -- same disclosed pattern as every other strategy. "
        "HOLDING PERIOD = 1 TRADING DAY (the shortest this program's Trade-based backtesting engine "
        "can express), combined with fill_timing=\"close_to_next_open\" (added 2026-09-06 to "
        "execution_realism_engine.py, purpose-built for this strategy) -- this now achieves a "
        "genuine buy-at-close/sell-at-next-open round trip: entry_price stays at that day's Close "
        "(correct, no substitution needed), and only exit_price is replaced, with exit_date's OWN "
        "Open (not the day after) -- since the 1-trading-day hold already makes exit_date the very "
        "next trading day after entry, this is exactly Close(entry_date) -> Open(exit_date). FIXED "
        "2026-09-06 after the original 2026-09-05 run (EXP-076, REJECT) used fill_timing="
        "\"next_day_open\" instead, which shifts BOTH legs to an Open price, spanning Open(t+1) to "
        "Open(t+2) -- one full extra intraday session the source papers say moves opposite the "
        "effect under test, contaminating that result. Re-run under the corrected mechanics."
    ),
    distinctiveness=(
        "First strategy in this program selecting on a RETURN COMPONENT (overnight only) rather "
        "than total return -- every existing strategy (momentum, reversal, MAX Effect, Amihud, "
        "Betting Against Beta, Idiosyncratic Volatility) is built on Close-to-Close total return or "
        "a risk/liquidity proxy derived from it. Needs zero new data (Open and Close are already "
        "columns in every OHLCV pull this program makes)."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. "
        "21-day formation window: MINOR-to-MODERATE -- a restatement into this program's own "
        "convention, not the paper's single prescribed window. "
        "Single-vintage holding: MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN, same reasoning as "
        "every prior cross-sectional strategy. "
        "1-trading-day hold under close_to_next_open fills (see scope_reductions above): MINOR, "
        "a direct, faithful isolation of the paper's own overnight round trip as of the 2026-09-06 "
        "fix -- the prior next_day_open-based run's MATERIAL, LIKELY-UNDERSTATING contamination no "
        "longer applies."
    ),
)


OVERNIGHT_RETURN_ANOMALY_US = PublishedStrategy(
    name="Overnight Return Anomaly (US)",
    source_citation=OVERNIGHT_RETURN_ANOMALY.source_citation,
    mechanism=OVERNIGHT_RETURN_ANOMALY.mechanism,
    rules=OVERNIGHT_RETURN_ANOMALY.rules,
    variant_chosen=OVERNIGHT_RETURN_ANOMALY.variant_chosen,
    scope_reductions=(
        "Same 21-day formation window, single-vintage holding, 1-trading-day time-stop, "
        "protective stop and position sizing adaptations as the India version (see "
        "OVERNIGHT_RETURN_ANOMALY above for the full reasoning) -- unchanged, none of it is "
        "India-specific. CRITICALLY, the SAME fill_timing=\"close_to_next_open\" execution-realism "
        "override (execution_realism_engine.py) is applied here from this strategy's very first US "
        "run -- see run_overnight_return_us_experiment()'s own docstring. Unlike every other US "
        "port in this program, that override is not an enhancement on top of the platform default; "
        "it is a precondition for this backtest meaning anything at all, because the signal under "
        "test IS the close-to-open gap, and the platform default (next_day_open) adds a full extra "
        "intraday session per leg that the source papers' own 'tug of war' finding says moves "
        "opposite the effect being measured -- exactly the contamination that produced the India "
        "version's first, REJECTed run (EXP-076) before the fix. Long-only: this codebase has no "
        "short-selling infrastructure for ANY market yet (not an NSE-specific gap -- the constraint "
        "is this codebase's own execution layer, not the exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India PASS verdict (overnight_return_anomaly, live in paper "
        "trading). Lou, Polk & Skouras (2019) and Berkman et al. (2012) are themselves US-sample "
        "studies, so this test is closer to the papers' own native market than the India "
        "application ever was. Needs zero new data (Open and Close are already columns in every "
        "US OHLCV pull this program makes)."
    ),
    assumptions_impact=(
        OVERNIGHT_RETURN_ANOMALY.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
          "market -- the fill-timing sensitivity is a property of the mechanism (the overnight gap "
          "IS the signal), not of NSE vs. US market structure specifically, though US open auctions "
          "are their own, separately-documented source of elevated open-of-day spreads/slippage "
          "(see research_roadmap.py's known_weaknesses note for this candidate)."
    ),
)


HIGH_VOLUME_RETURN_PREMIUM = PublishedStrategy(
    name="High-Volume Return Premium",
    source_citation=(
        "Gervais, S., Kaniel, R. and Mingelgrin, D.H. (2001), \"The High-Volume Return Premium,\" "
        "The Journal of Finance, Vol. 56, No. 3."
    ),
    mechanism=(
        "An INVESTOR RECOGNITION / VISIBILITY effect (building on Merton, 1987): a sudden spike in "
        "a stock's trading volume, relative to its own typical level, draws attention to it and "
        "temporarily expands its investor base and demand -- this takes time to fully play out, "
        "producing predictable subsequent price appreciation. Distinct from Amihud's illiquidity "
        "premium (SW-010), which uses volume as the DENOMINATOR of a liquidity-cost proxy -- this "
        "strategy selects on volume ITSELF (a visibility/attention shock), not a cost measure "
        "volume happens to enter into."
    ),
    rules=(
        "Volume shock = a stock's recent (day-to-week) trading volume relative to its own typical "
        "(longer-run) trading volume. Cross-sectional decile sort by this shock ratio at each "
        "formation date. Long the TOP decile (largest positive shock) -- the paper's own long-side "
        "finding. Holding period: approximately one month."
    ),
    variant_chosen=(
        "Recent window = 5 trading days (1 week, the paper's own upper-bound recent-window "
        "language), baseline window = 252 trading days (1 year, ending immediately before the "
        "recent window, no overlap) -- this program's own reasoned operationalization of "
        "\"recent vs. typical\" volume, since the paper's own precise ratio construction was not "
        "independently reproduced here. See swing_research/cross_sectional.py's "
        "VOLUME_SHOCK_RECENT_DAYS/VOLUME_SHOCK_BASELINE_DAYS. 21-trading-day (1-month) holding "
        "period -- a direct restatement of the paper's own headline horizon."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy). SINGLE-VINTAGE "
        "HOLDING with an 8% protective stop-loss and 1% risk-per-unit sizing, NOT PART OF THE "
        "ORIGINAL METHODOLOGY AT ALL -- same disclosed pattern as every other strategy. The "
        "recent/baseline volume-shock window lengths are a reasoned, disclosed interpretive "
        "choice (same category as Amihud's regression-to-decile-sort translation, SW-010), not "
        "an independently-reproduced replication of the paper's own precise construction."
    ),
    distinctiveness=(
        "First strategy in this program selecting on a VOLUME metric alone as an "
        "attention/visibility signal, rather than volume entering as a cost-proxy denominator "
        "(Amihud, SW-010) or a confirmation filter alongside a price pattern. Zero new data needed "
        "(Volume is already a column in every OHLCV pull this program makes). Deliberately chosen "
        "over Long-Term (De Bondt-Thaler) Reversal, the roadmap's own #2-ranked candidate, which "
        "was set aside per explicit direction (2026-09-06) for its 3-5 year holding period -- "
        "operationally mismatched with every other strategy in this program (1.5 to 76 days) and "
        "poorly suited to this platform's 10-year history (too few non-overlapping multi-year eras "
        "to walk-forward validate with real confidence)."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. "
        "Volume-shock window construction (5-day recent / 252-day baseline): MODERATE, "
        "DIRECTIONALLY UNKNOWN -- a different choice of window lengths could plausibly move both "
        "which stocks qualify and the measured effect size; not an independently-reproduced "
        "replication of the paper's own precise ratio. "
        "21-day holding period: MINOR, a direct restatement of the paper's own headline horizon. "
        "Single-vintage holding: MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN, same reasoning as "
        "every prior cross-sectional strategy. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that NEITHER exists in the source paper at all."
    ),
)


HIGH_VOLUME_RETURN_PREMIUM_US = PublishedStrategy(
    name="High-Volume Return Premium (US)",
    source_citation=HIGH_VOLUME_RETURN_PREMIUM.source_citation,
    mechanism=HIGH_VOLUME_RETURN_PREMIUM.mechanism,
    rules=HIGH_VOLUME_RETURN_PREMIUM.rules,
    variant_chosen=HIGH_VOLUME_RETURN_PREMIUM.variant_chosen,
    scope_reductions=(
        "Same 5-day-recent/252-day-baseline volume-shock construction, single-vintage holding, "
        "21-day time-stop, protective stop and position sizing adaptations as the India version "
        "(see HIGH_VOLUME_RETURN_PREMIUM above for the full reasoning) -- unchanged, none of it is "
        "India-specific. Long-only: this codebase has no short-selling infrastructure for ANY "
        "market yet (not an NSE-specific gap -- the constraint is this codebase's own execution "
        "layer, not the exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India PASS verdict (high_volume_return_premium, live in "
        "paper trading). Gervais, Kaniel & Mingelgrin (2001)'s own sample IS US (NYSE) data, so "
        "this test is closer to the paper's own native market than the India application ever "
        "was -- but unlike Minervini and Cross-Sectional Momentum US, this candidate carries a "
        "real open question the roadmap itself flags: the 1963-1996 NYSE sample predates "
        "today's fragmented, largely algorithmic US trading volume, so 'unusually high volume' "
        "may no longer signal the same attention/visibility effect it did in the original sample. "
        "A REJECT here is a genuinely informative test of whether that 1960s-90s mechanism "
        "survives in the modern tape, not a wasted cycle -- see the candidate's own "
        "evidence_sufficiency_note in research_roadmap.py."
    ),
    assumptions_impact=(
        HIGH_VOLUME_RETURN_PREMIUM.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
        "market -- every estimate above was already about the STRATEGY's own documented-rules "
        "gaps, not about India specifically, so it applies unchanged here. One market-specific "
        "addition: modern US trading volume is split across many venues and heavily "
        "algorithmic, a structural difference from the paper's 1963-1996 NYSE sample that this "
        "program's cross-sectional volume-shock ratio has no way to correct for -- see this "
        "variant's own distinctiveness note above."
    ),
)


EARNINGS_ANNOUNCEMENT_PREMIUM = PublishedStrategy(
    name="Earnings Announcement Premium",
    source_citation=(
        "Frazzini, A. and Lamont, O.A. (2007), \"The Earnings Announcement Premium and Trading "
        "Volume,\" NBER Working Paper 13090; Barber, B.M., De George, E.T., Lehavy, R. and Trueman, B. "
        "(2013), \"The earnings announcement premium around the globe,\" Journal of Financial "
        "Economics 108(1), 118-138."
    ),
    mechanism=(
        "A scheduled earnings announcement is an attention-grabbing event: attention-constrained "
        "individual investors who rarely sell short are net BUYERS of any stock in the news, and "
        "volume predictably surges at the release -- the resulting price pressure lifts the stock "
        "before, at and after the announcement (F&L Table VII: ~25 bps in the 10 days before, ~21 bps "
        "in the 3-day window, ~30 bps after). Stocks whose past volume concentrates in announcement "
        "months carry the bulk of the premium (153 bps/month vs 39 bps for low-concentration stocks). "
        "Distinct from PEAD (SW-007), which enters AFTER the announcement conditional on the surprise "
        "sign; this enters BEFORE it, unconditionally, and holds through it."
    ),
    rules=(
        "Expected announcer for month t = announced in the same calendar month one year earlier, "
        "restricted to firms with exactly 4 announcements in the prior 12 months (93% forecast "
        "accuracy). On the last trading day of month t-1 buy every expected announcer; hold until the "
        "last trading day of month t; re-form monthly. Cross-sectional sort by the volume "
        "concentration ratio: the share of the stock's total volume over the previous 4 years that "
        "fell in its actual announcement months, lagged 3 months. US 1973-2004: long-short 61 "
        "bps/month (t > 5, Sharpe 0.94), 153 bps/month for high-concentration stocks (~18%/yr). "
        "Global 1990-2009 (46 countries): announcement months beat other months by ~11%/yr; India "
        "within-country coefficient +0.287%/month, t = 0.63 (positive, not significant)."
    ),
    variant_chosen=(
        "F&L's previous-year-announcement-month forecast (their more accurate method) with the "
        "exactly-4-announcements restriction; month-end-to-month-end holding exactly as published; "
        "the volume concentration ratio used as the entry RANKING (Signal.confidence) rather than a "
        "quintile cut, because this engine holds at most 10 positions -- ranking all qualifying "
        "announcers and taking the top of the list is the high-concentration group in practice. "
        "Ratio computed from as few as 24 months / 8 announcement months (F&L: 48) as a disclosed "
        "warm-up relaxation. Announcement dates from yfinance's reported-earnings history (date only)."
    ),
    scope_reductions=(
        "LONG ONLY (expected-announcer leg only; the expected non-announcer short leg dropped -- same "
        "reason as every prior strategy). 8% protective stop-loss and 1% risk-per-unit sizing, NOT "
        "PART OF THE ORIGINAL METHODOLOGY AT ALL. At most 10 positions vs F&L's value-weighted "
        "portfolio of hundreds of announcers. India-specific published evidence is weak (see rules) -- "
        "disclosed before the experiment, not after."
    ),
    distinctiveness=(
        "First swing candidate sourced by literature search per explicit direction (2026-09-07), and "
        "the first calendar/event-scheduled entry in this program: entries fire only on a month's last "
        "trading day for stocks with a scheduled event NEXT month. Nothing in Pool A trades the "
        "pre-announcement window -- PEAD trades the post-announcement drift, Turn-of-the-Month trades "
        "the calendar itself irrespective of firm events."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. "
        "yfinance announcement dates (unofficial, date-only, 7-day dedupe): MINOR -- only the month "
        "matters, matching F&L's own tolerance of Compustat's day-level ambiguity. "
        "Exactly-4 restriction over a trailing 365-day window: MINOR, a direct restatement. "
        "Volume concentration ratio as ranking with a 24-month warm-up relaxation: MODERATE, "
        "DIRECTIONALLY UNKNOWN -- with ~150-250 expected announcers in a results month, this ranking "
        "decides which 10 are held. "
        "Calendar-derived month-end detection: NEGLIGIBLE. "
        "Protective stop-loss (8%): MODERATE, one-directional -- announcement months are the most "
        "volatile months, so the stop fires more often here than elsewhere. "
        "10 equal-risk positions vs a broad value-weighted portfolio: MODERATE -- changes dispersion, "
        "not the sign of the effect."
    ),
)


EARNINGS_ANNOUNCEMENT_PREMIUM_US = PublishedStrategy(
    name="Earnings Announcement Premium (US)",
    source_citation=EARNINGS_ANNOUNCEMENT_PREMIUM.source_citation,
    mechanism=EARNINGS_ANNOUNCEMENT_PREMIUM.mechanism,
    rules=EARNINGS_ANNOUNCEMENT_PREMIUM.rules,
    variant_chosen=(
        "Same estimator, same month-end-to-month-end entry/exit, same volume-concentration-ratio "
        "ranking as the India version (see EARNINGS_ANNOUNCEMENT_PREMIUM above) -- unchanged, none "
        "of it is India-specific. Announcement dates come from the same "
        "data/fetch_earnings_calendar.get_announcement_date_history(), which already takes bare "
        "US tickers exactly as it takes NSE's \".NS\"-suffixed ones; the on-disk cache is keyed by "
        "symbol, so this run's US dates and the India run's NSE dates never collide in the same "
        "cache file. The only input that changed is the universe and price data (S&P 500, "
        "swing_research/universe_us.py, in place of the NSE 500)."
    ),
    scope_reductions=(
        EARNINGS_ANNOUNCEMENT_PREMIUM.scope_reductions
        + " Long-only: this codebase has no short-selling infrastructure for ANY market yet (not "
        "an NSE-specific gap -- the constraint is this codebase's own execution layer, not the "
        "exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India RESEARCH-status verdict (earnings_announcement_premium, "
        "EXP-081, PASS, paper trading). F&L (2007)'s own sample IS US (CRSP/NYSE/AMEX/Nasdaq) "
        "equities, so this test is the factor's home market, not a transplant, unlike the India "
        "application -- and the 2013 Barber et al. JFE international study explicitly covers the "
        "US as well. No existing US-lane candidate or registered strategy carries the "
        "'earnings_drift'/'seasonality_calendar' tags yet, so this is a genuinely new factor family "
        "for the US lane specifically. Sequenced LAST of the US lane's queued ports per this "
        "candidate's own research_roadmap.py entry: EARNINGS_HISTORY_LIMIT caps the announcement-"
        "date history at roughly four years, materially shorter than the backtest span available to "
        "every other US-lane candidate, so this verdict is more period-dependent than the others. "
        "The India version's PASS and paper-trading status should be read as encouraging context "
        "only, not a strong prior for this US run -- the published India within-country coefficient "
        "itself was positive but NOT statistically significant (t = 0.63)."
    ),
    assumptions_impact=(
        EARNINGS_ANNOUNCEMENT_PREMIUM.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
        "market -- every estimate above was already about the STRATEGY's own documented-rules "
        "gaps, not about India specifically, so it applies unchanged here. One market-specific "
        "addition: S&P 500 constituents should have BETTER earnings-date coverage and reliability "
        "via yfinance than the NSE universe this strategy was originally tested against, but the "
        "four-year history depth is unchanged by market -- it is a property of "
        "EARNINGS_HISTORY_LIMIT, not of which exchange the symbols trade on."
    ),
)


CRYPTO_XS_MOMENTUM = PublishedStrategy(
    name="Crypto Cross-Sectional Momentum",
    source_citation=(
        "Liu, Y., Tsyvinski, A. and Wu, X. (2022), \"Common Risk Factors in Cryptocurrency,\" The "
        "Journal of Finance 77(2), 1133-1177; Liu, Y. and Tsyvinski, A. (2021), \"Risks and Returns of "
        "Cryptocurrency,\" Review of Financial Studies 34(6), 2689-2727."
    ),
    mechanism=(
        "Coins have no cash-flow anchor, so nothing pulls a price back quickly once attention and "
        "momentum traders move it: past one-to-four-week returns predict the next week's cross-section "
        "of coin returns. LTW's three-factor model (market, size, momentum) explains the coin "
        "cross-section; the three-week-formation momentum factor is their strongest. Investor "
        "attention (Google searches, Twitter) is the documented driver."
    ),
    rules=(
        "Weekly: rank coins on their trailing three-week return; long the top quintile, short the "
        "bottom quintile; hold one week; rebalance weekly. Universe filtered to coins with market cap "
        "above US$1m and price above US$1 (LTW), 2014-2020 sample: long-short 3-week momentum "
        "quintile spread ~3.3%/week with t-statistics above 3 (their Table 4); the long leg alone "
        "carries most of it because coins are hard to short."
    ),
    variant_chosen=(
        "Three-week formation (LTW's strongest horizon), weekly Monday-UTC rebalance, top quintile = "
        "cross-sectional percentile >= 80 among the 40 largest USDT spot pairs on Binance, hold seven "
        "calendar days. A coin that re-qualifies on rebalance day is re-entered the same day (exits are "
        "processed before entries), which is a weekly rebalance in effect."
    ),
    scope_reductions=(
        "LONG ONLY (no spot shorting on Indian exchanges). Universe of 40 large coins, not LTW's "
        "1,800+, so quintiles hold ~8 coins. 20% protective stop and 2.5% risk-per-unit sizing (12.5% "
        "of the book per coin) are NOT in the source. Book in USDT (1,000 USDT), fractional "
        "quantities. Costs (0.30%/side + 10 bps spread) and India's 31.2% per-profitable-trade VDA "
        "tax with no loss set-off are applied BEFORE the audit -- the verdict is post-tax, and the "
        "pre-tax result is recorded alongside. Sample here is the last ~5 years of Binance history, "
        "entirely after LTW's 2014-2020 sample."
    ),
    distinctiveness=(
        "First non-equity, first seven-day-week, first tax-judged strategy in this program; the crypto "
        "lane (Pool E) exists to answer whether ANY documented crypto anomaly survives Indian tax -- "
        "this is its cleanest, most-cited candidate."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. 40-coin universe vs 1,800: MODERATE -- the "
        "large-cap cross-section is where LTW's effect is weakest. Monday rebalance: MINOR. Quintile "
        "at the 80th percentile: MINOR. 20% stop: MODERATE, one-directional. Equal-risk sizing: MINOR. "
        "USDT book / USD-INR conversion: NEGLIGIBLE for the verdict. Costs and 31.2% no-offset tax: "
        "MAJOR and one-directional -- the experiment's whole question."
    ),
)


CRYPTO_TREND_TIMING = PublishedStrategy(
    name="Crypto Trend Timing (Faber 10-month SMA)",
    source_citation=(
        "Faber, M.T. (2007), \"A Quantitative Approach to Tactical Asset Allocation,\" The Journal of "
        "Wealth Management 9(4), 69-79 (2013 update, SSRN 962461); Hurst, B., Ooi, Y.H. and Pedersen, L.H. "
        "(2017), \"A Century of Evidence on Trend-Following Investing,\" Journal of Portfolio Management 44(1)."
    ),
    mechanism=(
        "Prices trend because information is absorbed slowly and investors herd; a long moving-average "
        "filter stays with the trend and steps aside for the deepest drawdowns. Faber's rule -- hold an "
        "asset when its month-end price is above its 10-month SMA, otherwise cash -- matched buy-and-hold "
        "returns across five asset classes over 1973-2012 with roughly half the drawdown, trading 3-4 "
        "times a year per asset. Crypto's trends and 70-80% drawdowns are the textbook case for it."
    ),
    rules=(
        "At each month-end, for each asset: buy (or stay long) if the month-end price is above the "
        "10-month simple moving average of month-end prices; otherwise sell to cash. Equal allocation "
        "across assets; all decisions on month-end prices only; no stop, no target. US stocks 1901-2012: "
        "timing 10.2%/yr vs buy-and-hold 9.3%, max drawdown -50% vs -84%."
    ),
    variant_chosen=(
        "The five largest coins (BTC, ETH, BNB, XRP, SOL) as the timed assets, 20% sleeves, month-end = "
        "last UTC calendar day, SMA of the last 10 month-end closes including the current one, exactly as "
        "Faber computes it. A coin joins the universe when its Binance history allows a 10-month SMA."
    ),
    scope_reductions=(
        "20% protective stop (not in the source) because this engine sizes from the entry-to-stop "
        "distance; 4% risk-per-unit against it reproduces the 20% sleeve. Book in USDT with fractional "
        "quantities. Costs (0.30%/side + 10 bps spread) and India's 31.2% per-profitable-trade VDA tax "
        "with no loss set-off are applied before the audit; pre-tax recorded alongside. Sample: Binance "
        "history from 2018 (SOL from 2020), which includes the 2018, 2022 and 2025-26 bear phases."
    ),
    distinctiveness=(
        "First TIME-SERIES rule in the crypto lane, chosen because EXP-082's record set turnover as the "
        "binding constraint: this trades ~3-4 times a year per coin instead of ~50. Nothing in the equity "
        "pools times an asset against its own long moving average."
    ),
    assumptions_impact=(
        "Five majors as asset classes: MODERATE, directionally unknown. 20% stop: MODERATE, "
        "one-directional -- it can eject a coin Faber would have held through a mid-month dip. Equal "
        "sleeves: MINOR. UTC month-end: NEGLIGIBLE. Costs and 31.2% no-offset tax: MAJOR, one-directional "
        "-- the question the experiment answers."
    ),
)


DOWNSIDE_BETA = PublishedStrategy(
    name="Downside Beta",
    source_citation=(
        "Ang, A., Chen, J. and Xing, Y. (2006), \"Downside Risk,\" The Review of Financial Studies "
        "19(4), 1191-1239."
    ),
    mechanism=(
        "Investors who are averse to losses in bad states (disappointment aversion) demand a premium for "
        "stocks whose co-movement with the market is strongest when the market falls. Downside beta -- "
        "the market beta estimated only on days the market's return is below its mean -- captures that "
        "exposure; the highest-downside-beta stocks earn roughly 6% per year more than the lowest, and "
        "the premium survives controls for regular beta, size, book-to-market, momentum, coskewness and "
        "liquidity. A risk premium, not a mispricing, so it is not expected to be arbitraged away."
    ),
    rules=(
        "Each month: estimate downside beta from the past 12 months of daily returns, "
        "cov(r_i, r_m | r_m < mu_m) / var(r_m | r_m < mu_m); sort stocks into quintiles; hold the "
        "portfolios one month, equal-weighted; re-form monthly. US 1963-2001: top-minus-bottom "
        "downside-beta quintile spread about 6% per year, robust across sub-periods."
    ),
    variant_chosen=(
        "The paper's own one-year daily-return estimator with the downside condition and the mean taken "
        "within each rolling 252-day window; Nifty 50 as the market; top quintile = cross-sectional "
        "percentile >= 80; state-transition entry (the first day a stock enters the top quintile), "
        "21-trading-day single-vintage hold -- this program's standard translation of monthly "
        "portfolio formation (max_effect, high_volume_return_premium)."
    ),
    scope_reductions=(
        "LONG ONLY, the high-downside-beta quintile; the paper's spread also shorts the low quintile. "
        "At most 10 positions ranked by percentile, 8% protective stop and 1% risk-per-unit sizing, "
        "none of which are in the source. Daily returns not converted to excess returns. One year of "
        "extra history fetched as warm-up; the walk-forward judgement starts a year after the data "
        "start so no window is blind. The roadmap profile's direction text (long LOW downside beta) "
        "contradicted the source and was corrected before implementation."
    ),
    distinctiveness=(
        "Risk-based family, like Betting Against Beta (SW-009, REJECT) and Idiosyncratic Volatility "
        "(SW-012, INCONCLUSIVE), but on the OPPOSITE side: those bought the calm stocks; this buys the "
        "stocks that fall hardest with the market, on the premium side of the risk-return trade-off. "
        "First conditional (down-market-only) estimator in the program."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN. Quintile at the 80th percentile: NEGLIGIBLE. Within-window "
        "mean as the downside threshold and no risk-free subtraction: NEGLIGIBLE. Transition-day entry "
        "with a 21-day vintage instead of month-end formation: MINOR, directionally unknown. 8% stop: "
        "MODERATE, one-directional -- these are the gappiest stocks by construction. 10-position cap "
        "vs an equal-weighted quintile of ~90 names: MODERATE, changes dispersion not sign."
    ),
)


DOWNSIDE_BETA_US = PublishedStrategy(
    name="Downside Beta / Downside Risk (US)",
    source_citation=DOWNSIDE_BETA.source_citation,
    mechanism=DOWNSIDE_BETA.mechanism,
    rules=DOWNSIDE_BETA.rules,
    variant_chosen=(
        "Same estimator, same state-transition entry / 21-trading-day single-vintage hold as the "
        "India version (see DOWNSIDE_BETA above) -- unchanged, none of it is India-specific. The "
        "market series is the S&P 500 index (^GSPC, data.fetch_historical.fetch_sp500_index) in "
        "place of Nifty 50, the only input that needed to change for this market."
    ),
    scope_reductions=(
        DOWNSIDE_BETA.scope_reductions
        + " Long-only: this codebase has no short-selling infrastructure for ANY market yet (not "
        "an NSE-specific gap -- the constraint is this codebase's own execution layer, not the "
        "exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India RESEARCH-status PASS verdict (downside_beta, EXP-086). "
        "Ang, Chen & Xing (2006)'s own sample IS US (CRSP) equities, so this test is the factor's "
        "home market, not a transplant, unlike the India application. No existing US-lane "
        "candidate or registered strategy carries the 'risk_based' tag yet, so this is a genuinely "
        "new factor family for the US lane specifically -- see this candidate's own "
        "research_roadmap.py entry. The India version's PASS carries deployment_status RESEARCH "
        "rather than PAPER_TRADING, a real but lower-conviction result that should be read as "
        "encouraging context only, not a strong prior for this US run."
    ),
    assumptions_impact=(
        DOWNSIDE_BETA.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
        "market -- every estimate above was already about the STRATEGY's own documented-rules "
        "gaps, not about India specifically, so it applies unchanged here. One market-specific "
        "addition: the S&P 500 is a deeper, more efficiently-priced large-cap universe than the "
        "NSE universe the India version passed on, so a weaker or absent premium here would be an "
        "informative result on its own, not evidence of an implementation error."
    ),
)


CRYPTO_TSMOM = PublishedStrategy(
    name="Crypto Time-Series Momentum (12-month)",
    source_citation=(
        "Moskowitz, T.J., Ooi, Y.H. and Pedersen, L.H. (2012), \"Time Series Momentum,\" Journal of "
        "Financial Economics 104(2), 228-250; Liu, Y. and Tsyvinski, A. (2021), \"Risks and Returns of "
        "Cryptocurrency,\" Review of Financial Studies 34(6)."
    ),
    mechanism=(
        "An asset's own past 12-month return predicts its next month: initial under-reaction to news and "
        "delayed over-reaction by trend chasers keep a move going. MOP find it in 58 futures across "
        "equities, bonds, currencies and commodities 1965-2009, with the strongest results in extreme "
        "markets; Liu & Tsyvinski find Bitcoin's own past returns predict its future returns."
    ),
    rules=(
        "Each month-end, for every asset: long if the trailing 12-month excess return is positive, short "
        "if negative; scale each position to 40% annualised ex-ante volatility; hold one month; rebalance "
        "monthly. Diversified across assets the strategy earned a Sharpe ratio above 1 in MOP's sample."
    ),
    variant_chosen=(
        "12-month lookback read on the last UTC calendar day of each month, five majors (BTC, ETH, BNB, "
        "XRP, SOL) in equal 20% sleeves, signal computed on full history and supplied to every "
        "walk-forward window as warm-up. Same coins, same sleeves and same stop as the Faber rule in "
        "Pool E, so the two are directly comparable."
    ),
    scope_reductions=(
        "LONG ONLY (negative signal = cash). NO volatility scaling: this engine sizes from the stop "
        "distance, so MOP's 40%/sigma scaling is replaced by equal sleeves. 20% protective stop, not in "
        "the source. Costs and India's 31.2% no-offset tax applied before the audit; pre-tax recorded."
    ),
    distinctiveness=(
        "A second trend rule on the same coins as SW-020 (Faber): deliberately a ROBUSTNESS test of "
        "whether the Pool E PASS depends on the moving-average form, not a diversifier. The 12-month "
        "sign rule is the most-cited time-series momentum specification in the literature."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN. No vol scaling: MODERATE. 365-calendar-day lookback and no "
        "risk-free subtraction: NEGLIGIBLE. 20% stop: MODERATE, one-directional. Costs and tax: MAJOR, "
        "one-directional, the lane's standing question."
    ),
)

CRYPTO_ILLIQUIDITY_PREMIUM = PublishedStrategy(
    name="Cryptocurrency Illiquidity Premium (Amihud-style)",
    source_citation=(
        "Ali, A., Peng, S. and Shams, S. (2025), \"Unravelling cross-sectional patterns in "
        "cryptocurrencies: a four-factor asset pricing model,\" China Accounting and Finance Review, "
        "Vol. 27, No. 4, 493; corroborated by Zhang, W. and Li, Y. (2023), \"Liquidity risk and "
        "expected cryptocurrency returns,\" International Journal of Finance & Economics, Vol. 28, "
        "472-492."
    ),
    mechanism=(
        "Investors demand compensation for holding hard-to-trade (price-impact-sensitive) coins -- "
        "the crypto-market application of the same friction already priced in this program's "
        "India-equity Amihud Illiquidity Premium (SW-010). Ali-Peng-Shams build a dedicated crypto "
        "illiquidity factor ('CIHML', 1,160 coins, Jan 2014-Dec 2022) as part of a four-factor crypto "
        "asset-pricing model and find it survives controlling for their own crypto size and reversal "
        "factors; Zhang-Li independently corroborate a priced crypto liquidity-risk premium using a "
        "related measure."
    ),
    rules=(
        "ILLIQ_i = mean(|daily return| / daily dollar volume) over a formation period (Amihud's own "
        "headline measure uses the prior year). Cross-sectional decile sort by ILLIQ at each "
        "formation date. Long the TOP decile (most illiquid) -- each paper's own long-side framing "
        "of the premium, a disclosed reduction from their long-short factor-portfolio construction, "
        "the same interpretive step already used by this program's equity Amihud strategy."
    ),
    variant_chosen=(
        "365-CALENDAR-day (not the equity lane's 252-TRADING-day) ILLIQ formation window -- crypto "
        "trades every day, so 252 bars would be ~8.3 months, not the paper's annual window; 365 "
        "matches crypto_tsmom.py's own disclosed 12-month-as-365-days convention (see "
        "swing_research/cross_sectional.py's CRYPTO_ILLIQ_FORMATION_DAYS). Monthly single-vintage "
        "reformation (last UTC calendar day of each month) -- the standard crypto cross-sectional "
        "factor-sort cadence this lane's own crypto_xs_momentum.py (weekly) and crypto_tsmom.py "
        "(monthly) already use; a monthly reformation is the natural match for an annual-formation "
        "signal, and Amihud's own test itself re-estimates its cross-section monthly despite each "
        "ILLIQ value looking back a full year. Dollar volume proxied as Close x Volume (USDT), the "
        "exact same proxy as the equity strategy, reused verbatim via "
        "execution_realism_engine.compute_trailing_illiq() with this strategy's own formation window."
    ),
    scope_reductions=(
        "LONG ONLY (same disclosed reason as every strategy in this program). ZERO-VOLUME DAYS "
        "excluded from the trailing ILLIQ average (not treated as infinite illiquidity), same "
        "disclosed detail as the equity strategy. SINGLE-VINTAGE MONTHLY HOLDING: a position closes "
        "only at the first month-end on or after 25 calendar days have elapsed (this candidate's own "
        "disclosed holding_days_min) -- every month has >=28 days, so this always resolves to 'the "
        "next month-end,' never an early or doubled-up exit. TOP-DECILE THRESHOLD (percentile >=90, "
        "matching the equity strategy's own threshold) with a 20% protective stop-loss -- NOT the "
        "equity strategy's 8%, which this lane's own crypto_xs_momentum.py/crypto_tsmom.py/"
        "crypto_trend_timing*.py already disclose is an equity-volatility number inappropriate for "
        "crypto's much higher daily volatility; 20% is reused from those strategies rather than "
        "inventing a third number. 2.5% risk-per-unit sizing (12.5% of the book per coin) -- "
        "identical sizing convention to crypto_xs_momentum.py (same universe, same decile-scale "
        "qualifying count), not a new number invented for this strategy. Book in USDT, fractional "
        "quantities. Costs (0.30%/side + 10bps spread) and India's 31.2% per-profitable-trade VDA tax "
        "with no loss set-off are applied before the audit, exactly as for every other crypto "
        "strategy -- the verdict is post-tax, pre-tax recorded alongside."
    ),
    distinctiveness=(
        "First crypto-lane liquidity-risk strategy. Directly shares this program's 'liquidity' factor "
        "tag with the already-implemented, PASS-verdicted (but robustness-REJECTed) India-equity "
        "Amihud Illiquidity Premium -- meaningful diversification overlap by design, though a "
        "different asset class and market than that existing strategy. Amihud-style measures are "
        "known to be sensitive to exchange/venue choice in crypto specifically -- reported volume "
        "differs materially across exchanges and wash-trading is a documented concern on some venues "
        "(this platform's own data/fetch_crypto.py uses Binance only, one of the more scrutinized "
        "large venues, which mitigates but does not eliminate this concern)."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. 365-calendar-day (vs equity's 252-trading-day) "
        "formation window: MINOR -- a slightly longer, smoother ILLIQ estimate. Monthly reformation "
        "cadence: MINOR -- matches the paper's own monthly re-estimation. Top-decile threshold "
        "(percentile >=90): MINOR. 20% crypto-scaled stop (not the equity strategy's 8%): MODERATE, "
        "one-directional. 2.5% risk-per-unit / 12.5%-of-book sizing: MINOR. USDT book / USD-INR "
        "conversion: NEGLIGIBLE for the verdict. Costs and 31.2% no-offset tax: MAJOR and "
        "one-directional -- the lane's standing question."
    ),
)


CRYPTO_VOL_MANAGED = PublishedStrategy(
    name="Crypto Volatility-Managed Exposure",
    source_citation=(
        "Moreira, A. and Muir, T. (2017), \"Volatility-Managed Portfolios,\" The Journal of Finance 72(4), "
        "1611-1644."
    ),
    mechanism=(
        "Volatility is highly persistent from one month to the next while expected returns are not, so the "
        "risk-return trade-off is worst right after a volatile month. Scaling exposure by the inverse of "
        "last month's realized variance -- less after volatile months, more after calm ones -- raised the "
        "Sharpe ratio of the US market and most factor portfolios in MM's 1926-2015 sample, with the gain "
        "coming mainly from sidestepping the worst drawdowns. Crypto volatility clusters even more strongly."
    ),
    rules=(
        "Weight on the asset each month = c / (previous month's realized daily-return variance), c a scale "
        "constant set so the managed and unmanaged series have equal long-run volatility; rebalance monthly; "
        "long only by construction. Market portfolio 1926-2015: alpha ~4.9% per year, Sharpe up from 0.41 to 0.55."
    ),
    variant_chosen=(
        "Cash-constrained, no leverage: weight = min(1, (60% / sigma)^2), sigma = trailing 30-day realized "
        "volatility annualised; five majors in 20% sleeves each scaled by its own weight; month-end "
        "rebalance implemented as exit-and-re-enter at the new weight, skipped when the weight moved by "
        "10% or less; weight computed on full history as warm-up."
    ),
    scope_reductions=(
        "No leverage (MM's weights exceed 1 in calm months); 60% target instead of MM's variance-matching "
        "constant, a disclosed choice with a one-directional effect on scale but not on the month ranking. "
        "20% protective stop, not in the source. Monthly exit/re-entry books a taxable gain in every "
        "profitable month -- the paper's own turnover, at the lane's limit. Costs and India's 31.2% "
        "no-offset tax before the audit; pre-tax recorded."
    ),
    distinctiveness=(
        "First always-long, size-only rule in the crypto lane -- a volatility-timing mechanism, not trend. "
        "Answers a different question from SW-020/SW-021: does sizing by recent volatility survive the tax "
        "when the position itself never goes to cash on a signal?"
    ),
    assumptions_impact=(
        "No leverage: MODERATE, one-directional (lower return, lower drawdown). 60% target: MODERATE on "
        "scale, NEGLIGIBLE on ranking. 30-day realized vol: NEGLIGIBLE. 10% rebalance band: MINOR. 20% "
        "stop: MODERATE, one-directional. Monthly taxable rebalancing: MAJOR -- the question itself."
    ),
)


REALIZED_LOW_VOLATILITY = PublishedStrategy(
    name="Realized Low Volatility (Nifty100 Low Volatility 30 methodology)",
    source_citation=(
        "NSE Indices Limited, Nifty100 Low Volatility 30 Index Methodology (launched 2016, base 2005); "
        "Ang, A., Hodrick, R.J., Xing, Y. and Zhang, X. (2006), \"The Cross-Section of Volatility and "
        "Expected Returns,\" Journal of Finance 61(1); Baker, M., Bradley, B. and Wurgler, J. (2011), "
        "\"Benchmarks as Limits to Arbitrage,\" Financial Analysts Journal 67(1)."
    ),
    mechanism=(
        "Low-volatility stocks earn returns comparable to or above high-volatility stocks with far less "
        "risk: benchmark-constrained institutions overpay for volatile names and cannot lever the calm "
        "ones, and lottery-seeking retail demand crowds into high-volatility stocks. NSE's index applies "
        "it mechanically: the 30 least volatile Nifty 100 stocks, inverse-volatility weighted."
    ),
    rules=(
        "From the Nifty 100, volatility = standard deviation of daily log returns over one year; select "
        "the 30 lowest; weight by inverse volatility; reconstitute semi-annually (weights rebalanced "
        "quarterly). Live since 2016; the index's own factsheets show lower drawdown than the Nifty 100 "
        "with comparable long-run return."
    ),
    variant_chosen=(
        "Bottom decile of this program's Nifty 500 universe by 1-year realized volatility (percentile <= "
        "10), ranked lowest-first for the 10 slots; entry on the first day a stock enters the decile; "
        "hold 126 trading days (one reconstitution period); percentile computed on full history with a "
        "one-year warm-up so no walk-forward window starts blind."
    ),
    scope_reductions=(
        "Nifty 500 in place of Nifty 100 (no point-in-time Nifty 100 membership held). No inverse-"
        "volatility weighting (equal risk sizing). At most 10 positions, 8% stop, 1% risk-per-unit -- "
        "program conventions, not in the methodology. Quarterly weight rebalance not reproduced."
    ),
    distinctiveness=(
        "Total (not residual) volatility and a six-month hold: distinct construction from Idiosyncratic "
        "Volatility (SW-012, INCONCLUSIVE, one-month hold). Same risk-based family as Betting Against "
        "Beta (SW-009, REJECT) -- a close cousin, disclosed as such."
    ),
    assumptions_impact=(
        "Nifty 500 universe: MODERATE, directionally unknown. Decile at 10th percentile: MINOR. Equal "
        "sizing vs inverse-vol: MINOR. 126-day single-vintage hold: MINOR. 8% stop: MODERATE, "
        "one-directional but least likely to bind on the calmest names. Warm-up: none on the rules."
    ),
)


MA_PULLBACK = PublishedStrategy(
    name="Moving Average Pullback",
    source_citation=(
        "This program's own prototype (strategies/pullback_continuation.py, July 2026), ported unchanged into "
        "swing_research/strategies/ma_pullback.py on 2026-09-06. Not from a published paper; the pattern is the "
        "common practitioner 'buy the pullback to a rising moving average in an uptrend' setup."
    ),
    mechanism=(
        "In an established uptrend (20-day average above 50-day), a dip to the 20-day average that closes back "
        "above it on a green candle is read as buyers defending the trend; the trade targets the recent swing "
        "high. A trend-continuation pattern, not an anomaly with an academic literature."
    ),
    rules=(
        "Uptrend: 20-day MA above 50-day MA. Pullback: today's Low within 1.5% of the 20-day MA from above, "
        "no close below it. Reaction: close above both the 20-day MA and today's Open. Entry on the day all "
        "three first hold. Stop: the tighter of (Low minus an ATR buffer) or (20-day MA less 3%), bounded to "
        "1.5%-10% risk. Target: the highest High of the last 20 days including today, taken only if it gives "
        "at least 1.8x reward-to-risk."
    ),
    variant_chosen="The ported rules exactly as they run in Pool A (SW-014), including the fixed target.",
    scope_reductions=(
        "Long only. 1% risk per unit against the pattern's own stop, at most 10 positions, ranked by entry order "
        "(no natural cross-sectional ranking measure). The informal 5-year, 26-symbol prototype backtest "
        "(242 trades, 37.6% win rate, net +Rs.5,830) was never a walk-forward test; this is its first."
    ),
    distinctiveness="Pattern-based trend continuation with a fixed target -- no other Pool A strategy uses a price target.",
    assumptions_impact="Long-only: DIRECTIONALLY UNKNOWN. Entry-order ranking for the 10 slots: MINOR. Everything else is the prototype's own rule.",
)

VOLUME_BACKED_BREAKOUT = PublishedStrategy(
    name="Volume-Backed Breakout",
    source_citation=(
        "This program's own prototype (strategies/volume_backed_breakout.py, 2026-09-05), ported unchanged into "
        "swing_research/strategies/volume_backed_breakout_pool_a.py on 2026-09-06. Not from a published paper; "
        "the pattern is the common practitioner 'new high on heavy volume' breakout."
    ),
    mechanism=(
        "A close above the prior 20-day high on at least 1.5x normal volume is read as institutional buying "
        "starting a move; the trade rides it to a fixed 2x reward-to-risk target. Trend initiation, not an "
        "anomaly with an academic literature."
    ),
    rules=(
        "Breakout: Close above the highest High of the prior 20 days (excluding today). Volume: today's Volume "
        "at least 1.5x the prior 20-day average. Entry on the day both hold. Stop: the tighter of (prior 20-day "
        "high minus an ATR buffer) or (1.5 ATR below entry). Target: entry plus 2x the stop distance."
    ),
    variant_chosen="The ported rules exactly as they run in Pool A (SW-015), including the fixed target.",
    scope_reductions=(
        "Long only. 1% risk per unit against the pattern's own stop, at most 10 positions, ranked by entry order. "
        "The informal 5-year, 26-symbol prototype backtest (415 trades, 37.1% win rate, net +Rs.11,507) was "
        "never a walk-forward test; this is its first."
    ),
    distinctiveness="A volume-confirmed breakout with a fixed 2:1 target -- Turtle System 2 (SW-001) is the only other breakout rule, with no volume filter and no target.",
    assumptions_impact="Long-only: DIRECTIONALLY UNKNOWN. Entry-order ranking for the 10 slots: MINOR. Everything else is the prototype's own rule.",
)


CRYPTO_TREND_TIMING_WEEKLY = PublishedStrategy(
    name="Crypto Weekly Trend Timing (Faber 10-month SMA, weekly cadence)",
    source_citation=(
        "Faber, M.T. (2007), \"A Quantitative Approach to Tactical Asset Allocation,\" The Journal of "
        "Wealth Management 9(4) -- same rule as SW-020, this program's own weekly-cadence variant "
        "(2026-09-17), built after direction to give the crypto lane visible, more frequent activity."
    ),
    mechanism=(
        "Identical to SW-020: a long moving-average filter stays with a trend and steps aside for deep "
        "drawdowns. This variant reads the filter every week instead of every month -- crypto trades "
        "every day, so a weekly check is a natural cadence; the question is whether faster reaction to "
        "a trend change (helps) outweighs reacting to more noise (hurts) once costs and tax are paid."
    ),
    rules="Exactly Faber's rule (see SW-020): hold above the 10-month SMA, cash below it -- read on the last day of every ISO week instead of every month.",
    variant_chosen="Same five majors, 20% sleeves, 20% stop, ~300-day SMA warmed up from full history; decision day = every Sunday (UTC) instead of month-end.",
    scope_reductions="Identical to SW-020's (long only, no leverage, 20% stop not in the source, costs and 31.2% tax before the audit); the only change is decision frequency.",
    distinctiveness="A cadence robustness check on SW-020's own rule, not a new mechanism -- built to answer whether more frequent decisions survive the tax, not to add a different signal.",
    assumptions_impact="Identical to SW-020 except: weekly instead of monthly decisions -- MODERATE, DIRECTIONALLY UNKNOWN, the experiment's own question.",
)


CRYPTO_TREND_TIMING_DAILY = PublishedStrategy(
    name="Crypto Daily Trend Timing (Faber 10-month SMA, daily cadence)",
    source_citation=(
        "Faber, M.T. (2007), \"A Quantitative Approach to Tactical Asset Allocation,\" The Journal of "
        "Wealth Management 9(4) -- this program's own daily-cadence variant (2026-09-17), the third "
        "cadence of the same rule alongside SW-020 (monthly) and SW-028 (weekly)."
    ),
    mechanism="Identical to SW-020/SW-028: hold above the 10-month SMA, cash below it. This variant reads the filter every day, the fastest cadence tested for this trend-hold rule.",
    rules="Faber's rule (see SW-020), read every day instead of every month or week.",
    variant_chosen="Same five majors, 20% sleeves, 20% stop, ~300-day SMA warmed up from full history; decision day = every day.",
    scope_reductions="Identical to SW-020's (long only, no leverage, 20% stop not in the source, costs and 31.2% tax before the audit); the only change is decision frequency.",
    distinctiveness="The fastest cadence of the SW-020 rule tested, completing the monthly/weekly/daily set requested to see where daily-tax economics stop supporting more frequent decisions.",
    assumptions_impact="Identical to SW-020 except: daily instead of monthly decisions -- the experiment's own question, expected (per SW-028's result) to trade more and carry a rougher drawdown.",
)


TURNOVER_LIQUIDITY = PublishedStrategy(
    name="Turnover / Liquidity Anomaly",
    source_citation=(
        "Datar, V.T., Naik, N.Y. and Radcliffe, R. (1998), \"Liquidity and Stock Returns: An "
        "Alternative Test,\" Journal of Financial Markets, Vol. 1, No. 2."
    ),
    mechanism=(
        "Stocks that trade a smaller fraction of their own shares outstanding are harder to enter and "
        "exit in size, and demand a return premium for that illiquidity -- a second, independent "
        "operationalization of the same liquidity-premium family already tested via Amihud Illiquidity "
        "(SW-010, a price-impact-per-rupee-traded proxy). Turnover and Amihud's ILLIQ are correlated "
        "but not identical: turnover ignores price impact entirely and only measures how much of a "
        "company's own float actually changes hands."
    ),
    rules=(
        "Turnover, each formation date: trailing average of (daily Volume / shares outstanding). "
        "Cross-sectional decile sort by turnover at each formation date. Long the BOTTOM decile "
        "(lowest turnover, most illiquid) -- the paper's documented finding is an inverse relationship "
        "between turnover and subsequent return."
    ),
    variant_chosen=(
        "1-month (21-trading-day) trailing average turnover, this program's own established "
        "cross-sectional formation window (same as RS, momentum, reversal, MAX effect) rather than a "
        "paper-specific window independently re-verified beyond the paper's existence. 1-month holding, "
        "single-vintage, same structural adaptation as every prior cross-sectional strategy."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy). SHARES OUTSTANDING IS A "
        "CURRENT SNAPSHOT (data/fetch_shares_outstanding.py), not a historical series -- applied across "
        "the whole backtest. This is the central disclosed approximation of this strategy: mild for a "
        "large, stable Nifty 500 constituent, more material for anything with a big past split, bonus "
        "issue, buyback or follow-on dilution between the backtest's start date and today. "
        "SINGLE-VINTAGE HOLDING instead of any overlapping-portfolio construction. EXIT RULE is ONLY "
        "the 21-trading-day time-stop or the synthetic protective stop -- no percentile-based early "
        "exit, same discipline as every prior strategy. PROTECTIVE STOP-LOSS (8%) and POSITION SIZING "
        "(1% risk per unit) are NOT PART OF THE ORIGINAL METHODOLOGY AT ALL -- the source paper is a "
        "factor-return study with no position-level risk management whatsoever."
    ),
    distinctiveness=(
        "A second, independent liquidity-premium operationalization alongside Amihud Illiquidity "
        "(SW-010) -- picked over the higher-raw-score Nifty Momentum 30 style and Industry Momentum "
        "candidates specifically because the roadmap's own diversification scoring rates it far above "
        "either (9.0/10 vs ~7.5): this program already has two PASS momentum-family strategies "
        "(SW-003, SW-006), so a third adds little; a genuinely different risk-premium family adds more. "
        "Reuses swing_research/cross_sectional.py's existing vectorized .rank(pct=True, axis=1) "
        "pattern via a new compute_turnover_percentile_ranks() function, and the new "
        "data/fetch_shares_outstanding.py cache module for the one new data input this candidate "
        "needs that no prior strategy has required."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact. "
        "Current-snapshot shares outstanding (vs. a true historical series): MINOR for most Nifty 500 "
        "constituents (stable float), but POTENTIALLY MATERIAL for any name with a large historical "
        "split/bonus/buyback/dilution inside the backtest window -- not individually audited per symbol "
        "here. 1-month formation window (vs. a paper-specific window not independently re-verified): "
        "MINOR, a direct reuse of this program's own established cross-sectional default. "
        "Single-vintage holding (vs. an overlapping-portfolio construction): MODERATE, same direction "
        "and magnitude as every prior cross-sectional strategy's identical deviation. "
        "8% stop-loss and 1% position sizing (not part of the original methodology): MODERATE, adds "
        "risk control the zero-cost academic portfolio never needed, likely REDUCES both upside and "
        "drawdown versus the paper's unconstrained long leg."
    ),
)

SIZE_PREMIUM_BANZ = PublishedStrategy(
    name="Size Premium (Small-Cap Effect)",
    source_citation=(
        "Banz, R.W. (1981), \"The Relationship Between Return and Market Value of Common Stocks,\" "
        "Journal of Financial Economics, Vol. 9, No. 1, 3-18."
    ),
    mechanism=(
        "Smaller-market-cap firms earn systematically higher risk-adjusted returns than larger firms, a "
        "premium the CAPM alone does not explain -- one of the three original anomalies (alongside value "
        "and momentum) that motivated multi-factor asset pricing models, later formalized as the SMB "
        "(Small Minus Big) factor in Fama-French (1992/1993). A genuinely new factor family for this "
        "program -- no existing strategy carries a 'size' tag."
    ),
    rules=(
        "Market capitalization = price x shares outstanding, at each formation date. Cross-sectional "
        "decile sort by market cap at each formation date. Long the BOTTOM decile (smallest market cap) "
        "-- the paper's documented finding is an inverse relationship between size and subsequent "
        "risk-adjusted return."
    ),
    variant_chosen=(
        "Point-in-time market cap (no formation-window averaging, unlike this program's other "
        "cross-sectional signals) -- faithful to the paper's own annual size-sort at the formation date. "
        "Annual (252-trading-day / 365-calendar-day) holding, single-vintage, matching Fama-French's own "
        "annual (June) rebalance cadence for size-sorted portfolios -- the same structural adaptation "
        "(single-vintage instead of an overlapping-portfolio construction) as every prior cross-sectional "
        "strategy in this program."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy) -- the original "
        "construction is long-short (small minus big). SHARES OUTSTANDING IS A CURRENT SNAPSHOT "
        "(data/fetch_shares_outstanding.py), not a historical series -- applied across the whole "
        "backtest. This is the central disclosed approximation of this strategy, identical to Turnover/ "
        "Liquidity's own: mild for a large, stable Nifty 500 constituent, more material for anything "
        "with a big past split, bonus issue, buyback or follow-on dilution between the backtest's start "
        "date and today. SINGLE-VINTAGE HOLDING instead of any overlapping-portfolio construction. EXIT "
        "RULE is ONLY the 252-trading-day time-stop or the synthetic protective stop -- no percentile- "
        "based early exit, same discipline as every prior strategy. PROTECTIVE STOP-LOSS (8%) and "
        "POSITION SIZING (1% risk per unit) are NOT PART OF THE ORIGINAL METHODOLOGY AT ALL -- the "
        "source paper is a factor-return study with no position-level risk management whatsoever."
    ),
    distinctiveness=(
        "The first 'size' factor-family strategy in this program -- no existing strategy (momentum, "
        "value-adjacent, risk-based, liquidity, or behavioral) shares this tag, so diversification credit "
        "is clean. Reuses swing_research/cross_sectional.py's existing vectorized .rank(pct=True, axis=1) "
        "pattern via a new compute_market_cap_percentile_ranks() function, and the existing "
        "data/fetch_shares_outstanding.py cache module (already built for Turnover/Liquidity) for the "
        "one data input this candidate needs."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact. "
        "Current-snapshot shares outstanding (vs. a true historical series): MINOR for most Nifty 500 "
        "constituents (stable float), but POTENTIALLY MATERIAL for any name with a large historical "
        "split/bonus/buyback/dilution inside the backtest window -- not individually audited per symbol "
        "here, and more consequential here than for Turnover/Liquidity since the signal IS the market-cap "
        "level itself, not a ratio that partially cancels share-count changes. Point-in-time market cap "
        "(vs. a paper-specific formation-window average, which this signal doesn't use at all): MINOR, a "
        "direct, faithful restatement of the paper's own point-in-time annual sort. Single-vintage "
        "holding (vs. an overlapping-portfolio construction): MODERATE, same direction and magnitude as "
        "every prior cross-sectional strategy's identical deviation -- more consequential here given the "
        "long (1-year) holding period, since a single-vintage annual hold captures far fewer independent "
        "trade observations per unit of backtest history than this program's typical 1-month holds. 8% "
        "stop-loss and 1% position sizing (not part of the original methodology): MODERATE, adds risk "
        "control the zero-cost academic portfolio never needed, likely REDUCES both upside and drawdown "
        "versus the paper's unconstrained long leg. Also disclosed per the roadmap candidate's own "
        "evidence_sufficiency_note: whether a clean size premium still exists post-discovery is a "
        "well-cited, CONTESTED question in the literature (much of the original premium may be "
        "concentrated in a January-effect/small-sample artifact), unlike value or momentum -- this is "
        "not a settled anomaly, so a REJECT here would be consistent with a large and credible strand of "
        "the modern literature, not merely an implementation artifact."
    ),
)

TURN_OF_YEAR = PublishedStrategy(
    name="Turn-of-the-Year / January Effect",
    source_citation=(
        "Keim, D.B. (1983), \"Size-Related Anomalies and Stock Return Seasonality: Further "
        "Empirical Evidence,\" Journal of Financial Economics, Vol. 12, No. 1."
    ),
    mechanism=(
        "Small-cap stocks show abnormally strong returns in the first days of January -- "
        "historically linked to December tax-loss-selling pressure unwinding and a subsequent "
        "early-January rebound. Keim documents that roughly half of the small-firm size "
        "premium's entire annual magnitude is concentrated in the first few trading days of "
        "January alone, with the single largest abnormal return on the very first trading day."
    ),
    rules=(
        "Small-cap concentration: the effect is documented specifically for the smallest-"
        "market-cap firms, not the broad market. Window: the abnormal return concentrates in "
        "roughly the first five trading days of January."
    ),
    variant_chosen=(
        "Long-only, bottom-decile market-cap filter (same cut and same "
        "compute_market_cap_percentile_ranks() function as Size Premium / Banz) -- enter at "
        "Close on the last trading day of December (January 1st itself is never a trading day), "
        "exit exactly 5 trading days later (computed by row position, same precedent as "
        "Turn-of-the-Month's own row-position exit, not a calendar-day approximation)."
    ),
    scope_reductions=(
        "SMALL-CAP FILTER REUSES SIZE PREMIUM / BANZ'S OWN MACHINERY, UNCHANGED: bottom "
        "market-cap decile (percentile <=10), identical compute_market_cap_percentile_ranks() "
        "function, identical current-snapshot shares-outstanding caveat "
        "(data/fetch_shares_outstanding.py) -- mild for a large, stable Nifty 500 constituent, "
        "more material for anything with a big historical split/bonus issue/buyback/dilution. "
        "NO DIVERSIFICATION HASH FIX (unlike Turn-of-the-Month): the bottom-decile market-cap "
        "filter already narrows the universe to roughly 10% of symbols before the shared "
        "engine's max_units_total=10 cap applies -- the same natural narrowing Size Premium / "
        "Banz already relies on -- so Turn-of-the-Month's own alphabetical-collapse problem "
        "(documented in that strategy's module docstring) does not reappear here in the same "
        "form. HOLDING PERIOD computed by ROW POSITION (exactly 5 trading days after entry), "
        "same reasoning as Turn-of-the-Month's own short, weekend-sensitive horizon -- NOT "
        "tuned against any backtest result (none has been run); sized to Keim's own 'roughly "
        "half the annual premium in the first five trading days' finding, within the roadmap "
        "candidate profile's own holding_days_min=1/holding_days_max=10 bounds. "
        "TRANSFERABILITY (disclosed, NOT corrected for): the mechanism is tied to the US tax "
        "year (calendar year, Dec 31 loss-selling deadline); India's capital-gains tax year "
        "ends in March, not December, so this test asks whether a US-calendar-specific effect "
        "also shows up in NSE small-caps, not whether an analogous India-fiscal-year-end effect "
        "exists -- the published January window is implemented AS PUBLISHED, not shifted to "
        "India's fiscal year-end, per direction not to deviate from the published mechanism to "
        "make it perform better. PROTECTIVE STOP-LOSS (8%) and POSITION SIZING (1% risk per "
        "unit) are NOT PART OF THE ORIGINAL METHODOLOGY AT ALL -- the source paper is a "
        "factor-return seasonality study with no position-level risk management whatsoever."
    ),
    distinctiveness=(
        "First strategy in this program to combine the pure calendar/seasonality mechanism "
        "(Turn-of-the-Month) with a cross-sectional size filter (Size Premium / Banz) -- neither "
        "building block is new, but the combination is. Also directly tests a link Size Premium "
        "/ Banz's own assumptions_impact note already flagged as a live, well-cited concern in "
        "the literature: that much of the original size premium may be concentrated in a "
        "January-effect/small-sample artifact rather than being a clean, persistent small-cap "
        "risk premium -- this strategy's own result bears directly on how that caveat should be "
        "read, whatever it comes out as."
    ),
    assumptions_impact=(
        "Small-cap filter (bottom decile, current-snapshot shares outstanding): MINOR for most "
        "Nifty 500 constituents, POTENTIALLY MATERIAL for any name with a large historical "
        "split/bonus/buyback/dilution inside the backtest window -- identical caveat and "
        "identical magnitude as Size Premium / Banz's own disclosure, inherited unchanged. "
        "5-trading-day holding window (vs. Keim's own less rigidly defined 'first days of "
        "January'): MODERATE -- a materially shorter or longer window could change which part of "
        "the documented effect is captured; 5 was chosen for the reasoning above, before any "
        "backtest was run, not tuned on a result. Row-position-based exit (kept faithful, not "
        "approximated): NEGLIGIBLE incremental risk, more precise than the generic calendar-day "
        "approximation used elsewhere. US-calendar mechanism tested on an India fiscal year "
        "(not corrected for): DIRECTIONALLY UNKNOWN but POTENTIALLY MATERIAL -- this is the "
        "candidate profile's own flagged known_weakness, and the single largest open question "
        "about whether this test is even asking the right question for the NSE market, as "
        "opposed to a faithful but possibly moot replication of a US-specific tax-calendar "
        "effect. Once-a-year trade frequency: ~10 independent annual events over a 10-year "
        "backtest window, the same low-event-count concern the roadmap candidate profile's own "
        "evidence_sufficiency_note already flags -- any verdict from this few independent trials "
        "carries unusually wide statistical uncertainty regardless of the point estimate. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that neither exists in the source paper at all -- and at "
        "only a 5-trading-day hold, the 8% stop is far less likely to bind than in most other "
        "strategies in this program, so its practical impact here is likely smaller than usual."
    ),
)


SHORT_TERM_REVERSAL_US = PublishedStrategy(
    name="Short-Term Reversal (US)",
    source_citation=SHORT_TERM_REVERSAL.source_citation,
    mechanism=SHORT_TERM_REVERSAL.mechanism,
    rules=SHORT_TERM_REVERSAL.rules,
    variant_chosen=SHORT_TERM_REVERSAL.variant_chosen,
    scope_reductions=(
        "Same formation window, single-vintage holding, exit rule, protective stop and position "
        "sizing adaptations as the India version (see SHORT_TERM_REVERSAL above for the full "
        "reasoning) -- unchanged, none of it is India-specific. Long-only: this codebase has no "
        "short-selling infrastructure for ANY market yet (not an NSE-specific gap -- the constraint "
        "is this codebase's own execution layer, not the exchange)."
    ),
    distinctiveness=(
        "Same code, same rules, DIFFERENT market and DIFFERENT data -- a genuinely separate "
        "backtest, not a reuse of the India PASS verdict (short_term_reversal, SW-008, live in "
        "paper trading). Jegadeesh (1990) is itself a US-equity (NYSE/AMEX) study, so this is "
        "closer to the paper's own native sample than the India application ever was -- but unlike "
        "the Minervini and Cross-Sectional Momentum US ports, the roadmap's own expected-robustness "
        "score for this one is low (3/10): short-term reversal is among the most heavily documented "
        "DECAYED anomalies in US equities post-2000, concentrated in small/illiquid names, close to "
        "the opposite of the S&P 500 large-cap universe this is the only US universe available. A "
        "REJECT here would be a genuinely useful, cost-informed result about large-cap liquidity "
        "provision, not a wasted cycle -- see the candidate's own evidence_sufficiency_note."
    ),
    assumptions_impact=(
        SHORT_TERM_REVERSAL.assumptions_impact
        + " NEW for this variant: none of the above assumption-impact reasoning changes with "
        "market -- every estimate above was already about the STRATEGY's own documented-rules "
        "gaps, not about India specifically, so it applies unchanged here. One market-specific "
        "addition: this program's execution_realism_engine.py cost modelling is expected to matter "
        "more here than for any prior US port, given the strategy's full monthly rotation and the "
        "roadmap's own disclosed concern about transaction-cost sensitivity."
    ),
)

NIFTY_MOMENTUM_30_STYLE = PublishedStrategy(
    name="Risk-Adjusted Blended Momentum (Nifty200 Momentum 30 methodology)",
    source_citation=(
        "Nifty200 Momentum 30 Index Methodology (official NSE Indices Limited methodology "
        "document, nsearchives.nseindia.com) -- verified via WebFetch/WebSearch 2026-08-15 and "
        "2026-10-10, not from memory. Live since 2019, with multiple AMCs (SBI, HDFC, etc.) "
        "running index funds/ETFs that track this exact methodology."
    ),
    mechanism=(
        "A 'Normalised Momentum Score' blends each stock's 6-month AND 12-month price return, "
        "each divided by the stock's own trailing 12-month daily-return volatility (a "
        "Sharpe-ratio-like risk adjustment) -- a more sophisticated construction than a single-"
        "horizon raw-return momentum score. A real, live, institutionally-tracked product, not an "
        "academic finding."
    ),
    rules=(
        "6-month and 12-month Close-to-Close returns, EACH divided by the SAME trailing 12-month "
        "standard deviation of daily returns. The two resulting ratios are each cross-sectionally "
        "standardised into a Z-score, averaged 50%/50% into a 'Weighted Average Z Score,' then "
        "passed through an asymmetric transform (1+Z for Z>=0, 1/(1-Z) for Z<0) used for the "
        "index's own free-float-market-cap x score portfolio weighting. Universe: Nifty 200 "
        "constituents with >=1 year listing history and derivatives-segment availability. "
        "Selects the top 30 stocks by score. Semi-annual (June/December) reconstitution, with a "
        "rank-based buffer to reduce turnover."
    ),
    variant_chosen=(
        "The documented dual-horizon (6M+12M), single-volatility-window (12M) risk-adjusted "
        "blend, computed via swing_research/cross_sectional.py's "
        "compute_nifty_momentum_30_score(). Single-vintage holding instead of the index's "
        "semi-annual whole-portfolio reconstitution -- the same structural adaptation already "
        "applied to Cross-Sectional Momentum and 52-Week High Momentum, approved for the "
        "identical underlying reason (see scope_reductions below)."
    ),
    scope_reductions=(
        "LONG ONLY -- a direct restatement of the source's own long-only index construction, not "
        "a deviation. BLENDED RATIO, NOT Z-SCORE-THEN-ASYMMETRIC-TRANSFORM: the 6-month and "
        "12-month risk-adjusted ratios are blended 50%/50% directly, then cross-sectionally "
        "percentile-ranked once, rather than each ratio being Z-scored, averaged, and passed "
        "through the index's own portfolio-weighting transform -- this program's framework has no "
        "equivalent of cap-weighted index-fund portfolio construction, only a decile-cutoff "
        "position rule, which only needs the same relative ordering. SINGLE-VINTAGE HOLDING "
        "instead of the index's semi-annual whole-portfolio reconstitution -- identical structural "
        "adaptation to Cross-Sectional Momentum and 52-Week High Momentum, approved for the "
        "identical reason. RANK THRESHOLD of percentile >=90 (top decile) standing in for the "
        "index's own 'top 30 of 200' selection (~top 15%). EXIT RULE is ONLY a 126-trading-day "
        "time-stop (standing in for the ~6-month semi-annual cadence) or the synthetic protective "
        "stop -- deliberately no percentile-based early exit, same discipline as every prior "
        "cross-sectional strategy. PROTECTIVE STOP-LOSS (8%) and POSITION SIZING (1% risk per "
        "unit) are NOT PART OF THE ORIGINAL METHODOLOGY AT ALL -- the source is an index "
        "construction/weighting methodology with no position-level risk management whatsoever. "
        "UNIVERSE is whatever universe this experiment is run against, with no derivatives-"
        "availability or minimum-listing-history filter applied."
    ),
    distinctiveness=(
        "Fourth strategy in this program requiring a genuinely cross-sectional computation (after "
        "Minervini's RS percentile, 52-Week High Momentum's nearness percentile, and Cross-"
        "Sectional Momentum's single-horizon formation return) -- reuses "
        "swing_research/cross_sectional.py's existing vectorized .rank(pct=True, axis=1) pattern "
        "via a new compute_nifty_momentum_30_percentile_ranks() function. Same broad momentum "
        "factor family already represented twice in this program (Cross-Sectional Momentum and "
        "52-Week High Momentum, both PASS) -- the dual-horizon blend and volatility adjustment are "
        "real, disclosed refinements (per the roadmap candidate's own known_weaknesses), but the "
        "marginal diversification value of a THIRD momentum-family candidate is limited, same "
        "reasoning already applied when scoring Industry Momentum and other momentum-adjacent "
        "candidates on the global roadmap. Its real distinguishing feature is evidentiary TYPE, not "
        "mechanism: an audited, live, institutionally-tracked index methodology rather than an "
        "academic replication -- see the roadmap candidate's own evidence_sufficiency_note."
    ),
    assumptions_impact=(
        "Long-only scope: N/A, a direct restatement of the source's own long-only construction. "
        "Blended-ratio-then-percentile-rank (vs. Z-score-then-asymmetric-transform-then-cap-"
        "weighting): MINOR for a decile-cutoff entry rule -- both constructions are monotonic "
        "transforms of the same two underlying risk-adjusted ratios, so the resulting ORDERING "
        "(which this strategy's entry rule actually depends on) should track closely, though not "
        "identically, especially near the decile boundary where a few symbols could swap sides "
        "between a raw blend and a transform-then-weighted construction. Single-vintage holding "
        "(vs. the index's semi-annual whole-portfolio reconstitution): MODERATE-to-MATERIAL, "
        "DIRECTIONALLY UNKNOWN -- identical reasoning to Cross-Sectional Momentum's own single-"
        "vintage deviation; realizes one entry point's path per qualifying episode, with "
        "materially higher variance than the index's smoothed, diversified 30-stock portfolio. "
        "90th-percentile rank threshold (vs. the index's own ~top-15% selection): MINOR-to-"
        "MODERATE, a slightly tighter cutoff erring toward the stronger-signal side of the same "
        "underlying score. 126-trading-day time-stop exit: N/A, a direct analogue of the "
        "documented semi-annual cadence. Protective stop-loss (8%) and position sizing (1% risk/"
        "unit): MODERATE by themselves (standard conventions already used elsewhere), but "
        "structurally significant in that NEITHER exists in the source at all -- the original is "
        "an index construction/weighting methodology, not a trading system, and has zero position-"
        "level risk management. Also disclosed per the roadmap candidate's own "
        "evidence_sufficiency_note: 'the index exists and has AUM' is a different TYPE of evidence "
        "than 'a paper found a statistically significant premium' -- a PASS here would show this "
        "implementation faithfully captures a real, live, audited product's own return "
        "construction, not that an independent academic study found the same effect."
    ),
)

NIFTY_ALPHA_JENSENS = PublishedStrategy(
    name="Jensen's Alpha Selection (Nifty Alpha 50 / Nifty200 Alpha 30 methodology)",
    source_citation=(
        "Nifty Alpha 50 / Nifty200 Alpha 30 Index Methodology (official NSE Indices Limited "
        "methodology document) -- verified via WebSearch 2026-08-15, per "
        "swing_research.research_roadmap's own CandidateProfile (key=\"nifty_alpha_jensens\")."
    ),
    mechanism=(
        "Selects and weights stocks by Jensen's Alpha -- the INTERCEPT term of a CAPM-style "
        "regression of each stock's returns against the market (Nifty), i.e. risk-adjusted "
        "outperformance NOT explained by market beta. A real, live, institutionally-tracked "
        "index product, not an academic finding."
    ),
    rules=(
        "Jensen's Alpha = the intercept of a single-factor (CAPM/market-model) regression of each "
        "stock's returns against the market index's returns. Universe: Nifty 100/200 "
        "constituents. Selects (and weights) the top stocks by Jensen's Alpha. Semi-annual "
        "reconstitution."
    ),
    variant_chosen=(
        "A plain (unshrunk) single-factor OLS market-model regression, computed via "
        "swing_research/cross_sectional.py's compute_jensens_alpha_score() -- selecting on the "
        "regression's INTERCEPT, which this methodology documents, is a genuinely different "
        "economic claim from Betting Against Beta's (SW-009, REJECT) SLOPE-based selection, so a "
        "plain OLS estimator is used rather than BAB's own paper-specific shrink-toward-1.0 "
        "estimator. Single-vintage holding instead of the index's semi-annual whole-portfolio "
        "reconstitution -- the same structural adaptation already applied to Cross-Sectional "
        "Momentum, 52-Week High Momentum and the Nifty200 Momentum 30 methodology, approved for "
        "the identical underlying reason (see scope_reductions below)."
    ),
    scope_reductions=(
        "LONG ONLY -- a direct restatement of the source's own long-only index construction, not "
        "a deviation. PLAIN (UNSHRUNK) OLS REGRESSION, not Betting Against Beta's shrink-toward-"
        "1.0 beta estimator or its overlapping-3-day-return thin-trading correction -- those are "
        "that OTHER paper's own specific estimator choices, not a general convention for every "
        "market-model regression in this program (same reasoning already applied by "
        "Idiosyncratic Volatility's own plain-daily-return market-model regression). REGRESSION "
        "LOOKBACK SHORTENED TO 1 YEAR (252 trading days, NIFTY_ALPHA_JENSENS_LOOKBACK_DAYS) -- the "
        "identical structural reason as Betting Against Beta's own approved lookback shortening "
        "(this program's frozen 3-year recent-period check, swing_research/acceptance_criteria.py "
        "RECENT_PERIOD_YEARS=3, never modified, cannot absorb a multi-year regression warm-up "
        "with any days left to trade). The roadmap candidate's own known_weaknesses note "
        "explicitly flags that this lookback-length tension 'would need to be resolved again here "
        "before implementation, not assumed solved' -- it is resolved here the SAME way as BAB, "
        "for the SAME structural reason, deliberately re-examined rather than silently inherited. "
        "RAW DAILY RETURNS used in place of returns in excess of a risk-free rate for the "
        "regression (no risk-free-rate time series is integrated anywhere in this platform) -- "
        "identical, negligible-impact simplification to Betting Against Beta's own assumption #4. "
        "SINGLE-VINTAGE HOLDING instead of continuous semi-annual rebalancing into overlapping "
        "positions -- mirrors every prior cross-sectional strategy's own approved deviation. RANK "
        "THRESHOLD of percentile >=90 (top decile) standing in for the index's own 'top 30-50 of "
        "100-200' selection. EXIT RULE is ONLY a 126-trading-day time-stop (standing in for the "
        "~6-month semi-annual cadence) or the synthetic protective stop -- deliberately no "
        "percentile-based early exit, same discipline as every prior cross-sectional strategy. "
        "PROTECTIVE STOP-LOSS (8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE "
        "ORIGINAL METHODOLOGY AT ALL -- the source is an index construction/weighting methodology "
        "with no position-level risk management whatsoever. UNIVERSE is whatever universe this "
        "experiment is run against, with no derivatives-availability or minimum-listing-history "
        "filter applied."
    ),
    distinctiveness=(
        "Shares computational machinery and the RISK-BASED/regression family with Betting Against "
        "Beta (SW-009, REJECT) -- not the same signal (intercept, not slope), but enough "
        "conceptual/methodological overlap that a moderate, not full, diversification credit is "
        "warranted, per the roadmap candidate's own known_weaknesses. Reuses "
        "swing_research/cross_sectional.py's existing vectorized .rank(pct=True, axis=1) pattern "
        "via a new compute_jensens_alpha_percentile_ranks() function, and is the second strategy "
        "(after Betting Against Beta and Idiosyncratic Volatility) needing an EXTERNAL "
        "market-index series (Nifty 50 daily closes) as an input to its own cross-sectional "
        "signal. Its real distinguishing feature is evidentiary TYPE, not mechanism: an audited, "
        "live, institutionally-tracked index methodology rather than an academic replication -- "
        "see the roadmap candidate's own evidence_sufficiency_note."
    ),
    assumptions_impact=(
        "Long-only scope: N/A, a direct restatement of the source's own long-only construction. "
        "Plain OLS regression (vs. BAB's shrink-toward-1.0 estimator): N/A -- selecting on the "
        "intercept is this methodology's own documented construction, not a simplification of "
        "BAB's slope-based estimator. Regression lookback shortened to 1 year: MODERATE, "
        "DIRECTIONALLY UNKNOWN -- a 1-year window is noisier/more regime-reactive than a "
        "multi-year estimate would be, identical fidelity cost to BAB's own disclosed deviation, "
        "accepted here for the identical structural reason (this platform's frozen recency gate). "
        "Raw returns vs. excess-of-risk-free returns: NEGLIGIBLE at daily frequency, standard "
        "simplification already used elsewhere in this program. Single-vintage holding: "
        "MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical reasoning to every prior "
        "cross-sectional strategy's own single-vintage deviation; realizes one entry point's path "
        "per qualifying episode, with materially higher variance than the index's smoothed, "
        "diversified multi-stock portfolio. 90th-percentile rank threshold (vs. the index's own "
        "~top-15-30% selection): MINOR-to-MODERATE, a slightly tighter cutoff erring toward the "
        "stronger-signal side of the same underlying score. 126-trading-day time-stop exit: N/A, "
        "a direct analogue of the documented semi-annual cadence. Protective stop-loss (8%) and "
        "position sizing (1% risk/unit): MODERATE by themselves (standard conventions already used "
        "elsewhere), but structurally significant in that NEITHER exists in the source at all -- "
        "the original is an index construction/weighting methodology, not a trading system, and "
        "has zero position-level risk management. Also disclosed per the roadmap candidate's own "
        "evidence_sufficiency_note: 'the index exists and has AUM' is a different TYPE of evidence "
        "than 'a paper found a statistically significant premium' -- a PASS here would show this "
        "implementation faithfully captures a real, live, audited product's own return "
        "construction, not that an independent academic study found the same effect."
    ),
)

NIFTY_ALPHA_LOW_VOLATILITY_30 = PublishedStrategy(
    name="Combined Alpha + Low-Volatility Screen (Nifty Alpha Low-Volatility 30 methodology)",
    source_citation=(
        "Nifty Alpha Low-Volatility 30 Index Methodology (official NSE Indices Limited "
        "methodology document, index launched 2017) -- verified via WebSearch 2026-08-15, per "
        "swing_research.research_roadmap's own CandidateProfile "
        "(key=\"nifty_alpha_low_volatility_30\")."
    ),
    mechanism=(
        "A real, separately-published NSE index combining the Alpha selection (Jensen's Alpha, "
        "the INTERCEPT of a CAPM-style regression against the market) with a low-volatility "
        "screen (standard deviation of daily returns over the last one year) into one combined "
        "score -- a genuinely distinct, separately-tracked product, not merely 'the average of "
        "two already-implemented strategies' by informal description alone."
    ),
    rules=(
        "Combined score = Alpha score (Jensen's Alpha vs. the market) blended with a "
        "low-volatility score (1-year daily-return standard deviation, low=good). Universe: "
        "Nifty 100 constituents. Selects (and weights) the top stocks by the combined score. "
        "Semi-annual reconstitution."
    ),
    variant_chosen=(
        "Reuses nifty_alpha_jensens's own plain (unshrunk) single-factor OLS market-model "
        "regression for the Alpha leg and realized_low_volatility's own rolling 1-year "
        "standard-deviation-of-daily-log-returns for the Low-Volatility leg, UNCHANGED -- "
        "neither leg is re-derived or re-tuned here, only combined. Single-vintage holding "
        "instead of the index's semi-annual whole-portfolio reconstitution -- the same "
        "structural adaptation already applied to every prior cross-sectional strategy in this "
        "program, approved for the identical underlying reason (see scope_reductions below)."
    ),
    scope_reductions=(
        "LONG ONLY -- a direct restatement of the source's own long-only index construction, "
        "not a deviation. COMBINATION METHOD: each leg is percentile-ranked cross-sectionally "
        "FIRST (not blended in raw units -- Alpha's ~1e-4-scale daily-return units and "
        "volatility's ~1e-2-scale daily-return-stdev units are not directly comparable, unlike "
        "nifty_momentum_30_style's own same-units blend), the two percentiles are averaged "
        "50/50 (no weighting is documented either way in the roadmap candidate's own mechanism "
        "note), and the average is percentile-ranked ONE more time so the final value is a true "
        "top-decile-of-the-combined-score percentile. This stands in for the official "
        "methodology's own cross-sectional Z-score-then-sum construction -- this program has no "
        "Z-score convention, and a percentile rank plays the same normalizing role every other "
        "cross-sectional strategy here already uses (see "
        "swing_research/cross_sectional.py's compute_nifty_alpha_low_volatility_30_percentile_"
        "ranks() for the full reasoning). BOTH LEGS REUSE THEIR OWN STRATEGY'S EXISTING 252-"
        "trading-day LOOKBACK UNCHANGED -- not re-derived here, same structural reason "
        "(this platform's frozen 3-year recent-period check, "
        "swing_research/acceptance_criteria.py RECENT_PERIOD_YEARS=3) each leg's own strategy "
        "already discloses. RAW DAILY RETURNS used in place of returns in excess of a "
        "risk-free rate for the Alpha leg's regression (no risk-free-rate time series is "
        "integrated anywhere in this platform) -- identical, negligible-impact simplification "
        "already used by every other market-model-regression strategy. SINGLE-VINTAGE HOLDING "
        "instead of continuous semi-annual rebalancing into overlapping positions -- mirrors "
        "every prior cross-sectional strategy's own approved deviation. RANK THRESHOLD of "
        "percentile >=90 (top decile) standing in for the index's own 'top 30 of 100' "
        "selection. EXIT RULE is ONLY a 126-trading-day time-stop (standing in for the ~6-month "
        "semi-annual cadence) or the synthetic protective stop -- deliberately no percentile-"
        "based early exit, same discipline as every prior cross-sectional strategy. PROTECTIVE "
        "STOP-LOSS (8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE ORIGINAL "
        "METHODOLOGY AT ALL -- the source is an index construction/weighting methodology with "
        "no position-level risk management whatsoever. UNIVERSE is whatever universe this "
        "experiment is run against, with no derivatives-availability or minimum-listing-history "
        "filter applied."
    ),
    distinctiveness=(
        "Touches BOTH the risk_based_alpha tag (shared with nifty_alpha_jensens) AND the "
        "risk_based tag (shared with Betting Against Beta, SW-009, REJECT, and with "
        "nifty_low_volatility_30) -- the weakest diversification case of any candidate in this "
        "batch by construction, since it is explicitly a combination of two already-represented "
        "mechanisms, per the roadmap candidate's own known_weaknesses. Reuses "
        "swing_research/cross_sectional.py's existing vectorized .rank(pct=True, axis=1) "
        "pattern, plus the two already-existing compute_nifty_alpha_jensens_score() and "
        "compute_realized_volatility_score() functions UNCHANGED, via a new "
        "compute_nifty_alpha_low_volatility_30_percentile_ranks() combining function. Its real "
        "distinguishing feature is evidentiary TYPE, not mechanism: an audited, live, "
        "institutionally-tracked index methodology rather than an academic replication -- see "
        "the roadmap candidate's own evidence_sufficiency_note."
    ),
    assumptions_impact=(
        "Long-only scope: N/A, a direct restatement of the source's own long-only construction. "
        "Percentile-rank-then-average-then-percentile-rank (vs. Z-score-then-sum): MINOR-to-"
        "MODERATE, DIRECTIONALLY UNKNOWN for a decile-cutoff entry rule -- both constructions "
        "normalize each leg onto a comparable scale before combining, so the resulting ORDERING "
        "should track closely, though not identically, especially near the decile boundary "
        "where a few symbols could swap sides between a percentile-based blend and a "
        "Z-score-based one. Reused 252-trading-day lookback on each leg: N/A, a direct reuse of "
        "each leg's own already-approved, already-disclosed lookback (not a new deviation "
        "introduced here). Raw returns vs. excess-of-risk-free returns: NEGLIGIBLE at daily "
        "frequency, standard simplification already used elsewhere in this program. "
        "Single-vintage holding: MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical "
        "reasoning to every prior cross-sectional strategy's own single-vintage deviation; "
        "realizes one entry point's path per qualifying episode, with materially higher "
        "variance than the index's smoothed, diversified 30-stock portfolio. 90th-percentile "
        "rank threshold (vs. the index's own ~top-30-of-100 selection): MINOR-to-MODERATE, a "
        "slightly tighter cutoff erring toward the stronger-signal side of the same underlying "
        "score. 126-trading-day time-stop exit: N/A, a direct analogue of the documented "
        "semi-annual cadence. Protective stop-loss (8%) and position sizing (1% risk/unit): "
        "MODERATE by themselves (standard conventions already used elsewhere), but structurally "
        "significant in that NEITHER exists in the source at all -- the original is an index "
        "construction/weighting methodology, not a trading system, and has zero position-level "
        "risk management. Also disclosed per the roadmap candidate's own "
        "evidence_sufficiency_note: 'the index exists and has AUM' is a different TYPE of "
        "evidence than 'a paper found a statistically significant premium' -- a PASS here would "
        "show this implementation faithfully captures a real, live, audited product's own "
        "return construction, not that an independent academic study found the same effect. "
        "Given the compounded family overlap flagged above, even a PASS here is, per the "
        "roadmap candidate's own evidence_sufficiency_note, the lowest-research-priority result "
        "in its batch -- informative about this specific combined product, but weak evidence of "
        "a genuinely independent new effect."
    ),
)

CRYPTO_IDIOSYNCRATIC_VOLATILITY = PublishedStrategy(
    name="Cryptocurrency Idiosyncratic Volatility Factor",
    source_citation=(
        "Zhang, W. and Li, Y. (2020), \"Is idiosyncratic volatility priced in cryptocurrency "
        "markets?\", Research in International Business and Finance, Vol. 54, Elsevier."
    ),
    mechanism=(
        "For each coin, regress daily returns on a crypto-market-factor proxy (a Fama-MacBeth-"
        "style market model, the same general regression machinery this program already built "
        "for Betting Against Beta and the equity Idiosyncratic Volatility Anomaly); the "
        "regression RESIDUAL's volatility is that coin's idiosyncratic volatility (IVOL), net of "
        "common crypto-market risk. Cross-sectionally sorting coins by IVOL finds a POSITIVE "
        "IVOL-return relationship in crypto -- the OPPOSITE sign from the well-known equity-market "
        "'IVOL puzzle' (Ang, Chen, Xing and colleagues' negative relationship, already represented "
        "in this program's own 'risk_based' family via idiosyncratic_volatility, INCONCLUSIVE/"
        "PAPER_TRADING). The first crypto candidate that cross-sectionally ranks coins by a RISK "
        "measure (residual volatility) rather than by price-return momentum/reversal/trend, or by "
        "Crypto Volatility-Managed Exposure's entirely different, time-series (not cross-sectional) "
        "use of volatility."
    ),
    rules=(
        "IVOL_i = std dev of the residuals from a regression of the coin's daily returns on a "
        "crypto-market-factor proxy, over a formation period (the paper's own Fama-MacBeth "
        "regression cadence is monthly). Cross-sectional decile sort by IVOL at each formation "
        "date. Long the TOP decile (highest IVOL) -- the paper's own documented positive-sign "
        "finding for crypto, a disclosed reduction from its long-short portfolio-sort "
        "construction, the same interpretive step already used by every prior strategy in this "
        "program."
    ),
    variant_chosen=(
        "SINGLE-FACTOR (CAPM/market-model) residual volatility, via the SAME closed-form identity "
        "(for a single-regressor OLS, Var(residual) = Var(Y) x (1 - rho^2), so idio_vol = "
        "sigma_coin x sqrt(1 - rho^2)) already established for the equity lane's own "
        "idiosyncratic_volatility.py -- not a new formula invented for crypto, the same "
        "regression machinery reused with a crypto-specific market factor and formation window. "
        "30-CALENDAR-day (not the equity lane's 21-TRADING-day) IVOL formation window -- crypto "
        "trades every day, so 21 bars would be ~3 weeks, not a full month; 30 matches this lane's "
        "own 252->365 calendar-day conversion already established by crypto_illiquidity_premium.py "
        "(see swing_research/cross_sectional.py's CRYPTO_IVOL_FORMATION_DAYS). Monthly single-"
        "vintage reformation (last UTC calendar day of each month) -- the standard crypto "
        "cross-sectional factor-sort cadence this lane's own crypto_illiquidity_premium.py / "
        "crypto_tsmom.py already use, and a direct match for the paper's own monthly Fama-MacBeth "
        "cadence."
    ),
    scope_reductions=(
        "LONG ONLY (same disclosed reason as every strategy in this program). CRYPTO-MARKET-"
        "FACTOR PROXY built from this experiment's OWN universe (swing_research/"
        "cross_sectional.py's compute_crypto_market_factor_close(), an equal-weighted index of "
        "daily returns across the fetched coins) rather than a separately-fetched market index -- "
        "this platform has no such index for crypto, unlike the equity lane's fetched Nifty 50 "
        "Close series; each coin therefore contributes a small self-weight to the very factor it "
        "is regressed against. SINGLE-VINTAGE MONTHLY HOLDING: a position closes only at the "
        "first month-end on or after 25 calendar days have elapsed (this candidate's own "
        "disclosed holding_days_min) -- every month has >=28 days, so this always resolves to "
        "'the next month-end,' never an early or doubled-up exit. TOP-DECILE THRESHOLD "
        "(percentile >=90) with a 20% protective stop-loss -- NOT the equity strategy's 8%, which "
        "this lane's own crypto_xs_momentum.py/crypto_illiquidity_premium.py/crypto_tsmom.py/"
        "crypto_trend_timing*.py already disclose is an equity-volatility number inappropriate for "
        "crypto's much higher daily volatility; 20% is reused from those strategies rather than "
        "inventing a third number. 2.5% risk-per-unit sizing (12.5% of the book per coin) -- "
        "identical sizing convention to crypto_xs_momentum.py / crypto_illiquidity_premium.py "
        "(same universe, same decile-scale qualifying count), not a new number invented for this "
        "strategy. Book in USDT, fractional quantities. Costs (0.30%/side + 10bps spread) and "
        "India's 31.2% per-profitable-trade VDA tax with no loss set-off are applied before the "
        "audit, exactly as for every other crypto strategy -- the verdict is post-tax, pre-tax "
        "recorded alongside."
    ),
    distinctiveness=(
        "First crypto-lane strategy that cross-sectionally ranks coins by a RISK measure (residual "
        "volatility) rather than by price-return momentum/reversal/trend -- a genuinely different "
        "mechanism SHAPE from every other crypto candidate, including Crypto Volatility-Managed "
        "Exposure (crypto_vol_managed, already implemented, REJECT), which TIME-SCALES one "
        "portfolio's net exposure by its own trailing realized volatility over time rather than "
        "cross-sectionally ranking coins against each other. Shares this program's 'risk_based' "
        "factor tag with the already-implemented, INCONCLUSIVE equity Idiosyncratic Volatility "
        "Anomaly -- not the same signal (crypto vs. India equities, OPPOSITE documented sign), but "
        "real conceptual/mechanical lineage (both are residual-volatility measures from a "
        "market-model regression), so a meaningful, not full, diversification credit is warranted. "
        "The sign of this effect is genuinely contested in the broader crypto-volatility "
        "literature (e.g. crypto 'low volatility anomaly' studies report the opposite, negative "
        "relationship in different samples/periods) -- this implementation tests the paper's own "
        "documented positive-sign finding empirically on this platform's own universe, not a "
        "settled direction assumed going in."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. Single-factor (not Fama-French multi-factor) "
        "residual volatility: NEGLIGIBLE -- the source paper's own primary specification is "
        "already a single-factor crypto market model, unlike the equity Idiosyncratic Volatility "
        "Anomaly's documented 3-factor-to-1-factor reduction. Equal-weighted, universe-built "
        "market-factor proxy (vs. a separately-fetched index): MINOR -- the small self-weight "
        "inflates every coin's own correlation with the factor symmetrically across the "
        "cross-section, so it does not favor one coin's rank over another's. 30-calendar-day (vs "
        "equity's 21-trading-day) formation window: MINOR -- matches the paper's own monthly "
        "re-formation, just a day-count convention. Monthly reformation cadence: MINOR -- matches "
        "the paper's own Fama-MacBeth cadence directly. Top-decile threshold (percentile >=90): "
        "MINOR. 20% crypto-scaled stop (not the equity strategy's 8%): MODERATE, one-directional. "
        "2.5% risk-per-unit / 12.5%-of-book sizing: MINOR. USDT book / USD-INR conversion: "
        "NEGLIGIBLE for the verdict. Costs and 31.2% no-offset tax: MAJOR and one-directional -- "
        "the lane's standing question."
    ),
)

CRYPTO_LONG_HORIZON_REVERSAL = PublishedStrategy(
    name="Cryptocurrency Long-Horizon Reversal",
    source_citation=(
        "Dobrynskaya, V. (2023), \"Cryptocurrency Momentum and Reversal,\" The Journal of "
        "Alternative Investments, Vol. 26, No. 1, 65-76; corroborated by Ficura, M. and Colak, G. "
        "(2023), \"Impact of Size and Volume on Cryptocurrency Momentum and Reversal,\" SSRN "
        "working paper."
    ),
    mechanism=(
        "Using a sample of up to 2,000 cryptocurrencies (2014-2020), Dobrynskaya finds momentum "
        "at SHORT horizons (up to 2-4 weeks) but a significant REVERSAL once the formation/"
        "holding horizon extends beyond roughly one month -- past losers over these longer "
        "windows subsequently outperform. Ficura & Colak corroborate a related horizon-dependent "
        "momentum/reversal switch, also modulated by coin size and volume. The authors describe "
        "crypto's much faster switch from momentum to reversal (about 1 month) than equities' "
        "multi-year De Bondt-Thaler-style reversal as evidence of a 'faster metabolism' in crypto "
        "markets -- the first genuinely REVERSAL mechanism in this program's crypto lane; every "
        "other crypto strategy implemented so far is either short-horizon momentum/trend-following "
        "(crypto_xs_momentum, crypto_tsmom, crypto_trend_timing*) or volatility-based "
        "(crypto_vol_managed, crypto_idiosyncratic_volatility), never reversal."
    ),
    rules=(
        "Cross-sectional sort of coins by their formation-period return; momentum at short (2-4 "
        "week) horizons, reversal once the horizon extends beyond ~1 month, strongest in the "
        "roughly 1-3 month band. Long the top decile of past LOSERS over the longer-horizon "
        "formation window -- each paper's own long-short construction reduced to long-only, the "
        "same disclosed interpretive step already used by every prior strategy in this program."
    ),
    variant_chosen=(
        "60-CALENDAR-day formation AND holding horizon -- this module's own conservative midpoint "
        "of the candidate's disclosed 'roughly 1-3 month' strongest-reversal band (research_"
        "roadmap.py's typical_holding_period field), NOT a number taken directly from either "
        "paper's own stated rule; the candidate's own known_weaknesses field explicitly flags that "
        "the exact switch-point needs confirmation against the full papers before implementation, "
        "which this implementation does not have access to and discloses rather than assumes away "
        "(see swing_research/cross_sectional.py's CRYPTO_LONG_HORIZON_REVERSAL_FORMATION_DAYS and "
        "the strategy's own module docstring). Monthly single-vintage reformation (last UTC "
        "calendar day of each month) -- the same cadence this lane's own crypto_illiquidity_"
        "premium.py and crypto_idiosyncratic_volatility.py already use for a formation window "
        "longer than a single rebalance period."
    ),
    scope_reductions=(
        "LONG ONLY (same disclosed reason as every strategy in this program). BOTTOM-DECILE "
        "THRESHOLD (percentile <=10, past LOSERS -- the opposite polarity from every momentum "
        "strategy's >=90 threshold, the same <=10 convention the equity lane's own compute_short_"
        "term_reversal_percentile_ranks() already established for a structurally identical, "
        "much-shorter-horizon reversal effect). SINGLE-VINTAGE HOLDING: a position closes only at "
        "the first month-end on or after 55 calendar days have elapsed (HOLDING_PERIOD_DAYS=55), "
        "which -- combined with the month-end-only exit gate -- always resolves to 'the SECOND "
        "month-end after entry' (~60 calendar days held, matching the 60-day formation/reversal "
        "horizon above), never a 1-month or doubled-up exit. 20% protective stop-loss -- NOT the "
        "equity strategy's 8%, which this lane's own crypto_xs_momentum.py/crypto_tsmom.py/"
        "crypto_trend_timing*.py/crypto_illiquidity_premium.py/crypto_idiosyncratic_volatility.py "
        "already disclose is an equity-volatility number inappropriate for crypto's much higher "
        "daily volatility; 20% is reused from those strategies rather than inventing a new number. "
        "2.5% risk-per-unit sizing (12.5% of the book per coin) -- identical sizing convention to "
        "every other cross-sectional crypto strategy in this lane, not a new number invented for "
        "this strategy. Book in USDT, fractional quantities. Costs (0.30%/side + 10bps spread) and "
        "India's 31.2% per-profitable-trade VDA tax with no loss set-off are applied before the "
        "audit, exactly as for every other crypto strategy -- the verdict is post-tax, pre-tax "
        "recorded alongside."
    ),
    distinctiveness=(
        "First crypto-lane REVERSAL strategy -- genuinely orthogonal mechanism (reversal, not "
        "continuation) to every crypto strategy currently implemented in this program, all of "
        "which are momentum/trend-following or volatility-based. Shares this program's "
        "'reversal_long_horizon' factor tag with no existing crypto strategy, and shares only a "
        "structural (not mechanistic) resemblance with the equity lane's compute_short_term_"
        "reversal_percentile_ranks() (same bottom-decile polarity convention, a completely "
        "different horizon and asset class). Two independent, recent (2023) studies corroborate "
        "the same horizon-dependent momentum-to-reversal switch, a real replication -- partially "
        "offset by at least one more recent (2026) critical paper (Grobys, \"Cryptocurrency "
        "Momentum: Is It an Illusion?\", International Journal of Finance & Economics) actively "
        "disputing the robustness of crypto momentum/reversal patterns more broadly, a live "
        "academic disagreement this candidate should be read against, not treated as settled."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. 60-calendar-day formation/holding horizon "
        "(this module's own disclosed midpoint estimate, not independently re-derived from the "
        "full papers): MODERATE -- a materially different true switch-point could change both "
        "signal quality and the appropriate holding period. Bottom-decile threshold (percentile "
        "<=10): MINOR. Monthly reformation cadence: MINOR -- matches the lane's own established "
        "cadence for longer-than-rebalance-period formation windows. 55-calendar-day/'second "
        "month-end' holding-period resolution: MINOR, same reasoning as crypto_illiquidity_"
        "premium.py's analogous 25-day/'next month-end' choice. 20% crypto-scaled stop (not the "
        "equity strategy's 8%): MODERATE, one-directional. 2.5% risk-per-unit / 12.5%-of-book "
        "sizing: MINOR. USDT book / USD-INR conversion: NEGLIGIBLE for the verdict. Costs and "
        "31.2% no-offset tax: MAJOR and one-directional -- the lane's standing question."
    ),
)


CRYPTO_SHORT_TERM_REVERSAL = PublishedStrategy(
    name="Short-Term Reversal (Crypto)",
    source_citation=(
        "Kozlowski, S.E., Puleo, M.R. and Zhou, J. (2021), \"Cryptocurrency return reversals,\" "
        "Applied Economics Letters, Vol. 28, No. 11, 887-893 (DOI 10.1080/13504851.2020.1784831); "
        "Zaremba, A., Bilgin, M.H., Long, H., Mercik, A. and Szczygielski, J.J. (2021), \"Up or "
        "down? Short-term reversal, momentum, and liquidity effects in cryptocurrency markets,\" "
        "International Review of Financial Analysis, Vol. 78, 101908 (DOI 10.1016/"
        "j.irfa.2021.101908). Same underlying mechanism already registered for this program's India "
        "implementation (short_term_reversal, PASS, paper trading): Jegadeesh, N. (1990), "
        "\"Evidence of Predictable Behavior of Security Returns,\" The Journal of Finance, Vol. 45, "
        "No. 3."
    ),
    mechanism=(
        "Kozlowski, Puleo & Zhou test 200 cryptocurrencies (2015-2019) and find a return-reversal "
        "effect that holds at daily, weekly AND monthly rebalancing, surviving controls for size, "
        "turnover and illiquidity. Zaremba et al. independently corroborate a daily reversal across "
        "a much larger sample (3,600+ coins), attributing it to illiquidity. Both find the SAME "
        "underlying liquidity-provision mechanism already registered for this program's India "
        "strategy short_term_reversal (PASS, paper trading): a short-horizon loser is often a coin "
        "that just absorbed selling pressure, and the reversal compensates whoever supplied that "
        "liquidity. The first SHORT-horizon reversal mechanism in this program's crypto lane -- this "
        "lane's only other reversal strategy, crypto_long_horizon_reversal, targets the much longer "
        "(~2-month) horizon where Dobrynskaya (2023) finds crypto momentum switches sign; this "
        "candidate targets the short, Jegadeesh-style 1-month horizon instead."
    ),
    rules=(
        "The source papers test daily, weekly and monthly rebalancing and find the effect at all "
        "three. Cross-sectional decile sort by formation-period return at each formation date. Long "
        "the BOTTOM decile (worst performers / 'losers'); the papers' zero-cost portfolios short the "
        "top decile (best performers / 'winners'), the reverse polarity of every momentum strategy "
        "already tested in this program's crypto lane."
    ),
    variant_chosen=(
        "30-CALENDAR-day formation AND holding period -- the SAME 21-TRADING-day -> 30-CALENDAR-day "
        "conversion already established for this lane's own crypto_idiosyncratic_volatility.py "
        "(CRYPTO_IVOL_FORMATION_DAYS), matching this program's India/US siblings' own 1-month "
        "formation/hold, which the candidate's own typical_holding_period field (research_roadmap.py) "
        "names as 'the natural starting specification here too.' SINGLE-VINTAGE, DAILY STATE-"
        "TRANSITION entry (the direct crypto analogue of the India sibling's own design -- entry "
        "fires the day a coin's percentile first drops to <=10), not the month-end-gated batch "
        "reformation this lane's own crypto_long_horizon_reversal.py/crypto_illiquidity_premium.py/"
        "crypto_idiosyncratic_volatility.py use -- those three gate to month-end specifically "
        "because each one's OWN formation window is LONGER than its own rebalance period; here "
        "formation and holding are the SAME length (30 days each), exactly the India sibling's own "
        "21-day/21-day relationship, so its daily-transition design is the more faithful port."
    ),
    scope_reductions=(
        "LONG ONLY (same disclosed reason as every strategy in this program). BOTTOM-DECILE "
        "THRESHOLD (percentile <=10, past LOSERS), the same convention as every reversal strategy "
        "in this program. SINGLE-VINTAGE, DAILY-TRANSITION HOLDING instead of the papers' "
        "overlapping-portfolio construction -- mirrors the India sibling's own approved deviation. "
        "EXIT RULE is ONLY the 30-calendar-day time-stop or the synthetic protective stop -- "
        "deliberately no percentile-based early exit, same discipline as every prior strategy. 20% "
        "protective stop-loss -- NOT the India sibling's 8%, which this lane's own crypto_xs_"
        "momentum.py/crypto_tsmom.py/crypto_trend_timing*.py/crypto_illiquidity_premium.py/crypto_"
        "idiosyncratic_volatility.py/crypto_long_horizon_reversal.py already disclose is an "
        "equity-volatility number inappropriate for crypto's much higher daily volatility; reused "
        "rather than inventing a new number. 2.5% risk-per-unit sizing (12.5% of the book per coin) "
        "-- identical sizing convention to every other cross-sectional crypto strategy in this lane. "
        "Book in USDT, fractional quantities. Costs (0.30%/side + 10bps spread) and India's 31.2% "
        "per-profitable-trade VDA tax with no loss set-off are applied before the audit, exactly as "
        "for every other crypto strategy -- the verdict is post-tax, pre-tax recorded alongside."
    ),
    distinctiveness=(
        "First SHORT-horizon (not long-horizon) crypto-lane reversal strategy -- shares this "
        "program's 'reversal_short_horizon' tag directly with the India strategy and its US port, a "
        "third test of the identical mechanism, so its marginal value as NEW mechanistic knowledge "
        "is lower than a brand-new factor family's would be (no existing crypto strategy shares this "
        "tag today, so lane-scoped diversification scoring does not mechanically penalize it). "
        "CENTRAL DISCLOSED CAVEAT, carried verbatim from the candidate's own known_weaknesses field: "
        "both source papers are explicit that the reversal effect is CONCENTRATED IN SMALL, "
        "ILLIQUID coins, while the largest, most liquid coins instead show MOMENTUM (the opposite "
        "sign) -- and this platform's own crypto universe (data/fetch_crypto.py's CRYPTO_UNIVERSE) "
        "is deliberately the 40 largest, most liquid USDT pairs, explicitly the segment BOTH papers "
        "say shows momentum, not reversal. A REJECT, or even a sign-flipped result, would itself be "
        "a genuinely informative finding given this disclosed tension, not a wasted research cycle."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. 30-calendar-day formation/holding period "
        "(the same conversion already used elsewhere in this lane, matching the India/US siblings' "
        "1-month specification): MINOR, a direct restatement of the documented/sibling rule. "
        "Single-vintage daily-transition holding (vs. the papers' overlapping-portfolio "
        "construction): MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical reasoning to the "
        "India sibling's own single-vintage deviation. Bottom-decile threshold (percentile <=10): "
        "MINOR. 20% crypto-scaled stop (not the equity strategy's 8%): MODERATE, one-directional. "
        "2.5% risk-per-unit / 12.5%-of-book sizing: MINOR. USDT book / USD-INR conversion: "
        "NEGLIGIBLE for the verdict. Costs and 31.2% no-offset tax: MAJOR and one-directional -- the "
        "lane's standing question. UNIVERSE MISMATCH (this platform's large/liquid-coin universe vs. "
        "the papers' documented small/illiquid-coin effect): the central, disclosed reason this "
        "candidate's own expected_robustness_score (2/10) is this roadmap's lowest -- a REJECT or "
        "sign flip here would be consistent with, not contrary to, the source papers' own findings."
    ),
)


CRYPTO_MAX_EFFECT = PublishedStrategy(
    name="MAX Effect / Lottery-Demand Anomaly (Crypto)",
    source_citation=(
        "Grobys, K. and Junttila, J. (2021), \"Speculation and lottery-like demand in "
        "cryptocurrency markets,\" Journal of International Financial Markets, Institutions and "
        "Money, Vol. 71, 101289 (DOI 10.1016/j.intfin.2021.101289); corroborated at an intraday "
        "horizon by Yadav, M. (2025), \"Intraday lottery demands in cryptocurrency market,\" "
        "Studies in Economics and Finance (Emerald), DOI 10.1108/SEF-07-2024-0461. The underlying "
        "MAX measure is Bali, T.G., Cakici, N. and Whitelaw, R.F. (2011), \"Maxing Out: Stocks as "
        "Lotteries and the Cross-Section of Expected Returns,\" Journal of Financial Economics, "
        "Vol. 99, No. 2 -- the same citation already registered for this program's India "
        "implementation (max_effect, PASS, paper trading)."
    ),
    mechanism=(
        "Adapting Bali-Cakici-Whitelaw's MAX measure (the single largest daily return over a "
        "trailing window) to cryptocurrencies, Grobys & Junttila sort 20 large, liquid coins into "
        "MAX quintiles at a WEEKLY rebalance and find a high-MAX-minus-low-MAX spread exceeding "
        "1.5% per week: lottery-like (high-MAX) coins subsequently UNDERPERFORM, the same sign and "
        "economic story as this program's registered India strategy max_effect (PASS, paper "
        "trading). Yadav (2025) corroborates the same negative sign using intraday (hourly) MAX on "
        "the top 100 most liquid coins. The first behavioural/lottery-demand mechanism in this "
        "program's crypto lane -- every existing crypto strategy (implemented or candidate) is "
        "either price-momentum/trend-based, volatility-time-scaled, or residual-volatility-ranked "
        "(crypto_idiosyncratic_volatility); none measures a single extreme-return lottery payoff "
        "the way MAX does."
    ),
    rules=(
        "MAX, each formation date: the single highest daily return a coin experienced within a "
        "trailing window. Cross-sectional QUINTILE sort by MAX at a WEEKLY rebalance (the paper's "
        "own documented grouping is quintiles, not this program's usual decile). Long the bottom "
        "quintile (lowest MAX -- calmest, least lottery-like coins); the paper's zero-cost "
        "portfolio shorts the top quintile (highest MAX -- most lottery-like coins)."
    ),
    variant_chosen=(
        "30-CALENDAR-day MAX formation window (~1 month) -- the same 21-TRADING-day -> "
        "30-CALENDAR-day conversion already established for this lane's own crypto_idiosyncratic_"
        "volatility.py / crypto_short_term_reversal.py (CRYPTO_MAX_EFFECT_FORMATION_DAYS), a direct "
        "restatement of the India/US max_effect.py's own 'within the past month' MAX(1) window. "
        "WEEKLY REBALANCE (Monday, UTC) -- deliberately NOT the India sibling's monthly cadence: "
        "the candidate's own known_weaknesses field (research_roadmap.py) documents that the sign "
        "of the crypto MAX effect is horizon-dependent and contested -- weekly and intraday "
        "horizons agree with the India sibling's sign, but daily/monthly horizons (the India "
        "sibling's own cadence) are shown by two other studies to find the OPPOSITE sign ('MAX "
        "momentum'). Testing this candidate at the India sibling's monthly cadence could therefore "
        "easily test the wrong, already-contradicted sign, so the rebalance cadence is pinned to "
        "the weekly horizon the negative-sign studies actually tested. The underlying MAX "
        "measurement window (~1 month) and the rebalance/hold cadence (weekly) are therefore "
        "deliberately different lengths -- the same 'formation window != hold period' pattern this "
        "lane's own crypto_xs_momentum.py already uses (3-week formation, 1-week hold), since the "
        "candidate's own mechanism field describes a 'trailing window' without naming its exact "
        "length, separately from the paper's weekly rebalance cadence."
    ),
    scope_reductions=(
        "LONG ONLY (bottom quintile, lowest MAX) -- same disclosed long-only reduction as every "
        "strategy in this program. BOTTOM-QUINTILE THRESHOLD (percentile <=20), NOT this program's "
        "usual decile cutoff -- the paper's own documented rule is a quintile sort. WEEKLY "
        "rebalance (Monday UTC), the SAME convention as crypto_xs_momentum.py: entries fire only on "
        "Mondays, exits on the following Monday's close (7 calendar days); a coin still in the "
        "bottom quintile is re-entered the same day, which IS a weekly rebalance, matching the "
        "candidate's own disclosed 'High -- weekly full-book rotation' expected trade frequency "
        "(unlike this lane's other cross-sectional strategies' single-vintage, state-transition "
        "designs). 20% protective stop-loss -- NOT the India sibling's 8%, which this lane's own "
        "crypto_xs_momentum.py/crypto_tsmom.py/crypto_trend_timing*.py/crypto_illiquidity_premium.py/"
        "crypto_idiosyncratic_volatility.py/crypto_long_horizon_reversal.py/crypto_short_term_"
        "reversal.py already disclose is an equity-volatility number inappropriate for crypto's "
        "much higher daily volatility; reused rather than inventing a new number. 2.5% "
        "risk-per-unit sizing (12.5% of the book per coin) -- identical sizing convention to every "
        "other cross-sectional crypto strategy in this lane. Book in USDT, fractional quantities. "
        "Costs (0.30%/side + 10bps spread) and India's 31.2% per-profitable-trade VDA tax with no "
        "loss set-off are applied before the audit, exactly as for every other crypto strategy -- "
        "the verdict is post-tax, pre-tax recorded alongside."
    ),
    distinctiveness=(
        "First behavioural/lottery-demand mechanism in this program's crypto lane -- genuinely "
        "distinct from every other candidate's mechanism (momentum, trend, reversal, "
        "volatility-based), though it shares this program's 'behavioral_lottery' tag conceptually "
        "with the India strategy max_effect, albeit a looser link than a typical cross-market port "
        "given the horizon-dependent sign dispute below. CENTRAL DISCLOSED CAVEAT, carried verbatim "
        "from the candidate's own known_weaknesses field: the sign of the crypto MAX effect is "
        "GENUINELY HORIZON-DEPENDENT and contested in a young literature -- two studies at adjacent "
        "short horizons (weekly, intraday) agree with the India sibling's sign, while two further "
        "studies at the longer daily/monthly horizon the India sibling actually trades find the "
        "OPPOSITE sign. This candidate's own expected_robustness_score (3/10) reflects that "
        "contested evidence; a REJECT or a sign-flipped result at this weekly horizon would still "
        "be informative given the disclosed tension, not a wasted research cycle -- this "
        "implementation does not adjust the mechanism to try to force a particular verdict."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. 30-calendar-day MAX formation window (the same "
        "conversion already used elsewhere in this lane, matching the India/US sibling's 1-month "
        "specification): MINOR, a direct restatement of the documented/sibling rule. Weekly "
        "rebalance cadence (Monday UTC, 7-calendar-day hold) instead of the India sibling's monthly "
        "cadence: this is NOT a scope reduction but the candidate's own documented, deliberately "
        "chosen specification -- pinning to the horizon the negative-sign studies actually tested, "
        "to avoid testing the already-contradicted opposite-sign horizon. Bottom-quintile threshold "
        "(percentile <=20, not this module's usual decile): MINOR, a direct restatement of the "
        "paper's own documented rule. 20% crypto-scaled stop (not the equity strategy's 8%): "
        "MODERATE, one-directional. 2.5% risk-per-unit / 12.5%-of-book sizing: MINOR. USDT book / "
        "USD-INR conversion: NEGLIGIBLE for the verdict. Costs and 31.2% no-offset tax: MAJOR and "
        "one-directional -- the lane's standing question, and especially pointed here given weekly "
        "full-book rotation implies far more taxable events per year than this lane's monthly- or "
        "single-vintage-rebalanced strategies."
    ),
)


INDUSTRY_MOMENTUM = PublishedStrategy(
    name="Industry Momentum",
    source_citation=(
        "Moskowitz, T.J. and Grinblatt, M. (1999), \"Do Industries Explain Momentum?\", "
        "The Journal of Finance, Vol. 54, No. 4."
    ),
    mechanism=(
        "A large share of the well-documented individual-stock momentum effect (Jegadeesh & "
        "Titman 1993, this program's own Cross-Sectional Momentum) is argued to be substantially "
        "an INDUSTRY-level effect -- buying stocks in recently-strong industries, rather than "
        "recently-strong individual stocks, captures most of the same premium with different "
        "turnover/risk characteristics."
    ),
    rules=(
        "Formation-period return: for EACH INDUSTRY, the industry portfolio's cumulative return "
        "over the prior J months (the paper tests J=1,6,12; J=6 is the specification shared with "
        "this program's existing Cross-Sectional Momentum headline result). Cross-sectional "
        "decile sort of INDUSTRIES (not individual stocks) by formation-period return at each "
        "formation date. Long the stocks belonging to top-decile industries (past winning "
        "industries); the paper's zero-cost portfolio shorts stocks in bottom-decile industries. "
        "Holding period K months (K=6, matching the headline J=6/K=6 specification). Standard "
        "overlapping-portfolio construction: a new K-month portfolio formed every month, K "
        "simultaneous vintages held at once."
    ),
    variant_chosen=(
        "J=6 months formation, K=6 months holding -- the same headline specification already "
        "used for this program's Cross-Sectional Momentum, so the two strategies are directly "
        "comparable on formation horizon. Single-vintage holding, not the paper's overlapping-"
        "portfolio construction -- identical structural adaptation to Cross-Sectional Momentum "
        "and 52-Week High Momentum, approved for the identical underlying reason."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy -- no NSE SLB "
        "infrastructure for a genuine multi-month short). EQUAL-WEIGHTED (not value/cap-weighted) "
        "INDUSTRY PORTFOLIOS -- this program has no reliable point-in-time market-cap series to "
        "build a cap-weighted industry return from, so each industry's formation return is an "
        "equal-weighted average of its constituent stocks' own J=6-month formation returns. "
        "COARSE NSE-SECTOR MAP, NOT FAMA-FRENCH INDUSTRIES -- industry membership is this "
        "program's existing sector_map (the same mapping already used for Turtle's correlation-"
        "group position caps), coarser than the original paper's industry classification; stocks "
        "with no sector-map entry are excluded from every industry's average and never qualify "
        "for entry themselves. SINGLE-VINTAGE HOLDING instead of the paper's overlapping-"
        "portfolio construction (a new K-month position every month, K simultaneous vintages) -- "
        "mirrors Cross-Sectional Momentum's and 52-Week High Momentum's own approved deviation "
        "exactly. NO SKIP PERIOD between formation and holding -- not part of this paper's own "
        "headline specification either. EXIT RULE is ONLY the 126-trading-day time-stop or the "
        "synthetic protective stop -- deliberately no percentile-based early exit, same "
        "discipline established for Cross-Sectional Momentum. PROTECTIVE STOP-LOSS (8%) and "
        "POSITION SIZING (1% risk per unit) are NOT PART OF THE ORIGINAL METHODOLOGY AT ALL -- "
        "the source paper is a factor-return study with no position-level risk management "
        "whatsoever."
    ),
    distinctiveness=(
        "Third strategy in this program explicitly from the broad momentum family (after Cross-"
        "Sectional Momentum and 52-Week High Momentum) -- genuine family overlap, disclosed in "
        "this candidate's own research_roadmap.py known_weaknesses (research_value_score=4, the "
        "lowest in this program's momentum cluster). The mechanism is nonetheless structurally "
        "distinct: ranking happens at the INDUSTRY level via a NEW compute_industry_momentum_"
        "percentile_ranks() function (swing_research/cross_sectional.py) -- an equal-weighted "
        "average of same-industry constituents' own J=6-month formation scores (reusing compute_"
        "momentum_score(), unmodified), re-ranked cross-sectionally across INDUSTRIES rather than "
        "across stocks -- not a relabeled copy of compute_momentum_percentile_ranks(). Every "
        "stock in a qualifying industry shares the identical percentile value on a given date, by "
        "construction -- a materially different signal shape (many fewer independent qualifying "
        "episodes than stock-level momentum, clustered by industry) than Cross-Sectional "
        "Momentum's per-stock signal, even at the identical J=6/K=6 horizon."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact -- omits the short side "
        "entirely, doesn't bias the long side's own measured performance. "
        "J=6-month formation: MINOR, a direct restatement of a documented, tested specification. "
        "Equal-weighted (not value-weighted) industry portfolios: MODERATE, DIRECTIONALLY "
        "UNKNOWN -- over-weights small/illiquid constituents relative to the paper's cap-weighted "
        "construction. Coarse NSE-sector map instead of Fama-French industries: MODERATE, "
        "DIRECTIONALLY UNKNOWN -- a coarser grouping mixes sub-industries with different momentum "
        "profiles into one bucket, which could dilute or occasionally invert a true finer-grained "
        "industry signal. Single-vintage holding (vs. the paper's overlapping-portfolio "
        "construction): MODERATE-to-MATERIAL, DIRECTIONALLY UNKNOWN -- identical reasoning to "
        "Cross-Sectional Momentum's and 52-Week High Momentum's own single-vintage deviation. "
        "No skip period between formation and holding: MINOR-to-MODERATE, DIRECTIONALLY UNKNOWN "
        "-- mirrors Cross-Sectional Momentum's own identical assumption and impact estimate. "
        "Exit rule (126-trading-day time-stop only, no percentile-based early exit): N/A for the "
        "time-stop itself (direct analogue of the documented K=6-month holding period). "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that NEITHER exists in the source paper at all -- the "
        "original is a factor-return study with zero position-level risk management."
    ),
)


PRICE_DELAY_FACTOR_US = PublishedStrategy(
    name="Price Delay Factor (Slow Information Diffusion)",
    source_citation=(
        "Hou, K. and Moskowitz, T.J. (2005), \"Market Frictions, Price Delay, and the Cross-"
        "Section of Expected Returns,\" The Review of Financial Studies, Vol. 18, No. 3, "
        "981-1020 -- verified real via WebSearch 2026-10-03 per this candidate's "
        "research_roadmap.py entry (key=\"us_price_delay_factor\")."
    ),
    mechanism=(
        "Each stock's weekly return is regressed on the contemporaneous AND several lagged "
        "weekly market returns over a rolling ~3-year window; 'delay' (D1) is the fraction of "
        "that regression's R^2 that comes only from the lagged terms -- how much of a stock's "
        "reaction to market-wide information arrives late rather than immediately. The authors "
        "attribute the premium mainly to investor-recognition frictions (smaller, less-followed "
        "names diffuse information more slowly), and directly test that it is not explained by "
        "size, liquidity or microstructure effects. UNLIKE every momentum/reversal candidate on "
        "this roadmap (which measure a stock's own past return) and this program's beta-based "
        "risk candidates (Betting Against Beta, Downside Beta, Jensen's Alpha -- a CONTEMPORANEOUS "
        "regression coefficient at a single lag), this measures the LAG STRUCTURE of a stock's "
        "co-movement with the market -- a measure of information-processing speed, not of price "
        "direction at all. See this candidate's own research_roadmap.py entry for the full "
        "mechanism description this implementation follows."
    ),
    rules=(
        "Monthly re-formation: estimate D1 = 1 - R2_restricted/R2_unrestricted per stock from a "
        "rolling 156-week (~3-year) window of weekly returns, contemporaneous market return plus "
        "4 lagged weekly market returns (unrestricted) vs. contemporaneous only (restricted). "
        "Sort into deciles; the paper's premium accrues to the TOP decile (highest delay). Hold "
        "one month; re-form monthly. Equal weights, long-only (a disclosed reduction from the "
        "paper's long-short construction, per the roadmap's own `direction` field)."
    ),
    variant_chosen=(
        "This program's usual state-transition entry (buy at the close of the first day a stock "
        "enters the top decile, not the prior day) and single-vintage 21-trading-day hold, in "
        "place of the paper's month-end portfolio formation -- the same substitution this "
        "program already uses for max_effect, high_volume_return_premium and downside_beta. "
        "NUM_LAGS=4 weekly lagged market terms: the paper's primary D1 specification (a longer "
        "lag count is reported there only as a robustness check)."
    ),
    scope_reductions=(
        "Long-only: this codebase has no short-selling infrastructure for ANY market yet (not "
        "specific to this candidate). Decile sort (percentile >= 90), not the paper's own exact "
        "portfolio construction. 8% protective stop and 1% risk-per-unit position sizing: not in "
        "the source at all -- the original is a pure factor-return study with no position-level "
        "risk management, same scope reduction every strategy on this platform carries."
    ),
    distinctiveness=(
        "The first GENUINELY NEW factor mechanism for the US lane since it was stood up, as "
        "distinct from every existing US-lane strategy, which is a cross-market port of an "
        "already-researched India strategy (see this candidate's own research_roadmap.py entry). "
        "Mechanically distinct from every other candidate in this program: it measures the LAG "
        "STRUCTURE of a stock's co-movement with the broad market (a rolling multi-lag "
        "regression's R^2 decomposition), not a stock's own past return or a single-lag beta. "
        "No India-specific or NSE replication of this exact measure was found or attempted -- "
        "this candidate is scoped to the US lane specifically, not proposed as a transferable "
        "India candidate, per the roadmap's own known_weaknesses note."
    ),
    assumptions_impact=(
        "Long-only scope reduction: DIRECTIONALLY UNKNOWN impact -- standard for this program, "
        "doesn't bias the long side's own measured performance. "
        "NUM_LAGS=4: MINOR -- D1 is a relative (decile) cross-sectional ranking, not an absolute "
        "threshold, so a different lag count would shift absolute delay values more than the "
        "cross-sectional ordering. "
        "156-week rolling window: NONE on rules (the paper's own window), but MATERIAL in that it "
        "shortens the usable backtest window substantially -- the walk-forward judgement does not "
        "start until this ~3-year warm-up has elapsed (run_price_delay_factor_us_experiment's "
        "warm_up_days), similar in spirit to this program's already-disclosed Long-Term Reversal "
        "formation-window concern. "
        "S&P 500 index as the market series (vs. an equal-weighted composite of the same "
        "universe): NEGLIGIBLE, a defensible standard choice. "
        "State-transition entry / single-vintage 21-day hold (vs. the paper's month-end "
        "portfolio formation): MINOR, DIRECTIONALLY UNKNOWN -- entries spread across the month "
        "instead of clustering at month-end, the same substitution and impact estimate already "
        "disclosed for downside_beta. "
        "8% protective stop and 1% risk-per-unit sizing: MODERATE, one-directional for the stop "
        "-- the authors attribute the premium to smaller, less-followed names, which may gap more "
        "than the broad universe, same concern already disclosed for downside_beta's high-"
        "downside-beta names. "
        "Re-verification caveat: the authors themselves find delay correlates with size, analyst "
        "coverage and institutional ownership and control for this in the original paper, but a "
        "from-scratch implementation here needs to independently re-verify the premium survives "
        "on this platform's own S&P 500 universe and period, not assume the 2005 result transfers "
        "unchanged two decades later -- exactly the open item the roadmap's own "
        "evidence_sufficiency_note flags."
    ),
)


DAY_OF_WEEK = PublishedStrategy(
    name="Day-of-the-Week (Weekend) Effect",
    source_citation=(
        "French, K.R. (1980), \"Stock Returns and the Weekend Effect,\" Journal of Financial "
        "Economics, Vol. 8, No. 1."
    ),
    mechanism=(
        "Average Close-to-Close returns differ systematically by the weekday on which they are "
        "realized -- specifically, the average Monday return (Friday Close to Monday Close) is "
        "significantly NEGATIVE, while every other weekday's average return is positive. One of "
        "the earliest documented market-efficiency anomalies, and, per the roadmap candidate "
        "profile's own evidence_sufficiency_note, the weakest evidentiary case in this program's "
        "entire roadmap -- most modern replications find the effect has largely decayed in liquid "
        "markets. Second pure CALENDAR/SEASONALITY mechanism in this program after Turn-of-the-"
        "Month -- no per-symbol selection criterion at all, since the finding is about which day a "
        "return is earned on, not about selecting specific stocks."
    ),
    rules=(
        "Return attribution by weekday: return_t = Close_t / Close_{t-1} - 1, attributed to the "
        "weekday of t. The paper's finding is that this return is significantly negative "
        "specifically when t is a Monday (equivalently, the Friday-Close-to-Monday-Close window), "
        "and positive on every other weekday on average."
    ),
    variant_chosen=(
        "Long-only, applied per-symbol to every stock in the universe uniformly (see "
        "scope_reductions below for why) -- enter at Close on every trading day whose own next "
        "trading day is not a Monday, exit exactly 1 trading day later (computed by row position, "
        "not a calendar-day approximation). This is the long-only-compatible expression of the "
        "roadmap candidate profile's own `direction` field (\"avoid/short-window around specific "
        "weekdays\"): the strategy deliberately never holds a position whose exit lands on a "
        "Monday, the one weekday French's own finding says is bad."
    ),
    scope_reductions=(
        "APPLIED PER-SYMBOL, UNIFORMLY, NOT AS A MARKET-INDEX TIMING SIGNAL (disclosed) -- same "
        "adaptation as Turn-of-the-Month: the original paper tests the aggregate market (index) "
        "return; this platform's Strategy interface is per-symbol, so every symbol in the universe "
        "qualifies on the same calendar day. "
        "LONG-ONLY AVOID, NOT A GENUINE SHORT of the Monday window -- this codebase has no NSE "
        "cash SLB infrastructure for a genuine short, same reason as every other strategy in this "
        "program; avoiding exposure to the window (never entering a trade whose exit lands on a "
        "Monday) is the long-only-compatible test of 'avoid' from the roadmap's own direction "
        "field, in place of an actual short position over the weekend. "
        "'NEXT TRADING DAY IS MONDAY', NOT 'TODAY IS FRIDAY' -- the skip-entry check looks at the "
        "next row's own weekday (holiday-robust: whichever trading day actually precedes a Monday "
        "in a given week, ordinarily Friday but Thursday if Friday is a market holiday, is the one "
        "that skips entry) rather than hard-coding weekday==Friday. "
        "DIVERSIFICATION FIX, same per-period combined-rank mechanism as Turn-of-the-Month's own "
        "'ATTEMPT 2' (see that strategy's module docstring for the full empirical account of why a "
        "naive universe-wide signal collapses onto the same alphabetically-early ~10 symbols under "
        "the shared engine's max_units_total=10 cap) -- here keyed by CALENDAR DATE rather than "
        "month, since this signal fires on nearly every trading day rather than once a month, "
        "making the same collapse risk even more acute if left unfixed. Injects its column via "
        "extra_columns_by_symbol, the same mechanism Turn-of-the-Month already uses for its own "
        "per-month version -- does not change the shared backtesting engine or any other "
        "strategy's own frozen results. "
        "HOLDING PERIOD computed by ROW POSITION (exactly 1 trading day after entry), not the "
        "generic trading-day-to-calendar-day approximation every longer-hold strategy in this "
        "program uses -- matches the roadmap candidate profile's own holding_days_min=max=1. "
        "PROTECTIVE STOP-LOSS (8%) and POSITION SIZING (1% risk per unit) are NOT PART OF THE "
        "ORIGINAL METHODOLOGY AT ALL -- the source paper is a market-return-pattern study with no "
        "position-level risk management whatsoever, same disclosed gap as Turn-of-the-Month. "
        "TRANSACTION COSTS are not modeled by this platform's backtesting engine yet (disclosed in "
        "the roadmap candidate profile's own known_weaknesses) -- given the very small expected "
        "per-trade edge this effect carries even if genuinely present, this is flagged there as "
        "very plausibly large enough to erase any measured effect entirely."
    ),
    distinctiveness=(
        "Second pure calendar/seasonality mechanism in this program after Turn-of-the-Month -- no "
        "percentile ranking, no external market-index series, no rolling-window formation period "
        "of any kind. Distinct from Turn-of-the-Month in frequency and anchor: Turn-of-the-Month "
        "fires once a month on a 3-trading-day hold; this fires on nearly every trading day on a "
        "1-trading-day hold, anchored to the WEEKLY calendar (which trading day precedes a Monday) "
        "rather than the monthly calendar. Needs essentially no historical warm-up "
        "(min_lookback_days=1), the same structural situation as Turn-of-the-Month."
    ),
    assumptions_impact=(
        "Per-symbol application instead of an index-level timing signal: DIRECTIONALLY UNKNOWN -- "
        "same reasoning and estimate as Turn-of-the-Month's identical adaptation. "
        "Long-only avoid instead of a genuine short of the Monday window: DIRECTIONALLY UNKNOWN -- "
        "this backtest tests whether avoiding the Monday-exit window improves on a baseline that "
        "does not avoid it, a related but distinct question from directly shorting that window. "
        "Per-day combined-rank diversification fix: MODERATE, LIKELY POSITIVE for external "
        "validity -- same reasoning as Turn-of-the-Month's identical fix, and more consequential "
        "here given this signal's much higher firing frequency. "
        "Row-position-based 1-trading-day exit (kept faithful, not approximated): NEGLIGIBLE "
        "incremental risk, more precise than the generic calendar-day approximation used "
        "elsewhere. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that NEITHER exists in the source paper at all -- and at only "
        "a 1-trading-day hold, the 8% stop is expected to be a near-total no-op, likely an even "
        "smaller practical impact than Turn-of-the-Month's own identical disclosure given the "
        "shorter hold. "
        "Unmodeled transaction costs: per the roadmap candidate profile's own known_weaknesses, "
        "this is the single largest open risk to this candidate's result being economically "
        "meaningful even if statistically present -- explicitly NOT corrected for here, same as "
        "every other strategy on this platform, but flagged as more likely to matter given this "
        "candidate's own very-small-expected-edge framing."
    ),
)


VOLUME_WEIGHTED_MOMENTUM_INDIA = PublishedStrategy(
    name="Volume-Weighted Momentum (India)",
    source_citation=(
        "Maheshwari, S. and Dhankar, R.S. (2017), \"Profitability of Volume-based Momentum and "
        "Contrarian Strategies in the Indian Stock Market,\" published in a peer-reviewed journal "
        "(SAGE) -- verified real via WebSearch 2026-08-15."
    ),
    mechanism=(
        "Forms momentum/contrarian portfolios using TRADING VOLUME as a screen or weighting input "
        "alongside past return, rather than a pure price-return formation score -- a genuinely "
        "distinct signal CONSTRUCTION from every price-only momentum/reversal candidate already "
        "tested in this program (Cross-Sectional Momentum, Short-Term Reversal, Industry "
        "Momentum), even though the broad economic story (continuation/reversal) is related."
    ),
    rules=(
        "The candidate profile's own mechanism field describes volume as a screen or weighting "
        "input alongside a past-return formation score; the paper's own precise construction was "
        "not independently re-verified beyond its existence and abstract-level description. "
        "Direction: long-short in the original. Typical holding period: not independently "
        "re-confirmed, assumed comparable to other Indian momentum studies (months, not years; "
        "holding_days_min=30, holding_days_max=180 in research_roadmap.py). Expected trade "
        "frequency: Moderate."
    ),
    variant_chosen=(
        "Lee & Swaminathan (2000)'s \"momentum life cycle\" finding -- low-trading-volume past "
        "winners show the most persistent continuation -- used as the concrete, disclosed "
        "substitute for the paper's own unreproduced volume-weighting formula: trading volume as "
        "a SCREEN (bottom tercile) alongside a J=6-month momentum formation score (top decile), "
        "rather than a single blended score. Single-vintage, 63-trading-day (~3 month) holding "
        "period -- the midpoint of the candidate profile's own disclosed 30-180 calendar-day "
        "range, since the paper's own precise holding period was not independently confirmed. See "
        "swing_research/strategies/volume_weighted_momentum_india.py's module docstring for the "
        "full numbered assumption list."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy -- no NSE SLB "
        "infrastructure for a genuine multi-month short), matching the candidate profile's own "
        "disclosed direction reduction. VOLUME MEASURE is raw average traded Volume (not true "
        "share turnover = volume/shares outstanding) -- this candidate's own data_requirements "
        "list only daily_ohlcv_history, with no shares-outstanding series. SINGLE-VINTAGE HOLDING "
        "with an 8% protective stop-loss and 1% risk-per-unit sizing, NOT PART OF THE ORIGINAL "
        "METHODOLOGY AT ALL -- the source paper is a factor-return study with no position-level "
        "risk management whatsoever, same disclosed pattern as every other strategy in this "
        "program. NO percentile-based early exit -- only the time-stop or the synthetic stop, "
        "same discipline established for every prior cross-sectional strategy."
    ),
    distinctiveness=(
        "First strategy in this program conditioning a momentum signal on a SECOND, independent "
        "cross-sectional leg (volume LEVEL, not a shock-relative-to-self ratio like High-Volume "
        "Return Premium's own volume_shock_percentile, and not blended into one combined score "
        "like Nifty Alpha Low-Volatility 30's averaged percentile) -- a genuine two-legged JOINT "
        "SCREEN, reusing compute_momentum_score() unchanged for the momentum leg and a new "
        "trailing-average-Volume cross-sectional rank for the volume leg (see "
        "swing_research/cross_sectional.py's compute_volume_weighted_momentum_percentile_ranks()). "
        "Still broadly in the momentum/reversal family by mechanism, so meaningful (if not "
        "complete) tag overlap with Cross-Sectional Momentum / Short-Term Reversal / Industry "
        "Momentum, per the candidate profile's own disclosed known_weaknesses."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard. "
        "Volume-weighting substitute (Lee & Swaminathan's low-volume-winner-continuation finding, "
        "in place of the paper's own unreproduced formula): MODERATE-to-MATERIAL, DIRECTIONALLY "
        "UNKNOWN -- the single biggest assumption in this implementation, since the paper's own "
        "precise mechanism was not available here. "
        "Raw average Volume as the volume-level proxy (vs. true share turnover): MINOR-to-"
        "MODERATE -- a reasonable within-universe ranking proxy, not identical to a turnover sort "
        "across stocks of very different float sizes. "
        "J=6-month momentum formation (reused unchanged from Cross-Sectional Momentum): MINOR, a "
        "direct reuse of an already-approved convention in this program. "
        "Joint screen thresholds (momentum top decile AND volume bottom TERCILE, not decile): "
        "MODERATE, DIRECTIONALLY UNKNOWN -- a stricter or looser volume cutoff would plausibly "
        "change both trade frequency and which names qualify; the tercile choice is this "
        "program's own disclosed compromise to avoid an overly restrictive double-decile "
        "intersection. "
        "63-trading-day single-vintage holding period (midpoint of the profile's own disclosed "
        "30-180 calendar-day range): MODERATE, DIRECTIONALLY UNKNOWN -- not an independently-"
        "reproduced holding period from the source paper. "
        "Protective stop-loss (8%) and position sizing (1% risk/unit): MINOR by themselves, but "
        "structurally significant in that NEITHER exists in the source paper at all."
    ),
)


LIQUIDITY_SWEEP_ORDER_BLOCK_INDIA = PublishedStrategy(
    name="Liquidity Sweep + Order Block (Smart Money Concepts)",
    source_citation=(
        "Practitioner method (ICT / 'Smart Money Concepts'); requested by Suraj 2026-12-12 from an "
        "Instagram reel, 'Stock Selection Process with Order Block and Liquidity'. No peer-reviewed "
        "source -- a popular discretionary trading method, written down here as exact daily-bar "
        "rules so it can be backtested like everything else in this program (research_roadmap.py "
        "key='liquidity_sweep_order_block_india', academic_evidence_score=1)."
    ),
    mechanism=(
        "A stop-run-then-reclaim entry inside an already-strong stock: pick stocks in the top "
        "quintile of recent price strength, then wait for a day that takes out the stops resting "
        "below a recent swing low (a 'liquidity sweep') but closes back above it -- read as a sign "
        "that larger buyers absorbed the forced selling at that level -- then buy a pullback into "
        "the 'order block' (the last down candle before that sweep), with a stop just below the "
        "sweep low and a target at the liquidity resting above the recent range."
    ),
    rules=(
        "(1) Selection: 20-day return in the top 20% of the universe AND Close above the 50-day "
        "average. (2) Liquidity sweep: a day whose Low breaks below the lowest Low of the previous "
        "20 days but which CLOSES back above that prior low. (3) Order block: the last down candle "
        "(Close < Open) on or before the sweep day; its High-Low range is the zone. (4) Entry: buy "
        "at the zone's High if price trades back into the zone within the next 5 trading days (no "
        "fill -> no trade). (5) Stop: just below the sweep day's Low. (6) Target: the highest High "
        "of the previous 20 days, or 2x the risk if that is nearer; time stop after 15 trading "
        "days. Every number above is the candidate profile's own first guess to be tested, not "
        "tuned for this backtest."
    ),
    variant_chosen=(
        "The ONLY documented variant -- the candidate profile (research_roadmap.py) gives one "
        "single, fully-specified reading of the method (not a family of parameter choices the way "
        "a published paper sometimes offers, e.g. Cross-Sectional Momentum's J/K grid). Implemented "
        "exactly as specified, with no parameter search."
    ),
    scope_reductions=(
        "LONG ONLY (approved, disclosed, same reason as every prior strategy in this program -- no "
        "NSE SLB infrastructure for a genuine short). SINGLE-VINTAGE, NO PYRAMIDING (max_units=1) "
        "-- the profile describes one setup per symbol at a time, not a pyramided position, so no "
        "reduction was actually needed here (unlike Turtle). PROTECTIVE STOP-LOSS AND POSITION "
        "SIZING (1% risk per unit) are this program's own standard convention, not an invented "
        "addition beyond the profile's own documented stop/target/time-stop rules -- see the "
        "strategy module's own numbered implementation-assumptions list "
        "(swing_research/strategies/liquidity_sweep_order_block_india.py) for the full, "
        "numbered account of every reading choice (selection percentile convention, selection "
        "timing, missing-order-block handling, the stop's 'just below' buffer, the 5-trading-day "
        "entry window's exact forward-fill construction, the literal zone-high entry fill, the "
        "'nearer of the two targets' reading, and the time-stop's trading-to-calendar-day "
        "conversion)."
    ),
    distinctiveness=(
        "The first PRICE-ACTION/pattern strategy in this program that is neither a pure "
        "cross-sectional decile sort (Cross-Sectional Momentum, Short-Term Reversal, Industry "
        "Momentum, ...) nor a pure single-symbol breakout/pullback rule (MA Pullback, "
        "Volume-Backed Breakout) but a genuine HYBRID of the two: a cross-sectional 'strongest "
        "stocks' quintile screen gating a per-symbol, event-driven stop-run-and-reclaim entry "
        "trigger with a MULTI-DAY pending zone (price must return to a level set on an earlier day, "
        "within a bounded window) -- no existing strategy in this program tracks a pending setup "
        "across several subsequent days the way this one does. Also the first strategy in this "
        "program sourced from social-media/practitioner content rather than an academic paper or an "
        "NSE index methodology document, which is exactly why its academic_evidence_score is 1 and "
        "its own evidence_sufficiency_note says to judge it strictly on the walk-forward/"
        "out-of-sample numbers like everything else, not on any prior literature (there is none)."
    ),
    assumptions_impact=(
        "Long-only: DIRECTIONALLY UNKNOWN, standard for this program. "
        "Selection percentile convention (top-quintile 20-day-return cross-sectional percentile "
        ">=80, restated from the profile's own 'top 20% of the universe'): MINOR, a direct "
        "restatement. "
        "Selection checked on the sweep day rather than the entry day: MINOR -- a genuinely strong "
        "stock rarely stops qualifying within the 5-day entry window. "
        "Order-block-missing handling (no trade if no down candle has ever occurred): MINOR -- "
        "essentially never binds with 50+ days of history. "
        "Stop buffer ('just below' the sweep low, read as a fixed 0.3%): MINOR -- the profile names "
        "no exact number, and 0.3% is a small, disclosed buffer in the same spirit as this "
        "program's existing ATR-buffer convention (ma_pullback.py), just simplified to a flat "
        "percentage since this strategy needs no ATR for any other purpose. "
        "5-trading-day entry window (via a limited forward-fill, sweep day itself excluded from "
        "firing, a newer sweep superseding an older pending one): MINOR-to-MODERATE, DIRECTIONALLY "
        "UNKNOWN -- a reasonable, disclosed reading of the profile's own plain-English window; a "
        "stricter or looser window would plausibly change trade frequency. "
        "Literal zone-high entry fill with no price improvement on a gap day: MINOR, "
        "DIRECTIONALLY CONSERVATIVE -- can only make the modeled fill worse than the published "
        "rule on a gap day, never better. "
        "Target = min(prior-20-day high, entry + 2x risk): MINOR, a direct restatement of the "
        "profile's own 'or 2x the risk if that is nearer' language. "
        "15-trading-day time-stop restated as a calendar-day threshold: MINOR, the same convention "
        "already established by every other single-vintage time-stop strategy in this program. "
        "Protective stop-loss/position sizing being this program's own standard convention rather "
        "than part of the original method: MINOR by itself, but structurally significant in that "
        "the original Instagram-reel method documents no position-sizing rule at all -- this "
        "applies to EVERY strategy in this program, not specific to this one, same disclosure "
        "every prior PublishedStrategy record makes."
    ),
)
