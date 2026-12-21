# Tesla AI + News Research Dashboard

A Tesla-only Streamlit app using Alpaca IEX 5-minute stock candles and recent Alpaca TSLA news headlines. It trains a gradient boosting classifier to predict whether TSLA will rise by a chosen percentage over the next 5, 15, 30 or 60 minutes.

## Deploy
Upload `app.py`, `requirements.txt`, and `README.md` to the root of a **new GitHub repository**. This avoids overwriting your Bitcoin simulator. Deploy the new repo via Streamlit Community Cloud, main file `app.py`.

Add Alpaca paper market data credentials in **Streamlit Secrets** (never GitHub):

```toml
ALPACA_API_KEY = "YOUR_KEY"
ALPACA_SECRET_KEY = "YOUR_SECRET"
```

## Accuracy metrics
- Chronological 70/30 train/test split with horizon gap.
- Accuracy, ROC AUC, Brier score, precision, recall, target event frequency, always-no-trade baseline.
- Confusion matrix and CSV of every test prediction.
- **News**: recent headlines plus a simple keyword score. News is **not yet used in training** because historical timestamp-aligned news is needed to avoid leakage. Thus the model is price-based AI with a separate news context panel.

## Limitations
- Historical test observations overlap at horizons >5 minutes, so effective sample size is smaller than the row count.
- Latest AI probability is trained on the earlier portion of data, not a full refit. No guarantee of accuracy or profit.
- Free IEX data does not represent all US exchange trading. Quotes and news access depend on Alpaca entitlements.
- No broker trades or paper orders are placed. No claim of real-time news-driven prediction.
