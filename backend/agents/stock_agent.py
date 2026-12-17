"""Tool-calling agent loop on Groq."""
import json
import os

from openai import BadRequestError, OpenAI

from backend.tools.stock_tools import (
    PERIODS,
    analyze_performance,
    get_company_info,
    get_stock_price,
)
from configs.settings import GEMINI_MODEL

SYSTEM_PROMPT = """You are a research assistant for Indian (NSE/BSE) and global stocks.
Fetch data with the tools before quoting any number, and never calculate or recall figures yourself.
For comparisons, call the tools once for each company.
Indices such as Sensex and Nifty are available through the tools. Look them up and never say you
cannot fetch data without calling a tool first. Data can be a few minutes old; say so if asked "right now".
Quote only values the tools return. Do not compute ratios, percentages or differences, and do not
compare with averages or benchmarks you were not given.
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

def _complete(client, history: list, attempts: int = 3):
    """Call the model. Retries when it emits a malformed tool call (400 BadRequestError)."""
    for attempt in range(attempts):
        try:
            return client.chat.completions.create(
                model=GEMINI_MODEL,
                messages=[{"role": "system", "content": SYSTEM_PROMPT}] + history,
                tools=TOOLS,
                tool_choice="auto",
            ).choices[0].message
        except BadRequestError:
            if attempt == attempts - 1:
                raise

def run_agent(user_message: str, history: list | None = None, client=None) -> dict:
    """Return {answer, history, tickers, steps}. The caller's history is not mutated."""
    client = client or OpenAI(
        api_key=os.getenv("GEMINI_API_KEY"),
        base_url="https://googleapis.com",
    )
    history = trim_history((history or []) + [{"role": "user", "content": user_message}])
    tickers, steps = [], []

    for _ in range(MAX_STEPS):
        message = _complete(client, history)  # <-- Uses _complete() now!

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
