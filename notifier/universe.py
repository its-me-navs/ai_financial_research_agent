"""Stocks to screen, with sectors.

Uses data/nifty500.csv (the official constituent list) when present, else a small built-in list.
"""
import csv
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "universe.csv"
SECTORS = {
    "Banking": ["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK"],
    "Finance": ["BAJFINANCE", "BAJAJFINSV"],
    "IT": ["TCS", "INFY", "HCLTECH", "WIPRO", "TECHM"],
    "Energy": ["RELIANCE", "ONGC", "COALINDIA"],
    "Power": ["NTPC", "POWERGRID"],
    "Consumer": ["HINDUNILVR", "ITC", "NESTLEIND", "TITAN", "ASIANPAINT"],
    "Auto": ["MARUTI", "M&M", "BAJAJ-AUTO", "EICHERMOT"],
    "Pharma": ["SUNPHARMA", "DRREDDY", "CIPLA"],
    "Metals": ["TATASTEEL", "JSWSTEEL", "HINDALCO"],
    "Telecom": ["BHARTIARTL"],
    "Infrastructure": ["LT", "ULTRACEMCO", "GRASIM", "ADANIPORTS"],
}
BUILT_IN = {f"{s}.NS": sector for sector, symbols in SECTORS.items() for s in symbols}


def load_universe(path: Path = CSV_PATH) -> dict:
    """Return {SYMBOL.NS: industry}."""
    if not path.exists():
        return BUILT_IN
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {f"{row['Symbol'].strip()}.NS": row["Industry"].strip() for row in csv.DictReader(handle)}


SECTOR_OF = load_universe()

def load_names(path: Path = CSV_PATH) -> dict:
    """Return {SYMBOL.NS: company name}. Empty when the CSV is missing."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {f"{row['Symbol'].strip()}.NS": row["Company Name"].strip() for row in csv.DictReader(handle)}


NAMES = load_names()