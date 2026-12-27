"""Morning message. `python -m notifier.run --dry-run` prints it using sample holdings."""
import argparse
import datetime as dt
import json
import logging
import os
import urllib.parse
import urllib.request

import yfinance as yf
from dotenv import load_dotenv

from configs.settings import GEMINI_MODEL
from evals.grounding import unsupported_numbers
from notifier.screen import industry_weights, parse_holdings, screen
from notifier.universe import NAMES, SECTOR_OF
from notifier.news import news_lines

SAMPLE = "symbol,quantity,avg_price\nTCS,2,3500\nITC,10,420\n"

def fetch_closes(symbols, batch: int = 100) -> dict:
    """Download in batches. Stale, delisted or failed symbols are left out."""
    symbols, closes = sorted(symbols), {}
    for i in range(0, len(symbols), batch):
        try:
            table = yf.download(symbols[i:i + batch], period="2y", auto_adjust=True,
                                progress=False, multi_level_index=True)["Close"]
        except Exception as exc:
            print(f"A price batch failed: {type(exc).__name__}")
            continue
        for symbol in table.columns:
            series = table[symbol].dropna()
            if len(series) and (dt.date.today() - series.index[-1].date()).days <= 7:
                closes[symbol] = series
    return closes


def describe(pick: dict) -> str:
    held = "you own it" if pick["owned"] else "new to you"
    share = "" if pick["new_sector"] else f" You hold {pick['sector_share']}% in this industry."
    return (f"{pick['symbol']} (₹{pick['price']:,.2f}, {held})\n"
            f"{pick['sector']}.{share} {pick['above_200dma_pct']}% above its 200-day average, "
            f"RSI {pick['rsi']}.")

def has_llm_key() -> bool:
    return bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))

def ask_llm(system: str, user: str) -> str:
    """One model call that returns text."""
    from google import genai
    from google.genai import types

    client = genai.Client()  # keep a reference, or the connection is closed mid-request
    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=user,
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",  # the news step expects JSON back
        ),
    )
    return response.text

def explain(picks: list) -> str | None:
    """Optional plain-English note. Dropped if it invents numbers or the call fails."""
    if not picks or not has_llm_key():
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client()  # Automatically reads GEMINI_API_KEY from environment
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=json.dumps(picks),
            config=types.GenerateContentConfig(
                system_instruction=(
                    "In at most 50 words, tell a beginner what these two lists mean: 'Similar' stocks are in "
                    "industries they already own, 'To diversify' stocks are in industries they don't. Say each "
                    "stock trades just above its 200-day average, a common trend filter. There is no table. "
                    "No advice, no predictions, no numbers."
                )
            ),
        )
        reply = response.text
    except Exception as exc:
        print(f"Explanation skipped: {type(exc).__name__}")
        return None
    if not reply or unsupported_numbers(reply, picks):
        return None
    return reply.strip()


def build_message(picks: list, note: str | None = None, weights: dict | None = None,
                  news: dict | None = None) -> str:
    if not picks:
        return "Morning check: nothing passes your rules today."
    parts = []
    if weights:
        split = ", ".join(f"{name} {share:.0%}" for name, share in list(weights.items())[:5])
        parts.append(f"Your money by industry: {split}")
    for title, new in (("Similar to what you own:", False), ("To diversify:", True)):
        group = [p for p in picks if p["new_sector"] is new]
        if group:
            parts.append(title)
            parts += [f"{i}. {describe(p)}" + (f"\n{news[p['symbol']]}" if news and p["symbol"] in news else "")
                      for i, p in enumerate(group, 1)]
    if note:
        parts.append(note)
    parts.append("Based on past prices. A shortlist to research, not advice. No orders are placed.")
    return "\n\n".join(parts)


def send_telegram(text: str):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    body = urllib.parse.urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text[:4000],
                                   "disable_web_page_preview": "true"}).encode()
    try:
        urllib.request.urlopen(url, data=body, timeout=30)
    except Exception as exc:
        # Never echo the URL: it contains the bot token and CI logs are public.
        raise SystemExit(f"Telegram send failed: {type(exc).__name__}") from None


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="sample holdings, print only")
    args = parser.parse_args()
    logging.getLogger("yfinance").setLevel(logging.CRITICAL)  # keeps symbols out of logs

    text = SAMPLE if args.dry_run else os.getenv("HOLDINGS", "")
    if not text.strip():
        raise SystemExit("HOLDINGS is not set")
    try:
        holdings = parse_holdings(text)
    except Exception:
        raise SystemExit("HOLDINGS is malformed. Expected: symbol,quantity,avg_price") from None

    closes = fetch_closes(set(SECTOR_OF) | set(holdings))
    if len(closes) < len(SECTOR_OF) * 0.8:
        raise SystemExit("Too much price data is missing, so nothing was sent")
    picks = screen(holdings, closes, SECTOR_OF)
    news = news_lines(picks, ask_llm if has_llm_key() else None, NAMES)
    message = build_message(picks, explain(picks), industry_weights(holdings, closes, SECTOR_OF), news)
    if args.dry_run:
        print(message)
    else:
        send_telegram(message)
        print("Sent")


if __name__ == "__main__":
    main()
