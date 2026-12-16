# Bitcoin AI Forecast & Accuracy Tracker

BTC/USD-only Streamlit app. Adds **3- and 5-minute forecasts**, plus 15, 30 and 60 minutes. Uses Alpaca US crypto **1-minute bars** (not 5-minute bars). Page auto-refreshes every 15 seconds, while market bars and model predictions are cached for 55 seconds.

## Deploy on your existing Streamlit website
Upload these files to the **root** of your existing GitHub repository, replacing `app.py`, `engine.py`, `requirements.txt`, and `README.md`:

- `app.py`
- `engine.py`
- `bitcoin_data.py` (new)
- `tracker.py` (new)
- `requirements.txt`
- `README.md`

Your previous `data.py`, `alpaca_data.py`, and `crypto_data.py` can remain, but this Bitcoin-only version does not import them. Keep Streamlit main file path `app.py`.

## Accuracy measurement
- Every time the app fetches a new completed one-minute bar, it records a forecast for the selected horizon and target, without duplicate records for that same combination.
- When a candle with the exact forecast-due timestamp arrives, it scores the forecast as correct if `actual_close / entry_close - 1 >= target`.
- The app shows the event frequency, forward classification accuracy at a 50% cutoff, and the Brier probability score among completed predictions. For a calibrated probabilistic model, probability bins (e.g. 60%-70%) should roughly match their observed frequencies. Do not equate event accuracy with trading profitability.
- Forecasts are only logged while the app is running and being refreshed. A visitor closing the page or hosting sleeping means missing forecasts.
- **Important**: Local SQLite on Streamlit Community Cloud is **not durable** across restarts or redeploys. Export the CSV frequently. For a real 30-day tracker, connect Supabase/Postgres and run scheduled collection separately.
- The historical backtest is an optimistic research illustration, not proof of profitability. It does not use next-bar executable fills, spreads, liquidity constraints, or walk-forward retraining.

## Data
The public Alpaca crypto bars endpoint is used. The app does not place trades or use your paper trading keys. BTC/USD trades 24/7. Provider API availability and data gaps can affect predictions and evaluation.
