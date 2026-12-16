import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import roc_auc_score, brier_score_loss

COLS=['r1','r3','r6','range','volrel','magap','sigma','rsi','hour','weekday']

def prepare(raw,horizon=6,target=0.003,crypto=False):
    d=raw.copy(); c=d.close
    d['r1']=c.pct_change(); d['r3']=c.pct_change(3); d['r6']=c.pct_change(6)
    d['range']=(d.high-d.low)/c
    d['volrel']=d.volume/d.volume.rolling(20).mean()
    d['magap']=c/c.rolling(20).mean()-1
    d['sigma']=d.r1.rolling(20).std()
    diff=c.diff(); gain=diff.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    loss=(-diff.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    d['rsi']=100-100/(1+gain/loss.replace(0,np.nan))
    d['hour']=d.index.hour; d['weekday']=d.index.dayofweek
    future=c.shift(-horizon)
    # Stocks: prevent crossing sessions; crypto: allow 24/7.
    valid=pd.Series(True,index=d.index) if crypto else pd.Series(d.index.date,index=d.index).eq(pd.Series(d.index.date,index=d.index).shift(-horizon))
    d['forward']=(future/c-1).where(valid)
    d['label']=np.where(d.forward.notna(),(d.forward>=target).astype(float),np.nan)
    return d.replace([np.inf,-np.inf],np.nan)

def predict(raw,horizon=6,target=0.003,cutoff=.60,fee_bps=2,slip_bps=3,crypto=False):
    d=prepare(raw,horizon,target,crypto)
    usable=d.dropna(subset=COLS+['label','forward'])
    if len(usable)<400: raise ValueError(f'Need at least 400 labeled bars; received {len(usable)}')
    split=int(len(usable)*.7)
    train=usable.iloc[:split-horizon]; test=usable.iloc[split:].copy()
    model=HistGradientBoostingClassifier(max_iter=120,max_leaf_nodes=15,l2_regularization=5,random_state=42) if train.label.nunique()>1 else DummyClassifier(strategy='prior')
    model.fit(train[COLS],train.label.astype(int)); classes=list(model.classes_)
    def probs(frame):
        return model.predict_proba(frame[COLS])[:,classes.index(1)] if 1 in classes else np.zeros(len(frame))
    p=probs(test); test['probability']=p
    records=[]; last=-1
    for i in range(len(test)-horizon):
        if i<=last or p[i]<cutoff: continue
        if not crypto and test.index[i].date()!=test.index[i+horizon].date(): continue
        # Research-only idealized close-to-close fills, NOT realistic executions.
        ret=float(test.close.iloc[i+horizon]/test.close.iloc[i]-1)-2*(fee_bps+slip_bps)/10000
        records.append({'entry':str(test.index[i]),'exit':str(test.index[i+horizon]),'probability':float(p[i]),'net_return':ret})
        last=i+horizon
    trades=pd.DataFrame(records,columns=['entry','exit','probability','net_return'])
    latest=d.dropna(subset=COLS).iloc[[-1]]
    equity=(1+trades.net_return).cumprod() if len(trades) else pd.Series(dtype=float)
    metrics={'auc':float(roc_auc_score(test.label.astype(int),p)) if test.label.nunique()>1 else None,
             'brier':float(brier_score_loss(test.label.astype(int),p)),
             'test_bars':len(test),'base_rate':float(test.label.mean()),'trades':len(trades),
             'win_rate':float((trades.net_return>0).mean()) if len(trades) else None,
             'avg_net':float(trades.net_return.mean()) if len(trades) else None,
             'compounded':float(equity.iloc[-1]-1) if len(equity) else None}
    return {'price':float(latest.close.iloc[0]),'time':str(latest.index[0]),'prob':float(probs(latest)[0])},test,trades,metrics
