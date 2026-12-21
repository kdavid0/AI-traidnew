import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

FEATURES=['r1','r2','r3','r6','r12','r24','v3','v6','v12','v24','ma3','ma6','ma12','ma24','hour','weekday']
def dataset(bars):
 d=bars.copy().sort_index();c=d.close
 # Indicators from completed bars; target is next 6 five-minute closes.
 for n in (1,2,3,6,12,24):d[f'r{n}']=c.pct_change(n)
 for n in (3,6,12,24):
  d[f'v{n}']=c.pct_change().rolling(n).std()
  d[f'ma{n}']=c/c.rolling(n).mean()-1
 d['hour']=d.index.hour+d.index.minute/60;d['weekday']=d.index.dayofweek
 d['future_return']=c.shift(-6)/c-1
 d['future_time']=pd.Series(d.index,index=d.index).shift(-6)
 same_day=pd.Series(d.index.date,index=d.index).eq(pd.Series(d.index.date,index=d.index).shift(-6))
 d.loc[~same_day,'future_return']=np.nan
 return d.replace([np.inf,-np.inf],np.nan)

def predict_rolling(d,window=32,alpha=.1,recency=.7):
 # A historical target is known only after its horizon is complete.
 # Use at least a 6-bar embargo between the signal and training examples.
 data=d.dropna(subset=FEATURES).copy();idx=data.index
 out=[]
 for i in range(40,len(data)):
  history=data.iloc[max(0,i-6-window):i-6].dropna(subset=['future_return'])
  if len(history)<12:continue
  sc=StandardScaler().fit(history[FEATURES]);age=np.arange(len(history)-1,-1,-1)
  w=np.power(recency,age/max(1,len(history)-1))
  m=Ridge(alpha=alpha).fit(sc.transform(history[FEATURES]),history.future_return,sample_weight=w)
  forecast=float(m.predict(sc.transform(data.iloc[[i]][FEATURES]))[0])
  out.append({'time':idx[i],'predicted_return':forecast,'actual_return':data.future_return.iloc[i],
              'signal_close':data.close.iloc[i]})
 return pd.DataFrame(out)

def backtest(bars,forecasts,starting=1000.,cost_bps=30.,edge=.012,allocation=.25):
 # Next bar OPEN execution, close after 30 minutes using first bar opening at/after exit time.
 cash=float(starting);trades=[];next_free=None
 for row in forecasts.itertuples():
  if next_free is not None and row.time<next_free:continue
  if row.predicted_return<=cost_bps/10000+edge:continue
  entry_candidates=bars.index[bars.index>row.time]
  if len(entry_candidates)==0:continue
  entry=entry_candidates[0];exit_at=entry+pd.Timedelta(minutes=30)
  exit_candidates=bars.index[bars.index>=exit_at]
  if len(exit_candidates)==0:continue
  exit_=exit_candidates[0]
  if entry.date()!=exit_.date() or exit_-entry>pd.Timedelta(minutes=35):continue
  ret=bars.loc[exit_,'open']/bars.loc[entry,'open']-1-cost_bps/10000
  pnl=cash*allocation*ret;cash+=pnl;next_free=exit_
  trades.append({'signal_time':row.time,'entry_time':entry,'exit_time':exit_,
                 'predicted_return':row.predicted_return,'net_return_on_position':ret,'pnl_usd':pnl,'balance':cash})
 return cash,pd.DataFrame(trades)
