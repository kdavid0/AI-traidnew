from datetime import datetime,timedelta,timezone
import pandas as pd
import requests
import streamlit as st

URL='https://data.alpaca.markets/v1beta3/crypto/us'

def auth(key,secret):
    return {'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret}

@st.cache_data(ttl=40,show_spinner=False)
def candles(key,secret,days=4):
    now=datetime.now(timezone.utc)
    # End before current minute; only completed bars should enter features.
    end=now.replace(second=0,microsecond=0)-timedelta(seconds=1)
    start=end-timedelta(days=days)
    params={'symbols':'BTC/USD','timeframe':'1Min','start':start.isoformat(),
            'end':end.isoformat(),'limit':10000,'sort':'asc'}
    rows=[]
    with requests.Session() as session:
        for _ in range(15):
            r=session.get(URL+'/bars',headers=auth(key,secret),params=params,timeout=20)
            r.raise_for_status()
            body=r.json(); rows.extend(body.get('bars',{}).get('BTC/USD',[]))
            token=body.get('next_page_token')
            if not token: break
            params['page_token']=token
        else: raise ValueError('Too many data pages')
    if not rows: raise ValueError('No Bitcoin bars received')
    d=pd.DataFrame(rows)
    d.index=pd.DatetimeIndex(pd.to_datetime(d['t'],utc=True))
    d=d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})
    d=d[['open','high','low','close','volume']].astype(float)
    d=d[~d.index.duplicated(keep='last')].sort_index()
    return d[d.index < pd.Timestamp.now(tz='UTC').floor('min')]

@st.cache_data(ttl=4,show_spinner=False)
def quote(key,secret):
    r=requests.get(URL+'/latest/quotes',headers=auth(key,secret),params={'symbols':'BTC/USD'},timeout=12)
    r.raise_for_status()
    q=r.json().get('quotes',{}).get('BTC/USD')
    if not q: raise ValueError('No BTC quote returned')
    bid=float(q['bp']); ask=float(q['ap']); ts=pd.Timestamp(q['t']).tz_convert('UTC')
    age=(pd.Timestamp.now(tz='UTC')-ts).total_seconds()
    if bid<=0 or ask<bid or not -5<=age<=30: raise ValueError(f'Invalid or stale quote (age {age:.0f}s)')
    return {'bid':bid,'ask':ask,'time':ts.isoformat()}
