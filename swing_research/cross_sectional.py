"""
Cross-sectional relative-strength (RS) percentile ranking -- the one
computation Minervini's Trend Template criterion 8 ("RS ranking >= 70th
percentile vs. the universe") needs that no single symbol's own price
history can answer alone. Reusable as-is for the Cross-Sectional Momentum
strategy later in the roadmap, which needs the identical kind of
whole-universe percentile rank.

IBD's own RS Rating formula is proprietary and not publicly documented in
exact form -- compute_rs_score() below is a transparent, commonly-cited
OPEN substitute (a recency-weighted blend of trailing 3/6/9/12-month
returns), disclosed as an approximation, not a claim of replicating IBD's
real algorithm. See swing_research/strategy_library/ for the documented-
rules-vs-assumptions distinction this feeds into.

Vectorized, not a per-day Python loop: builds one wide DataFrame (dates x
symbols) of RS scores and calls pandas' .rank(axis=1, pct=True) ONCE to get
every symbol's cross-sectional percentile for every day simultaneously --
the same lesson learned from the earlier intraday research_lab/market_state.py
cross-sectional work, where per-day loops over hundreds of symbols were the
actual performance bottleneck.
"""

import numpy as np
import pandas as pd

# Recency-weighted blend, matching the commonly-cited open approximation of
# IBD's RS Rating: heaviest weight on the most recent quarter.
_RS_WEIGHTS = {"r3": 0.4, "r6": 0.2, "r9": 0.2, "r12": 0.2}
_TRADING_DAYS_PER_MONTH = 21

# Rows (dates) ranked per slab by _percentile_rank_rows() below.
_RANK_ROWS_PER_SLAB = 256


def _percentile_rank_rows(wide: pd.DataFrame) -> pd.DataFrame:
    """
    wide.rank(axis=1, pct=True) * 100 -- every symbol's percentile among that day's valid scores
    -- computed a slab of dates at a time into one preallocated result.

    WHY (2026-10-25). Ranking the whole dates x symbols frame at once made pandas allocate
    several full-size temporaries together (sort indexer, mask, ranks, the x100 copy): ~55 MB of
    transient peak for the 503-symbol, 10-year US universe, on a 458 MB VPS. Each row is ranked
    on its own (axis=1: one day's cross-section, ties averaged and NaN left out within that row
    only), so ranking any subset of rows gives exactly the values the whole-frame call gives for
    those rows, bit for bit -- the slabs only bound how much is allocated at once. Anything other
    than an all-float64 frame takes the original single call unchanged.
    """
    if len(wide) <= _RANK_ROWS_PER_SLAB or not all(dtype == np.float64 for dtype in wide.dtypes):
        return wide.rank(axis=1, pct=True) * 100
    out = np.empty(wide.shape, dtype=np.float64)
    for start in range(0, len(wide), _RANK_ROWS_PER_SLAB):
        stop = start + _RANK_ROWS_PER_SLAB
        out[start:stop] = (wide.iloc[start:stop].rank(axis=1, pct=True) * 100).to_numpy()
    return pd.DataFrame(out, index=wide.index, columns=wide.columns)


def compute_rs_score(price_history: pd.DataFrame) -> pd.Series:
    """
    Recency-weighted composite of trailing 3/6/9/12-month returns, using
    Close-to-Close percent change over each lookback (`.shift()` before the
    ratio, so a given row's score never uses data from after that row's
    own date -- no lookahead).
    """
    close = price_history["Close"]
    r3 = close / close.shift(3 * _TRADING_DAYS_PER_MONTH) - 1
    r6 = close / close.shift(6 * _TRADING_DAYS_PER_MONTH) - 1
    r9 = close / close.shift(9 * _TRADING_DAYS_PER_MONTH) - 1
    r12 = close / close.shift(12 * _TRADING_DAYS_PER_MONTH) - 1
    return (_RS_WEIGHTS["r3"] * r3 + _RS_WEIGHTS["r6"] * r6
            + _RS_WEIGHTS["r9"] * r9 + _RS_WEIGHTS["r12"] * r12)


def compute_rs_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of rs_percentile (0-100), indexed by date} --
    each symbol's percentile rank AMONG WHATEVER SYMBOLS HAVE VALID DATA
    that day (pandas' rank(pct=True) naturally excludes NaN rows/symbols
    from that day's ranking rather than penalizing a symbol for another
    symbol's missing data).
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_rs_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)  # outer-joins on the union of all symbols' date indices
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


MOMENTUM_FORMATION_DAYS = 126  # J=6 months, ~21 trading days/month -- Jegadeesh & Titman
                                # (1993)'s own most-cited J=6/K=6 specification


def compute_momentum_score(price_history: pd.DataFrame) -> pd.Series:
    """
    Jegadeesh & Titman (1993)'s formation-period return: cumulative Close-
    to-Close return over the prior MOMENTUM_FORMATION_DAYS (126) trading
    days, a SINGLE period -- NOT compute_rs_score()'s multi-horizon
    3/6/9/12-month blend (that function is Minervini's own disclosed
    open-approximation of IBD's proprietary RS Rating, a different
    strategy's different undocumented criterion). This is a faithful,
    direct restatement of the paper's own single-J-month formation return,
    for the Cross-Sectional Momentum strategy specifically. No .shift()
    needed before .rolling() -- the return at row i uses only Close
    prices up to and including row i, no lookahead.
    """
    close = price_history["Close"]
    return close / close.shift(MOMENTUM_FORMATION_DAYS) - 1


def compute_momentum_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of momentum_percentile (0-100), indexed by
    date} -- each symbol's cross-sectional percentile rank, among whatever
    symbols have a valid (non-NaN, i.e. >=126 bars of history) formation
    return that day, of its own J=6-month formation-period return. Same
    vectorized .rank(axis=1, pct=True) construction as
    compute_rs_percentile_ranks()/compute_52w_high_nearness_percentile_ranks()
    -- one call ranks every symbol for every day simultaneously.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_momentum_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


VOLUME_WEIGHTED_MOMENTUM_FORMATION_DAYS = 126  # reuses MOMENTUM_FORMATION_DAYS's own J=6-month
                                                 # window for BOTH legs below, so the momentum and
                                                 # volume scores look at the identical lookback.
VOLUME_WEIGHTED_MOMENTUM_LOW_VOLUME_PERCENTILE_THRESHOLD = 30.0  # bottom tercile, not decile --
                                                 # see strategies/volume_weighted_momentum_india.py's
                                                 # module docstring for why a joint top-decile-
                                                 # momentum AND bottom-decile-volume screen would be
                                                 # too restrictive for this candidate's own expected
                                                 # "Moderate" trade frequency.


def compute_volume_weighted_momentum_percentile_ranks(data: dict) -> dict:
    """
    Maheshwari & Dhankar (2017) -- volume-conditioned momentum/contrarian
    portfolios (research_roadmap.py key="volume_weighted_momentum_india").
    DISCLOSED OPERATIONALIZATION: the paper's own precise volume-weighting
    formula was not independently re-verified beyond its existence and
    abstract-level description (see that CandidateProfile's own
    known_weaknesses). This reuses the well-established Lee & Swaminathan
    (2000) "momentum life cycle" finding -- LOW-TRADING-VOLUME past
    winners show the most persistent price continuation -- as the
    concrete, disclosed substitute: trading volume is used as a SCREEN
    alongside the past-return formation score, exactly as the candidate
    profile's own mechanism field describes ("volume as a screen... input
    alongside past return"), rather than blended into one combined score.
    Contrast with compute_nifty_alpha_low_volatility_30_percentile_ranks()'s
    single averaged score -- that methodology standardizes two factors
    into one number; this strategy's own mechanism is a two-legged joint
    screen, so both legs are returned as separate percentile columns and
    the STRATEGY itself (not this function) applies the joint condition.

    data: {symbol: DataFrame of daily OHLCV bars}.

    Momentum leg: reuses compute_momentum_score() UNCHANGED -- the same
    126-trading-day/J=6-month formation-period return already used by
    Cross-Sectional Momentum (this program's own existing price-only
    momentum candidate). This strategy's distinctiveness is the volume
    SCREEN layered on top, not a different momentum formula.

    Volume leg: a stock's own trailing VOLUME_WEIGHTED_MOMENTUM_FORMATION_DAYS
    average traded Volume, percentile-ranked cross-sectionally -- a raw
    volume LEVEL comparison, not a shock-relative-to-self ratio (unlike
    compute_volume_shock_score(), which measures a TEMPORARY spike in a
    stock's OWN volume for a different paper's different mechanism; this
    measures which stocks are persistently high/low-volume names relative
    to the rest of the universe, matching the volume-momentum literature's
    own cross-sectional turnover-sort story). DISCLOSED SIMPLIFICATION:
    the published literature's own volume measure is typically share
    TURNOVER (volume / shares outstanding); this candidate's own
    data_requirements (research_roadmap.py) list only daily_ohlcv_history,
    with no shares-outstanding series, so raw average volume is used as
    the cross-sectional proxy instead -- a reasonable substitute for
    ranking RELATIVE volume levels within one universe snapshot, though
    not identical to a true turnover sort across stocks of very different
    float sizes.

    Returns {symbol: pd.DataFrame} -- NOT pd.Series, unlike every other
    function in this module -- with columns "vwm_momentum_percentile" and
    "vwm_volume_percentile" (both 0-100), NaN wherever either leg's own
    126-day rolling window is not yet full. Two columns because the
    strategy needs BOTH percentiles simultaneously to apply its joint
    screen -- swing_research.backtesting_engine.simulate_portfolio()'s own
    extra_columns_by_symbol docstring explicitly allows a DataFrame value
    (joined via df.join()), not just a Series, for exactly this case.
    """
    momentum_scores = {}
    volume_scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        sorted_df = df.sort_index()
        momentum_scores[symbol] = compute_momentum_score(sorted_df)
        volume_scores[symbol] = sorted_df["Volume"].rolling(VOLUME_WEIGHTED_MOMENTUM_FORMATION_DAYS).mean()

    if not momentum_scores:
        return {}

    momentum_pct = _percentile_rank_rows(pd.DataFrame(momentum_scores))
    volume_pct = _percentile_rank_rows(pd.DataFrame(volume_scores))

    return {
        symbol: pd.DataFrame({
            "vwm_momentum_percentile": momentum_pct[symbol],
            "vwm_volume_percentile": volume_pct[symbol],
        })
        for symbol in momentum_pct.columns
    }


