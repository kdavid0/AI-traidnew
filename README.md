# Tesla Multi-Factor AI, supplier-related markets, historical news and walk-forward accuracy

## Deploy as a new Streamlit app
1. Extract ZIP, create a **new** GitHub repository `Tesla-MultiFactor-AI` so your Bitcoin app is not overwritten.
2. Upload `app.py`, `engine.py`, `data_sources.py`, `requirements.txt`, `README.md` to repository root.
3. Deploy via Streamlit Community Cloud with main file `app.py`.
4. Add your existing Alpaca Paper credentials under Streamlit App Settings > Secrets, never GitHub:

```toml
ALPACA_API_KEY = "YOUR_KEY"
ALPACA_SECRET_KEY = "YOUR_SECRET"
```

## What it tests
- Price-only gradient boosting baseline.
- Price + lagged market, EV peer, materials and semiconductor proxies.
- Price + factors + timestamped Tesla headlines (simple positive/negative keyword count, 60-minute trailing window).
- Expanding-window 4-fold chronological testing with a forecast-horizon gap and disjoint test windows.
- Target is future Tesla return greater than your **assumed round-trip cost threshold**, not merely any upward movement.
- Accuracy, majority-class baseline, ROC AUC, Brier score, precision, recall, confusion counts and CSV.
- Descriptive TSLA correlation table for market/industry instruments.

## Supplier relationship boundaries
Tesla's 2025 Form 10-K names **Panasonic and CATL** as battery-cell suppliers. Their overseas listings cannot be fetched from Alpaca's free US IEX feed. The app instead uses **US-listed proxies** (ALB, LIT, NVDA, ON, STM, SWKS) to investigate battery/materials and semiconductor exposure. Do not interpret these as a complete or confirmed active supplier list. Other relevant industries include auto peers and broad equity indices.

## Research limitations
- No guarantee that news API permissions or complete historical articles are available; when unavailable the app reports it and runs price/factor models only.
- News keyword score is **not a language-model sentiment analysis**; it is a crude timestamped news feature. Article availability is not guaranteed to reflect what was accessible in real time.
- US IEX data is exchange-limited, and thin trading may leave missing bars. All historical bars are assumed to be observable by their timestamp, which is optimistic for bar-close trading.
- Model tests may be optimistic due to overlapping forecast horizons, tuning choices, and short history. Do not repeatedly tune against the same folds.
- Cost threshold is a simplified target, not a broker execution backtest; no simulated order fills or real orders are placed.

## Sparse-data fix
The minimum usable observations is 240 instead of 650. Missing proxy bars are filled with a neutral zero return rather than deleting Tesla observations. Small samples yield unstable estimates; check sample counts and avoid relying on apparent improvements.
