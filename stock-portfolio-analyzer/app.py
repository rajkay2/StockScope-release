import csv
from datetime import date

import pandas as pd
import streamlit as st

from analytics_engine import calculate
from advisor import advisor_tab, advisor_intro
from benchmarks import BENCHMARKS, compare
from market import market_data, sample_prices
from dividends import dividend_tab, sample_dividends
from transactions import DATA, parse, snapshot
from views import performance, lifetime

st.set_page_config(page_title="StockScope", page_icon="📈", layout="wide")
st.markdown("""<style>
.block-container{max-width:1260px;padding-top:2.4rem}
[data-testid="stMetric"]{background:#f1f6f6;border-radius:14px;padding:14px 18px}
[data-testid="stMetricValue"]{font-size:clamp(18px,2vw,29px)}
[data-baseweb="tab"]{font-weight:600}
</style>""", unsafe_allow_html=True)
st.title("StockScope")
st.caption("PORTFOLIO ANALYTICS   /   USD   /   FIFO")
status = st.container()
perf, tx, life, income, advisor = st.tabs(["Portfolio performance", "Transactions", "Lifetime analytics", "Dividend income", "Portfolio Advisor"])
with tx:
    project_csv = DATA.parents[1] / "Project1" / "Sample Data.csv"
    sources = ["Upload CSV", "Demo", "Saved locally"]
    if project_csv.is_file():
        sources.append("Project1 CSV")
    source = st.segmented_control("Transaction source", sources,
                                  default="Upload CSV", selection_mode="single", key="trade_source")
    sample = (DATA / "sample.csv").read_bytes()
    demo = source == "Demo"
    trades = []
    if source == "Upload CSV":
        a, b = st.columns([3, 1])
        upload = a.file_uploader("Brokerage transactions", type="csv")
        b.download_button("CSV template with demo rows", sample, "sample.csv", "text/csv")
        st.caption("Date, Symbol, Action, Quantity, Price and optional Fees. Use USD buys and sells with historical share counts and prices adjusted for splits.")
        st.caption("Yahoo Finance receives ticker symbols and the start date. Only explicitly saved trades persist in the local database.")
        if upload:
            try:
                trades = parse(upload.getvalue())
            except (ValueError, csv.Error) as exc:
                st.error(str(exc))
    elif source == "Project1 CSV":
        st.caption("Project1 / Sample Data.csv · Yahoo Finance receives tickers and start date.")
        try:
            trades = parse(project_csv.read_bytes())
        except (ValueError, csv.Error, OSError) as exc:
            st.error(str(exc))
    elif demo:
        trades = parse(sample)
    elif source == "Saved locally":
        trades = snapshot()
        if not trades:
            st.info("No local snapshot yet. Upload a CSV to save one.")

    if trades:
        records = pd.DataFrame([t.model_dump() for t in trades])
        duplicates = int(records.duplicated().sum())
        if duplicates:
            st.warning(f"{duplicates} repeated rows detected. All rows are included. Check for duplicate trades before using the results.")
        if source == "Upload CSV":
            with st.expander("Save on this computer"):
                st.caption("One unencrypted SQLite snapshot is shared by users of this local app.")
                confirm = st.checkbox("Replace the saved snapshot with this upload")
                if st.button("Save transactions", disabled=not confirm):
                    snapshot(trades)
                    st.success("Saved locally.")
        symbols = sorted(records.symbol.unique().tolist())
        left, right = st.columns(2)
        selected = left.multiselect("Filter preview by ticker", symbols)
        side = right.selectbox("Filter preview by action", ["All", "Buy", "Sell"])
        shown = records if not selected else records[records.symbol.isin(selected)]
        if side != "All":
            shown = shown[shown.action == side]
        st.caption(f"{len(shown)} of {len(records)} trades · Charts use the complete history.")
        st.dataframe(shown, hide_index=True, width="stretch")
    if not trades:
        st.info("Choose Demo to explore all five tabs with fictional data.")
if not trades:
    with advisor:
        advisor_intro()
    with perf:
        st.subheader("Holdings summary")
        st.write("Open Transactions to upload a CSV or select a portfolio, then return here to see your holdings and returns.")
        st.button("Explore demo holdings", on_click=lambda: st.session_state.update(trade_source="Demo"))
    for tab in (life, income, advisor):
        with tab:
            st.info("Upload a CSV or choose Demo in Transactions.")
    st.stop()

ranges = {}
benchmark = False
comparison = None
if demo:
    distributions = sample_dividends()
    quotes = sample_prices()
    days = pd.bdate_range(trades[0].date, quotes.index.max())
    quotes = quotes.reindex(days).interpolate().bfill()
    status.caption("Demo · Fictional trades and interpolated sample prices · No live data")
else:
    with tx:
        benchmark = st.checkbox("Compare with QQQ and the S&P 500 index", value=True)
        if st.button("Refresh prices and dividends"):
            market_data.clear()
    with st.spinner("Loading historical closes from Yahoo Finance…"):
        try:
            tickers = tuple(sorted(set(symbols) | (set(BENCHMARKS) | {"VOO"} if benchmark else set())))
            quotes, distributions, ranges = market_data(tickers, trades[0].date)
        except Exception:
            distributions = pd.DataFrame(index=pd.DatetimeIndex([]))
            quotes = pd.DataFrame(index=pd.DatetimeIndex([]))
            status.warning("Prices unavailable. Check the tickers and connection, then refresh. Trade totals remain available.")
    if not quotes.empty:
        status.caption(f"Yahoo Finance via yfinance · Latest available session {quotes.index.max():%d %b %Y} · Cached for one hour")
        if (date.today()-quotes.index.max().date()).days > 4:
            status.warning("The latest available prices are more than four days old.")

history, positions = calculate(trades, quotes)
if history.Value.isna().any():
    missing = positions.loc[positions.Value.isna(), "Symbol"].tolist()
    status.warning("Some dates lack closing prices. Incomplete valuations and affected returns are omitted." +
               (" Missing latest prices for " + ", ".join(missing) if missing else ""))
with perf:
    if benchmark:
        try:
            comparison, shifted = compare(trades, quotes)
            if shifted:
                st.caption("Benchmark comparison only · Trades grouped with the next available close: " + ", ".join(shifted))
        except ValueError as exc:
            st.warning(str(exc))
    performance(history, positions, demo, comparison)
with life:
    lifetime(history)
with income:
    dividend_tab(trades, distributions, quotes.index.max() if demo else pd.Timestamp.today().normalize(), demo)
with advisor:
    advisor_tab(trades, positions, quotes, distributions, ranges, demo, benchmark)
