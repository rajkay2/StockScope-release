# StockScope

Analyze stock and ETF transactions in a local Streamlit dashboard. Compare performance with QQQ and the S&P 500, estimate dividend income, and model alternative allocations.

[User guide and CSV format](stock-portfolio-analyzer/README.md) · [Architecture](architecture/portfolio-architecture.md) · [Sample trades](stock-portfolio-analyzer/data/sample.csv)

## Demo

Ten fictional trades leave four holdings worth **$10,915.00** on July 31, 2025. Their remaining cost basis is $9,327.97, giving an unrealized gain of **$1,587.03**.

![Demo allocation by market value. AAA 45.4%, BBB 25.8%, CCC 19.2%, DDD 9.5%.](architecture/demo.svg)

After [starting StockScope](#quick-start), select **Explore demo holdings**. To see why AAA accounts for 45.4% of the portfolio, open **Transactions** and filter by **AAA**. The sample starts with 60 shares and sells 10 twice, leaving 40 shares worth $124 each. The filter only changes the trade preview.

## Quick start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the extracted bundle or repository folder.

```powershell
cd stock-portfolio-analyzer
uv sync --locked
uv run --locked streamlit run app.py
```

Visit http://127.0.0.1:8501 and choose **Transactions → Demo** to explore the five tabs with fictional data. After setup the demo works offline. Live data requires an internet connection.

Use **Upload CSV** to analyze your own trades. Personal transaction files and saved databases are excluded from this distribution. The optional Project1 source appears only when a local Project1 folder contains Sample Data.csv.
