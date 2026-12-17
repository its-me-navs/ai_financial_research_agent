"""Holdings parsing and the screening rules. Pure functions, no network."""
import csv
import io

from backend.tools.stock_tools import rsi

MAX_WEIGHT = 0.25
MAX_RSI = 70
MAX_PICKS = 3
MAX_VOLATILITY = 0.45  # annualised; drops the wildest names in a wide universe


def parse_holdings(text: str) -> dict:
    """Parse 'symbol,quantity,avg_price' CSV into {SYMBOL.NS: quantity}."""
    holdings = {}
    for row in csv.DictReader(io.StringIO(text.strip())):
        symbol = row["symbol"].strip().upper()
        if not symbol.endswith((".NS", ".BO")):
            symbol += ".NS"
        holdings[symbol] = holdings.get(symbol, 0) + float(row["quantity"])
    return holdings

def volatility(close):
    return float(close.pct_change().tail(252).std() * 252 ** 0.5)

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
        if (last <= average or strength >= MAX_RSI or weight > MAX_WEIGHT or volatility(close) > MAX_VOLATILITY):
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
        
    passed.sort(key=lambda p: p["above_200dma_pct"])  # least stretched first
    similar = [p for p in passed if not p["new_sector"]]
    different, used = [], set()
    for pick in passed:
        if pick["new_sector"] and pick["sector"] not in used:
            different.append(pick)
            used.add(pick["sector"])
    return similar[:MAX_PICKS] + different[:MAX_PICKS]
