import os

from dotenv import load_dotenv

load_dotenv()

# Overridable, so the next model retirement needs a config change, not a code change.
GROQ_MODEL = os.getenv("GROQ_MODEL", "gemini-2.5-flash")
GEMINI_MODEL = "gemini-3.5-flash-lite"

INDIAN_STOCKS = {
    "RELIANCE": "RELIANCE.NS",
    "TCS": "TCS.NS",
    "INFOSYS": "INFY.NS",
    "INFY": "INFY.NS",
    "HDFC": "HDFCBANK.NS",
    "HDFC BANK": "HDFCBANK.NS",
    "HDFCBANK": "HDFCBANK.NS",
    "HDFC LIFE": "HDFCLIFE.NS",
    "ICICI": "ICICIBANK.NS",
    "ICICI BANK": "ICICIBANK.NS",
    "SBI": "SBIN.NS",
    "WIPRO": "WIPRO.NS",
    "HCL": "HCLTECH.NS",
    "BAJAJ FINANCE": "BAJFINANCE.NS",
    "BAJAJ AUTO": "BAJAJ-AUTO.NS",
    "ITC": "ITC.NS",
    "AIRTEL": "BHARTIARTL.NS",
    "MARUTI": "MARUTI.NS",
    "NIFTY": "^NSEI",
    "NIFTY50": "^NSEI",
    "NIFTY 50": "^NSEI",
    "NIFTY BANK": "^NSEBANK",
    "BANK NIFTY": "^NSEBANK",
    "SENSEX": "^BSESN",
}