SHORT_TERM_REVERSAL_FORMATION_DAYS = 21  # 1 month -- Jegadeesh (1990)'s headline lag


def compute_short_term_reversal_score(price_history: pd.DataFrame) -> pd.Series:
    """
    Jegadeesh (1990)'s 1-month formation-period return -- same single-
    period cumulative-return construction as compute_momentum_score(),
    just a much shorter (21 trading day) lookback. Kept as its own
    dedicated function (not a shared/parametrized helper) per this
    program's established precedent -- each strategy's cross-sectional
    signal is independently named and disclosed, never silently shared
    between strategies even when the underlying math is structurally
    similar. No .shift() needed before .rolling() -- no lookahead.
    """
    close = price_history["Close"]
    return close / close.shift(SHORT_TERM_REVERSAL_FORMATION_DAYS) - 1


def compute_short_term_reversal_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of reversal_percentile (0-100), indexed by
    date} -- each symbol's cross-sectional percentile rank, among whatever
    symbols have a valid (non-NaN, i.e. >=21 bars of history) formation
    return that day, of its own 1-month formation-period return. Same
    vectorized .rank(axis=1, pct=True) construction as every other
    cross-sectional signal in this module -- LOW percentile here means a
    WORSE recent return (this strategy's entry condition is percentile
    <=10, the bottom decile, the reverse polarity of every momentum
    strategy's >=90 threshold).
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_short_term_reversal_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


MAX_EFFECT_FORMATION_DAYS = 21  # ~1 month -- Bali, Cakici & Whitelaw (2011)'s own "within a month" window


def compute_max_effect_score(price_history: pd.DataFrame) -> pd.Series:
    """
    Bali, Cakici & Whitelaw (2011)'s MAX(1): the single HIGHEST daily
    return within the trailing MAX_EFFECT_FORMATION_DAYS (21 trading days,
    ~1 calendar month) window ending at (and including) the current row --
    the paper's own headline/most-cited specification (MAX(5), the average
    of the 5 highest days in the month, is the paper's disclosed robustness
    variant, not implemented here -- see swing_research/strategy_library/
    max_effect.md for the full documented-rule-vs-implementation-assumption
    breakdown). No .shift() needed before .rolling() -- daily_return at
    row i depends only on Close[i] and Close[i-1], and .rolling(21).max()
    at row i looks only at rows i-20..i, never a future row -- no
    lookahead, the same property every other score function in this
    module already relies on.
    """
    daily_return = price_history["Close"].pct_change()
    return daily_return.rolling(MAX_EFFECT_FORMATION_DAYS).max()


def compute_max_effect_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of max_effect_percentile (0-100), indexed by
    date} -- each symbol's cross-sectional percentile rank, among whatever
    symbols have a valid (non-NaN, i.e. >=21 bars of history) MAX score
    that day, of its own trailing-month single-highest-daily-return. Same
    vectorized .rank(axis=1, pct=True) construction as every other
    cross-sectional signal in this module -- LOW percentile here means a
    LOW recent maximum daily return (a calmer, less lottery-like stock --
    this strategy's entry condition is percentile <=10, the bottom decile,
    the same "long the calmer/less extreme decile" polarity already used
    by Betting Against Beta's bottom-decile-of-beta convention).
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_max_effect_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


TURNOVER_FORMATION_DAYS = 21   # ~1 month -- same window convention as every other cross-sectional
                               # score in this module (RS, momentum, reversal, MAX effect); the
                               # source paper's own formation window is not independently
                               # re-verified beyond its existence (see turnover_liquidity.py's
                               # module docstring), so this reuses the program's own established
                               # default rather than inventing a paper-specific one.


def compute_turnover_score(price_history: pd.DataFrame, shares_outstanding: float) -> pd.Series:
    """Datar, Naik & Radcliffe (1998)'s turnover measure: traded volume as
    a fraction of shares outstanding, averaged over the trailing
    TURNOVER_FORMATION_DAYS. shares_outstanding is a single CURRENT
    snapshot value (see data/fetch_shares_outstanding.py's module
    docstring for the disclosed historical-series limitation) applied
    across the whole price history -- if shares_outstanding is missing or
    non-positive, returns an all-NaN Series so the symbol simply never
    qualifies rather than dividing by zero."""
    if not shares_outstanding or shares_outstanding <= 0:
        return pd.Series(float("nan"), index=price_history.index)
    daily_turnover = price_history["Volume"] / shares_outstanding
    return daily_turnover.rolling(TURNOVER_FORMATION_DAYS).mean()


def compute_turnover_percentile_ranks(data: dict, shares_outstanding: dict) -> dict:
    """data: {symbol: DataFrame of daily OHLCV bars}. shares_outstanding:
    {symbol: float}, from data/fetch_shares_outstanding.py.

    Returns {symbol: pd.Series of turnover_percentile (0-100)} -- each
    symbol's cross-sectional percentile rank, among whatever symbols have
    both price history and a known share count that day, of its own
    trailing-month average turnover. LOW percentile = LOW turnover (an
    illiquid stock, trading a small fraction of its shares outstanding) --
    this strategy's entry condition is percentile <=10, the bottom decile,
    the same "long the calmer/less-traded decile" polarity as MAX Effect
    and Betting Against Beta's bottom-decile conventions. Symbols with no
    shares-outstanding figure are silently excluded from the cross-section
    for every date (their score is all-NaN, so pandas' rank() ignores
    them), not treated as automatically illiquid."""
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_turnover_score(df.sort_index(), shares_outstanding.get(symbol))

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


# Frazzini & Pedersen (2014) beta estimator: beta = rho x (sigma_i / sigma_m),
# shrunk 0.6/0.4 toward 1.0. BETA_LOOKBACK_DAYS is an APPROVED DEVIATION
# (2026-08-15) from the paper's own preferred 5-year (minimum 3-year)
# volatility window -- that window is structurally incompatible with this
# program's frozen 3-year recent-period check (acceptance_criteria.py,
# RECENT_PERIOD_YEARS=3, never modified): a 3-5 year warm-up would consume
# the entire recent-period slice with zero days left to trade. 1 year
# (matching the paper's own correlation window) is the shortest choice that
# still lets the frozen _feasible_window_count machinery produce a
# meaningful recent-period result. See
# swing_research/strategy_library/betting_against_beta.md and
# swing_research/published_research_analyst.py's BETTING_AGAINST_BETA record
# for the full disclosed reasoning.
BETA_LOOKBACK_DAYS = 252            # 1 year -- both sigma AND rho windows (approved deviation for sigma)
BETA_CORRELATION_RETURN_LAG_DAYS = 3  # overlapping 3-day log returns, paper-exact (approved 2026-08-15)
BETA_SHRINKAGE_WEIGHT = 0.6         # w in beta = w*beta_TS + (1-w)*1 -- the paper's own stated constant


def _overlapping_log_returns(close: pd.Series, lag_days: int) -> pd.Series:
    """log(Close_t) - log(Close_{t-lag_days}) computed for every day t --
    an OVERLAPPING series (each value shares lag_days-1 days with its
    neighbors), the paper's own deliberate construction to correct for
    non-synchronous/thin-trading understatement of correlation, not a
    naive/accidental overlap."""
    log_close = np.log(close)
    return log_close - log_close.shift(lag_days)


def compute_shrunk_beta_score(price_history: pd.DataFrame, market_close: pd.Series) -> pd.Series:
    """
    Frazzini & Pedersen (2014) beta, faithful to the paper's rho x
    (sigma_i/sigma_m) construction and 0.6/0.4 shrinkage, with the
    volatility/correlation lookback shortened to 1 year (BETA_LOOKBACK_DAYS
    -- see module-level comment above for why). No .shift() needed before
    .rolling()/.corr() -- consistent with every other score function in
    this module, the value at row i uses only data up to and including row
    i's own Close, no lookahead.

    market_close: the market index's (Nifty 50) own daily Close series,
    reindexed to price_history's own dates and forward-filled for any date
    the index itself is missing but the stock traded -- this is the first
    function in this module needing an EXTERNAL series alongside a single
    symbol's own price_history (every prior compute_*_score() function is
    self-contained).
    """
    stock_close = price_history["Close"]
    aligned_market = market_close.reindex(stock_close.index).ffill()

    stock_r3 = _overlapping_log_returns(stock_close, BETA_CORRELATION_RETURN_LAG_DAYS)
    market_r3 = _overlapping_log_returns(aligned_market, BETA_CORRELATION_RETURN_LAG_DAYS)
    rho = stock_r3.rolling(BETA_LOOKBACK_DAYS).corr(market_r3)

    stock_r1 = np.log(stock_close) - np.log(stock_close.shift(1))
    market_r1 = np.log(aligned_market) - np.log(aligned_market.shift(1))
    sigma_i = stock_r1.rolling(BETA_LOOKBACK_DAYS).std()
    sigma_m = market_r1.rolling(BETA_LOOKBACK_DAYS).std()

    beta_ts = rho * (sigma_i / sigma_m)
    return BETA_SHRINKAGE_WEIGHT * beta_ts + (1 - BETA_SHRINKAGE_WEIGHT) * 1.0


def compute_shrunk_beta_percentile_ranks(data: dict, market_close: pd.Series) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}. market_close: the
    market index's own daily Close series (see compute_shrunk_beta_score()).

    Returns {symbol: pd.Series of beta_percentile (0-100), indexed by
    date} -- each symbol's cross-sectional percentile rank, among whatever
    symbols have a valid (non-NaN) shrunk beta that day, of its own
    estimated systematic risk. LOW percentile means LOW beta -- this
    strategy's entry condition is percentile <=10 (bottom decile, lowest
    beta), the same polarity convention as
    compute_short_term_reversal_percentile_ranks()'s bottom-decile
    threshold. Same vectorized .rank(axis=1, pct=True) construction as
    every other cross-sectional signal in this module.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_shrunk_beta_score(df.sort_index(), market_close)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


