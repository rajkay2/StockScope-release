import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics_engine import returns, xirr
from market import sector
from benchmarks import compound

TEAL, RED, BLUE = "#087b69", "#cc475b", "#425fc2"
PALETTE = [TEAL, BLUE, "#eda443", "#8b57b9", "#23a3b6", "#d66083", "#647785"]


def cash(n):
    return "—" if pd.isna(n) else f"${n:,.2f}"


def percent(n):
    return "—" if pd.isna(n) else f"{n:+.2%}"


def chart(fig, height=340):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=18, b=10),
                      font=dict(family="Segoe UI, sans-serif", color="#183747"),
                      legend=dict(orientation="h", y=-0.15), colorway=PALETTE)
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False}, theme=None)


def metrics(items):
    for col, (name, value) in zip(st.columns(len(items)), items):
        col.metric(name, value)


def benchmark_chart(daily):
    cumulative = compound(daily)
    final = cumulative.iloc[-1]
    st.subheader("Portfolio vs. benchmarks")
    st.caption(f"{daily.index[0]:%d %b %Y} to {daily.index[-1]:%d %b %Y} · Time-weighted price returns from the first common close · Dividends excluded")
    metrics([(name, percent(value)) for name, value in final.items()])
    st.caption("Portfolio lead (+) or lag (−) in percentage points   ·   " +
               "   ·   ".join(f"{name}  {100*(final.Portfolio-final[name]):+.2f}" for name in final.index[1:]))
    fig = go.Figure()
    for name, color, dash in zip(final.index, [TEAL, BLUE, "#b66a10"], ["solid", "dash", "dot"]):
        fig.add_scatter(x=cumulative.index, y=cumulative[name], name=name, mode="lines",
                        line=dict(color=color, dash=dash, width=2.5), hovertemplate="%{y:.2%}")
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickformat=".0%")
    chart(fig)
    with st.expander("Yearly comparison and daily data"):
        yearly = compound(daily, "Y")
        yearly.index = yearly.index.astype(str)
        st.dataframe(yearly.style.format("{:+.2%}"), width="stretch")
        st.download_button("Download cumulative returns", cumulative.to_csv().encode(), "benchmark-returns.csv")


def holdings_circle(active, group, weight):
    weights = active.groupby(group)[weight].sum().sort_values(ascending=False)
    count = len(active)
    label = "holding" if count == 1 else "holdings"
    basis = "Cost basis" if weight == "Basis" else "Market value"
    fig = go.Figure(go.Pie(
        labels=weights.index.tolist(), values=weights.tolist(), hole=.66, sort=False,
        marker=dict(colors=PALETTE, line=dict(color="white", width=2)),
        texttemplate="%{label}<br>%{percent:.1%}", textposition="inside",
        insidetextorientation="horizontal", textfont_size=13,
        hovertemplate="<b>%{label}</b><br>"+basis+" · $%{value:,.2f}<br>%{percent:.1%} of total<extra></extra>"))
    fig.update_layout(uniformtext=dict(minsize=11, mode="hide"), legend_itemclick=False,
                      legend_itemdoubleclick=False)
    fig.add_annotation(x=.5, y=.5, xref="paper", yref="paper", xanchor="center", yanchor="middle",
                       text=f"{count} {label}<br><b>{cash(weights.sum())}</b><br>{basis}",
                       showarrow=False, font_size=14)
    return fig


