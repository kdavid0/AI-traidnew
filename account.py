import sqlite3
from pathlib import Path
import pandas as pd
DB=Path('/tmp/bitcoin_improved_account.sqlite3')

def connection():
    c=sqlite3.connect(DB,timeout=15)
    c.execute('CREATE TABLE IF NOT EXISTS wallet (id INTEGER PRIMARY KEY,cash REAL,btc REAL,initial REAL)')
    c.execute('''CREATE TABLE IF NOT EXISTS decisions (
      candle TEXT PRIMARY KEY, decision TEXT, probability REAL, reference_close REAL,
      quote_time TEXT, bid REAL, ask REAL, executed TEXT, cash REAL, btc REAL,
      equity REAL, actual_up INTEGER, correct INTEGER)''')
    c.commit();return c

def apply(pred,decision,q,initial,fee,slip):
    candle=pred['candle'].isoformat();cost=(fee+slip)/10000
    with connection() as c:
        c.execute('BEGIN IMMEDIATE')
        wallet=c.execute('SELECT cash,btc,initial FROM wallet WHERE id=1').fetchone()
        if wallet is None:
            c.execute('INSERT INTO wallet VALUES (1,?,?,?)',(initial,0.,initial))
            cash,btc,initial_value=float(initial),0.,float(initial)
        else: cash,btc,initial_value=wallet
        exists=c.execute('SELECT 1 FROM decisions WHERE candle=?',(candle,)).fetchone()
        if not exists:
            executed='HOLD'
            if decision=='BUY' and cash>0:
                btc=cash/(q['ask']*(1+cost));cash=0.;executed='BUY'
            elif decision=='SELL' and btc>0:
                cash=btc*q['bid']*(1-cost);btc=0.;executed='SELL'
            equity=cash+btc*q['bid']*(1-cost)
            c.execute('UPDATE wallet SET cash=?,btc=? WHERE id=1',(cash,btc))
            c.execute('''INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                      (candle,decision,pred['prob'],pred['price'],q['time'],q['bid'],q['ask'],executed,cash,btc,equity,None,None))
    return state()

def settle(bars):
    with connection() as c:
        pending=c.execute('SELECT candle,reference_close,probability FROM decisions WHERE actual_up IS NULL').fetchall()
        for candle,reference,p in pending:
            ts=pd.Timestamp(candle)
            due=ts+pd.Timedelta(minutes=1)
            if due not in bars.index: continue
            outcome=int(float(bars.loc[due,'close'])>reference)
            predicted=int(p>=.5)
            c.execute('UPDATE decisions SET actual_up=?,correct=? WHERE candle=?',(outcome,int(outcome==predicted),candle))

def state():
    with connection() as c:
        wallet=c.execute('SELECT cash,btc,initial FROM wallet WHERE id=1').fetchone()
        df=pd.read_sql_query('SELECT * FROM decisions ORDER BY candle DESC LIMIT 5000',c)
    return wallet,df

def reset():
    with connection() as c:
        c.execute('DELETE FROM decisions');c.execute('DELETE FROM wallet')
