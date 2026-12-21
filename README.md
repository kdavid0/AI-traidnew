# Tesla V6 validation-first research dashboard

Upload app.py, strategy.py, engine.py, data_sources.py, requirements.txt to a Streamlit GitHub repository. Configure ALPACA_API_KEY and ALPACA_SECRET_KEY in Streamlit Secrets. No real orders.

* Requests up to 180 days of Alpaca 5-minute IEX market bars for TSLA and market/sector proxies, with pagination. Alpaca access and retention limits may prevent full history.
* Requests timestamped historical TSLA headlines, includes five-minute publication buffer and 60-minute rolling keyword sentiment. This is NOT FinBERT and does not establish historical availability of every article.
* Expanding model features from Tesla and lagged market proxy prices. Training 55%, validation 25%, untouched final 20%, with horizon embargo at split boundaries. Validation selects feature group, complexity and BUY threshold.
* If no candidate generates a positive validation return after assumed costs, strategy stays in cash. Holdout performance is not guaranteed positive.
* Long-only, one position, same-day fixed-horizon exit, next available five-minute close; costs configured in bps. This is still optimistic: no executable bid/ask, fills, tax, latency, market impact or realistic liquidity checks.
* This version is a deployable research app, not an independently verified profitable model. No credentials available here to fetch more actual Alpaca data or perform a live holdout test. Repeated reruns and threshold adjustments after seeing the final holdout invalidate its untouched status.
