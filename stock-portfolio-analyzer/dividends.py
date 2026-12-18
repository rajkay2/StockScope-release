from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from views import cash, chart, metrics, PALETTE


def sample_dividends():
    return pd.DataFrame({"AAA": [0.35, 0, 0.36, 0], "BBB": [0, 0.42, 0, 0.43],
                         "CCC": [0, 0.25, 0, 0.25], "DDD": [0.0]*4},
                        index=pd.to_datetime(["2025-02-03", "2025-03-12", "2025-05-09", "2025-06-16"]))


def income_events(trades, distributions, as_of):
    by_symbol = defaultdict(list)
    for trade in sorted(trades, key=lambda t: t.date):
        by_symbol[trade.symbol].append(trade)
    records, missing = [], []
    for symbol, orders in by_symbol.items():
        series = distributions.get(symbol)
        if series is None:
            missing.append(symbol)
            continue
        series = series.loc[orders[0].date.isoformat():as_of.isoformat()].dropna()
        if series.empty:
            missing.append(symbol)
            continue
        balance = Decimal(0)
        i = 0
        for day, rate in series[series > 0].sort_index().items():
            # Trades on the ex-date affect subsequent distributions only.
            while i < len(orders) and orders[i].date < day.date():
                trade = orders[i]
                balance += Decimal(str(trade.quantity)) * (1 if trade.action == "Buy" else -1)
                i += 1
            if balance > 0:
                amount = (balance * Decimal(str(rate))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                records.append((day, symbol, float(balance), float(rate), float(amount)))
    return pd.DataFrame(records, columns=["Ex-date", "Ticker", "Eligible shares", "USD per share",
                                          "Estimated USD"]).sort_values("Ex-date"), missing


def dividend_tab(trades, distributions, as_of, demo):
    st.subheader("Dividend income")
    st.caption(("Fictional demo distributions" if demo else "Yahoo Finance via yfinance") +
               " · Estimated gross USD by ex-dividend date, before taxes and withholding. "
               "Uses shares held before the ex-date, including past holdings. "
               "Payment dates and broker deposits are not verified.")
    events, missing = income_events(trades, distributions, as_of)
    if missing:
        st.warning("Dividend history unavailable for " + ", ".join(missing) + ". Totals exclude these tickers.")
    if len(missing) == len({t.symbol for t in trades}):
        st.info("Refresh prices and dividends in Transactions to retry.")
        return
    if events.empty:
        st.info("No eligible dividends were found in the available history.")
        return
    amount = events["Estimated USD"]
    year = events["Ex-date"].dt.year
    metrics([("Lifetime estimate", cash(amount.sum())),
             (f"{as_of.year} year to date", cash(amount[year == as_of.year].sum())),
             ("Dividend-paying tickers", str(events.Ticker.nunique()))])
    st.caption("Dividend estimates are separate from portfolio returns and lifetime gains.")
    period = st.radio("Income frequency", ["Monthly", "Yearly"], horizontal=True, key="div_freq")
    freq = "M" if period == "Monthly" else "Y"
    periods = events["Ex-date"].dt.to_period(freq)
    totals = events.groupby([periods, "Ticker"])["Estimated USD"].sum().unstack(fill_value=0)
    totals = totals.reindex(pd.period_range(trades[0].date, as_of, freq=freq), fill_value=0)
    left, right = st.columns([2, 1])
    with left:
        fig = go.Figure()
        for i, ticker in enumerate(totals):
            fig.add_bar(name=ticker, x=totals.index.astype(str), y=totals[ticker],
                        marker_color=PALETTE[i % len(PALETTE)], hovertemplate="$%{y:,.2f}")
        fig.update_layout(barmode="stack", hovermode="x unified")
        fig.update_xaxes(type="category")
        fig.update_yaxes(tickprefix="$")
        chart(fig)
    with right:
        st.markdown("**Lifetime income by ticker**")
        summary = totals.sum().sort_values(ascending=False).rename("Estimated USD")
        st.dataframe(summary.to_frame().style.format("${:,.2f}"), width="stretch")
    st.markdown("**Dividend history**")
    report = events.iloc[::-1].copy()
    report["Ex-date"] = report["Ex-date"].dt.strftime("%Y-%m-%d")
    st.dataframe(report.style.format({"USD per share": "${:.5f}", "Estimated USD": "${:,.2f}",
                                      "Eligible shares": "{:,.8g}"}), hide_index=True, width="stretch")
    st.download_button("Download dividend history", report.to_csv(index=False).encode(),
                       "dividend-income.csv", "text/csv")
