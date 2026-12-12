import numpy as np
import pandas as pd

from evals.grounding import unsupported_numbers
from evals.run import score
from notifier.backtest import backtest
from notifier.run import build_message
from notifier.screen import parse_holdings, screen


def trend(start, end, n=260):
    """Rising or falling series with small dips so RSI stays below the cap."""
    wiggle = np.where(np.arange(n) % 2, 3.0, -3.0)
    return pd.Series(np.linspace(start, end, n) + wiggle, index=pd.bdate_range("2025-01-01", periods=n))


SECTORS = {"A.NS": "IT", "B.NS": "Auto", "C.NS": "Pharma"}


def test_parse_holdings_merges_rows():
    assert parse_holdings("symbol,quantity,avg_price\ntcs,1,10\nTCS,2,12") == {"TCS.NS": 3}


def test_screen_applies_rules():
    closes = {"A.NS": trend(100, 130), "B.NS": trend(100, 130), "C.NS": trend(130, 100)}
    picks = screen({"A.NS": 1}, closes, SECTORS)
    # A is the whole portfolio (over the weight cap) and C is in a downtrend.
    assert [p["symbol"] for p in picks] == ["B"]
    assert picks[0]["new_sector"]


def test_grounding():
    data = [{"price": 1234.45, "market_cap": 15_000_000_000}]
    assert unsupported_numbers("It is ₹1,234.45, cap ₹1,500 crore.", data) == []
    assert unsupported_numbers("It is ₹999.", data) == ["999"]


def test_eval_score():
    case = {"tool": "get_stock_price", "tickers": ["TCS"]}
    log = [("get_stock_price", "TCS.NS", None, {"current_price": 3000.5})]
    assert all(score(case, "TCS is ₹3,000.5.", log).values())
    assert not score(case, "You should buy it at ₹3,100.", log)["no_advice"]


def test_backtest_and_empty_message():
    prices = pd.DataFrame({"A.NS": trend(100, 200, 400)})
    result = backtest(prices, trend(100, 110, 400))
    assert result["months"] > 0 and result["strategy_return_pct"] > 0
    assert "nothing passes" in build_message([])
