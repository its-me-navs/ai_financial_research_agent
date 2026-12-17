import itertools

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from backend.agents import langgraph_agent as lg
from backend.agents import stock_agent as manual


class Scripted(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def tool_call(ticker, call_id="1"):
    return AIMessage(content="", tool_calls=[
        {"name": "get_stock_price", "args": {"ticker": ticker}, "id": call_id}])


def test_graph_calls_tool_then_answers(monkeypatch):
    monkeypatch.setitem(manual.TOOL_MAP, "get_stock_price", lambda ticker: {"ticker": "TCS.NS"})
    model = Scripted(messages=iter([tool_call("TCS"), AIMessage(content="done")]))
    result = lg.run_agent("TCS price?", model=model)
    assert result["answer"] == "done"
    assert result["tickers"] == ["TCS.NS"]
    assert result["steps"] == [{"tool": "get_stock_price", "arguments": '{"ticker": "TCS"}'}]
    assert [m["role"] for m in result["history"]] == ["user", "assistant"]


def test_tool_failure_goes_back_to_model(monkeypatch):
    def broken(ticker):
        raise ValueError("No market data found")
    monkeypatch.setitem(manual.TOOL_MAP, "get_stock_price", broken)
    model = Scripted(messages=iter([tool_call("NOPE"), AIMessage(content="no data")]))
    assert lg.run_agent("NOPE price?", model=model)["answer"] == "no data"


def test_step_limit_stops_the_loop(monkeypatch):
    monkeypatch.setitem(manual.TOOL_MAP, "get_stock_price", lambda ticker: {"ticker": "X.NS"})
    model = Scripted(messages=(tool_call("X", str(i)) for i in itertools.count()))
    assert "too many" in lg.run_agent("loop", model=model)["answer"]


def test_accepts_history_from_manual_agent():
    history = [{"role": "user", "content": "hi"},
               {"role": "assistant", "content": "", "tool_calls": [{"id": "1"}]},
               {"role": "tool", "tool_call_id": "1", "content": "{}"},
               {"role": "assistant", "content": "hello"}]
    result = lg.run_agent("again", history, model=Scripted(messages=iter([AIMessage(content="ok")])))
    assert [m["content"] for m in result["history"]] == ["hi", "hello", "again", "ok"]

def test_langgraph_retries_malformed_tool_call():
    from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError

    class Flaky(Scripted):
        failed: bool = False

        def _generate(self, *args, **kwargs):
            if not self.failed:
                self.failed = True
                raise ChatGoogleGenerativeAIError("output_parse_failed")
            return super()._generate(*args, **kwargs)

    assert lg.run_agent("hi", model=Flaky(messages=iter([AIMessage(content="ok")])))["answer"] == "ok"
