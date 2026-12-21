import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

FEATURES = ['r1','r2','r3','r6','r12','r24','v3','v6','v12','v24','ma3','ma6','ma12','ma24','hour','weekday']

def features(bars):
    d=bars.sort_index().copy(); c=d['close']
    for n in (1,2,3,6,12,24): d[f'r{n}']=c.pct_change(n)
    for n in (3,6,12,24):
        d[f'v{n}']=c.pct_change().rolling(n).std()
        d[f'ma{n}']=c/c.rolling(n).mean()-1
    ny=d.index.tz_convert('America/New_York')
    d['hour']=ny.hour+ny.minute/60;d['weekday']=ny.dayofweek
    # Two completed five-minute bars ahead. Exclude overnight targets.
    d['target']=c.shift(-2)/c-1
    d['target_end']=pd.Series(d.index,index=d.index).shift(-2)
    same=pd.Series(ny.date,index=d.index).eq(pd.Series(ny.date,index=d.index).shift(-2))
    d.loc[~same,'target']=np.nan
    return d.replace([np.inf,-np.inf],np.nan)

def forecast(bars,now,window=32,alpha=.1,recency=.7):
    d=features(bars).dropna(subset=FEATURES)
    if len(d)<50: raise ValueError('Need at least 50 completed five-minute bars')
    latest=d.iloc[[-1]]
    # Only fit outcomes fully known at prediction time.
    train=d[(d.target_end.notna()) & (d.target_end<=pd.Timestamp(now))].dropna(subset=['target']).tail(window)
    if len(train)<20:raise ValueError('Insufficient matured training labels')
    scaler=StandardScaler().fit(train[FEATURES])
    ages=np.arange(len(train)-1,-1,-1)
    weights=np.power(recency,ages/max(1,len(train)-1))
    model=Ridge(alpha=alpha).fit(scaler.transform(train[FEATURES]),train.target,sample_weight=weights)
    return float(model.predict(scaler.transform(latest[FEATURES]))[0]),len(train),d.index[-1]
