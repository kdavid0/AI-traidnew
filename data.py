from datetime import datetime, timedelta, timezone
import pandas as pd
import requests

STOCKS = ['SPY','MSFT','NVDA','TSLA','AAPL','AMD','GLD','IAU']
SYMBOLS = STOCKS + ['BTC/USD']

def _fetch(url, params, headers=None, crypto=False, symbol=None):
    bars=[]
    with requests.Session() as session:
        for _ in range(30):
            r=session.get(url,params=params,headers=headers,timeout=25)
            if not r.ok:
                raise RuntimeError(f'Market data HTTP {r.status_code}: {r.text[:180]}')
            payload=r.json()
            bars.extend(payload.get('bars',{}).get(symbol,[]) if crypto else payload.get('bars',[]))
            token=payload.get('next_page_token')
            if not token: break
            params['page_token']=token
        else: raise RuntimeError('Too many data pages')
    if not bars: raise RuntimeError('No bars returned; market or provider may be unavailable')
    d=pd.DataFrame(bars)
    d.index=pd.DatetimeIndex(pd.to_datetime(d['t'],utc=True)).tz_convert('America/New_York')
    d=d.rename(columns={'o':'open','h':'high','l':'low','c':'close','v':'volume'})
    d=d[['open','high','low','close','volume']].astype(float)
    d=d[~d.index.duplicated(keep='last')].sort_index()
    return d if crypto else d.between_time('09:30','15:55')

def bars(symbol,key='',secret='',feed='iex',days=35):
    end=datetime.now(timezone.utc)-timedelta(minutes=6)
    start=end-timedelta(days=days)
    params={'timeframe':'5Min','start':start.isoformat(),'end':end.isoformat(),'limit':10000,'sort':'asc'}
    if symbol=='BTC/USD':
        params['symbols']=symbol
        return _fetch('https://data.alpaca.markets/v1beta3/crypto/us/bars',params,crypto=True,symbol=symbol)
    if symbol not in STOCKS: raise ValueError('Unsupported symbol')
    if not key or not secret: raise ValueError('Missing Alpaca credentials in Streamlit Secrets')
    params.update({'feed':feed,'adjustment':'all'})
    headers={'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret}
    return _fetch(f'https://data.alpaca.markets/v2/stocks/{symbol}/bars',params,headers=headers)
