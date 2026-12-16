import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score,roc_auc_score

FEATURES=['r1','r3','r5','r15','spread','vol_ratio','ma5','ma20','vol20','hour']

def simulate(raw, initial=1000., fee_bps=10., slippage_bps=5., probability_cutoff=.50):
    d=raw.copy().sort_index()
    c=d.close
    for n in [1,3,5,15]: d[f'r{n}']=c.pct_change(n)
    d['spread']=(d.high-d.low)/c
    d['vol_ratio']=d.volume/d.volume.rolling(20).mean()
    d['ma5']=c/c.rolling(5).mean()-1
    d['ma20']=c/c.rolling(20).mean()-1
    d['vol20']=d.r1.rolling(20).std()
    d['hour']=d.index.hour
    # Predict next completed minute close, from current completed minute.
    d['next_close']=c.shift(-1)
    d['label']=np.where(d.next_close.notna(),(d.next_close>c).astype(float),np.nan)
    d=d.replace([np.inf,-np.inf],np.nan).dropna(subset=FEATURES+['label']).copy()
    if len(d)<500: raise ValueError('Need at least 500 usable minute bars')
    cut=int(len(d)*.7)
    train=d.iloc[:cut-1]
    test=d.iloc[cut:].copy()
    model=(HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,l2_regularization=10,random_state=42)
           if train.label.nunique()>1 else DummyClassifier(strategy='prior'))
    model.fit(train[FEATURES],train.label.astype(int))
    classes=list(model.classes_)
    p=model.predict_proba(test[FEATURES])[:,classes.index(1)] if 1 in classes else np.zeros(len(test))
    test['prob_up']=p
    test['decision']=np.where(p>=probability_cutoff,'BUY','SELL')
    # A decision on bar t can execute only at bar t+1 open. Skip gaps and don't fill at unknown prices.
    # Maintain long-only position, 100% cash or 100% BTC, no margin, no shorts.
    cash=float(initial); btc=0.; rows=[]; trades=0
    cost=(fee_bps+slippage_bps)/10000
    for i in range(len(test)-1):
        now=test.index[i]; nxt=test.index[i+1]
        if nxt-now!=pd.Timedelta(minutes=1):
            continue
        decision=str(test.decision.iloc[i]); price=float(test.open.iloc[i+1]); executed='HOLD'
        if decision=='BUY' and btc==0 and cash>0:
            btc=cash/(price*(1+cost)); cash=0.; executed='BUY'; trades+=1
        elif decision=='SELL' and btc>0:
            cash=btc*price*(1-cost); btc=0.; executed='SELL'; trades+=1
        equity=cash+btc*float(test.close.iloc[i+1])
        rows.append({'decision_time':now,'execution_time':nxt,'decision':decision,
                     'executed':executed,'prob_up':float(p[i]),'fill_open':price,
                     'btc_held':btc,'cash':cash,'equity':equity})
    log=pd.DataFrame(rows)
    if log.empty: raise ValueError('No consecutive test candles for execution')
    # Liquidation value at last close after an estimated sell cost.
    last_close=float(test.close.loc[log.execution_time.iloc[-1]])
    ending=float(cash+btc*last_close*(1-cost))
    first_open=float(log.fill_open.iloc[0]); baseline=initial*last_close/first_open
    equity=log.equity
    metrics={'initial':initial,'ending':ending,'return_pct':ending/initial-1,
             'buy_hold_end':baseline,'buy_hold_pct':baseline/initial-1,
             'trades':trades,'decisions':len(log),
             'accuracy':float(accuracy_score(test.label.astype(int),p>=.5)),
             'auc':float(roc_auc_score(test.label.astype(int),p)) if test.label.nunique()>1 else None,
             'max_drawdown':float((equity/equity.cummax()-1).min()),
             'test_start':str(test.index[0]),'test_end':str(test.index[-1]),
             'latest_decision':str(test.decision.iloc[-1]),'latest_probability':float(p[-1]),
             'latest_bar':str(test.index[-1])}
    return metrics,log,test
