import sqlite3
import pandas as pd
from datetime import timezone

def connect(path):
    db=sqlite3.connect(path,timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS events (slot TEXT PRIMARY KEY, signal_time TEXT, forecast REAL, action TEXT, price REAL, note TEXT)')
    db.execute('CREATE TABLE IF NOT EXISTS trades (id INTEGER PRIMARY KEY AUTOINCREMENT, entry_time TEXT, entry_price REAL, exit_time TEXT, exit_price REAL, allocation REAL, pnl REAL)')
    db.execute('CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)')
    db.execute("INSERT OR IGNORE INTO state VALUES ('balance','1000')")
    db.commit();return db

def balance(db):return float(db.execute("SELECT value FROM state WHERE key='balance'").fetchone()[0])
def position(db):
    return db.execute('SELECT id,entry_time,entry_price,allocation FROM trades WHERE exit_time IS NULL ORDER BY id DESC LIMIT 1').fetchone()
def close_if_due(db,now,price,cost_bps):
    pos=position(db)
    if not pos:return None
    id_,entered,entry,allocated=pos
    if (now-pd.Timestamp(entered)).total_seconds()<600:return None
    pnl=allocated*((price/entry)-1-cost_bps/10000)
    with db:
        db.execute('UPDATE trades SET exit_time=?,exit_price=?,pnl=? WHERE id=?',(now.isoformat(),price,pnl,id_))
        db.execute("UPDATE state SET value=? WHERE key='balance'",(str(balance(db)+pnl),))
    return pnl

def act(db,now,price,forecast,signal_bar,edge=.012,cost_bps=30,allocation=.25):
    ny=now.tz_convert('America/New_York')
    # 10-minute clock slots aligned to exchange local time; no opening after 15:40.
    slot=ny.floor('10min')
    slot_key=slot.isoformat()
    if db.execute('SELECT 1 FROM events WHERE slot=?',(slot_key,)).fetchone():return 'Already evaluated this slot'
    allowed=(ny.weekday()<5 and (ny.hour>9 or (ny.hour==9 and ny.minute>=40)) and (ny.hour<15 or (ny.hour==15 and ny.minute<=40)))
    action='HOLD';note='No qualified entry'
    if not allowed:note='Outside entry hours'
    elif position(db):note='Position already open'
    elif forecast>cost_bps/10000+edge:
        action='BUY';note='Virtual entry, 25% allocation'
    with db:
        db.execute('INSERT INTO events VALUES (?,?,?,?,?,?)',(slot_key,now.isoformat(),forecast,action,price,note))
        if action=='BUY':db.execute('INSERT INTO trades (entry_time,entry_price,allocation) VALUES (?,?,?)',(now.isoformat(),price,balance(db)*allocation))
    return action
