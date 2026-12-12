"""Large-cap watchlist with sectors. Edit freely."""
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
SECTOR_OF = {f"{s}.NS": sector for sector, symbols in SECTORS.items() for s in symbols}
