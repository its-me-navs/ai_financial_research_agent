"""Holdings parsing and the screening rules. Pure functions, no network."""
import csv
import io

from backend.tools.stock_tools import rsi

MAX_WEIGHT = 0.25
MAX_RSI = 70
MAX_PICKS = 3


def parse_holdings(text: str) -> dict:
    """Parse 'symbol,quantity,avg_price' CSV into {SYMBOL.NS: quantity}."""
    holdings = {}
    for row in csv.DictReader(io.StringIO(text.strip())):
        symbol = row["symbol"].strip().upper()
        if not symbol.endswith((".NS", ".BO")):
            symbol += ".NS"
        holdings[symbol] = holdings.get(symbol, 0) + float(row["quantity"])
    return holdings


def screen(holdings: dict, closes: dict, sectors: dict) -> list[dict]:
    """Pick up to MAX_PICKS stocks. `closes` maps symbol to a Series of daily closes."""
    missing = [s for s in holdings if s not in closes]
    if missing:
        # Weights would be wrong without every holding priced, so fail loudly.
        raise ValueError(f"{len(missing)} holding(s) have no price data")
    values = {s: q * float(closes[s].iloc[-1]) for s, q in holdings.items()}
    total = sum(values.values())
    owned_sectors = {sectors.get(s) for s in holdings}

    passed = []
    for symbol, close in closes.items():
        if symbol not in sectors or len(close) < 200:
            continue
        last = float(close.iloc[-1])
        average = float(close.rolling(200).mean().iloc[-1])
        strength = float(rsi(close).iloc[-1])
        weight = values.get(symbol, 0) / total if total else 0
        if last <= average or strength >= MAX_RSI or weight > MAX_WEIGHT:
            continue
        passed.append({
            "symbol": symbol.removesuffix(".NS"),
            "sector": sectors[symbol],
            "new_sector": sectors[symbol] not in owned_sectors,
            "owned": symbol in holdings,
            "price": round(last, 2),
            "above_200dma_pct": round((last / average - 1) * 100, 1),
            "rsi": round(strength),
        })
    # New sectors first, then the ones least stretched above their average.
    passed.sort(key=lambda p: (not p["new_sector"], p["above_200dma_pct"]))
    picks, used = [], set()
    for pick in passed:
        if pick["sector"] not in used:
            picks.append(pick)
            used.add(pick["sector"])
    return picks[:MAX_PICKS]