# 1 year, same length as BETA_LOOKBACK_DAYS and for the IDENTICAL structural
# reason (see that constant's own comment above): the paper/methodology's own
# preferred estimation window is not documented here as a short-formation
# measure, and a multi-year regression window would consume this program's
# frozen 3-year recent-period check (swing_research/acceptance_criteria.py,
# RECENT_PERIOD_YEARS=3) with no days left to trade. Betting Against Beta's
# own known_weaknesses note (research_roadmap.py, key="nifty_alpha_jensens")
# explicitly flags that this lookback-length tension "would need to be
# resolved again here before implementation, not assumed solved" -- it is
# resolved here the SAME way, for the SAME reason, not silently inherited.
NIFTY_ALPHA_JENSENS_LOOKBACK_DAYS = 252


def compute_nifty_alpha_jensens_score(price_history: pd.DataFrame, market_close: pd.Series) -> pd.Series:
    """
    Jensen's Alpha -- the INTERCEPT of a single-factor (CAPM/market-model)
    OLS regression of the stock's daily returns on the market's (Nifty 50)
    daily returns: r_i = alpha + beta * r_m + residual. Mechanically related
    to (reuses the same rho x sigma_i/sigma_m beta-estimation algebra as)
    compute_shrunk_beta_score(), but selects on the regression's INTERCEPT
    rather than its SLOPE -- see research_roadmap.py's nifty_alpha_jensens
    CandidateProfile for why this is a genuinely different economic claim
    from Betting Against Beta, not a restatement of it.

    DISCLOSED DEVIATION FROM compute_shrunk_beta_score(): this uses a PLAIN
    (unshrunk) OLS beta and PLAIN (non-overlapping) daily returns, not
    Frazzini-Pedersen's shrink-toward-1.0 estimator or their overlapping-
    3-day-return thin-trading correction -- those are that OTHER paper's own
    specific estimator choices, not a general convention for every strategy
    needing a market-model regression (same reasoning already applied by
    compute_idiosyncratic_volatility_score()'s own plain-daily-return
    market-model regression, which this mirrors).

    For a single-regressor OLS, both the slope and intercept have closed
    forms that avoid running an actual regression (consistent with this
    module's existing idiosyncratic-volatility closed-form convention):
        beta_ols  = cov(r_i, r_m) / var(r_m) = rho * (sigma_i / sigma_m)
        alpha_ols = mean(r_i) - beta_ols * mean(r_m)
    using PLAIN daily returns (not excess-of-risk-free -- no risk-free-rate
    time series is integrated anywhere in this platform, same disclosed,
    negligible-at-daily-frequency simplification as Betting Against Beta's
    own assumption #4) over the trailing NIFTY_ALPHA_JENSENS_LOOKBACK_DAYS window.

    market_close: the market index's (Nifty 50) own daily Close series,
    reindexed to price_history's own dates and forward-filled, same
    alignment convention as compute_shrunk_beta_score() /
    compute_idiosyncratic_volatility_score(). No .shift() needed before
    .rolling() -- the value at row i uses only data up to and including row
    i's own Close, no lookahead.
    """
    stock_close = price_history["Close"]
    aligned_market = market_close.reindex(stock_close.index).ffill()

    stock_r1 = stock_close.pct_change()
    market_r1 = aligned_market.pct_change()

    rho = stock_r1.rolling(NIFTY_ALPHA_JENSENS_LOOKBACK_DAYS).corr(market_r1)
    sigma_i = stock_r1.rolling(NIFTY_ALPHA_JENSENS_LOOKBACK_DAYS).std()
    sigma_m = market_r1.rolling(NIFTY_ALPHA_JENSENS_LOOKBACK_DAYS).std()
    beta_ols = rho * (sigma_i / sigma_m)

    mean_stock_r = stock_r1.rolling(NIFTY_ALPHA_JENSENS_LOOKBACK_DAYS).mean()
    mean_market_r = market_r1.rolling(NIFTY_ALPHA_JENSENS_LOOKBACK_DAYS).mean()

    return mean_stock_r - beta_ols * mean_market_r


def compute_nifty_alpha_jensens_percentile_ranks(data: dict, market_close: pd.Series) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}. market_close: the market
    index's own daily Close series (see compute_nifty_alpha_jensens_score()).

    Returns {symbol: pd.Series of jensens_alpha_percentile (0-100), indexed
    by date} -- each symbol's cross-sectional percentile rank, among
    whatever symbols have a valid (non-NaN) Jensen's Alpha that day, of its
    own risk-adjusted regression outperformance. HIGH percentile means HIGH
    alpha (beats what its market beta alone would predict) -- this
    strategy's entry condition is percentile >=90 (top decile), the same
    "selects the biggest positive outliers" polarity as
    compute_nifty_momentum_30_percentile_ranks()'s own top-decile threshold
    (both are NSE-index-methodology-derived cross-sectional selections).
    Same vectorized .rank(axis=1, pct=True) construction as every other
    cross-sectional signal in this module.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_nifty_alpha_jensens_score(df.sort_index(), market_close)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


def compute_nifty_alpha_low_volatility_30_percentile_ranks(data: dict, market_close: pd.Series) -> dict:
    """
    Nifty Alpha Low-Volatility 30 methodology: a combined score of Jensen's
    Alpha (research_roadmap.py key="nifty_alpha_jensens") and realized
    1-year volatility (key="nifty_low_volatility_30") -- see
    research_roadmap.py's own CandidateProfile (key=
    "nifty_alpha_low_volatility_30") for why this is a genuinely distinct,
    separately-tracked NSE product, not merely "the average of two rows
    above."

    Reuses compute_nifty_alpha_jensens_score() and
    compute_realized_volatility_score() UNCHANGED (same lookback, same
    plain-OLS/rolling-std construction each already uses standalone) --
    this adds only the combination step.

    DISCLOSED SIMPLIFICATION: the official NSE methodology standardises
    each factor into a cross-sectional Z-score before combining. This
    program has no Z-score convention; every other cross-sectional
    strategy here instead gets a single .rank(axis=1, pct=True) percentile
    step (see compute_nifty_momentum_30_score()'s own blended-ratio-then-
    percentile construction). Alpha (daily-return units, ~1e-4) and
    volatility (daily-return-stdev units, ~1e-2) are not on comparable
    scales, so unlike the momentum-30 blend this cannot blend the two RAW
    scores directly -- each is percentile-ranked cross-sectionally FIRST
    (putting both on a common 0-100 scale, the same role a Z-score would
    play), the two percentiles are averaged 50/50 (no weighting is
    documented either way), and the averaged score is percentile-ranked
    ONE more time so the final value is a true "top decile of the
    combined score" percentile, matching every other cross-sectional
    strategy's own decile-cutoff convention. Estimated impact: MINOR-to-
    MODERATE -- a monotonic-in-spirit but not identical substitute for
    Z-score-then-sum; could disagree with the official construction near
    the decile boundary.

    Volatility's percentile is inverted (negated before ranking) so HIGH
    percentile means HIGH desirability (low volatility) on both legs,
    matching Jensen's Alpha's own "high percentile = good" polarity before
    they are averaged.

    Returns {symbol: pd.Series of nifty_alpha_low_volatility_30_percentile
    (0-100), indexed by date}, NaN wherever either leg's own rolling
    window is not yet full (no lookahead on either leg).
    """
    alpha_scores = {}
    low_vol_scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        sorted_df = df.sort_index()
        alpha_scores[symbol] = compute_nifty_alpha_jensens_score(sorted_df, market_close)
        low_vol_scores[symbol] = -compute_realized_volatility_score(sorted_df)

    if not alpha_scores:
        return {}

    alpha_pct = _percentile_rank_rows(pd.DataFrame(alpha_scores))
    low_vol_pct = _percentile_rank_rows(pd.DataFrame(low_vol_scores))
    combined = (alpha_pct + low_vol_pct) / 2.0
    final_pct = _percentile_rank_rows(combined)
    return {symbol: final_pct[symbol] for symbol in final_pct.columns}


LOOKBACK_52W = 252  # trading days -- same convention as
                     # strategies/minervini_trend_template_filter.py's own LOOKBACK_52W


def compute_52w_high_nearness_score(price_history: pd.DataFrame) -> pd.Series:
    """
    George & Hwang (2004)'s nearness ratio: Close / rolling-252-day-high of
    Close. No .shift() needed before .rolling() here -- the ratio at row i
    uses the high INCLUDING today's own close (today's close cannot exceed
    today's own contribution to the rolling high by construction), which
    matches the paper's own "price relative to its 52-week high as of the
    formation date" definition exactly; the cross-sectional percentile
    rank derived from this (compute_52w_high_nearness_percentile_ranks())
    is what actually drives the strategy's entry decision.
    """
    close = price_history["Close"]
    high_52w = close.rolling(LOOKBACK_52W).max()
    return close / high_52w


def compute_52w_high_nearness_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of nearness_percentile (0-100), indexed by
    date} -- each symbol's cross-sectional percentile rank, among whatever
    symbols have a valid (non-NaN, i.e. >=252 bars of history) nearness
    ratio that day, of how close its price is to its own 52-week high.
    Same vectorized .rank(axis=1, pct=True) construction as
    compute_rs_percentile_ranks() -- one call ranks every symbol for every
    day simultaneously, not a per-day Python loop.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_52w_high_nearness_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


