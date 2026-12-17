import os

import streamlit as st

from backend.agents import langgraph_agent, stock_agent
from backend.tools.stock_tools import PERIODS, compute_stats, get_history, get_stock_price
from charts import comparison_chart, price_chart

st.set_page_config(page_title="AI Financial Research Agent", page_icon="📈", layout="wide")

SUGGESTIONS = [
    "Compare TCS and Infosys over the last year",
    "How risky has Reliance been in the last 6 months?",
    "Is HDFC Bank trading above its 50-day average?",
    "Tell me about Wipro as a company",
]


def fmt(value, suffix=""):
    return "n/a" if value is None else f"{value:,.2f}{suffix}"


def show_charts(tickers: list, period: str, key: str):
    """Draw charts for exactly the stocks the agent looked up."""
    frames = {}
    for symbol in tickers[:4]:
        try:
            frames[symbol] = get_history(symbol, period)[1]
        except Exception as exc:
            st.warning(f"Could not chart {symbol}: {exc}")
    if len(frames) > 1:
        st.plotly_chart(comparison_chart(frames), key=f"{key}-cmp")
    elif frames:
        symbol, frame = next(iter(frames.items()))
        st.plotly_chart(price_chart(frame, symbol), key=f"{key}-price")


def chat_tab(period: str, engine: str):
    state = st.session_state
    pending = None
    if not state.messages:
        cols = st.columns(2)
        for i, text in enumerate(SUGGESTIONS):
            if cols[i % 2].button(text, width="stretch"):
                pending = text

    log = st.container()
    prompt = st.chat_input("Ask about any stock...") or pending

    with log:
        for i, msg in enumerate(state.messages):
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                show_charts(msg.get("tickers", []), period, f"m{i}")
        if not prompt:
            return
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            if not os.getenv("GROQ_API_KEY"):
                st.error("GROQ_API_KEY is not set. Add it to .env or to Streamlit secrets.")
                return
            try:
                with st.spinner("Researching..."):
                    run = langgraph_agent.run_agent if engine == "LangGraph" else stock_agent.run_agent
                    result = run(prompt, state.history)
            except Exception as exc:
                st.error(f"The model request failed: {exc}")
                return
    state.history = result["history"]
    state.messages += [
        {"role": "user", "content": prompt},
        {"role": "assistant", "content": result["answer"], "tickers": result["tickers"]},
    ]
    st.rerun()


def dashboard_tab(period: str):
    name = st.text_input("Company or symbol", "RELIANCE")
    if not name.strip():
        return
    try:
        symbol, frame = get_history(name, period)
        quote = get_stock_price(symbol)
    except Exception as exc:
        st.error(f"Could not load '{name}': {exc}")
        return
    stats = compute_stats(frame)
    st.subheader(f"{quote['name']} ({symbol})")
    cols = st.columns(5)
    change = quote["change_percent"]
    cols[0].metric(f"Price ({quote['currency']})", fmt(quote["current_price"]),
                   None if change is None else f"{change:+.2f}%")
    cols[1].metric(f"Return ({period})", fmt(stats["return_pct"], "%"))
    cols[2].metric("Volatility (annual)", fmt(stats["annualised_volatility_pct"], "%"))
    cols[3].metric("Max drawdown", fmt(stats["max_drawdown_pct"], "%"))
    cols[4].metric("RSI (14)", fmt(stats["rsi_14"]))
    st.plotly_chart(price_chart(frame, symbol), key="dashboard-price")
    st.download_button("Download CSV", frame.to_csv(), f"{symbol}_{period}.csv", "text/csv")


st.session_state.setdefault("messages", [])
st.session_state.setdefault("history", [])

with st.sidebar:
    period = st.selectbox("Chart period", PERIODS, index=2)
    engine = st.radio("Agent engine", ["LangGraph", "Manual loop"], help="Same tools and prompt, two implementations")
    if st.button("Clear chat", width="stretch"):
        st.session_state.messages, st.session_state.history = [], []
    st.caption("Data from Yahoo Finance and may be delayed. Not investment advice.")

st.title("📈 AI Financial Research Agent")
st.caption("Indian and global stock research with a tool-calling LLM agent")
view = st.segmented_control("View", ["Chat", "Dashboard"], default="Chat", label_visibility="collapsed")
if view == "Dashboard":
    dashboard_tab(period)
else:
    chat_tab(period, engine)
