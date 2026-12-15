"""Research-only intraday signal engine. No brokerage orders."""
import numpy as np
import pandas as pd
import yfinance as yf
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, roc_auc_score, brier_score_loss

SYMBOLS = ['SPY', 'MSFT', 'NVDA', 'TSLA', 'AAPL', 'AMD']

def download(symbol, period='60d', interval='5m'):
    if symbol not in SYMBOLS:
        raise ValueError('Unsupported symbol')
    raw = yf.download(symbol, period=period, interval=interval, auto_adjust=True, progress=False, prepost=False, threads=False)
    if raw.empty:
        raise ValueError('No price data returned. Try again later or choose another symbol.')
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    raw = raw.rename(columns=str.lower)
    needed = ['open','high','low','close','volume']
    if not set(needed).issubset(raw.columns):
        raise ValueError('Market data missing required OHLCV columns')
    raw = raw[needed].dropna().sort_index()
    if raw.index.tz is None:
        raw.index = raw.index.tz_localize('UTC')
    return raw.tz_convert('America/New_York')

FEATURES = ['ret1','ret3','ret6','range','vol_ratio','ma_gap','volatility','rsi','hour','minute','weekday']

def features(raw, horizon=6, threshold=0.003):
    d = raw.copy()
    close = d.close
    d['ret1'] = close.pct_change()
    d['ret3'] = close.pct_change(3)
    d['ret6'] = close.pct_change(6)
    d['range'] = (d.high-d.low)/close
    d['vol_ratio'] = d.volume / d.volume.rolling(20).mean()
    d['ma_gap'] = close / close.rolling(20).mean()-1
    d['volatility'] = d.ret1.rolling(20).std()
    diff = close.diff()
    up = diff.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    down = (-diff.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rs = up/down.replace(0,np.nan)
    d['rsi'] = 100 - 100/(1+rs)
    d['hour'] = d.index.hour
    d['minute'] = d.index.minute
    d['weekday'] = d.index.dayofweek
    # Only label samples with the full forward horizon within the same NY trading day.
    future = close.shift(-horizon)
    same_day = pd.Series(d.index.date,index=d.index).eq(pd.Series(d.index.date,index=d.index).shift(-horizon))
    d['future_return'] = ((future/close)-1).where(same_day)
    d['target'] = np.where(d.future_return.notna(),(d.future_return >= threshold).astype(float),np.nan)
    d = d.replace([np.inf,-np.inf],np.nan)
    return d

def evaluate(raw, horizon=6, threshold=0.003, fee_bps=2, slippage_bps=3, probability_cutoff=0.60):
    d = features(raw,horizon,threshold)
    labeled = d.dropna(subset=FEATURES+['target','future_return']).copy()
    if len(labeled)<400:
        raise ValueError('Not enough intraday bars for a reliable train/test split (need at least 400).')
    # Chronological 70/30 split, purge horizon bars around boundary.
    split = int(len(labeled)*0.7)
    train = labeled.iloc[:max(0,split-horizon)]
    test = labeled.iloc[split:]
    if train.target.nunique()<2:
        model = DummyClassifier(strategy='prior')
    else:
        model = HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,l2_regularization=5,random_state=42)
    model.fit(train[FEATURES],train.target.astype(int))
    classes = list(model.classes_)
    p = model.predict_proba(test[FEATURES])[:,classes.index(1)] if 1 in classes else np.zeros(len(test))
    test = test.copy()
    test['prob_up'] = p
    test['signal'] = p >= probability_cutoff
    # Non-overlapping trades: at most one open position, holding fixed horizon bars.
    # This is an idealized close-to-close simulation, NOT executable fills.
    trades=[]
    last_exit=-1
    for i in range(len(test)):
        if i<=last_exit or not bool(test.signal.iloc[i]):
            continue
        # Skip trades whose exit lies outside the test period or across a trading day.
        if i+horizon>=len(test) or test.index[i].date()!=test.index[i+horizon].date():
            continue
        entry=float(test.close.iloc[i]); exit_=float(test.close.iloc[i+horizon])
        gross=exit_/entry-1
        net=gross-2*(fee_bps+slippage_bps)/10000
        trades.append({'entry_time':str(test.index[i]),'exit_time':str(test.index[i+horizon]),'entry':entry,'exit':exit_,'probability':float(p[i]),'gross_return':gross,'net_return':net})
        last_exit=i+horizon
    trades=pd.DataFrame(trades,columns=['entry_time','exit_time','entry','exit','probability','gross_return','net_return'])
    y=test.target.astype(int)
    metrics={'train_bars':len(train),'test_bars':len(test),'base_rate':float(y.mean()),'accuracy_at_50':float(accuracy_score(y,p>=0.5)),'auc':float(roc_auc_score(y,p)) if y.nunique()>1 else None,'brier':float(brier_score_loss(y,p)),'trades':len(trades),'win_rate':float((trades.net_return>0).mean()) if len(trades) else None,'average_net_return':float(trades.net_return.mean()) if len(trades) else None}
    if len(trades):
        equity=(1+trades.net_return).cumprod()
        metrics['compounded_trade_return']=float(equity.iloc[-1]-1)
        metrics['max_drawdown']=float((equity/equity.cummax()-1).min())
    else:
        metrics['compounded_trade_return']=None
        metrics['max_drawdown']=None
    # Latest completed candle only, prediction is research signal, not guaranteed.
    latest=d.dropna(subset=FEATURES).iloc[-1]
    latest_prob=float(model.predict_proba(pd.DataFrame([latest[FEATURES]],columns=FEATURES))[:,classes.index(1)][0]) if 1 in classes else 0.0
    return metrics,trades,test[['close','prob_up','signal','future_return']],{'time':str(latest.name),'price':float(latest.close),'probability':latest_prob,'signal':latest_prob>=probability_cutoff}