def performance(h, positions, demo, comparison):
    last = h.iloc[-1]
    metrics([("Holdings value", cash(last.Value)), ("Open cost basis", cash(last.Basis)),
             ("Unrealized gain / loss", cash(last.Value-last.Basis))])
    left, right = st.columns([1, 1], gap="large")
    with left:
        st.subheader("Holdings summary")
        active = positions[positions.Shares > 1e-9].copy()
        weight = "Basis" if pd.isna(last.Value) else "Value"
        if active.empty:
            st.info("All positions are closed.")
        else:
            group = "Symbol"
            if not demo and st.toggle("Group by sector"):
                with st.spinner("Looking up sectors…"):
                    active["Sector"] = active.Symbol.map(sector)
                group = "Sector"
            chart(holdings_circle(active, group, weight), 370)
    with right:
        st.subheader("Historical returns")
        period = st.radio("Period", ["Monthly", "Yearly"], horizontal=True, label_visibility="collapsed")
        freq = "M" if period == "Monthly" else "Y"
        grouped = compound(comparison, freq) if comparison is not None else None
        r = grouped.Portfolio if grouped is not None else returns(h, freq)
        if not r.notna().any():
            st.info("Complete market prices are needed for period returns.")
        else:
            fig = go.Figure(go.Bar(x=r.index.astype(str), y=r, name="Portfolio",
                                    marker_color=[TEAL if v >= 0 else RED for v in r],
                                    hovertemplate="%{x} · %{y:.2%}<extra></extra>"))
            if grouped is not None:
                for name, color in zip(grouped.columns[1:], [BLUE, "#b66a10"]):
                    fig.add_scatter(x=grouped.index.astype(str), y=grouped[name], name=name,
                                    mode="lines+markers", line_color=color)
            fig.update_yaxes(tickformat=".1%", zerolinecolor="#a5b7bc")
            fig.update_xaxes(type="category")
            chart(fig, 300)
    st.caption("Daily price returns compound within each period. Purchases enter at the start of the day and net sales leave at the end. First and last periods may be partial.")
    if comparison is not None:
        benchmark_chart(comparison)
    st.subheader("Performance by ticker")
    table = positions.copy()
    table["Gain / loss"] = table.Realized + table.Unrealized
    table = table.sort_values("Gain / loss", ascending=False)
    st.dataframe(table.style.format({c: "${:,.2f}" for c in table.columns[2:]}, na_rep="—"),
                 hide_index=True, width="stretch")


def lifetime(h):
    last = h.iloc[-1]
    st.caption(f"{h.index.min():%d %b %Y}  —  {h.index.max():%d %b %Y}")
    metrics([("Lifetime investments", cash(last.Investments)), ("Gross sales", cash(last.Sales)),
             ("Net proceeds", cash(last.Proceeds))])
    metrics([("Realized gain / loss", cash(last.Realized)), ("Total gain / loss", cash(last.Gain)),
             ("Total return", percent(last.Return))])
    st.subheader("Portfolio history")
    mode = st.radio("Trend", ["Portfolio value", "Total return", "Gains and losses"],
                    horizontal=True, label_visibility="collapsed")
    columns = {"Portfolio value": ["Value", "Basis"], "Total return": ["Return"],
               "Gains and losses": ["Gain", "Realized"]}[mode]
    labels = {"Value":"Market value", "Basis":"Open cost basis", "Return":"Cumulative return",
              "Gain":"Total gain / loss", "Realized":"Realized gain / loss"}
    fig = go.Figure()
    for col in columns:
        fig.add_scatter(x=h.index, y=h[col], name=labels[col], mode="lines+markers" if len(h)<3 else "lines",
                        line=dict(width=2.5, dash="dot" if col=="Basis" else "solid"),
                        hovertemplate="%{y:.2%}" if col=="Return" else "$%{y:,.2f}")
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickformat=".1%" if mode=="Total return" else "$,.0f")
    chart(fig, 380)
    twr = (1+h.Daily).prod(skipna=False)-1
    metrics([("Cumulative time-weighted return", percent(twr)), ("Annualized XIRR", percent(xirr(h)))])
    with st.expander("How the metrics work"):
        st.write("Investments include all purchases and buy fees, including reinvested amounts. Proceeds are gross sales less selling fees. Total gain equals holdings value plus proceeds minus investments. Total return divides that gain by investments.")
        st.write("FIFO assigns the earliest remaining purchases to each sale. Holdings exclude cash. Dividends, taxes and interest are excluded. Use split-adjusted trades with Yahoo closing prices.")
        st.write("Time-weighted return compounds daily returns. XIRR uses dated purchases, net sales and final holdings. It is omitted for ambiguous cash flows, missing values or no supported solution.")
    with st.expander("Monthly history"):
        monthly = h.groupby(h.index.to_period("M")).tail(1).drop(columns=["Daily", "CashFlow"])
        st.dataframe(monthly.iloc[::-1], width="stretch")
        st.download_button("Download monthly history", monthly.to_csv().encode(), "monthly-history.csv")
