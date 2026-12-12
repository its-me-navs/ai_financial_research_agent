"""Market data tools. Every number the model quotes is computed here, not by the model."""
import math
import time
from functools import wraps

import pandas as pd
import yfinance as yf

from configs.settings import INDIAN_STOCKS

PERIODS = ["1mo", "3mo", "6mo", "1y", "2y", "5y"]


def resolve_ticker(name: str) -> str:
    """Map a company name or bare symbol to a Yahoo Finance symbol."""
    key = " ".join(name.upper().split())
    return INDIAN_STOCKS.get(key, key.replace(" ", ""))


def candidates(name: str) -> list[str]:
    """Symbols to try, in order. A bare unknown symbol is tried on NSE first."""
    symbol = resolve_ticker(name)
    if "." in symbol or symbol.startswith("^"):
        return [symbol]
    return [f"{symbol}.NS", symbol]


def ttl_cache(seconds: int):
    def decorator(fn):
        store = {}

        @wraps(fn)
        def wrapper(*args):
            hit = store.get(args)
            if hit and time.monotonic() - hit[0] < seconds:
                return hit[1]
            value = fn(*args)
            store[args] = (time.monotonic(), value)
            return value

        wrapper.cache_clear = store.clear
        return wrapper

    return decorator


@ttl_cache(300)
def get_history(name: str, period: str = "1y") -> tuple[str, pd.DataFrame]:
    """Return (symbol, OHLCV frame). Raises ValueError if nothing is found."""
    for symbol in candidates(name):
        frame = yf.Ticker(symbol).history(period=period)
        frame = frame.dropna(subset=["Close"]) if not frame.empty else frame
        if not frame.empty:
            return symbol, frame
    raise ValueError(f"No market data found for '{name}'")


@ttl_cache(300)
def get_info(symbol: str) -> dict:
    return yf.Ticker(symbol).info or {}


def rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """Relative Strength Index with Wilder smoothing."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / window, min_periods=window, adjust=False).mean()
    return 100 - 100 / (1 + gain / loss)


def _num(value, digits: int = 2):
    """JSON-safe rounded float, or None when the value is missing."""
    if value is None or not math.isfinite(float(value)):
        return None
    return round(float(value), digits)


def compute_stats(frame: pd.DataFrame) -> dict:
    close = frame["Close"]
    daily = close.pct_change().dropna()
    return {
        "start_date": str(close.index[0].date()),
        "end_date": str(close.index[-1].date()),
        "start_close": _num(close.iloc[0]),
        "last_close": _num(close.iloc[-1]),
        "return_pct": _num((close.iloc[-1] / close.iloc[0] - 1) * 100),
        "period_high": _num(frame["High"].max()),
        "period_low": _num(frame["Low"].min()),
        "annualised_volatility_pct": _num(daily.std() * math.sqrt(252) * 100),
        "max_drawdown_pct": _num((close / close.cummax() - 1).min() * 100),
        "sma_20": _num(close.rolling(20).mean().iloc[-1]),
        "sma_50": _num(close.rolling(50).mean().iloc[-1]),
        "rsi_14": _num(rsi(close).iloc[-1]),
    }


def get_stock_price(ticker: str) -> dict:
    """Latest price, day change and key levels."""
    symbol, frame = get_history(ticker, "1y")
    info = get_info(symbol)
    close = frame["Close"]
    current = info.get("currentPrice") or info.get("regularMarketPrice") or float(close.iloc[-1])
    previous = info.get("previousClose") or (float(close.iloc[-2]) if len(close) > 1 else None)
    return {
        "ticker": symbol,
        "name": info.get("longName", symbol),
        "current_price": _num(current),
        "previous_close": _num(previous),
        "change": _num(current - previous) if previous else None,
        "change_percent": _num((current / previous - 1) * 100) if previous else None,
        "market_cap": info.get("marketCap"),
        "volume": info.get("volume"),
        "52w_high": _num(info.get("fiftyTwoWeekHigh")),
        "52w_low": _num(info.get("fiftyTwoWeekLow")),
        "currency": info.get("currency", "INR"),
    }


def analyze_performance(ticker: str, period: str = "6mo") -> dict:
    """Return, risk and technical indicators over a period (summary only, no raw rows)."""
    symbol, frame = get_history(ticker, period)
    return {"ticker": symbol, "period": period, **compute_stats(frame)}


def get_company_info(ticker: str) -> dict:
    """Fundamentals and business description."""
    symbol, _ = get_history(ticker, "1mo")
    info = get_info(symbol)
    roe = info.get("returnOnEquity")
    return {
        "ticker": symbol,
        "name": info.get("longName", symbol),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "description": (info.get("longBusinessSummary") or "")[:600],
        "pe_ratio": _num(info.get("trailingPE")),
        "pb_ratio": _num(info.get("priceToBook")),
        "dividend_yield_percent": _num(info.get("dividendYield")),
        "roe_percent": _num(roe * 100) if roe is not None else None,
        "revenue": info.get("totalRevenue"),
        "currency": info.get("financialCurrency"),
    }
