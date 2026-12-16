"""Alpaca BTC/USD one-minute historical candles (completed candles only)."""
from datetime import datetime, timedelta, timezone
import pandas as pd
import requests

def get_bitcoin_bars(days=10):
    now=datetime.now(timezone.utc)
    # Request only completed 1-minute candles; provider timestamps are bar start times.
    end=now.replace(second=0,microsecond=0)-timedelta(minutes=1)
    start=end-timedelta(days=days)
    params={'symbols':'BTC/USD','timeframe':'1Min','start':start.isoformat(),
            'end':end.isoformat(),'limit':10000,'sort':'asc'}
    rows=[]
    with requests.Session() as session:
        for _ in range(15):
            r=session.get('https://data.alpaca.markets/v1beta3/crypto/us/bars',params=params,timeout=25)
            if not r.ok: raise RuntimeError(f'Alpaca HTTP {r.status_code}: {r.text[:160]}')
            body=r.json()
            rows.extend(body.get('bars',{}).get('BTC/USD',[]))
            token=body.get('next_page_token')
            if not token: break
            params['page_token']=token
        else: raise RuntimeError('Too many data pages')
    if not rows: raise RuntimeError('Alpaca returned no BTC/USD bars')
    d=pd.DataFrame(rows)
    d.index=pd.DatetimeIndex(pd.to_datetime(d['t'],utc=True))
    d=d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})
    d=d[['open','high','low','close','volume']].astype(float)
    d=d[~d.index.duplicated(keep='last')].sort_index()
    # Remove incomplete last minute if returned despite requested end.
    return d[d.index < now.replace(second=0,microsecond=0)]
