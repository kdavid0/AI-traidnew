# Tesla AI V3: Honest Profitability Lab

Deploy all five files in a separate GitHub repo to Streamlit, main file `app.py`. In Streamlit Secrets set:

```toml
ALPACA_API_KEY = "..."
ALPACA_SECRET_KEY = "..."
```

Uses Alpaca US IEX 5-minute TSLA and related-market bars plus available timestamped Tesla news. Evaluates price, price+market, price+market+news; gradient-boosting direction classifier and return regressor; selects feature group, tree complexity and BUY threshold on a chronological validation period only. The final 20% is untouched until final evaluation, with a forecast embargo. Simulates long-only $1,000 account using next available bar-close entry and fixed-horizon exit, non-overlapping trades, same-day exits, and configurable costs. No broker orders. No guarantee of profit.

**Limitations:** Training/validation/test partition is row-based, not calendar-day based; adjacent horizon labels are embargoed but residual dependence persists. News features are keyword-based and available only if Alpaca news access permits. Supplier-related ETFs/stocks are proxies, not confirmed complete suppliers. FinBERT, genuine global supplier price feeds, corporate-event datasets, order-book execution, calibrated probabilities, persistent forward paper-trading, and multi-horizon nested selection are **not implemented**. Do not interpret this as production-grade or claim it will make money. Model selection may overfit validation. Results on free IEX close bars are indicative, not executable fills. Repeatedly modifying strategy after seeing final test makes it no longer untouched.
