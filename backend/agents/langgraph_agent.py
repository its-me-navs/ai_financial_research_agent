"""The same stock agent as stock_agent.py, built as a LangGraph graph.

    START -> agent -> (tool calls?) -> tools -> agent ... -> END

The model node and the tool node are separate, and the step limit is the graph's recursion limit.
"""
import json
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_google_genai.chat_models import ChatGoogleGenerativeAIError
from langgraph.errors import GraphRecursionError
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from backend.agents.stock_agent import MAX_STEPS, MAX_TURNS, SYSTEM_PROMPT, execute_tool
from configs.settings import GEMINI_MODEL

Period = Literal["1mo", "3mo", "6mo", "1y", "2y", "5y"]


def _call(name: str, **arguments) -> dict:
    # Goes through execute_tool, so failures come back as data and evals can swap the tools.
    return execute_tool(name, json.dumps(arguments))


@tool
def get_stock_price(ticker: str) -> dict:
    """Latest price, day change, market cap and 52-week range. ticker: company name or symbol."""
    return _call("get_stock_price", ticker=ticker)


@tool
def analyze_performance(ticker: str, period: Period = "6mo") -> dict:
    """Return, volatility, max drawdown, moving averages and RSI over a period."""
    return _call("analyze_performance", ticker=ticker, period=period)


@tool
def get_company_info(ticker: str) -> dict:
    """Sector, business summary and fundamentals such as P/E and ROE."""
    return _call("get_company_info", ticker=ticker)


TOOLS = [get_stock_price, analyze_performance, get_company_info]


def build_graph(model=None):
    """Compile the agent graph. `model` can be any chat model, which keeps tests offline."""
    model = (model or ChatGoogleGenerativeAI(model=GEMINI_MODEL)).bind_tools(TOOLS)

    # Retry on malformed tool calls / transient 400 errors
    model = model.with_retry(
        retry_if_exception_type=(ChatGoogleGenerativeAIError,),
        stop_after_attempt=3,
    )

    def call_model(state: MessagesState) -> dict:
        return {"messages": [model.invoke([SystemMessage(SYSTEM_PROMPT)] + state["messages"])]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition)
    graph.add_edge("tools", "agent")
    return graph.compile()


def _chat_only(history: list) -> list:
    """Keep plain user and assistant turns, so history from the manual agent also works."""
    keep = [m for m in history if m["role"] in ("user", "assistant")
            and isinstance(m.get("content"), str) and m["content"] and not m.get("tool_calls")]
    return keep[-2 * MAX_TURNS:]


def run_agent(user_message: str, history: list | None = None, model=None) -> dict:
    """Same contract as stock_agent.run_agent: {answer, history, tickers, steps}."""
    history = _chat_only(history or [])
    start = len(history) + 1  # messages before this point are input, not new output
    try:
        state = build_graph(model).invoke(
            {"messages": history + [HumanMessage(user_message)]},
            {"recursion_limit": 2 * MAX_STEPS + 1},  # each round is two graph steps
        )
    except GraphRecursionError:
        answer = "That needed too many data lookups. Try asking about fewer companies at once."
        return {"answer": answer, "tickers": [], "steps": [],
                "history": history + [{"role": "user", "content": user_message},
                                      {"role": "assistant", "content": answer}]}

    new = state["messages"][start:]
    steps = [{"tool": c["name"], "arguments": json.dumps(c["args"])}
             for m in new for c in getattr(m, "tool_calls", None) or []]
    tickers = []
    for m in new:
        if isinstance(m, ToolMessage):
            try:
                symbol = json.loads(m.content).get("ticker")
            except (TypeError, ValueError, AttributeError):
                continue
            if symbol and symbol not in tickers:
                tickers.append(symbol)
    last = state["messages"][-1].text  # works for both plain strings and content blocks
    answer = last if last.strip() else "I could not produce an answer. Please rephrase."
    return {"answer": answer, "tickers": tickers, "steps": steps,
            "history": history + [{"role": "user", "content": user_message},
                                  {"role": "assistant", "content": answer}]}