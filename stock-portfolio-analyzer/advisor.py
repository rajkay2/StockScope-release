import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from strategy import audit, plan, simulate, risk_table
from views import cash, chart, metrics, PALETTE


def advisor_tab(trades, positions, quotes, dividends, ranges, demo, benchmark):
    st.subheader("Portfolio Advisor")
    st.caption("Explore hypothetical allocations. Changes here never modify trades or place orders.")
    review = audit(trades, quotes, ranges)
    if not demo:
        flags = review["Check"] != "In range"
        if flags.any():
            st.warning(f"Review {flags.sum()} of {len(review)} trades before relying on the results. "
                       "Dates or prices could not be matched to regular-session ranges.")
        with st.expander("Execution price audit"):
            st.caption("A missing session uses the next close in simulations. Ranges use Yahoo daily lows and highs with a one-cent tolerance.")
            st.dataframe(review, hide_index=True, width="stretch")
    if quotes.empty or positions.Value.isna().any():
        st.info("Refresh prices in Transactions to value all open positions.")
        return
    values = positions.set_index("Symbol").Value
    total = values.sum()
    weights = values / total if total else values*0
    active = weights[weights>0].sort_values(ascending=False)
    metrics([("Open positions", str(len(active))), ("Holdings value", cash(total)),
             ("Top two weight", f"{active.head(2).sum():.1%}" if total else "—")])
    table = positions.set_index("Symbol").copy()
    table["Weight"] = weights
    table["Gain USD"] = table.Realized + table.Unrealized
    table = table.sort_values("Weight", ascending=False)
    if total:
        limit = st.slider("Single position review threshold (%)", 5, 100, 20, 5)
        over = active[active > limit/100]
        if not over.empty:
            st.info("Above your review threshold · " + ", ".join(f"{s} {v:.1%}" for s, v in over.items()))
    with st.expander("Position contributions and concentration", expanded=True):
        st.caption("Dollar gains include realized and unrealized trading results, excluding dividends. Weights are direct holdings only.")
        st.dataframe(table.style.format({"Weight": "{:.1%}", "Shares":"{:,.6g}",
                     **{c:"${:,.2f}" for c in ("Basis","Realized","Unrealized","Value","Gain USD")}}),
                     width="stretch")
    st.subheader("Rebalancing simulator")
    funds = ["VOO", "QQQ"] if benchmark else []
    assets = list(dict.fromkeys(funds + list(values.index)))
    profile = {"VOO":45, "QQQ":25, "MSFT":8, "AAPL":7, "TSLA":5, "Cash":10}
    if not (benchmark and set(values.index) == {"MSFT","AAPL","TSLA"}):
        profile = {s:0 for s in assets}
        if benchmark:
            profile.update(VOO=45, QQQ=25)
        pool = [s for s in assets if s not in funds and weights.get(s, 0)>0]
        remainder = 100-sum(profile.values())
        if pool:
            for s in pool:
                profile[s] = round(remainder/len(pool), 2)
        profile["Cash"] = round(100-sum(profile.values()), 2)
        if profile["Cash"] < 0:
            profile[pool[-1]] += profile["Cash"]
            profile["Cash"] = 0
    st.caption("Illustrative targets only. Cash represents the unassigned allocation. VOO tracks the S&P 500 and may overlap with QQQ and your individual stocks.")
    key = "|".join(assets)
    cols = st.columns(3)
    targets = {}
    for i, s in enumerate(assets+["Cash"]):
        targets[s] = cols[i%3].number_input(s+" target %", 0., 100., float(profile[s]), step=1.,
                                            key="weight"+key+s)/100
    contribution = st.number_input("New contribution for today's plan (USD)", 0., step=100.)
    st.caption(f"Target total · {sum(targets.values()):.2%}   /   Positive change adds to a position. Negative change reduces it.")
    try:
        orders = plan(values.to_dict(), targets, contribution)
    except ValueError as exc:
        st.warning(str(exc))
        return
    st.dataframe(orders.style.format({c:"{:.1%}" if "weight" in c else "${:,.2f}" for c in orders}),
                 width="stretch")
    st.caption("Today's plan starts from open holdings only. Existing cash, taxes and execution costs are excluded.")
    st.download_button("Download allocation plan", orders.to_csv(index_label="Asset").encode(), "allocation-plan.csv")
    st.subheader("Strategy backtest")
    if not funds:
        st.caption("Demo uses fictional data." if demo else "Enable the benchmark comparison in Transactions to include QQQ and VOO.")
    use_close = st.toggle("Replace recorded execution prices with session closes for this simulation", value=False)
    fee = st.number_input("Hypothetical fund and target trading costs (basis points)", 0, 500, 0)
    st.caption("Each buy funds every strategy with the same amount. Trade history keeps net sales in cash. Buy and hold skips sales. "
               "Target mix rebalances quarterly. QQQ and VOO use fractional purchases at the close. "
               "Dividends enter cash on ex-dates. Cash earns zero. Taxes and today's new contribution are excluded.")
    try:
        daily, wealth, opportunity = simulate(trades, quotes, dividends, targets, funds, fee, use_close)
    except ValueError as exc:
        st.warning(str(exc))
        return
    stats = risk_table(daily, wealth)
    st.caption(f"{daily.index[0]:%d %b %Y} through {daily.index[-1]:%d %b %Y} · Historical simulation using today's chosen assets. Results are sensitive to hindsight and trade data.")
    edge = stats.at["Trade history", "End USD"] - stats.at["Buy and hold", "End USD"]
    st.write(f"Trading finished {cash(abs(edge))} {'ahead of' if edge >= 0 else 'behind'} holding all purchases in this simulation.")
    view = st.radio("Chart", ["Cumulative return", "Account value", "Drawdown"], horizontal=True)
    growth = (1+daily).cumprod()
    series = {"Cumulative return": growth-1, "Account value": wealth,
              "Drawdown": growth/growth.cummax().clip(lower=1)-1}[view]
    fig = go.Figure()
    for i, col in enumerate(series):
        fig.add_scatter(x=series.index, y=series[col], name=col, mode="lines",
                        line=dict(color=PALETTE[i], width=3 if i==0 else 2, dash="dash" if col in funds else "solid"),
                        hovertemplate="$%{y:,.2f}" if view=="Account value" else "%{y:.2%}")
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickformat="$,.0f" if view=="Account value" else ".0%")
    chart(fig, 405)
    formats = {c:"{:.2f}" for c in stats}
    formats.update({"End USD":"${:,.2f}", "Return":"{:.2%}", "Volatility":"{:.2%}", "Max drawdown":"{:.2%}"})
    st.dataframe(stats.style.format(formats, na_rep="—"), width="stretch")
    st.caption("Returns compound daily with contributions at the start of each session. Volatility and Sharpe use 252 sessions and a zero risk-free rate. Beta uses VOO. Gaps are percentage points. "
               "Performance tab results differ because that tab excludes dividends and treats sales as withdrawals.")
    with st.expander("Opportunity cost by transaction"):
        st.caption("Each row is a separate what-if through the final close. Positive values favor the alternative over holding those shares. Buys use the purchase budget and sells use net proceeds. Includes subsequent dividends. Do not sum overlapping scenarios.")
        st.dataframe(opportunity.style.format({c:"${:,.2f}" for c in opportunity.columns[3:]}, na_rep="—"),
                     hide_index=True, width="stretch")
        st.download_button("Download trade comparison", opportunity.to_csv(index=False).encode(), "opportunity-cost.csv")
