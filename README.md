# Tesla Adaptive Ridge: Live decision and accuracy dashboard

Upload all six files to your Tesla Streamlit GitHub repository: app.py, engine.py, data_sources.py, trader.py, requirements.txt, README.md.

Streamlit Secrets (keep actual values private):
```toml
ALPACA_API_KEY = "your_key"
ALPACA_SECRET_KEY = "your_secret"
```

5-second IEX latest-trade polling when page is active. Every 10-minute New York exchange-clock slot the model retrains on the latest 32 mature 5-minute observations (Ridge alpha 0.1, recency 0.7), predicts a 10-minute return, and logs the forecast. Virtual BUY when forecast exceeds 0.30% assumed costs + 0.30% expected-return margin; virtual SELL after at least 5 minutes if the next forecast is negative, net unrealized loss exceeds 1%, or holding reaches 30 minutes. One open position at a time, 25% allocation, $1,000 initial balance. Close any open position near 15:50 New York time when dashboard is active. If offline near close, a position can remain open in the simulator; it does not guarantee a timely exit.

Accuracy dashboard evaluates each forecast using the first recorded fresh IEX trade at/after its 10-minute target (within 90 seconds); reports direction accuracy, majority-class baseline, return MAE. Trade dashboard shows closed-trade win rate, net realized P/L, profit factor, equity curve. Exports CSVs. 5-second polling is not tick-by-tick market coverage; IEX is not a consolidated executable price. There is no real broker order execution. Streamlit Cloud can sleep; local SQLite is not durable across redeploy/restart. Use an always-on worker and external database for unattended, durable evaluation. No profitability claim.
