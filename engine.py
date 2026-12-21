import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score,brier_score_loss
from data_sources import GROUPS

POS={'beat','growth','record','profit','upgrade','surge','strong','approval','increase','partnership','expansion','outperform','delivery'}
NEG={'miss','decline','recall','lawsuit','downgrade','fall','weak','investigation','drop','cut','probe','delay','disappoint'}

def headline_score(title):
    words=set(''.join(ch.lower() if ch.isalpha() else ' ' for ch in title).split())
    return len(words&POS)-len(words&NEG)

def prepare(frames,articles,horizon=30,cost_bps=20):
    d=frames['TSLA'].copy(); c=d.close
    for n in (1,3,6,12):d[f'tsla_r{n}']=c.pct_change(n)
    d['range']=(d.high-d.low)/c
    d['volrel']=d.volume/d.volume.rolling(20).mean()
    d['volatility']=c.pct_change().rolling(20).std()
    d['ma20']=c/c.rolling(20).mean()-1
    d['hour']=d.index.hour;d['weekday']=d.index.dayofweek
    base=list(d.columns[5:])
    # External factors are lagged one full bar: only prior completed bars used.
    factor_names=[]
    for group,syms in GROUPS.items():
        for sym in syms:
            if sym not in frames:continue
            r=frames[sym].close.pct_change().shift(1)
            name='lag_'+sym
            d[name]=r.reindex(d.index).fillna(0.0)  # unavailable proxy bar: neutral return, not a dropped TSLA row
            factor_names.append(name)
    # Historical headlines: available strictly before the candle start, with a 5-minute publication buffer.
    events=[]
    for a in articles:
        if not a.get('created_at'):continue
        t=pd.Timestamp(a['created_at']).tz_convert('America/New_York')+pd.Timedelta(minutes=5)
        events.append((t,headline_score(a.get('headline',''))))
    if events:
        ev=pd.DataFrame(events,columns=['time','score']).set_index('time').sort_index()
        ev=ev.groupby(level=0).agg(score=('score','sum'),count=('score','size'))
        timeline=d.index.union(ev.index).sort_values()
        news=ev.reindex(timeline,fill_value=0)
        # rolling time windows, then align to Tesla candle start.
        d['news_score_60m']=news.score.rolling('60min',closed='left').sum().reindex(d.index).fillna(0)
        d['news_count_60m']=news['count'].rolling('60min',closed='left').sum().reindex(d.index).fillna(0)
    else:
        d['news_score_60m']=0.;d['news_count_60m']=0.
    news_cols=['news_score_60m','news_count_60m']
    steps=horizon//5
    dates=pd.Series(d.index.date,index=d.index)
    valid=dates.eq(dates.shift(-steps))
    d['future_return']=(c.shift(-steps)/c-1).where(valid)
    # Minimum movement must exceed assumed round-trip cost.
    threshold=cost_bps/10000
    d['target']=np.where(d.future_return.notna(),(d.future_return>threshold).astype(float),np.nan)
    return d.replace([np.inf,-np.inf],np.nan),base,factor_names,news_cols,threshold

def evaluate(d,features,horizon=30,folds=4):
    steps=horizon//5
    data=d.dropna(subset=features+['target']).copy()
    if len(data)<240:raise ValueError(f'Only {len(data)} usable rows; need at least 240. Increase lookback or check TSLA data availability.')
    # Expanding-window evaluation, disjoint test windows, horizon embargo.
    n=len(data); start=int(n*.45); edges=np.linspace(start,n,folds+1,dtype=int)
    parts=[]
    for k in range(folds):
        lo,hi=edges[k],edges[k+1]
        train=data.iloc[:max(0,lo-steps)];test=data.iloc[lo:hi].copy()
        if len(train)<100 or train.target.nunique()<2:continue
        model=HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,l2_regularization=8,random_state=42)
        model.fit(train[features],train.target.astype(int))
        test['probability']=model.predict_proba(test[features])[:,list(model.classes_).index(1)]
        test['fold']=k+1;parts.append(test)
    if not parts:raise ValueError('Insufficient class diversity for walk-forward tests')
    result=pd.concat(parts)
    return result

def summary(result,cutoff=.60):
    y=result.target.astype(int).to_numpy();p=result.probability.to_numpy();pred=(p>=cutoff).astype(int)
    tp=int(((pred==1)&(y==1)).sum());fp=int(((pred==1)&(y==0)).sum())
    tn=int(((pred==0)&(y==0)).sum());fn=int(((pred==0)&(y==1)).sum())
    return {'n':len(y),'accuracy':float((pred==y).mean()),'baseline':float(max(y.mean(),1-y.mean())),
            'event_rate':float(y.mean()),'auc':float(roc_auc_score(y,p)) if len(set(y))>1 else None,
            'brier':float(brier_score_loss(y,p)),'precision':tp/(tp+fp) if tp+fp else None,
            'recall':tp/(tp+fn) if tp+fn else None,'tp':tp,'fp':fp,'tn':tn,'fn':fn}

def correlations(frames):
    ts=frames['TSLA'].close.pct_change()
    rows=[]
    for group,syms in GROUPS.items():
        for sym in syms:
            if sym not in frames:continue
            joined=pd.concat([ts,frames[sym].close.pct_change()],axis=1,join='inner').dropna()
            if len(joined)>30:rows.append({'Group':group,'Symbol':sym,'Same-bar correlation':joined.iloc[:,0].corr(joined.iloc[:,1]),'Bars':len(joined)})
    return pd.DataFrame(rows)
