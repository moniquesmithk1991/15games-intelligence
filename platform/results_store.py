"""Prospective research ledger. Manual results are explicitly unverified."""
import sqlite3, os, math
from pathlib import Path
from datetime import datetime, timezone, timedelta
from model_engine import MARKETS
from fixture_service import utc
def now(): return datetime.now(timezone.utc).isoformat()
def connect():
    p=Path(os.getenv("FIFTEEN_RESULTS_DB",str(Path.home()/".15games"/"results.sqlite")))
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    c=sqlite3.connect(p,timeout=30)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS fixtures(id TEXT PRIMARY KEY,league TEXT NOT NULL,home TEXT NOT NULL,away TEXT NOT NULL,kickoff TEXT NOT NULL,UNIQUE(league,home,away,kickoff));
    CREATE TABLE IF NOT EXISTS predictions(id INTEGER PRIMARY KEY,fixture_id TEXT NOT NULL REFERENCES fixtures(id),market TEXT NOT NULL,probability REAL NOT NULL,model TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(fixture_id,market,model));
    CREATE TABLE IF NOT EXISTS results(fixture_id TEXT PRIMARY KEY REFERENCES fixtures(id),hg INTEGER,ag INTEGER,void INTEGER NOT NULL,source TEXT NOT NULL,recorded_at TEXT NOT NULL);
    """)
    for t in ("fixtures","predictions","results"):
        for action in ("UPDATE","DELETE"):
            c.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{t}_{action} BEFORE {action} ON {t} BEGIN SELECT RAISE(ABORT,'Immutable ledger'); END")
    return c
def record(d):
    if d["market"] not in MARKETS or not math.isfinite(d["probability"]) or not 0<=d["probability"]<=1: raise ValueError("Invalid market or probability")
    k=utc(d["kickoff"])
    c=connect()
    try:
        with c:
            c.execute("BEGIN IMMEDIATE")
            stamp=now()
            if k<=stamp: raise ValueError("Kickoff already passed")
            f=(d["fixture_id"],d["league"],d["home"],d["away"],k)
            if d["home"]==d["away"]: raise ValueError("Invalid teams")
            c.execute("INSERT OR IGNORE INTO fixtures VALUES(?,?,?,?,?)",f)
            old=c.execute("SELECT * FROM fixtures WHERE id=?",(f[0],)).fetchone()
            if old is None or tuple(old)!=f: raise ValueError("Fixture identity conflict")
            i=c.execute("INSERT INTO predictions(fixture_id,market,probability,model,created_at) VALUES(?,?,?,?,?)",(f[0],d["market"],d["probability"],"manual_research",stamp)).lastrowid
        return {"id":i,"created_at":stamp,"model":"manual_research"}
    except sqlite3.IntegrityError: raise ValueError("Duplicate or conflicting prediction") from None
    finally: c.close()
def settle(d):
    if not d["source"].strip(): raise ValueError("Result source required")
    if not d["void"] and (d["hg"] is None or d["ag"] is None): raise ValueError("Regulation score required")
    if d["void"] and (d["hg"] is not None or d["ag"] is not None): raise ValueError("Void must not include score")
    c=connect()
    try:
        with c:
            c.execute("BEGIN IMMEDIATE")
            f=c.execute("SELECT kickoff FROM fixtures WHERE id=?",(d["fixture_id"],)).fetchone()
            if not f or datetime.fromisoformat(f[0])+timedelta(hours=2)>datetime.now(timezone.utc): raise ValueError("Unknown fixture or too early to settle")
            c.execute("INSERT INTO results VALUES(?,?,?,?,?,?)",(d["fixture_id"],d["hg"],d["ag"],int(d["void"]),d["source"],now()))
        return {"status":"manual_unverified"}
    except sqlite3.IntegrityError: raise ValueError("Result already recorded") from None
    finally: c.close()
def outcome(m,h,a):
    if m.startswith("Over "): return h+a>float(m.split()[1])
    if m.startswith("Under "): return h+a<float(m.split()[1])
    if m.startswith("Home ") and m.endswith("+"): return h>=int(m.split()[1][:-1])
    if m.startswith("Away ") and m.endswith("+"): return a>=int(m.split()[1][:-1])
    return {"Home win":h>a,"Draw":h==a,"Away win":a>h,"1X":h>=a,"X2":a>=h,"12":h!=a,"BTTS yes":h>0 and a>0,"BTTS no":h==0 or a==0}[m]
def report():
    c=connect()
    try:
        rows=[dict(r) for r in c.execute("SELECT p.*,f.league,f.home,f.away,f.kickoff,r.hg,r.ag,r.void,r.source,r.recorded_at FROM predictions p JOIN fixtures f ON f.id=p.fixture_id LEFT JOIN results r ON r.fixture_id=f.id ORDER BY p.id DESC")]
        groups={}
        for r in rows:
            r["status"]="pending" if r["recorded_at"] is None else "void" if r["void"] else "win" if outcome(r["market"],r["hg"],r["ag"]) else "loss"
            if r["status"] in ("win","loss"):
                g=groups.setdefault(r["market"],{"n":0,"wins":0,"brier_sum":0.0})
                y=int(r["status"]=="win");g["n"]+=1;g["wins"]+=y;g["brier_sum"]+=(r["probability"]-y)**2
        for g in groups.values(): g["accuracy"]=g["wins"]/g["n"];g["brier"]=g.pop("brier_sum")/g["n"]
        return {"predictions":len(rows),"manual_settled_fixtures":len({r["fixture_id"] for r in rows if r["status"] in ("win","loss")}),"verified_model_fixtures":0,"target":500,"roi":None,"verification":"manual_unverified","markets":groups,"archive":rows[:500]}
    finally: c.close()
