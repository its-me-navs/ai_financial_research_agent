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

from configs.settings import GROQ_MODEL
from evals.grounding import unsupported_numbers
from notifier.screen import parse_holdings, screen
from notifier.universe import SECTOR_OF

SAMPLE = "symbol,quantity,avg_price\nTCS,2,3500\nITC,10,420\n"


def fetch_closes(symbols) -> dict:
    closes = {}
    for symbol in symbols:
        try:
            frame = yf.Ticker(symbol).history(period="2y")
            series = frame["Close"].dropna()
        except Exception:
            continue
        # Ignore stale or delisted symbols.
        if len(series) and (dt.date.today() - series.index[-1].date()).days <= 7:
            closes[symbol] = series
    return closes


def describe(pick: dict) -> str:
    held = "you own it" if pick["owned"] else "new to you"
    new = ", a sector you don't hold" if pick["new_sector"] else ""
    return (f"{pick['symbol']} (₹{pick['price']:,.2f}, {held})\n"
            f"{pick['sector']}{new}. {pick['above_200dma_pct']}% above its 200-day average, "
            f"RSI {pick['rsi']}.")


def explain(picks: list) -> str | None:
    """Optional plain-English note. Dropped if it invents numbers or the call fails."""
    if not picks or not os.getenv("GROQ_API_KEY"):
        return None
    try:
        from groq import Groq
        reply = Groq().chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": "Explain to a beginner, in at most 60 words, what these "
                 "screening results mean. Use only the data given. No advice, no predictions."},
                {"role": "user", "content": json.dumps(picks)},
            ],
        ).choices[0].message.content
    except Exception as exc:
        print(f"Explanation skipped: {type(exc).__name__}")
        return None
    if not reply or unsupported_numbers(reply, picks):
        return None
    return reply.strip()


def build_message(picks: list, note: str | None = None) -> str:
    if not picks:
        return "Morning check: nothing passes your rules today."
    parts = ["Stocks that pass your rules today:"]
    parts += [f"{i}. {describe(p)}" for i, p in enumerate(picks, 1)]
    if note:
        parts.append(note)
    parts.append("Based on past prices. A shortlist to research, not advice. No orders are placed.")
    return "\n\n".join(parts)


def send_telegram(text: str):
    url = f"https://api.telegram.org/bot{os.environ['TELEGRAM_TOKEN']}/sendMessage"
    body = urllib.parse.urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"], "text": text}).encode()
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
    message = build_message(picks, explain(picks))
    if args.dry_run:
        print(message)
    else:
        send_telegram(message)
        print("Sent")


if __name__ == "__main__":
    main()
