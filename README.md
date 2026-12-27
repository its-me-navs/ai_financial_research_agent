# AI Financial Research Agent

A tool-calling and conversational agent for real-time Indian stock market research built with LangGraph, powered by [model]…powered by **Groq (gpt-oss-120b)**, **yfinance** for live market data, and an interactive **Streamlit** UI with **Plotly** charts.

🔗 **Live Demo:** https://its-me-navs-ai-financial-research-agent-app-mffxih.streamlit.app/

---

## Features

- Chat research agent with tool calling: price, performance and company fundamentals
- Return, volatility, max drawdown, SMA and RSI computed in Python, not by the LLM
- Candlestick, volume and RSI charts; rebased comparison chart for multiple stocks
- Dashboard view with key metrics and CSV download, no LLM key needed
- NSE names and symbols resolved automatically

## Screenshots

| Chat Interface | Stock Chart |
|---|---|
| ![Chat demo](pics/chat_interface.png) | ![Chart demo](pics/stock_chart.png) |

---

## Tech Stack

- LLM: Groq API, `openai/gpt-oss-120b` by default (set `GROQ_MODEL` to change)
- UI: Streamlit and Plotly
- Data: yfinance
- Tests: pytest

## Project Structure

```
app.py                        # Streamlit UI (chat and dashboard)
charts.py                     # Plotly figures
backend/agents/stock_agent.py # Agent loop
backend/tools/stock_tools.py  # Market data and indicators
configs/settings.py           # Model and ticker mappings
tests/test_app.py             # Offline tests
```

## How It Works

1. The question goes to the model along with three tools: `get_stock_price`, `analyze_performance`, `get_company_info`
2. The model calls them as needed (up to 6 rounds)
3. Tools return computed summaries, and the model writes the answer from those
4. The app charts exactly the stocks the tools looked up

Run tests with `pip install pytest && python -m pytest`.

## Getting Started

### 1. Clone the repository
```bash
git clone https://github.com/its-me-navs/AI_Financial_Research_Agent.git
cd AI_Financial_Research_Agent
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Set up environment variables
Create a `.env` file in the root directory:
```
GROQ_API_KEY=your_groq_api_key_here
```

### 4. Run the app
```bash
streamlit run app.py
```

---

## Example Queries

- "What is Reliance's current stock price?"
- "Compare TCS and Infosys"
- "Show HDFC Bank's last month performance"
- "Tell me about Wipro as a company"
- "What's the PE ratio of ICICI Bank?"

---

## Future Improvements

- News sentiment for queried stocks
- Portfolio and watchlist tracking
- Evaluation set for tool selection and numeric accuracy


## Morning notification

A weekday GitHub Actions job screens a large-cap watchlist and sends up to 3 stocks to Telegram.
It is a fixed pipeline, not an agent, and it has no access to any broker account.

Rules: above the 200-day average, RSI below 70, not already over 25% of your holdings,
one per sector, unowned sectors first.

1. Create a bot with @BotFather, message it once, and read your chat id from
   `https://api.telegram.org/bot<TOKEN>/getUpdates`.
2. Add repository secrets `HOLDINGS`, `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`, `GROQ_API_KEY`.
   `HOLDINGS` is CSV text with the header `symbol,quantity,avg_price`.
3. Run the "Morning stock check" workflow manually once from the Actions tab.

```
python -m notifier.run --dry-run   # sample holdings, prints the message
python -m notifier.backtest        # rules vs Nifty 50
python -m evals.run --limit 5      # agent evaluation
```