AMIHUD_ILLIQ_FORMATION_DAYS = 252  # ~1 year -- Amihud (2002)'s own preferred annual measurement
                                    # window, UNCHANGED (unlike Betting Against Beta's beta lookback,
                                    # this window fits comfortably within the frozen 3-year
                                    # recent-period check: 252 + MIN_TRADEABLE_DAYS_PER_WINDOW(60) = 312,
                                    # 756 // 312 = 2 feasible windows -- no shortening needed).
                                    # DISTINCT from execution_realism_engine.py's own trailing-ILLIQ
                                    # use for the EXECUTION COST estimate (20-day lookback, a
                                    # different purpose -- short-horizon liquidity AT THE MOMENT OF
                                    # A TRADE, not this strategy's own annual formation SIGNAL).


def compute_amihud_illiq_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of illiq_percentile (0-100), indexed by
    date} -- each symbol's cross-sectional percentile rank, among whatever
    symbols have a valid (non-NaN, i.e. >=252 bars of history) trailing
    252-day Amihud ILLIQ that day, of its own illiquidity. HIGH percentile
    means HIGH illiquidity (hard to trade) -- this strategy's entry
    condition is percentile >=90 (the top decile, MOST illiquid), the
    same polarity convention as every momentum strategy's >=90 threshold
    (compute_short_term_reversal_percentile_ranks() is the only strategy
    using the opposite, <=10, polarity).

    Reuses swing_research.execution_realism_engine.compute_trailing_illiq()
    -- the SAME Amihud (2002) ILLIQ formula (Close x Volume rupee-volume
    proxy, disclosed as the standard practice this platform already
    established) -- with THIS strategy's own 252-day formation window,
    not execution_realism_engine.py's own 20-day execution-cost-estimate
    window. One function, two callers, two different (disclosed, distinct-
    purpose) lookback lengths -- not a duplicated formula.
    """
    from swing_research.execution_realism_engine import compute_trailing_illiq

    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_trailing_illiq(df.sort_index(), lookback_days=AMIHUD_ILLIQ_FORMATION_DAYS)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


IVOL_FORMATION_DAYS = 21  # ~1 month -- Ang, Hodrick, Xing & Zhang (2006)'s own monthly
                           # re-formation window (a regression run on the trailing month's
                           # daily returns). Unlike Betting Against Beta's beta lookback, this
                           # window needs NO shortening for the frozen 3-year recent-period
                           # check -- the paper's own primary specification is already a
                           # short, 1-month window, not a multi-year one.


def compute_idiosyncratic_volatility_score(price_history: pd.DataFrame, market_close: pd.Series) -> pd.Series:
    """
    Ang, Hodrick, Xing & Zhang (2006)'s idiosyncratic volatility: the
    standard deviation of the residuals from a regression of the stock's
    daily returns on a market-return factor, over the trailing
    IVOL_FORMATION_DAYS (21 trading days, ~1 month) window.

    DISCLOSED DEVIATION FROM THE PAPER'S PRIMARY SPECIFICATION: the paper's
    headline construction regresses on the FAMA-FRENCH 3-FACTOR model
    (market, SMB size factor, HML value factor) -- SMB/HML require
    point-in-time market-cap and book-to-market data this platform has
    already confirmed unavailable (see research_roadmap.py's
    DATA_CAPABILITIES). A SINGLE-FACTOR (CAPM/market-model) residual
    volatility is used instead -- this is NOT an invented substitute: the
    paper's own robustness section reports results are qualitatively
    unchanged using a single-factor market-model residual, so this is a
    faithful, disclosed alternative specification drawn from the paper
    itself, not a simplification invented for this platform. See
    swing_research/strategy_library/idiosyncratic_volatility.md and
    published_research_analyst.py's IDIOSYNCRATIC_VOLATILITY_ANOMALY record
    for the full documented-rules-vs-implementation-assumptions breakdown.

    For a single-regressor OLS, the residual variance has a closed form
    that avoids running an actual regression: Var(residual) = Var(Y) x
    (1 - rho^2), where rho is the correlation between Y (stock returns) and
    the single regressor (market returns) -- so idio_vol = sigma_stock x
    sqrt(1 - rho^2), using PLAIN (non-overlapping) daily returns, matching
    the paper's own daily-frequency, within-the-month regression (NOT
    Betting Against Beta's own separate, disclosed choice of overlapping
    3-day returns, which was Frazzini-Pedersen's own specific thin-trading
    correction for a DIFFERENT paper's beta estimator, not a general
    convention for every strategy needing a market series).

    market_close: the market index's (Nifty 50) own daily Close series,
    reindexed to price_history's own dates and forward-filled, same
    alignment convention as compute_shrunk_beta_score(). No .shift() needed
    before .rolling() -- the value at row i uses only data up to and
    including row i's own Close, no lookahead.
    """
    stock_close = price_history["Close"]
    aligned_market = market_close.reindex(stock_close.index).ffill()

    stock_r1 = stock_close.pct_change()
    market_r1 = aligned_market.pct_change()

    rho = stock_r1.rolling(IVOL_FORMATION_DAYS).corr(market_r1)
    sigma_stock = stock_r1.rolling(IVOL_FORMATION_DAYS).std()

    return sigma_stock * np.sqrt(1 - rho ** 2)


def compute_idiosyncratic_volatility_percentile_ranks(data: dict, market_close: pd.Series) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}. market_close: the market
    index's own daily Close series (see compute_idiosyncratic_volatility_score()).

    Returns {symbol: pd.Series of idio_vol_percentile (0-100), indexed by
    date} -- each symbol's cross-sectional percentile rank, among whatever
    symbols have a valid (non-NaN) idiosyncratic volatility that day, of
    its own residual (market-model-adjusted) volatility. LOW percentile
    means LOW idiosyncratic volatility (a calmer, less lottery-like stock
    once market-wide moves are stripped out) -- this strategy's entry
    condition is percentile <=10 (bottom decile, lowest idio-vol), the
    paper's own "long the calmest quintile" finding, same polarity
    convention as Betting Against Beta's and MAX Effect's own bottom-decile
    thresholds. Same vectorized .rank(axis=1, pct=True) construction as
    every other cross-sectional signal in this module.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_idiosyncratic_volatility_score(df.sort_index(), market_close)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


def compute_market_cap_score(price_history: pd.DataFrame, shares_outstanding: float) -> pd.Series:
    """Banz (1981)'s size measure: market capitalization = Close x shares
    outstanding, a POINT-IN-TIME figure -- no rolling/averaging window,
    faithful to the paper's own annual size-sort at the formation date
    (unlike this module's other cross-sectional signals, which deliberately
    average over a formation window). shares_outstanding is a single
    CURRENT snapshot value (see data/fetch_shares_outstanding.py's module
    docstring for the disclosed historical-series limitation), applied
    across the whole price history -- same convention as
    compute_turnover_score()'s identical snapshot limitation. Returns an
    all-NaN Series if shares_outstanding is missing or non-positive, so the
    symbol simply never qualifies rather than multiplying by a bad value."""
    if not shares_outstanding or shares_outstanding <= 0:
        return pd.Series(float("nan"), index=price_history.index)
    return price_history["Close"] * shares_outstanding


def compute_market_cap_percentile_ranks(data: dict, shares_outstanding: dict) -> dict:
    """data: {symbol: DataFrame of daily OHLCV bars}. shares_outstanding:
    {symbol: float}, from data/fetch_shares_outstanding.py.

    Returns {symbol: pd.Series of market_cap_percentile (0-100)} -- each
    symbol's cross-sectional percentile rank, among whatever symbols have
    both price history and a known share count that day, of its own market
    capitalization. LOW percentile = LOW market cap (a small-cap firm) --
    this strategy's entry condition is percentile <=10, the bottom decile,
    the size-premium candidate's own long-only reduction of Banz (1981)'s
    size-sorted portfolio. Symbols with no shares-outstanding figure are
    silently excluded from the cross-section for every date (their score is
    all-NaN, so pandas' rank() ignores them), not treated as automatically
    small-cap. Same vectorized .rank(axis=1, pct=True) construction as every
    other cross-sectional signal in this module."""
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_market_cap_score(df.sort_index(), shares_outstanding.get(symbol))

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


OVERNIGHT_RETURN_FORMATION_DAYS = 21  # 1 month -- this program's convention, see strategy module docstring


def compute_overnight_return_score(price_history: pd.DataFrame) -> pd.Series:
    """
    Lou, Polk & Skouras (2019)'s cumulative overnight (Close-to-Open)
    return over a trailing formation window. Daily overnight return_t =
    Open_t / Close_{t-1} - 1 (captures ONLY the close-to-open move, zero
    intraday-session exposure -- unlike compute_momentum_score()'s
    Close-to-Close construction). The formation-period figure compounds
    these daily overnight returns over OVERNIGHT_RETURN_FORMATION_DAYS
    trading days: product(1 + overnight_return_t) - 1.
    """
    daily_overnight_return = price_history["Open"] / price_history["Close"].shift(1) - 1
    return (1 + daily_overnight_return).rolling(OVERNIGHT_RETURN_FORMATION_DAYS).apply(
        lambda window: window.prod() - 1, raw=True
    )


def compute_overnight_return_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of overnight_percentile (0-100), indexed by
    date} -- each symbol's cross-sectional percentile rank, among whatever
    symbols have a valid (non-NaN, i.e. >=21 bars of history) formation
    overnight return that day, of its own cumulative overnight return.
    HIGH percentile means a STRONGER recent cumulative overnight return --
    this strategy's entry condition is percentile >=90 (top decile), the
    paper's own long-side persistence finding. Same vectorized
    .rank(axis=1, pct=True) construction as every other cross-sectional
    signal in this module.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_overnight_return_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


VOLUME_SHOCK_RECENT_DAYS = 5      # "a day or a week" -- the paper's own recent-window language
VOLUME_SHOCK_BASELINE_DAYS = 252  # 1 trading year -- the stock's own typical volume level


def compute_volume_shock_score(price_history: pd.DataFrame) -> pd.Series:
    """
    Gervais, Kaniel & Mingelgrin (2001)'s volume "shock" -- a stock's
    recent trading activity relative to its OWN typical level, since raw
    volume differs enormously across stocks by size alone and can't be
    compared cross-sectionally without normalizing each stock against
    itself first. score_t = (mean Volume over the trailing
    VOLUME_SHOCK_RECENT_DAYS) / (mean Volume over the trailing
    VOLUME_SHOCK_BASELINE_DAYS, ENDING right before the recent window --
    no overlap between the two windows, so the recent window's own volume
    never inflates its own baseline).
    """
    volume = price_history["Volume"]
    recent_avg = volume.rolling(VOLUME_SHOCK_RECENT_DAYS).mean()
    # Baseline ends immediately before the recent window starts: shift by
    # VOLUME_SHOCK_RECENT_DAYS first, then take the trailing baseline mean,
    # so today's baseline reflects days [t - recent - baseline, t - recent).
    baseline_avg = volume.shift(VOLUME_SHOCK_RECENT_DAYS).rolling(VOLUME_SHOCK_BASELINE_DAYS).mean()
    return recent_avg / baseline_avg.replace(0, float("nan"))


CRYPTO_MOMENTUM_LOOKBACK_DAYS = 21   # three weeks -- Liu, Tsyvinski & Wu (2022)'s strongest horizon


def compute_crypto_momentum_score(price_history: pd.DataFrame,
                                  lookback_days: int = CRYPTO_MOMENTUM_LOOKBACK_DAYS) -> pd.Series:
    """Trailing `lookback_days` calendar-day return (crypto trades every
    day, so calendar days ARE bars), as of each day's close -- Liu,
    Tsyvinski & Wu's 3-week momentum. No shift: the signal is used at the
    close it is computed on, and the entry fills at that same close."""
    close = price_history["Close"]
    return close / close.shift(lookback_days) - 1


def compute_crypto_momentum_percentile_ranks(data: dict, lookback_days: int = CRYPTO_MOMENTUM_LOOKBACK_DAYS) -> dict:
    """{symbol: Series of crypto_momentum_percentile (0-100)} -- each
    coin's cross-sectional rank by trailing 3-week return among the coins
    with a valid score that day. Same .rank(axis=1, pct=True) construction
    as every other signal in this module."""
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_crypto_momentum_score(df.sort_index(), lookback_days)
    if not scores:
        return {}
    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


def compute_volume_shock_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of volume_shock_percentile (0-100), indexed
    by date} -- each symbol's cross-sectional percentile rank, among
    whatever symbols have a valid (non-NaN) volume shock score that day,
    of its own recent-vs-typical volume ratio. HIGH percentile means an
    UNUSUALLY LARGE recent volume spike relative to that stock's own
    history -- this strategy's entry condition is percentile >=90 (top
    decile), the paper's own long-side finding (high-volume shocks predict
    price appreciation over the following month). Same vectorized
    .rank(axis=1, pct=True) construction as every other cross-sectional
    signal in this module.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_volume_shock_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


# Ang, Chen & Xing (2006) downside beta: beta of the stock to the market
# on the days the market's return is BELOW its own mean over the window,
# daily returns over the past year (the paper's own estimator).
DOWNSIDE_BETA_LOOKBACK_DAYS = 252
DOWNSIDE_BETA_MIN_DOWN_DAYS = 60   # a 252-day window has ~110-130 down days; fewer than 60 means data gaps


def compute_downside_beta_score(price_history: pd.DataFrame, market_close: pd.Series,
                                lookback_days: int = DOWNSIDE_BETA_LOOKBACK_DAYS) -> pd.Series:
    """beta_minus_t = cov(r_i, r_m | r_m < mean(r_m)) / var(r_m | r_m < mean(r_m))
    over the `lookback_days` daily log returns ending at day t, the
    condition and the means taken WITHIN each window (exact, via sliding
    windows). NaN until a full window of valid returns exists, or when a
    window has fewer than DOWNSIDE_BETA_MIN_DOWN_DAYS market-down days.
    market_close is aligned to the stock's own dates and forward-filled,
    as compute_shrunk_beta_score() does."""
    from numpy.lib.stride_tricks import sliding_window_view

    stock_close = price_history["Close"]
    aligned_market = market_close.reindex(stock_close.index).ffill()
    r_i = (np.log(stock_close) - np.log(stock_close.shift(1))).to_numpy(dtype=float)
    r_m = (np.log(aligned_market) - np.log(aligned_market.shift(1))).to_numpy(dtype=float)
    n = len(r_i)
    out = np.full(n, np.nan)
    if n <= lookback_days:
        return pd.Series(out, index=stock_close.index)

    Ri = sliding_window_view(r_i[1:], lookback_days)     # window k ends at index k + lookback_days
    Rm = sliding_window_view(r_m[1:], lookback_days)
    valid = np.isfinite(Ri) & np.isfinite(Rm)
    full = valid.all(axis=1)
    Ri0, Rm0 = np.where(valid, Ri, 0.0), np.where(valid, Rm, 0.0)
    mu_m = Rm0.sum(axis=1) / np.maximum(valid.sum(axis=1), 1)
    down = valid & (Rm0 < mu_m[:, None])
    cnt = down.sum(axis=1)
    safe_cnt = np.maximum(cnt, 1)
    mean_i = (Ri0 * down).sum(axis=1) / safe_cnt
    mean_m = (Rm0 * down).sum(axis=1) / safe_cnt
    dev_i = (Ri0 - mean_i[:, None]) * down
    dev_m = (Rm0 - mean_m[:, None]) * down
    cov = (dev_i * dev_m).sum(axis=1) / safe_cnt
    var = (dev_m * dev_m).sum(axis=1) / safe_cnt
    beta = np.where((var > 0) & full & (cnt >= DOWNSIDE_BETA_MIN_DOWN_DAYS), cov / np.where(var > 0, var, 1.0), np.nan)
    out[lookback_days:] = beta
    return pd.Series(out, index=stock_close.index)


def compute_downside_beta_percentile_ranks(data: dict, market_close: pd.Series,
                                           lookback_days: int = DOWNSIDE_BETA_LOOKBACK_DAYS) -> dict:
    """{symbol: Series of downside_beta_percentile (0-100)}: each stock's
    cross-sectional rank by downside beta among the stocks with a valid
    estimate that day. HIGH percentile = HIGH downside beta = the side
    Ang, Chen & Xing find the premium on. Same .rank(axis=1, pct=True)
    construction as every other signal here."""
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_downside_beta_score(df.sort_index(), market_close, lookback_days)
    if not scores:
        return {}
    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


# Hou & Moskowitz (2005) price delay (us_price_delay_factor, added 2026-11-25). For each stock,
# regress its own WEEKLY log return on the CONTEMPORANEOUS weekly market return AND
# PRICE_DELAY_NUM_LAGS lagged weekly market returns, over a rolling PRICE_DELAY_LOOKBACK_WEEKS
# (~3-year) window; "delay" (the paper's D1) is the fraction of R^2 lost by dropping the lagged
# terms -- i.e. how much of the stock's reaction to market-wide information arrives late:
#
#   D1 = 1 - R2_restricted / R2_unrestricted
#
# where the unrestricted regression has the contemporaneous AND lagged market terms, and the
# restricted regression has the contemporaneous term only. UNLIKE compute_downside_beta_score
# (a single-regressor conditional cov/var ratio with a closed-form sliding-window formula), this
# is a multi-regressor OLS, so there is no simple rolling cov/var shortcut. It is still computed
# without a per-window Python loop: the market design matrix is IDENTICAL for every stock (only
# each stock's own y differs), so each stock's whole set of rolling-window regressions is solved
# at once via a single batched np.linalg.solve over a stacked (num_windows, k, k) system -- see
# _batched_r_squared() below. This is the "rolling-regression-with-multiple-lagged-terms
# machinery" the roadmap profile flagged as not yet existing in this codebase (unlike the
# single-lag CAPM-style regressions behind Jensen's Alpha / Betting Against Beta).
PRICE_DELAY_LOOKBACK_WEEKS = 156   # ~3 years of weekly observations -- the paper's own window
PRICE_DELAY_NUM_LAGS = 4           # DISCLOSED ASSUMPTION: the paper's primary D1 specification;
                                    # a longer lag count is reported only as a robustness check.
PRICE_DELAY_RIDGE = 1e-10          # tiny Tikhonov term so a near-singular window (e.g. a long
                                    # flat stretch) solves instead of raising LinAlgError; far
                                    # below any real variance in weekly market returns.


def _weekly_log_returns(close: pd.Series) -> pd.Series:
    """Friday-anchored weekly close -> log returns. dropna() at each step so gaps (holidays,
    a short history) never leave a week silently duplicated via forward-fill."""
    weekly_close = close.resample("W-FRI").last().dropna()
    return (np.log(weekly_close) - np.log(weekly_close.shift(1))).dropna()


def _batched_r_squared(Xw: np.ndarray, yw: np.ndarray) -> np.ndarray:
    """Xw: (num_windows, lookback_weeks, k) design matrix per window (shared across stocks for a
    given k); yw: (num_windows, lookback_weeks) this stock's own weekly returns. Solves the
    normal equations beta = (X'X)^-1 X'y for every window AT ONCE via a single batched
    np.linalg.solve (numpy broadcasts linalg.solve over leading dimensions), then returns each
    window's R^2. No per-window Python loop."""
    k = Xw.shape[-1]
    XtX = np.einsum("wtk,wtl->wkl", Xw, Xw) + PRICE_DELAY_RIDGE * np.eye(k)
    Xty = np.einsum("wtk,wt->wk", Xw, yw)[..., np.newaxis]   # (W, k, 1) -- solve's batched-matrix path
    beta = np.linalg.solve(XtX, Xty)[..., 0]
    fitted = np.einsum("wtk,wk->wt", Xw, beta)
    resid = yw - fitted
    rss = np.sum(resid ** 2, axis=1)
    tss = np.sum((yw - yw.mean(axis=1, keepdims=True)) ** 2, axis=1)
    return np.where(tss > 1e-12, 1.0 - rss / tss, np.nan)


def compute_price_delay_score(price_history: pd.DataFrame, market_close: pd.Series,
                              lookback_weeks: int = PRICE_DELAY_LOOKBACK_WEEKS,
                              num_lags: int = PRICE_DELAY_NUM_LAGS) -> pd.Series:
    """
    Daily-indexed Series (forward-filled from the weekly regression, aligned to price_history's
    own daily index) of the stock's Hou & Moskowitz price-delay measure D1, clipped to [0, 1].
    NaN until a full `lookback_weeks` window of weekly stock/market returns exists. market_close
    is aligned to the stock's own dates and forward-filled first, same convention as
    compute_downside_beta_score.
    """
    stock_close = price_history["Close"]
    aligned_market = market_close.reindex(stock_close.index).ffill()

    r_i = _weekly_log_returns(stock_close)
    r_m = _weekly_log_returns(aligned_market)
    idx = r_i.index.intersection(r_m.index)
    r_i, r_m = r_i.loc[idx].to_numpy(dtype=float), r_m.loc[idx].to_numpy(dtype=float)

    # TOO SHORT TO ESTIMATE: all NaN, decided BEFORE building the lagged columns. With fewer weekly
    # returns than num_lags, r_m[:-lag] is shorter than its NaN padding and column_stack raised --
    # one newly listed S&P 500 name (a week or two of history) crashed the whole US backtest every
    # night from 2026-11-27 to 12-12, so the US lane never moved on.
    if len(idx) - num_lags < lookback_weeks:
        return pd.Series(np.nan, index=stock_close.index)

    # Contemporaneous + lagged regressors; a row needs num_lags prior weeks of market return, so
    # the first num_lags rows (which would need a lag before the series starts) are dropped.
    cols = [np.ones(len(idx)), r_m]
    for lag in range(1, num_lags + 1):
        cols.append(np.concatenate([np.full(lag, np.nan), r_m[:-lag]]))
    x_full = np.column_stack(cols)[num_lags:]
    y = r_i[num_lags:]
    valid_idx = idx[num_lags:]

    n = len(y)
    weekly_delay = pd.Series(np.nan, index=valid_idx)
    if n < lookback_weeks:
        return weekly_delay.reindex(stock_close.index, method="ffill")

    from numpy.lib.stride_tricks import sliding_window_view

    k_full = x_full.shape[1]
    xw_full = sliding_window_view(x_full, (lookback_weeks, k_full))[:, 0, :, :]
    xw_restricted = sliding_window_view(x_full[:, :2], (lookback_weeks, 2))[:, 0, :, :]
    yw = sliding_window_view(y, lookback_weeks)

    r2_full = _batched_r_squared(xw_full, yw)
    r2_restricted = _batched_r_squared(xw_restricted, yw)
    delay = np.where(r2_full > 1e-12, 1.0 - r2_restricted / np.where(r2_full > 1e-12, r2_full, 1.0), np.nan)
    delay = np.clip(delay, 0.0, 1.0)
    weekly_delay.iloc[lookback_weeks - 1:] = delay
    return weekly_delay.reindex(stock_close.index, method="ffill")


def compute_price_delay_percentile_ranks(data: dict, market_close: pd.Series,
                                         lookback_weeks: int = PRICE_DELAY_LOOKBACK_WEEKS,
                                         num_lags: int = PRICE_DELAY_NUM_LAGS) -> dict:
    """{symbol: Series of price_delay_percentile (0-100)}: each stock's cross-sectional rank by
    price delay among the stocks with a valid estimate that day. HIGH percentile = HIGH delay =
    the side Hou & Moskowitz find the premium on. Same .rank(axis=1, pct=True) construction as
    every other signal here."""
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_price_delay_score(df.sort_index(), market_close, lookback_weeks, num_lags)
    if not scores:
        return {}
    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


# Nifty100 Low Volatility 30 methodology: standard deviation of daily
# log returns over the last one year, lowest = selected.
REALIZED_VOL_LOOKBACK_DAYS = 252


def compute_realized_volatility_score(price_history: pd.DataFrame,
                                      lookback_days: int = REALIZED_VOL_LOOKBACK_DAYS) -> pd.Series:
    """Rolling 1-year standard deviation of daily log returns, as of each
    day's close (no lookahead). NaN until a full window exists."""
    close = price_history["Close"]
    r = np.log(close) - np.log(close.shift(1))
    return r.rolling(lookback_days).std()


def compute_realized_volatility_percentile_ranks(data: dict,
                                                 lookback_days: int = REALIZED_VOL_LOOKBACK_DAYS) -> dict:
    """{symbol: Series of realized_vol_percentile (0-100)} -- LOW percentile
    = LOW volatility, the selected side (entry condition <= 10). Same
    .rank(axis=1, pct=True) construction as every other signal here."""
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_realized_volatility_score(df.sort_index(), lookback_days)
    if not scores:
        return {}
    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


NIFTY_MOMENTUM_30_6M_DAYS = 126    # 6-month return leg
NIFTY_MOMENTUM_30_12M_DAYS = 252   # 12-month return leg, also the volatility lookback window
NIFTY_MOMENTUM_30_6M_WEIGHT = 0.5
NIFTY_MOMENTUM_30_12M_WEIGHT = 0.5


def compute_nifty_momentum_30_score(price_history: pd.DataFrame) -> pd.Series:
    """
    Risk-adjusted blended momentum score, per the Nifty200 Momentum 30
    Index methodology (NSE Indices, live since 2019): the 6-month and
    12-month Close-to-Close returns, EACH divided by the SAME trailing
    12-month (252-trading-day) standard deviation of daily returns -- a
    Sharpe-ratio-like risk adjustment -- then blended 50%/50%. No
    .shift() needed before .rolling()/the return ratios -- every value at
    row i uses only data up to and including row i, no lookahead.

    DISCLOSED SIMPLIFICATION: the official methodology standardises each
    of the two risk-adjusted ratios into a cross-sectional Z-score FIRST,
    averages the two Z-scores, and then applies an asymmetric non-linear
    transform (1+Z for Z>=0, 1/(1-Z) for Z<0) -- a transform that matters
    for THAT index's free-float-market-cap x score portfolio WEIGHTING,
    which this program's framework has no equivalent of. Like every other
    cross-sectional strategy already in this program (compute_rs_score(),
    compute_momentum_score(), etc.), this blends the raw ratios directly
    and leaves cross-sectional standardisation to the single
    .rank(pct=True) percentile step below, since a decile-cutoff entry
    rule only needs a consistent ORDERING, not the index's own
    score-as-a-portfolio-weight value.
    """
    close = price_history["Close"]
    r = np.log(close) - np.log(close.shift(1))
    vol_12m = r.rolling(NIFTY_MOMENTUM_30_12M_DAYS).std()
    ret_6m = close / close.shift(NIFTY_MOMENTUM_30_6M_DAYS) - 1
    ret_12m = close / close.shift(NIFTY_MOMENTUM_30_12M_DAYS) - 1
    ratio_6m = ret_6m / vol_12m
    ratio_12m = ret_12m / vol_12m
    return (NIFTY_MOMENTUM_30_6M_WEIGHT * ratio_6m
            + NIFTY_MOMENTUM_30_12M_WEIGHT * ratio_12m)


def compute_nifty_momentum_30_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of nifty_momentum_30_percentile (0-100),
    indexed by date} -- each symbol's cross-sectional percentile rank,
    among whatever symbols have a valid (non-NaN, i.e. >=252 bars of
    history) blended risk-adjusted momentum score that day. Same
    vectorized .rank(axis=1, pct=True) construction as every other signal
    in this module.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_nifty_momentum_30_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


CRYPTO_ILLIQ_FORMATION_DAYS = 365  # ~1 year of CALENDAR days, not the equity lane's 252 TRADING
                                     # days (AMIHUD_ILLIQ_FORMATION_DAYS above) -- crypto trades
                                     # every day, so 252 bars would be ~8.3 months, not a full year.
                                     # Same "every day is a bar, 12 months = 365 days" convention
                                     # crypto_tsmom.py's own TSMOM_LOOKBACK_DAYS already discloses.


def compute_crypto_illiq_percentile_ranks(data: dict, lookback_days: int = CRYPTO_ILLIQ_FORMATION_DAYS) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of crypto_illiq_percentile (0-100), indexed
    by date} -- each coin's cross-sectional percentile rank, among
    whatever coins have a valid (non-NaN, i.e. >=365 bars of history)
    trailing 365-day Amihud ILLIQ that day, of its own illiquidity. HIGH
    percentile means HIGH illiquidity (hard to trade) -- this strategy's
    entry condition is percentile >=90 (the top decile, MOST illiquid),
    the same polarity convention as compute_amihud_illiq_percentile_ranks().

    Reuses swing_research.execution_realism_engine.compute_trailing_illiq()
    -- the SAME Amihud (2002) ILLIQ formula (Close x dollar-volume proxy)
    already established for the equity Amihud strategy -- with THIS
    strategy's own 365-CALENDAR-day formation window, not the equity
    lane's 252-TRADING-day window or execution_realism_engine.py's own
    20-day execution-cost-estimate window. One function, three callers,
    three different (disclosed, distinct-purpose) lookback lengths -- not
    a duplicated formula.
    """
    from swing_research.execution_realism_engine import compute_trailing_illiq

    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_trailing_illiq(df.sort_index(), lookback_days=lookback_days)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


CRYPTO_IVOL_FORMATION_DAYS = 30  # ~1 month of CALENDAR days, not the equity lane's 21 TRADING
                                   # days (IVOL_FORMATION_DAYS above) -- crypto trades every day,
                                   # so 21 bars would be ~3 weeks, not a full month. 30 is the same
                                   # "every day is a bar" conversion already established by this
                                   # lane's own CRYPTO_ILLIQ_FORMATION_DAYS (252->365 for the
                                   # annual window; 21->30 here for the monthly one, same ~1.45x
                                   # trading-to-calendar ratio).


def compute_crypto_market_factor_close(data: dict) -> pd.Series:
    """
    An equal-weighted crypto market-factor proxy, built from `data` itself
    (the universe already fetched for this experiment) -- a synthetic
    daily index level series, usable as the `market_close` argument of
    compute_crypto_idiosyncratic_volatility_score()/_percentile_ranks()
    below, the same role Nifty 50's own fetched Close series plays for the
    equity lane's compute_idiosyncratic_volatility_score(). Unlike Nifty
    50, this platform has no separately-fetched "crypto market index"
    data source (see data/fetch_crypto.py) -- Zhang & Li's own
    Fama-MacBeth-style market factor is itself built from the authors' own
    coin sample, so an equal-weighted index of the SAME universe each
    experiment already fetches is a faithful, disclosed proxy, not an
    invented substitute.

    DISCLOSED DEVIATION: because the index is built from this experiment's
    own universe, each coin contributes to the market factor it is then
    regressed against (e.g. ~2.5% self-weight in the 40-coin
    CRYPTO_UNIVERSE) -- unlike Nifty 50 vs. an arbitrary NSE stock, where
    the two series are fetched independently. Estimated impact: MINOR --
    this slightly inflates every coin's own correlation with the market
    factor (and so slightly understates every coin's IVOL) by the same
    small amount, symmetrically across the whole cross-section, so it does
    not favor one coin over another in the resulting percentile ranks.

    Each day's cross-sectional mean of daily simple returns (across
    whichever coins have a valid prior-day Close that day -- a coin
    missing a day is simply excluded from that day's mean, not treated as
    a zero return) is compounded into an index level starting at 1.0.
    """
    returns = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        returns[symbol] = df.sort_index()["Close"].pct_change()

    if not returns:
        return pd.Series(dtype=float)

    wide_returns = pd.DataFrame(returns)
    market_return = wide_returns.mean(axis=1, skipna=True)
    return (1.0 + market_return.fillna(0.0)).cumprod()


def compute_crypto_idiosyncratic_volatility_score(price_history: pd.DataFrame, market_close: pd.Series,
                                                   lookback_days: int = CRYPTO_IVOL_FORMATION_DAYS) -> pd.Series:
    """
    Zhang & Li (2020)'s crypto idiosyncratic volatility: the standard
    deviation of the residuals from a regression of a coin's daily returns
    on a crypto-market-factor proxy, over the trailing `lookback_days`
    (30 calendar days, ~1 month -- see CRYPTO_IVOL_FORMATION_DAYS above).

    Same single-factor closed-form identity as the equity lane's own
    compute_idiosyncratic_volatility_score() (for a single-regressor OLS,
    Var(residual) = Var(Y) x (1 - rho^2), so idio_vol = sigma_coin x
    sqrt(1 - rho^2)) -- the regression machinery this candidate's own
    mechanism field says to reuse -- just with THIS strategy's own
    30-calendar-day window and crypto market-factor proxy (market_close:
    see compute_crypto_market_factor_close() above) in place of the equity
    lane's 21-trading-day window and fetched Nifty 50 Close series. Plain
    (non-overlapping) daily returns, no lookahead: the value at row i uses
    only data up to and including row i's own Close.

    clip(..., 0, None): a near-perfectly-correlated coin (rho within
    floating-point noise of +/-1.0, plausible here since this experiment's
    OWN universe partly makes up the market factor -- see
    compute_crypto_market_factor_close()'s own disclosed self-weighting)
    can otherwise push 1 - rho^2 to a tiny NEGATIVE number, turning a
    true, near-zero idiosyncratic volatility into NaN (sqrt of a negative
    number) instead of ~0.0.
    """
    coin_close = price_history["Close"]
    aligned_market = market_close.reindex(coin_close.index).ffill()

    coin_r1 = coin_close.pct_change()
    market_r1 = aligned_market.pct_change()

    rho = coin_r1.rolling(lookback_days).corr(market_r1)
    sigma_coin = coin_r1.rolling(lookback_days).std()

    return sigma_coin * np.sqrt((1 - rho ** 2).clip(lower=0.0))


def compute_crypto_idiosyncratic_volatility_percentile_ranks(
        data: dict, market_close: pd.Series, lookback_days: int = CRYPTO_IVOL_FORMATION_DAYS) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}. market_close: the
    crypto market-factor proxy (see compute_crypto_market_factor_close()).

    Returns {symbol: pd.Series of crypto_ivol_percentile (0-100), indexed
    by date} -- each coin's cross-sectional percentile rank, among
    whatever coins have a valid (non-NaN) idiosyncratic volatility that
    day, of its own residual (market-model-adjusted) volatility. HIGH
    percentile means HIGH idiosyncratic volatility -- this strategy's
    entry condition is percentile >=90 (the top decile), the paper's own
    documented POSITIVE crypto IVOL-return relationship -- the OPPOSITE
    polarity from the equity lane's own compute_idiosyncratic_volatility_
    percentile_ranks() (bottom-decile, lowest-idio-vol), which is this
    candidate's own disclosed, genuinely-different-sign mechanism, not an
    inconsistency between the two. Same vectorized .rank(axis=1, pct=True)
    construction as every other cross-sectional signal in this module.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_crypto_idiosyncratic_volatility_score(df.sort_index(), market_close, lookback_days)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


CRYPTO_LONG_HORIZON_REVERSAL_FORMATION_DAYS = 60  # ~2 calendar months -- the midpoint of this
    # candidate's own disclosed "roughly 1-3 month" strongest-reversal band (research_roadmap.py's
    # typical_holding_period field), not independently re-derived from Dobrynskaya (2023) /
    # Ficura & Colak (2023)'s own full papers (the candidate's own known_weaknesses field flags the
    # exact switch-point as needing that confirmation before implementation, which this module does
    # not have access to -- see the strategy's module docstring for the full disclosure). Crypto
    # trades every day, so calendar days are bars, same "every day is a bar" convention as
    # CRYPTO_ILLIQ_FORMATION_DAYS (252->365) and CRYPTO_IVOL_FORMATION_DAYS (21->30) above.


def compute_crypto_long_horizon_reversal_score(
        price_history: pd.DataFrame, lookback_days: int = CRYPTO_LONG_HORIZON_REVERSAL_FORMATION_DAYS) -> pd.Series:
    """Dobrynskaya (2023) / Ficura & Colak (2023)'s long-horizon formation return: trailing
    `lookback_days` calendar-day Close-to-Close return, as of each day's close -- the SAME
    single-period cumulative-return construction as compute_crypto_momentum_score() (just a much
    longer lookback: 60 calendar days vs. that function's 21-day/3-week horizon), since the two
    papers' documented finding is that this longer window is where crypto's short-horizon momentum
    switches sign into reversal. No .shift() needed before the ratio -- the value at row i uses
    only Close prices up to and including row i, no lookahead."""
    close = price_history["Close"]
    return close / close.shift(lookback_days) - 1


def compute_crypto_long_horizon_reversal_percentile_ranks(
        data: dict, lookback_days: int = CRYPTO_LONG_HORIZON_REVERSAL_FORMATION_DAYS) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of crypto_reversal_percentile (0-100), indexed by date} -- each
    coin's cross-sectional percentile rank, among whatever coins have a valid (non-NaN, i.e.
    >=`lookback_days` bars of history) trailing formation-period return that day, of its own
    60-calendar-day return. LOW percentile means a WORSE recent 60-day return -- this strategy's
    entry condition is percentile <=10 (the bottom decile, past LOSERS), the candidate's own
    disclosed long-only reduction of the papers' long-short reversal factor (direction field:
    "Long-only top-decile (past LOSERS...)"), the same <=10/bottom-decile polarity convention as
    compute_short_term_reversal_percentile_ranks() above -- a structurally identical mechanism at
    a much longer horizon, not a duplicated signal (short-term reversal's 21-trading-day equity
    formation window targets a completely different (1-month equity) effect than crypto's
    1-3-month "faster metabolism" switch this candidate's mechanism field describes). Same
    vectorized .rank(axis=1, pct=True) construction as every other cross-sectional signal in this
    module -- one call ranks every coin for every day simultaneously.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_crypto_long_horizon_reversal_score(df.sort_index(), lookback_days)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


CRYPTO_SHORT_TERM_REVERSAL_FORMATION_DAYS = 30  # ~1 month of CALENDAR days, the same 21-TRADING-day
    # -> 30-CALENDAR-day conversion already established for CRYPTO_IVOL_FORMATION_DAYS above -- this
    # candidate's own typical_holding_period field (research_roadmap.py) explicitly says the India/US
    # siblings' 1-month formation/hold is "the natural starting specification here too", not the
    # longer (~2 month) horizon crypto_long_horizon_reversal tests -- a different mechanism (short-,
    # not long-, horizon reversal) sharing only the bottom-decile polarity convention.


def compute_crypto_short_term_reversal_score(
        price_history: pd.DataFrame, lookback_days: int = CRYPTO_SHORT_TERM_REVERSAL_FORMATION_DAYS) -> pd.Series:
    """Kozlowski, Puleo & Zhou (2021) / Zaremba et al. (2021)'s short-horizon formation return: the
    SAME single-period cumulative-return construction as compute_short_term_reversal_score() (the
    equity lane's own 21-TRADING-day version) and compute_crypto_long_horizon_reversal_score() (this
    lane's own longer-horizon version) -- just this candidate's own 30-CALENDAR-day (~1 month)
    lookback. No .shift() needed before the ratio -- the value at row i uses only Close prices up to
    and including row i, no lookahead."""
    close = price_history["Close"]
    return close / close.shift(lookback_days) - 1


def compute_crypto_short_term_reversal_percentile_ranks(
        data: dict, lookback_days: int = CRYPTO_SHORT_TERM_REVERSAL_FORMATION_DAYS) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of crypto_short_reversal_percentile (0-100), indexed by date} -- each
    coin's cross-sectional percentile rank, among whatever coins have a valid (non-NaN, i.e.
    >=`lookback_days` bars of history) trailing formation-period return that day, of its own
    30-calendar-day return. LOW percentile means a WORSE recent 1-month return -- this strategy's
    entry condition is percentile <=10 (the bottom decile, past LOSERS), the same <=10/bottom-decile
    polarity convention as compute_short_term_reversal_percentile_ranks() (the equity lane's 1-month
    version) and compute_crypto_long_horizon_reversal_percentile_ranks() (this lane's own ~2-month
    version) -- a structurally identical mechanism at the SHORT end of the horizon spectrum the
    candidate's own source papers test (daily/weekly/monthly), not a duplicate of either. Same
    vectorized .rank(axis=1, pct=True) construction as every other cross-sectional signal in this
    module -- one call ranks every coin for every day simultaneously.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_crypto_short_term_reversal_score(df.sort_index(), lookback_days)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


INDUSTRY_MOMENTUM_FORMATION_DAYS = MOMENTUM_FORMATION_DAYS  # J=6 months, same formation window as
                                                              # compute_momentum_score() -- Moskowitz &
                                                              # Grinblatt (1999) test the same J=6/K=6
                                                              # specification Jegadeesh & Titman's own
                                                              # stock-level result is most cited for.


def compute_industry_momentum_percentile_ranks(data: dict, sector_map: dict) -> dict:
    """
    Moskowitz, T.J. and Grinblatt, M. (1999), "Do Industries Explain
    Momentum?" -- unlike compute_momentum_percentile_ranks() (which ranks
    STOCKS cross-sectionally by their OWN formation return), this ranks
    INDUSTRIES by an equal-weighted average of their constituent stocks'
    individual J=6-month (INDUSTRY_MOMENTUM_FORMATION_DAYS) formation
    returns, then assigns EVERY STOCK the percentile rank of its OWN
    industry -- the whole point of the paper being that stock-level
    momentum is substantially explained at the industry level, not
    stock-by-stock.

    sector_map: {symbol: industry}, this program's existing coarse NSE-
    sector proxy (the SAME mapping already used for Turtle's correlation-
    group position caps -- see research_director._sector_map_for_trades()
    / research_lab.performance_analyst.load_sector_map()), not the finer
    Fama-French-style industry classification the original paper uses --
    a disclosed adaptation (see this candidate's known_weaknesses in
    research_roadmap.py).

    Equal-weighted (not value/cap-weighted) industry portfolio return is
    itself a disclosed simplification: the paper's own industry
    portfolios are value-weighted; this program has no reliable point-in-
    time market-cap series to build a cap-weighted industry portfolio
    with, so an equal-weighted average of same-industry constituents'
    formation returns is used as the industry's own momentum score
    instead.

    Symbols with no entry in sector_map (or mapped to "" / "Unknown") are
    EXCLUDED from every industry's average return AND get no entry at all
    in the returned dict -- the caller's Strategy.precompute() already
    treats a genuinely absent column as "does not qualify" (same
    convention as compute_momentum_percentile_ranks() and every other
    cross-sectional signal in this module), so an unmapped stock simply
    never qualifies rather than being silently assigned a fabricated
    industry.

    Returns {symbol: pd.Series of industry_momentum_percentile (0-100),
    indexed by date} -- every mapped symbol in a qualifying top industry
    gets the SAME percentile value as every other stock in that industry,
    on a given date (by construction: they share one industry-level
    score).
    """
    industry_of = {
        symbol: sector_map.get(symbol)
        for symbol in data
        if sector_map.get(symbol) and sector_map.get(symbol) != "Unknown"
    }

    scores = {}
    for symbol, industry in industry_of.items():
        df = data.get(symbol)
        if df is None or df.empty:
            continue
        scores[symbol] = compute_momentum_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)  # dates x symbols

    # Group symbol COLUMNS by industry and average row-wise (one equal-weighted
    # industry portfolio return per day) without relying on the deprecated
    # groupby(axis=1): transpose so symbols become the index, group rows by the
    # industry_of mapping, average, then transpose back to dates x industries.
    industry_for_scored_symbol = {symbol: industry_of[symbol] for symbol in wide.columns}
    industry_returns = wide.T.groupby(by=industry_for_scored_symbol).mean().T

    industry_pct_ranks = industry_returns.rank(axis=1, pct=True) * 100

    result = {}
    for symbol, industry in industry_of.items():
        if symbol not in wide.columns or industry not in industry_pct_ranks.columns:
            continue
        result[symbol] = industry_pct_ranks[industry]
    return result


CRYPTO_MAX_EFFECT_FORMATION_DAYS = 30  # ~1 month of CALENDAR days, the same 21-TRADING-day ->
    # 30-CALENDAR-day conversion already established for CRYPTO_IVOL_FORMATION_DAYS /
    # CRYPTO_SHORT_TERM_REVERSAL_FORMATION_DAYS above -- a direct restatement of the India/US
    # max_effect.py's own "within the past month" MAX(1) window into calendar days, since crypto
    # trades every day. The candidate's own mechanism field (research_roadmap.py) describes MAX as
    # "the single largest daily return over a trailing window" without naming an exact day-count for
    # that window, and separately names the paper's rebalance cadence as WEEKLY -- those are not
    # necessarily the same number: this lane's own crypto_xs_momentum.py already establishes the
    # "formation window != hold period" pattern (3-week formation, 1-week hold), so the underlying
    # MAX measurement window is kept at the original ~1-month length here while only the REBALANCE
    # frequency (below) changes to weekly.


def compute_crypto_max_effect_score(price_history: pd.DataFrame,
                                     lookback_days: int = CRYPTO_MAX_EFFECT_FORMATION_DAYS) -> pd.Series:
    """Bali-Cakici-Whitelaw's MAX(1), adapted to cryptocurrencies by Grobys & Junttila (2021): the
    single HIGHEST daily return within the trailing `lookback_days` calendar-day window ending at
    (and including) the current row -- the SAME construction as the India/US max_effect.py's own
    compute_max_effect_score() above, just a calendar-day rather than trading-day window since
    crypto trades every day. No .shift() needed before .rolling() -- daily_return at row i depends
    only on Close[i] and Close[i-1], and .rolling(lookback_days).max() at row i looks only at rows
    i-(lookback_days-1)..i, never a future row -- no lookahead, the same property every other score
    function in this module already relies on."""
    daily_return = price_history["Close"].pct_change()
    return daily_return.rolling(lookback_days).max()


def compute_crypto_max_effect_percentile_ranks(data: dict,
                                                lookback_days: int = CRYPTO_MAX_EFFECT_FORMATION_DAYS) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of crypto_max_effect_percentile (0-100), indexed by date} -- each
    coin's cross-sectional percentile rank, among whatever coins have a valid (non-NaN, i.e.
    >=`lookback_days` bars of history) trailing MAX score that day, of its own trailing ~1-month
    single-highest-daily-return. LOW percentile means a LOW recent maximum daily return (a calmer,
    less lottery-like coin) -- this strategy's entry condition is percentile <=20, the bottom
    QUINTILE rather than this module's usual decile, since Grobys & Junttila's own documented rule
    sorts coins into MAX QUINTILES (not deciles) -- see the strategy's module docstring. Same
    vectorized .rank(axis=1, pct=True) construction as every other cross-sectional signal in this
    module -- one call ranks every coin for every day simultaneously.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_crypto_max_effect_score(df.sort_index(), lookback_days)

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}


LIQUIDITY_SWEEP_ORDER_BLOCK_FORMATION_DAYS = 20  # the candidate's own 20-day "strongest stocks"
                                                   # selection window (research_roadmap.py
                                                   # key="liquidity_sweep_order_block_india") -- a
                                                   # practitioner method, not a published paper, so
                                                   # unlike every J-month momentum window above this
                                                   # is restated directly from the candidate profile's
                                                   # own plain-English rule rather than a cited source.


def compute_liquidity_sweep_order_block_score(price_history: pd.DataFrame) -> pd.Series:
    """
    The candidate's own selection-leg formation return: cumulative Close-to-Close return over the
    prior LIQUIDITY_SWEEP_ORDER_BLOCK_FORMATION_DAYS (20) trading days -- the SAME single-period
    cumulative-return construction as compute_momentum_score()/compute_short_term_reversal_score(),
    just this candidate's own 20-day window. No .shift() needed before .rolling() -- the return at
    row i uses only Close prices up to and including row i, no lookahead.
    """
    close = price_history["Close"]
    return close / close.shift(LIQUIDITY_SWEEP_ORDER_BLOCK_FORMATION_DAYS) - 1


def compute_liquidity_sweep_order_block_percentile_ranks(data: dict) -> dict:
    """
    data: {symbol: DataFrame of daily OHLCV bars}.

    Returns {symbol: pd.Series of lsob_return_percentile (0-100), indexed by date} -- each symbol's
    cross-sectional percentile rank, among whatever symbols have a valid (non-NaN, i.e. >=20 bars of
    history) formation return that day, of its own trailing 20-day return. HIGH percentile means a
    STRONGER recent 20-day return -- this strategy's entry condition is percentile >=80 (the top
    QUINTILE, per the candidate profile's own "top 20% of the universe" language, not this module's
    usual decile), AND Close above its own 50-day average (checked by the strategy itself, not here
    -- this function only ever computes the UNIVERSE-RELATIVE return leg). Same vectorized
    .rank(axis=1, pct=True) construction as every other cross-sectional signal in this module.
    """
    scores = {}
    for symbol, df in data.items():
        if df is None or df.empty:
            continue
        scores[symbol] = compute_liquidity_sweep_order_block_score(df.sort_index())

    if not scores:
        return {}

    wide = pd.DataFrame(scores)
    pct_ranks = _percentile_rank_rows(wide)
    return {symbol: pct_ranks[symbol] for symbol in pct_ranks.columns}
