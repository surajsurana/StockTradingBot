"""
Market Flow: the shape of the trading day across every stock the bots trade.

Each stock is one line -- its % move from yesterday's close, bar by bar through the session -- so the
page can draw the whole universe fanning out from a single point (yesterday's close) into the green
names above and the red names below, then tally them and lead the strongest and weakest into tiles.
Asked for by Suraj on 2026-12-12 after an Instagram reel showed a similar view.

DATA: Yahoo 5-minute bars in ONE batched download (~16s for ~457 names), not Kite -- Kite's
historical API is one call per symbol, and its market-data app lapses monthly. Yahoo's NSE bars run
a few minutes behind; the page says so. The pure part (build_flow) takes a DataFrame of closes so it
is testable without the network.
"""
from __future__ import annotations

import math
import threading
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

IST = timezone(timedelta(hours=5, minutes=30))
TOP_TILES = 15                       # most net-bought / most net-sold names led into tiles on each side
CRORE = 1e7


def _r(x: float) -> Optional[float]:
    return None if x is None or not math.isfinite(x) else round(float(x), 2)


def build_flow(close, sector_map: dict, volume=None) -> dict:
    """close: DataFrame, DatetimeIndex (5-minute bars, any tz), one column per symbol (".NS" or bare);
    volume: the same shape, or None. Returns the payload the page draws. The session is the LAST date in
    the index; each stock's reference is its last close on the date before it -- so a Saturday shows
    Friday against Thursday.

    NET BUYING (Suraj, 2026-12-12: "top 15 stocks with volume buy in green and top 15 in volume sold in
    red ... demand and supply"). Every share traded has a buyer and a seller, so bought volume always
    equals sold volume; what differs is which side was pushing. Each 5-minute bar's rupee turnover
    (volume x close) counts as BUYING if the price rose over that bar and SELLING if it fell (unchanged
    bars count for neither) -- the standard money-flow split. nf = buying - selling, in rupees crore."""
    import pandas as pd

    if close is None or close.empty:
        return {"ok": False, "error": "No price data came back."}
    idx = close.index
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_convert(IST)
    close = close.copy()
    close.index = idx
    if volume is not None:
        volume = volume.copy()
        volume.index = idx
    dates = sorted(set(idx.date))
    if len(dates) < 2:
        return {"ok": False, "error": "Need two sessions of bars to measure today's move."}
    session, prev_date = dates[-1], dates[-2]
    today = close[close.index.date == session].sort_index()
    prev = close[close.index.date == prev_date].sort_index()
    prev_close = prev.ffill().iloc[-1]
    today = today.ffill()
    times = [t.strftime("%H:%M") for t in today.index]

    stocks = []
    for col in today.columns:
        base = prev_close.get(col)
        series = today[col]
        if base is None or not math.isfinite(base) or base <= 0 or series.dropna().empty:
            continue
        path = [_r((v / base - 1.0) * 100.0) if v == v else None for v in series.tolist()]
        last = next((p for p in reversed(path) if p is not None), None)
        if last is None:
            continue
        symbol = str(col).replace(".NS", "")
        row = {"s": symbol, "sec": sector_map.get(symbol) or "Others", "p": path, "last": last}
        if volume is not None and col in volume.columns:
            vol = volume[close.index.date == session].sort_index()[col].fillna(0.0)
            move = series.diff()
            move.iloc[0] = series.iloc[0] - base
            value = (vol * series).fillna(0.0)
            buy, sell = float(value[move > 0].sum()), float(value[move < 0].sum())
            row.update(buy=_r(buy / CRORE), sell=_r(sell / CRORE), nf=_r((buy - sell) / CRORE))
        stocks.append(row)

    stocks.sort(key=lambda x: -x["last"])
    sectors = {}
    for s in stocks:
        g = sectors.setdefault(s["sec"], {"name": s["sec"], "sum": 0.0, "n": 0, "up": 0, "down": 0})
        g["sum"] += s["last"]
        g["n"] += 1
        g["up"] += s["last"] > 0
        g["down"] += s["last"] < 0
    sector_rows = sorted(({"name": g["name"], "pct": _r(g["sum"] / g["n"]), "n": g["n"],
                           "up": g["up"], "down": g["down"]} for g in sectors.values()),
                         key=lambda g: -(g["pct"] or 0))
    up = sum(1 for s in stocks if s["last"] > 0)
    down = sum(1 for s in stocks if s["last"] < 0)
    return {"ok": True, "session": session.isoformat(), "prev_session": prev_date.isoformat(),
            "times": times, "as_of": times[-1] if times else "",
            "up": up, "down": down, "flat": len(stocks) - up - down,
            "top": TOP_TILES, "sectors": sector_rows, "stocks": stocks}


