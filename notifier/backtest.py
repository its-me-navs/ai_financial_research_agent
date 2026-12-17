"""Monthly backtest of the trend and RSI rules against the Nifty 50: python -m notifier.backtest"""
import pandas as pd
import yfinance as yf

from backend.tools.stock_tools import rsi
from notifier.screen import MAX_PICKS, MAX_RSI, MAX_VOLATILITY
from notifier.universe import SECTOR_OF

COST = 0.002  # assumed cost per unit of turnover

def backtest(prices: pd.DataFrame, benchmark: pd.Series) -> dict:
    """Each month-end, hold the picks equally for the next month. No look-ahead."""
    average = prices.rolling(200).mean()
    strength = prices.apply(rsi)
    distance = prices / average - 1
    swing = prices.pct_change(fill_method=None).rolling(252, min_periods=100).std() * 252 ** 0.5
    month_ends = prices.groupby(prices.index.to_period("M")).tail(1).index
    month_ends = [d for d in month_ends if average.loc[d].notna().any()]
    strategy, index, held = 1.0, 1.0, {}
    for start, end in zip(month_ends, month_ends[1:]):
        eligible = distance.loc[start][(distance.loc[start] > 0) & (strength.loc[start] < MAX_RSI) & (swing.loc[start] <= MAX_VOLATILITY)]
        picks, used = [], set()
        for symbol in eligible.sort_values().index:
            if SECTOR_OF.get(symbol, symbol) not in used and len(picks) < MAX_PICKS:
                picks.append(symbol)
                used.add(SECTOR_OF.get(symbol, symbol))
        target = {s: 1 / len(picks) for s in picks}
        turnover = sum(abs(target.get(s, 0) - held.get(s, 0)) for s in set(target) | set(held))
        gain = sum(w * (prices.at[end, s] / prices.at[start, s] - 1) for s, w in target.items())
        strategy *= (1 + gain) * (1 - COST * turnover)
        index *= benchmark.loc[:end].iloc[-1] / benchmark.loc[:start].iloc[-1]
        held = target
    return {"months": len(month_ends) - 1,
            "strategy_return_pct": round((strategy - 1) * 100, 1),
            "nifty_return_pct": round((index - 1) * 100, 1)}


def main():
    table = yf.download(list(SECTOR_OF) + ["^NSEI"], period="5y", auto_adjust=True, progress=False)["Close"]
    benchmark = table.pop("^NSEI").dropna()
    print(backtest(table.dropna(axis=1, how="all").sort_index().ffill(), benchmark))
    print("Caveats: today's watchlist applied to the past flatters results (survivorship bias); "
          "it ignores your holdings, taxes and dividend differences with the index.")


if __name__ == "__main__":
    main()
