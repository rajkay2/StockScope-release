# StockScope

Analyze stock and ETF transactions in a local Streamlit dashboard. Compare performance with QQQ and the S&P 500, estimate dividend income, and model alternative allocations.

[User guide and CSV format](stock-portfolio-analyzer/README.md) · [Architecture](architecture/portfolio-architecture.md) · [Sample trades](stock-portfolio-analyzer/data/sample.csv)

## Quick start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run these commands from the extracted bundle or repository folder.

```powershell
cd stock-portfolio-analyzer
uv sync --locked
uv run --locked streamlit run app.py
```

Visit http://127.0.0.1:8501 and choose **Transactions → Demo** to explore the five tabs with fictional data. After setup the demo works offline. Live data requires an internet connection.

Use **Upload CSV** to analyze your own trades. Personal transaction files and saved databases are excluded from this distribution. The optional Project1 source appears only when a local Project1 folder contains Sample Data.csv.
