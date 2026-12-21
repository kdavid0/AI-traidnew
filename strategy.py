import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier,HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score,brier_score_loss

def experiment(d,base,factors,news,horizon=30,cost_bps=30,capital=1000):
    """Chronological selection on validation; untouched final 20% for report."""
    steps=horizon//5
    sets={'Price':base,'Price + market':base+factors,'Price + market + news':base+factors+news}
    sets={k:list(dict.fromkeys(v)) for k,v in sets.items() if v and (news or k!='Price + market + news')}
    # All models share the same samples to avoid misleading comparisons.
    allcols=list(dict.fromkeys(sum(sets.values(),[])))
    x=d.dropna(subset=base+['future_return']).copy()
    x[allcols]=x[allcols].replace([np.inf,-np.inf],np.nan).fillna(0)
    n=len(x)
    if n<350:raise ValueError(f'Only {n} usable rows; need at least 350 for training, validation and untouched test.')
    a=int(n*.55);b=int(n*.80)
    # Embargo training labels whose 30-minute outcome extends into next split.
    train=x.iloc[:a-steps];val=x.iloc[a:b];dev=x.iloc[:b-steps];test=x.iloc[b:].copy()
    if min(len(train),len(val),len(test))<60:raise ValueError('Insufficient observations in chronological split.')
    # Test candidate horizons and feature groups separately; this function handles one horizon.
    candidates=[]
    for name,cols in sets.items():
        for leaf in (7,15):
            for threshold in (.55,.65,.75):
                clf=HistGradientBoostingClassifier(max_iter=80,max_leaf_nodes=leaf,l2_regularization=15,random_state=42)
                reg=HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=leaf,l2_regularization=15,random_state=42)
                if train.target.nunique()<2:continue
                clf.fit(train[cols],train.target.astype(int));reg.fit(train[cols],train.future_return)
                pv=clf.predict_proba(val[cols])[:,list(clf.classes_).index(1)]
                rv=reg.predict(val[cols]);pv=np.asarray(pv)
                # Validation-only candidate selection based on net strategy returns; no test tuning.
                sim=simulate(val,pv,rv,threshold,steps,cost_bps,capital)
                candidates.append((sim['ending'],name,leaf,threshold,cols))
    if not candidates:raise ValueError('Training labels contain only one outcome.')
    # Conservative fallback: if no positive validation strategy, do not claim a winning model.
    best=max(candidates,key=lambda z:z[0]);_,name,leaf,threshold,cols=best
    # Reject strategies that did not outperform cash in validation.
    if best[0]<=capital:
        return {'ending':float(capital),'return_pct':0.0,'trades':pd.DataFrame(), 'count':0, 'win_rate':None,'max_drawdown_pct':0.0,'model':'CASH (no validated edge)','leaf':None,'threshold':threshold,'validation_balance':best[0],'n':len(test),'accuracy':None,'baseline':float(max(test.target.mean(),1-test.target.mean())),'auc':None,'brier':None,'precision':None,'tp':0,'fp':0,'train_rows':len(train),'validation_rows':len(val),'predictions':pd.DataFrame({'time':test.index,'target':test.target.values})}
    clf=HistGradientBoostingClassifier(max_iter=80,max_leaf_nodes=leaf,l2_regularization=15,random_state=42)
    reg=HistGradientBoostingRegressor(max_iter=80,max_leaf_nodes=leaf,l2_regularization=15,random_state=42)
    clf.fit(dev[cols],dev.target.astype(int));reg.fit(dev[cols],dev.future_return)
    p=clf.predict_proba(test[cols])[:,list(clf.classes_).index(1)]
    r=reg.predict(test[cols])
    result=simulate(test,p,r,threshold,steps,cost_bps,capital)
    y=test.target.astype(int).to_numpy()
    pred=p>=threshold
    tp=int(((pred==1)&(y==1)).sum());fp=int(((pred==1)&(y==0)).sum())
    result.update(model=name,leaf=leaf,threshold=threshold,validation_balance=best[0],n=len(test),
                  accuracy=float((pred==y).mean()),baseline=float(max(y.mean(),1-y.mean())),
                  auc=float(roc_auc_score(y,p)) if len(set(y))>1 else None,
                  brier=float(brier_score_loss(y,p)),precision=tp/(tp+fp) if tp+fp else None,
                  tp=tp,fp=fp,train_rows=len(train),validation_rows=len(val))
    result['predictions']=pd.DataFrame({'time':test.index,'probability':p,'expected_return':r,'actual_return':test.future_return.values,'target':y,'signal':pred})
    return result

def simulate(frame,prob,expected,threshold,steps,cost_bps,capital):
    """Long-only, one position, next available 5m close entry, fixed-horizon exit; skip gaps/overnight."""
    prob=np.asarray(prob);expected=np.asarray(expected);balance=float(capital);trades=[];equity=[balance]
    i=0;fee=cost_bps/10000
    while i<len(frame)-steps-1:
        if prob[i]<threshold or expected[i]<=fee:
            i+=1;continue
        entry=i+1;exit_i=entry+steps
        if exit_i>=len(frame):break
        # Avoid crossing overnight and missing-bar time gaps.
        if frame.index[entry].date()!=frame.index[exit_i].date() or (frame.index[exit_i]-frame.index[entry]).total_seconds()>steps*300+60:
            i+=1;continue
        gross=frame.close.iloc[exit_i]/frame.close.iloc[entry]-1
        net=(1+gross)*(1-fee)-1
        balance*=1+net;equity.append(balance)
        trades.append({'signal_time':frame.index[i], 'entry_time':frame.index[entry], 'exit_time':frame.index[exit_i], 'gross_return':gross,'net_return':net,'balance':balance})
        i=exit_i+1
    trades=pd.DataFrame(trades)
    curve=np.asarray(equity);dd=float(np.min(curve/np.maximum.accumulate(curve)-1))
    return {'ending':balance,'return_pct':(balance/capital-1)*100,'trades':trades,'count':len(trades),
            'win_rate':float((trades.net_return>0).mean()) if len(trades) else None,'max_drawdown_pct':dd*100}
