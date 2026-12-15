import numpy as np
import pandas as pd
import yfinance as yf
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import roc_auc_score, accuracy_score, brier_score_loss

SYMBOLS = ['SPY', 'MSFT', 'NVDA', 'TSLA', 'AAPL', 'AMD', 'GLD', 'IAU', 'BTC/USD']
FEATURES = ['ret1','ret3','ret6','range','vol_ratio','ma_gap','volatility','rsi','hour','minute','weekday']

def download(symbol):
    if symbol not in SYMBOLS:
        raise ValueError('Unsupported symbol')
    d = yf.download(symbol, period='60d', interval='5m', auto_adjust=True, progress=False, prepost=False, threads=False)
    if d.empty:
        raise ValueError('No Yahoo Finance data returned')
    if isinstance(d.columns, pd.MultiIndex):
        d.columns = d.columns.get_level_values(0)
    d.columns = [c.lower() for c in d.columns]
    d = d[['open','high','low','close','volume']].dropna().sort_index()
    if d.index.tz is None:
        d.index = d.index.tz_localize('UTC')
    return d.tz_convert('America/New_York')

def make_features(raw, horizon, threshold, continuous=False):
    d = raw.copy()
    close = d.close
    d['ret1'] = close.pct_change()
    d['ret3'] = close.pct_change(3)
    d['ret6'] = close.pct_change(6)
    d['range'] = (d.high - d.low) / close
    d['vol_ratio'] = d.volume / d.volume.rolling(20).mean()
    d['ma_gap'] = close / close.rolling(20).mean() - 1
    d['volatility'] = d.ret1.rolling(20).std()
    change = close.diff()
    gain = change.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-change.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    d['rsi'] = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    d['hour'] = d.index.hour
    d['minute'] = d.index.minute
    d['weekday'] = d.index.dayofweek
    future = close.shift(-horizon)
    dates = pd.Series(d.index.date, index=d.index)
    same_day = pd.Series(True, index=d.index) if continuous else dates.eq(dates.shift(-horizon))
    d['future_return'] = (future / close - 1).where(same_day)
    d['target'] = np.where(d.future_return.notna(), (d.future_return >= threshold).astype(float), np.nan)
    return d.replace([np.inf,-np.inf], np.nan)

def evaluate(raw, horizon=6, threshold=0.003, fee_bps=2, slippage_bps=3, probability_cutoff=0.60, continuous=False):
    d = make_features(raw, horizon, threshold, continuous=continuous)
    labeled = d.dropna(subset=FEATURES + ['target','future_return']).copy()
    if len(labeled) < 400:
        raise ValueError(f'Insufficient usable price bars ({len(labeled)}); need at least 400')
    split = int(len(labeled) * 0.7)
    train = labeled.iloc[:split-horizon]
    test = labeled.iloc[split:].copy()
    model = (HistGradientBoostingClassifier(max_iter=120, max_leaf_nodes=15, l2_regularization=5, random_state=42)
             if train.target.nunique() > 1 else DummyClassifier(strategy='prior'))
    model.fit(train[FEATURES], train.target.astype(int))
    classes = list(model.classes_)
    def probability(frame):
        return model.predict_proba(frame[FEATURES])[:,classes.index(1)] if 1 in classes else np.zeros(len(frame))
    p = probability(test)
    test['prob_up'] = p
    test['signal'] = p >= probability_cutoff
    # Simplified research backtest: signals observed at bar close and idealized same-close fills.
    # Restrict to non-overlapping trades and same-day exits.
    trades = []
    last_exit = -1
    for i in range(len(test)):
        if i <= last_exit or not bool(test.signal.iloc[i]):
            continue
        if i + horizon >= len(test) or (not continuous and test.index[i].date() != test.index[i+horizon].date()):
            continue
        entry = float(test.close.iloc[i]); exit_price = float(test.close.iloc[i+horizon])
        gross = exit_price/entry - 1
        net = gross - 2*(fee_bps + slippage_bps)/10000
        trades.append({'entry_time':str(test.index[i]),'exit_time':str(test.index[i+horizon]),
                       'entry':entry,'exit':exit_price,'probability':float(p[i]),
                       'gross_return':gross,'net_return':net})
        last_exit = i+horizon
    trades = pd.DataFrame(trades, columns=['entry_time','exit_time','entry','exit','probability','gross_return','net_return'])
    y = test.target.astype(int)
    metrics = {'train_bars':len(train),'test_bars':len(test),'base_rate':float(y.mean()),
               'accuracy_at_50':float(accuracy_score(y,p>=0.5)),
               'auc':float(roc_auc_score(y,p)) if y.nunique()>1 else None,
               'brier':float(brier_score_loss(y,p)), 'trades':len(trades),
               'win_rate':float((trades.net_return>0).mean()) if len(trades) else None,
               'average_net_return':float(trades.net_return.mean()) if len(trades) else None}
    if len(trades):
        equity = (1+trades.net_return).cumprod()
        metrics['compounded_trade_return'] = float(equity.iloc[-1]-1)
        metrics['max_drawdown'] = float((equity/equity.cummax()-1).min())
    else:
        metrics['compounded_trade_return'] = None
        metrics['max_drawdown'] = None
    latest = d.dropna(subset=FEATURES).iloc[[-1]]
    latest_prob = float(probability(latest)[0])
    return metrics, trades, test[['close','prob_up','signal','future_return']], {
        'time':str(latest.index[-1]),'price':float(latest.close.iloc[0]),
        'probability':latest_prob,'signal':latest_prob>=probability_cutoff}
