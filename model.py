import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.dummy import DummyClassifier

COLS=['r1','r3','r5','r15','range','volrel','ma5','ma20','sigma','hour']

def build(d):
    f=d.copy(); c=f.close
    for n in (1,3,5,15): f[f'r{n}']=c.pct_change(n)
    f['range']=(f.high-f.low)/c
    f['volrel']=f.volume/f.volume.rolling(20).mean()
    f['ma5']=c/c.rolling(5).mean()-1
    f['ma20']=c/c.rolling(20).mean()-1
    f['sigma']=c.pct_change().rolling(20).std()
    f['hour']=f.index.hour
    f['future']=c.shift(-1)
    f['label']=np.where(f.future.notna(),(f.future>c).astype(float),np.nan)
    return f.replace([np.inf,-np.inf],np.nan)

def latest_prediction(raw):
    f=build(raw)
    usable=f.dropna(subset=COLS)
    # Require consecutive minute bars so a one-minute label really means one minute.
    nxt=pd.Series(f.index,index=f.index).shift(-1)
    valid=(nxt-f.index==pd.Timedelta(minutes=1))
    train=f[valid & f.label.notna()].dropna(subset=COLS).iloc[:-1]
    if len(train)<500: raise ValueError('Not enough consecutive training candles (need 500)')
    model=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,l2_regularization=10,random_state=42) if train.label.nunique()>1 else DummyClassifier(strategy='prior')
    model.fit(train[COLS],train.label.astype(int))
    last=usable.iloc[[-1]]
    classes=list(model.classes_)
    p=float(model.predict_proba(last[COLS])[0,classes.index(1)]) if 1 in classes else 0.
    return {'candle':last.index[-1], 'price':float(last.close.iloc[0]), 'prob':p, 'training_bars':len(train)}
