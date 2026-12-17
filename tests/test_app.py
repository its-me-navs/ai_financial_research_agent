import json
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd

from backend.agents import stock_agent as agent
from backend.tools import stock_tools as tools
from charts import comparison_chart, price_chart


def frame(closes):
    index = pd.bdate_range("2026-01-01", periods=len(closes), tz="Asia/Kolkata")
    close = pd.Series(closes, index=index, dtype=float)
    return pd.DataFrame({"Open": close, "High": close + 1, "Low": close - 1,
                         "Close": close, "Volume": 1000})


def test_ticker_resolution():
    assert tools.resolve_ticker("hdfc  life") == "HDFCLIFE.NS"
    assert tools.resolve_ticker("Bajaj Auto") == "BAJAJ-AUTO.NS"
    assert tools.candidates("TATASTEEL") == ["TATASTEEL.NS", "TATASTEEL"]
    assert tools.candidates("^NSEI") == ["^NSEI"]


def test_stats():
    stats = tools.compute_stats(frame([100, 120, 90, 110]))
    assert stats["return_pct"] == 10.0
    assert stats["max_drawdown_pct"] == -25.0
    assert stats["sma_20"] is None
    json.dumps(stats, allow_nan=False)


def test_rsi_limits():
    assert tools.rsi(pd.Series(np.arange(1.0, 40))).iloc[-1] == 100
    assert tools.rsi(pd.Series(np.arange(40.0, 1, -1))).iloc[-1] == 0


def test_tool_errors_are_returned():
    assert "error" in agent.execute_tool("nope", "{}")
    assert "error" in agent.execute_tool("get_stock_price", "not json")


def test_trim_history_starts_at_user():
    history = [{"role": r} for r in ["user", "assistant", "tool", "assistant"] * 10]
    trimmed = agent.trim_history(history, turns=2)
    assert len(trimmed) == 8 and trimmed[0]["role"] == "user"


class FakeClient:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.chat = NS(completions=NS(create=lambda **_: NS(choices=[NS(message=next(self.replies))])))


def test_agent_collects_tickers(monkeypatch):
    monkeypatch.setitem(agent.TOOL_MAP, "get_stock_price", lambda ticker: {"ticker": ticker})
    calls = [NS(id=str(i), function=NS(name="get_stock_price", arguments=json.dumps({"ticker": t})))
             for i, t in enumerate(["TCS.NS", "INFY.NS"])]
    client = FakeClient([NS(content=None, tool_calls=calls), NS(content="done", tool_calls=None)])
    result = agent.run_agent("compare", client=client)
    assert result["tickers"] == ["TCS.NS", "INFY.NS"]
    assert result["answer"] == "done"


def test_charts_build():
    data = frame(range(100, 180))
    assert len(price_chart(data, "X").data) == 5
    assert len(comparison_chart({"A": data, "B": data.iloc[10:]}).data) == 2

def test_malformed_tool_call_is_retried():
    import httpx
    from openai import BadRequestError

    calls = []

    def create(**_):
        calls.append(1)
        if len(calls) == 1:
            raise BadRequestError(
                "output_parse_failed",
                body=None,
                response=httpx.Response(400, request=httpx.Request("POST", "http://x")),
            )
        return NS(choices=[NS(message=NS(content="ok", tool_calls=None))])

    client = NS(chat=NS(completions=NS(create=create)))
    assert agent.run_agent("hi", client=client)["answer"] == "ok"
