import pandas as pd
import streamlit as st
import yfinance as yf

from transactions import DATA


@st.cache_data(ttl=3600, show_spinner=False)
def market_data(symbols, start):
    raw = yf.download(list(symbols), start=start, auto_adjust=False, actions=True, progress=False,
                      group_by="column", multi_level_index=True, timeout=10)
    if raw.empty:
        raise ValueError("Yahoo Finance returned no prices.")
    quotes = raw["Close"].reindex(columns=list(symbols)).sort_index()
    quotes.index = pd.to_datetime(quotes.index).tz_localize(None).normalize()
    dividends = pd.DataFrame(index=quotes.index, columns=list(symbols), dtype=float)
    if "Dividends" in raw:
        dividends = raw["Dividends"].reindex(columns=list(symbols)).sort_index()
        dividends.index = quotes.index
        dividends = dividends.where(quotes.notna())
    ranges = {}
    for field in ("Low", "High"):
        if field in raw:
            ranges[field] = raw[field].reindex(columns=list(symbols)).sort_index()
            ranges[field].index = quotes.index
    return quotes.where(quotes > 0), dividends, ranges


def prices_for(symbols, start):
    return market_data(symbols, start)[0]


@st.cache_data(ttl=86400, show_spinner=False)
def sector(symbol):
    try:
        return yf.Ticker(symbol).get_info().get("sector") or "Other"
    except Exception:
        return "Unavailable"


def sample_prices():
    df = pd.read_csv(DATA / "sample-prices.csv", parse_dates=["Date"])
    return df.pivot(index="Date", columns="Symbol", values="Close")
