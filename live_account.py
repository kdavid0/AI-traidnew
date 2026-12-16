"""Virtual account with idempotent one-decision-per-candle executions. Local SQLite is ephemeral on Streamlit Cloud."""
import sqlite3
from pathlib import Path
import pandas as pd

DB=Path('/tmp/btc_live_5s_paper.sqlite3')

def conn():
    c=sqlite3.connect(DB,timeout=15)
    c.execute('CREATE TABLE IF NOT EXISTS account (id INTEGER PRIMARY KEY, cash REAL, btc REAL, initial REAL)')
    c.execute('''CREATE TABLE IF NOT EXISTS decisions (
      candle TEXT PRIMARY KEY, action TEXT, probability REAL, quote_time TEXT,
      bid REAL, ask REAL, execution TEXT, cash REAL, btc REAL, equity REAL)''')
    c.commit()
    return c

def process(candle,action,probability,quote,initial,fee_bps,slip_bps):
    if action not in ('BUY','SELL'): raise ValueError('Invalid action')
    cost=(fee_bps+slip_bps)/10000
    if not (0<=cost<.2): raise ValueError('Invalid trading cost')
    candle=str(pd.Timestamp(candle).tz_convert('UTC'))
    with conn() as c:
        c.execute('BEGIN IMMEDIATE')
        account=c.execute('SELECT cash,btc,initial FROM account WHERE id=1').fetchone()
        if account is None:
            c.execute('INSERT INTO account(id,cash,btc,initial) VALUES (1,?,?,?)',(initial,0.,initial))
            cash,btc,original=initial,0.,initial
        else: cash,btc,original=account
        exists=c.execute('SELECT 1 FROM decisions WHERE candle=?',(candle,)).fetchone()
        if not exists:
            execution='HOLD'
            if action=='BUY' and cash>0:
                btc=cash/(quote['ask']*(1+cost));cash=0.;execution='BUY'
            elif action=='SELL' and btc>0:
                cash=btc*quote['bid']*(1-cost);btc=0.;execution='SELL'
            equity=cash+btc*quote['bid']*(1-cost)
            c.execute('UPDATE account SET cash=?,btc=? WHERE id=1',(cash,btc))
            c.execute('''INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?)''',
                      (candle,action,probability,quote['time'],quote['bid'],quote['ask'],execution,cash,btc,equity))
        rows=c.execute('SELECT * FROM decisions ORDER BY candle DESC LIMIT 3000').fetchall()
        cols=[x[1] for x in c.execute('PRAGMA table_info(decisions)').fetchall()]
        account=c.execute('SELECT cash,btc,initial FROM account WHERE id=1').fetchone()
    return account,pd.DataFrame(rows,columns=cols)

def reset():
    with conn() as c:
        c.execute('DELETE FROM decisions');c.execute('DELETE FROM account')
