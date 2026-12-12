"""Plotly figures used by the Streamlit app."""
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from backend.tools.stock_tools import rsi

UP, DOWN = "#26a69a", "#ef5350"


def price_chart(frame, symbol: str) -> go.Figure:
    """Candlesticks with moving averages, volume and RSI."""
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, row_heights=[0.6, 0.2, 0.2],
                        vertical_spacing=0.03)
    fig.add_trace(go.Candlestick(
        x=frame.index, open=frame["Open"], high=frame["High"], low=frame["Low"], close=frame["Close"],
        name=symbol, increasing_line_color=UP, decreasing_line_color=DOWN), row=1, col=1)
    for window in (20, 50):
        fig.add_trace(go.Scatter(x=frame.index, y=frame["Close"].rolling(window).mean(),
                                 name=f"SMA {window}", line=dict(width=1.5)), row=1, col=1)
    colors = [UP if c >= o else DOWN for o, c in zip(frame["Open"], frame["Close"])]
    fig.add_trace(go.Bar(x=frame.index, y=frame["Volume"], marker_color=colors, name="Volume",
                         showlegend=False), row=2, col=1)
    fig.add_trace(go.Scatter(x=frame.index, y=rsi(frame["Close"]), name="RSI 14", showlegend=False),
                  row=3, col=1)
    for level in (30, 70):
        fig.add_hline(y=level, line_dash="dot", line_width=1, row=3, col=1)
    fig.update_yaxes(title_text="Price", row=1, col=1)
    fig.update_yaxes(title_text="Volume", row=2, col=1)
    fig.update_yaxes(title_text="RSI", range=[0, 100], row=3, col=1)
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
    fig.update_layout(height=600, xaxis_rangeslider_visible=False, hovermode="x unified",
                      margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=1.05))
    return fig


def comparison_chart(frames: dict) -> go.Figure:
    """Rebase every stock to 100 so different price levels are comparable."""
    fig = go.Figure()
    closes = {symbol: frame["Close"] for symbol, frame in frames.items()}
    start = max(series.index[0].date() for series in closes.values())
    for symbol, series in closes.items():
        series = series[series.index.date >= start]
        fig.add_trace(go.Scatter(x=series.index.date, y=series / series.iloc[0] * 100, name=symbol))
    fig.update_layout(height=400, hovermode="x unified", yaxis_title="Rebased to 100",
                      margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h", y=1.1))
    return fig
