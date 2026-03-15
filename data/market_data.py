import yfinance as yf
import pandas as pd
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from asset_screener import get_all_tickers


def download_prices(tickers=None, use_screener=False):

    if use_screener or tickers is None:
        tickers = get_all_tickers()

    seen = set()
    tickers = [t for t in tickers if not (t in seen or seen.add(t))]

    data = yf.download(tickers, period="15y", auto_adjust=True)
    prices = data["Close"] if "Close" in data else data

    prices = prices.ffill()
    prices = prices.dropna(axis=1, thresh=252)

    return prices