def fetch_closes(symbols: list):
    """(closes, volumes): 5-minute bars for the last few sessions, one batched Yahoo call. period=5d so
    a Monday or the day after a holiday still has a previous session to measure against."""
    import yfinance as yf
    tickers = [s if s.endswith(".NS") else s + ".NS" for s in symbols]
    df = yf.download(tickers, period="5d", interval="5m", group_by="column", threads=True,
                     progress=False, auto_adjust=False)
    close = df["Close"] if "Close" in df else None
    volume = df["Volume"] if "Volume" in df else None
    del df
    return close, volume


def market_open_now(now: Optional[datetime] = None) -> bool:
    now = (now or datetime.now(IST)).astimezone(IST)
    if now.weekday() >= 5:
        return False
    minutes = now.hour * 60 + now.minute
    return 9 * 60 + 10 <= minutes <= 15 * 60 + 40


class MarketFlowCache:
    """Built in the background, and ONLY while someone is looking.

    The first request starts a refresher thread; it rebuilds every 5 minutes while the market is open
    (hourly when it is shut) and stops by itself once nobody has asked for 20 minutes -- so a page
    nobody opens costs this 458MB box nothing. Requests never wait on Yahoo: they get the last good
    payload, or a 'loading' answer the page retries."""

    def __init__(self, build: Optional[Callable[[], dict]] = None,
                 open_interval: float = 300.0, closed_interval: float = 3600.0, idle_stop: float = 1200.0):
        self._build = build or self._default_build
        self.open_interval, self.closed_interval, self.idle_stop = open_interval, closed_interval, idle_stop
        self._lock = threading.Lock()
        self._payload: Optional[dict] = None
        self._built_at = 0.0
        self._last_request = 0.0
        self._running = False
        self._error = ""

    @staticmethod
    def _default_build() -> dict:
        from research_lab.performance_analyst import load_sector_map
        from swing_research.universe import get_swing_universe
        close, volume = fetch_closes(get_swing_universe())
        return build_flow(close, load_sector_map(), volume)

    def _refresh_once(self) -> None:
        try:
            payload = self._build()
            with self._lock:
                if payload.get("ok"):
                    self._payload, self._error = payload, ""
                else:
                    self._error = payload.get("error", "unknown")
                self._built_at = time.time()
        except Exception as e:                     # Yahoo down, a bad symbol, anything: keep the last good one
            with self._lock:
                self._error = f"{type(e).__name__}: {e}"
                self._built_at = time.time()

    def _loop(self) -> None:
        while True:
            self._refresh_once()
            interval = self.open_interval if market_open_now() else self.closed_interval
            deadline = time.time() + interval
            while time.time() < deadline:
                time.sleep(5)
                with self._lock:
                    if time.time() - self._last_request > self.idle_stop:
                        self._running = False
                        return

    def get(self) -> dict:
        with self._lock:
            self._last_request = time.time()
            if not self._running:
                self._running = True
                threading.Thread(target=self._loop, daemon=True, name="market-flow").start()
            if self._payload is None:
                return {"ok": False, "loading": not self._error, "error": self._error}
            return {**self._payload, "built_at": datetime.fromtimestamp(self._built_at, IST).strftime("%H:%M"),
                    "stale_error": self._error, "market_open": market_open_now()}
