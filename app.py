import os
from datetime import datetime,timezone
import pandas as pd
import numpy as np
import streamlit as st
from data_sources import bars,last_trade
from engine import forecast
from trader import connect,balance,position,record_quote,evaluate,decide,close_position

st.set_page_config(page_title='Tesla Adaptive Live | Decisions & Accuracy',layout='wide')
st.title('Tesla Adaptive Ridge | Live decisions and accuracy')
st.caption('5-second IEX price polling, 10-minute model decisions, adaptive virtual BUY/SELL/HOLD. No real broker orders.')
st.warning('Experimental paper trading only. Positive returns are not established. The dashboard must remain open; local data may be lost on cloud restarts.')
try:key=st.secrets['ALPACA_API_KEY'];secret=st.secrets['ALPACA_SECRET_KEY']
except Exception:st.error('Set ALPACA_API_KEY and ALPACA_SECRET_KEY in Streamlit Secrets');st.stop()
db_path=os.environ.get('TESLA_DB_PATH','tesla_live10.sqlite')
@st.cache_data(ttl=240,show_spinner=False)
def history(k,s):return bars(k,s)

@st.fragment(run_every='5s')
def live():
 now=pd.Timestamp(datetime.now(timezone.utc))
 try:
  price,quote_time=last_trade(key,secret)
  age=(now-quote_time).total_seconds();ny=now.tz_convert('America/New_York')
  regular=ny.weekday()<5 and (ny.hour>9 or (ny.hour==9 and ny.minute>=30)) and ny.hour<16
  db=connect(db_path)
  if 0<=age<=30 and regular:
   record_quote(db,quote_time,price);evaluate(db,now)
   # Safety exit near close, independent of model decision slot.
   if ny.hour==15 and ny.minute>=50 and position(db):close_position(db,now,price,30)
   slot=ny.floor('10min').isoformat()
   if not db.execute('SELECT 1 FROM predictions WHERE slot=?',(slot,)).fetchone():
    hist=history(key,secret);pred,n,bar_time=forecast(hist,now)
    if (now-bar_time).total_seconds()<=900:decide(db,now,price,pred)
    else:st.warning('Five-minute bars stale: no decision.')
  else:st.caption('No new virtual trades: market closed or quote stale.')
  a,b,c,d=st.columns(4)
  a.metric('Latest TSLA IEX trade',f'${price:,.2f}')
  b.metric('Price age',f'{age:.0f}s')
  c.metric('Realized virtual balance',f'${balance(db):,.2f}')
  p=position(db);d.metric('Position','OPEN' if p else 'CASH')
  preds=pd.read_sql_query('SELECT * FROM predictions ORDER BY time',db)
  trades=pd.read_sql_query('SELECT * FROM trades ORDER BY entry_time',db)
  events=pd.read_sql_query('SELECT * FROM events ORDER BY signal_time DESC LIMIT 100',db)
  st.subheader('Forward prediction accuracy')
  evaluated=preds.dropna(subset=['actual']).copy()
  if len(evaluated):
   mae=np.mean(np.abs(evaluated.predicted-evaluated.actual))
   directional=np.mean((evaluated.predicted>0)==(evaluated.actual>0))
   majority=max(np.mean(evaluated.actual>0),np.mean(evaluated.actual<=0))
   x,y,z=st.columns(3)
   x.metric('Evaluated forecasts',len(evaluated));y.metric('Direction accuracy',f'{directional:.1%}');z.metric('Majority baseline',f'{majority:.1%}')
   st.metric('Return MAE',f'{mae:.3%}')
   st.line_chart(evaluated.set_index('time')[['predicted','actual']])
  else:st.info('Accuracy appears after the first 10-minute forecasts mature and fresh quotes are available.')
  st.subheader('Trading performance')
  done=trades.dropna(subset=['pnl'])
  if len(done):
   wins=(done.pnl>0).mean();gain=done.loc[done.pnl>0,'pnl'].sum();loss=-done.loc[done.pnl<0,'pnl'].sum()
   cols=st.columns(4)
   cols[0].metric('Closed trades',len(done));cols[1].metric('Win rate',f'{wins:.1%}')
   cols[2].metric('Net realized P/L',f'${done.pnl.sum():+.2f}');cols[3].metric('Profit factor',f'{gain/loss:.2f}' if loss>0 else 'N/A')
   equity=1000+done.pnl.cumsum();st.line_chart(pd.DataFrame({'Virtual balance':equity.values},index=done.exit_time))
  else:st.info('No closed virtual trades yet.')
  if p:st.info(f'Open virtual position: ${p[3]:.2f} allocated at ${p[2]:.2f}. Unrealized P/L after estimated costs: ${p[3]*(price/p[2]-1-.003):+.2f}')
  st.subheader('Latest decisions');st.dataframe(events,use_container_width=True)
  st.subheader('Forecast history');st.dataframe(preds.tail(100).iloc[::-1],use_container_width=True)
  st.subheader('Trade history');st.dataframe(trades.tail(100).iloc[::-1],use_container_width=True)
  st.download_button('Download predictions',preds.to_csv(index=False),'tsla_live_predictions.csv',key='p')
  st.download_button('Download trades',trades.to_csv(index=False),'tsla_live_trades.csv',key='t')
  db.close()
 except Exception as e:st.error(f'Live update error: {e}')
live()
