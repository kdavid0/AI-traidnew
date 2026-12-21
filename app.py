import os
from datetime import datetime,timezone
import pandas as pd
import streamlit as st
from data_sources import bars,last_trade
from engine import forecast
from trader import connect,balance,position,close_if_due,act

st.set_page_config(page_title='Tesla Adaptive Live 10m',layout='wide')
st.title('Tesla Adaptive Ridge | Live 10-minute paper trading')
st.caption('Market data polled every 5 seconds while this page is open. Virtual trades only; no broker orders.')
st.warning('This is an experimental paper simulator. The model has not demonstrated positive forward returns. IEX quotes can differ from executable prices.')
try:
    key=st.secrets['APCA_API_KEY_ID'];secret=st.secrets['APCA_API_SECRET_KEY']
except Exception:
    st.error('Add APCA_API_KEY_ID and APCA_API_SECRET_KEY to Streamlit Secrets.');st.stop()
# A persistent mounted volume is required for durable results across Streamlit Cloud restarts.
db_path=os.environ.get('TESLA_DB_PATH','tesla_live10.sqlite')
st.info('Keep this browser tab open for 5-second polling. Streamlit Cloud can sleep/restart; local SQLite may be lost on redeploy. For unattended durable trading use a scheduled worker and persistent database.')

@st.cache_data(ttl=240,show_spinner=False)
def history(k,s):return bars(k,s)

@st.fragment(run_every='5s')
def live():
    now=pd.Timestamp(datetime.now(timezone.utc))
    try:
        price,quote_time=last_trade(key,secret)
        age=(now-quote_time).total_seconds()
        ny=now.tz_convert('America/New_York')
        regular=(ny.weekday()<5 and (ny.hour>9 or (ny.hour==9 and ny.minute>=30)) and ny.hour<16)
        c1,c2,c3,c4=st.columns(4)
        c1.metric('TSLA latest IEX trade',f'${price:,.2f}')
        c2.metric('Quote age',f'{age:.0f} sec')
        c3.metric('Market session','OPEN' if regular else 'CLOSED')
        db=connect(db_path)
        # Do not use stale quotes for entry or exit.
        if regular and 0<=age<=30:
            closed=close_if_due(db,now,price,30)
            # Recalculate model only once per 10-minute slot, when price is fresh.
            slot=ny.floor('10min').isoformat()
            if not db.execute('SELECT 1 FROM events WHERE slot=?',(slot,)).fetchone():
                hist=history(key,secret)
                pred,n,bar_time=forecast(hist,now)
                if (now-bar_time).total_seconds()<=900:
                    act(db,now,price,pred,bar_time)
                else:st.warning('Historical bars are stale; no new decision.')
        else:st.caption('No trading: market closed or price stale.')
        c4.metric('Realized virtual balance',f'${balance(db):,.2f}')
        pos=position(db)
        if pos:
            unrealized=pos[3]*(price/pos[2]-1-0.003)
            st.info(f'OPEN virtual position | entry ${pos[2]:.2f} | allocated ${pos[3]:.2f} | estimated net P/L ${unrealized:+.2f}')
        events=pd.read_sql_query('SELECT * FROM events ORDER BY signal_time DESC LIMIT 100',db)
        trades=pd.read_sql_query('SELECT * FROM trades ORDER BY id DESC LIMIT 100',db)
        st.subheader('Latest decisions');st.dataframe(events,use_container_width=True)
        st.subheader('Virtual trades');st.dataframe(trades,use_container_width=True)
        st.download_button('Download decisions CSV',events.to_csv(index=False),'tsla_live_decisions.csv',key='decisions')
        st.download_button('Download trades CSV',trades.to_csv(index=False),'tsla_live_trades.csv',key='trades')
        db.close()
    except Exception as e:
        st.error(f'Live update failed: {e}')
live()
