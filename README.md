# Tesla AI V3: Honest Profitability Lab

Deploy all five files in a separate GitHub repo to Streamlit, main file `app.py`. In Streamlit Secrets set:

```toml
ALPACA_API_KEY = "..."
ALPACA_SECRET_KEY = "..."
```

Uses Alpaca US IEX 5-minute TSLA and related-market bars plus available timestamped Tesla news. Evaluates price, price+market, price+market+news; gradient-boosting direction classifier and return regressor; selects feature group, tree complexity and BUY threshold on a chronological validation period only. The final 20% is untouched until final evaluation, with a forecast embargo. Simulates long-only $1,000 account using next available bar-close entry and fixed-horizon exit, non-overlapping trades, same-day exits, and configurable costs. No broker orders. No guarantee of profit.

**Limitations:** Training/validation/test partition is row-based, not calendar-day based; adjacent horizon labels are embargoed but residual dependence persists. News features are keyword-based and available only if Alpaca news access permits. Supplier-related ETFs/stocks are proxies, not confirmed complete suppliers. FinBERT, genuine global supplier price feeds, corporate-event datasets, order-book execution, calibrated probabilities, persistent forward paper-trading, and multi-horizon nested selection are **not implemented**. Do not interpret this as production-grade or claim it will make money. Model selection may overfit validation. Results on free IEX close bars are indicative, not executable fills. Repeatedly modifying strategy after seeing final test makes it no longer untouched.

## Hourly V4 experiment
Only 09:30, 10:30, 11:30 etc. timestamps are eligible. Predictions target 60-minute movements. The entry and exit use consecutive hourly-sampled 5-minute closes, so the exit is approximately 60 minutes after entry. Training requires at least 65 eligible observations, but this is statistically weak; use more history. The hourly V3 preflight sample contained 44 observations, 12 positive outcomes, ROC AUC 0.536, and no BUY signals at 50-60%. The V4 model is NOT yet verified against live Alpaca history. This is a research prototype, not proof of improved accuracy.

## 30-minute V5
Decision timestamps: 09:30, 10:00, 10:30, etc. Target: 30-minute return. Execution uses next half-hourly sampled bar and exits at the subsequent half-hour sample. Still a research prototype; compare actual accuracy after deploying. No guarantee of positive returns.
