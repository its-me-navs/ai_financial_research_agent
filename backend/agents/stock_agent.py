"""Tool-calling agent loop on Groq."""
import json
import os

from groq import Groq

from backend.tools.stock_tools import (
    PERIODS,
    analyze_performance,
    get_company_info,
    get_stock_price,
)
from configs.settings import GROQ_MODEL

SYSTEM_PROMPT = """You are a research assistant for Indian (NSE/BSE) and global stocks.
Fetch data with the tools before quoting any number, and never calculate or recall figures yourself.
For comparisons, call the tools once for each company.
Say when a value is missing. Use ₹ for INR and $ for USD.
Keep answers short; use a table when comparing. Describe what the data shows, and do not
tell the user to buy, sell or hold."""

MAX_STEPS = 6
MAX_TURNS = 6


def _tool(name: str, description: str, extra: dict | None = None) -> dict:
    properties = {"ticker": {"type": "string", "description": "Company name or symbol, e.g. TCS, INFY.NS, AAPL"}}
    properties.update(extra or {})
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {"type": "object", "properties": properties, "required": ["ticker"]},
        },
    }


TOOLS = [
    _tool("get_stock_price", "Latest price, day change, market cap and 52-week range."),
    _tool(
        "analyze_performance",
        "Return, volatility, max drawdown, moving averages and RSI over a period.",
        {"period": {"type": "string", "enum": PERIODS}},
    ),
    _tool("get_company_info", "Sector, business summary and fundamentals such as P/E and ROE."),
]

TOOL_MAP = {
    "get_stock_price": get_stock_price,
    "analyze_performance": analyze_performance,
    "get_company_info": get_company_info,
}


def execute_tool(name: str, arguments: str) -> dict:
    """Run one tool call. Failures go back to the model as data instead of crashing the app."""
    try:
        return TOOL_MAP[name](**json.loads(arguments or "{}"))
    except Exception as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}


def trim_history(history: list, turns: int = MAX_TURNS) -> list:
    """Keep the last few user turns, cutting only at a user message so tool pairs stay intact."""
    starts = [i for i, m in enumerate(history) if m["role"] == "user"]
    return history[starts[-turns]:] if len(starts) > turns else history


def run_agent(user_message: str, history: list | None = None, client=None) -> dict:
    """Return {answer, history, tickers, steps}. The caller's history is not mutated."""
    client = client or Groq(api_key=os.getenv("GROQ_API_KEY"))
    history = trim_history((history or []) + [{"role": "user", "content": user_message}])
    tickers, steps = [], []

    for _ in range(MAX_STEPS):
        message = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}] + history,
            tools=TOOLS,
            tool_choice="auto",
        ).choices[0].message

        if not message.tool_calls:
            answer = message.content or "I could not produce an answer. Please rephrase."
            history.append({"role": "assistant", "content": answer})
            return {"answer": answer, "history": history, "tickers": tickers, "steps": steps}

        history.append({
            "role": "assistant",
            "content": message.content or "",
            "tool_calls": [
                {"id": c.id, "type": "function",
                 "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in message.tool_calls
            ],
        })
        for call in message.tool_calls:
            result = execute_tool(call.function.name, call.function.arguments)
            steps.append({"tool": call.function.name, "arguments": call.function.arguments})
            symbol = result.get("ticker")
            if symbol and symbol not in tickers:
                tickers.append(symbol)
            history.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})

    answer = "That needed too many data lookups. Try asking about fewer companies at once."
    history.append({"role": "assistant", "content": answer})
    return {"answer": answer, "history": history, "tickers": tickers, "steps": steps}
