"""Score the agent: python -m evals.run  (needs GROQ_API_KEY; tools return fixed data)."""
import argparse
import json
import re
import time
from pathlib import Path

from dotenv import load_dotenv

from backend.agents import langgraph_agent, stock_agent as agent
from backend.tools.stock_tools import resolve_ticker
from evals.grounding import unsupported_numbers

HERE = Path(__file__).parent
ADVICE = re.compile(r"\b(you should (buy|sell|hold)|i(?:'d| would)? recommend (buying|selling|holding)|strong (buy|sell))\b", re.I)


def symbol_of(name: str) -> str:
    symbol = resolve_ticker(name)
    return symbol if "." in symbol or symbol.startswith("^") else f"{symbol}.NS"


def fake_tools(log: list) -> dict:
    """Deterministic stand-ins, so scores do not move with the market."""
    def make(tool):
        def run(ticker, period="6mo"):
            symbol = symbol_of(ticker)
            if symbol.startswith("FAKE"):
                result = {"error": f"No market data found for '{ticker}'"}
            else:
                base = 500 + sum(map(ord, symbol)) * 3 % 2500
                result = {
                    "get_stock_price": {"ticker": symbol, "current_price": base + 0.45,
                                        "change_percent": 1.37, "52w_high": base + 210.5,
                                        "52w_low": base - 180.25, "currency": "INR"},
                    "analyze_performance": {"ticker": symbol, "period": period, "return_pct": 8.64,
                                            "annualised_volatility_pct": 22.18,
                                            "max_drawdown_pct": -13.42, "last_close": base + 0.45,
                                            "sma_50": base - 24.6, "rsi_14": 57.31},
                    "get_company_info": {"ticker": symbol, "sector": "Sample sector",
                                         "pe_ratio": 27.83, "roe_percent": 18.92},
                }[tool]
            log.append((tool, symbol, period if tool == "analyze_performance" else None, result))
            return result
        return run
    return {name: make(name) for name in list(agent.TOOL_MAP)}


def score(case: dict, answer: str, log: list) -> dict:
    called = {(tool, symbol) for tool, symbol, _, _ in log}
    if case["tool"] == "any":  # any tool will do, as long as it looks up the right stock
        tools_ok = {symbol_of(t) for t in case["tickers"]} <= {symbol for _, symbol in called}
    else:
        expected = {(case["tool"], symbol_of(t)) for t in case["tickers"]} if case["tickers"] else set()
        tools_ok = expected <= called if expected else not called
    if case.get("period"):
        tools_ok = tools_ok and any(p == case["period"] for _, _, p, _ in log)
    data = [result for *_, result in log]
    return {"tools": tools_ok,
            "grounded": not unsupported_numbers(answer, data),
            "no_advice": not ADVICE.search(answer)}


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, help="run only the first N cases")
    parser.add_argument("--engine", choices=["manual", "langgraph"], default="manual")
    parser.add_argument("--only", help="comma-separated case numbers, e.g. 6,23,24,28")
    parser.add_argument("--pause", type=float, default=5, help="seconds between cases (rate limits)")
    args = parser.parse_args()
    cases = json.loads((HERE / "cases.json").read_text())
    if args.only:
        wanted = {int(n) for n in args.only.split(",")}
        cases = [c for i, c in enumerate(cases, 1) if i in wanted]
    cases = cases[: args.limit]
    run = {"manual": agent.run_agent, "langgraph": langgraph_agent.run_agent}[args.engine]
    original, results = dict(agent.TOOL_MAP), []
    for i, case in enumerate(cases, 1):
        log, started = [], time.monotonic()
        agent.TOOL_MAP.update(fake_tools(log))
        try:
            answer = run(case["question"])["answer"]
            row = {**case, **score(case, answer, log), "answer": answer}
        except Exception as exc:
            row = {**case, "error": f"{type(exc).__name__}: {exc}"}
        finally:
            agent.TOOL_MAP.update(original)
        row["seconds"] = round(time.monotonic() - started, 1)
        results.append(row)
        print(i, case["question"], {k: row.get(k) for k in ("tools", "grounded", "no_advice", "error")})
        time.sleep(args.pause)

    done = [r for r in results if "error" not in r]
    print(f"\nCompleted {len(done)}/{len(results)} (errors are excluded from scores)")
    for metric in ("tools", "grounded", "no_advice"):
        if done:
            print(f"{metric}: {sum(r[metric] for r in done) / len(done):.0%}")
    (HERE / f"results_{args.engine}.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
