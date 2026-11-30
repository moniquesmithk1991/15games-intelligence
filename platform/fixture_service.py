"""Explicit, bounded odds retrieval. No network calls on import or page load."""
import os, json, csv, io, math, sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
SPORTS={"soccer_epl":"England Premier League","soccer_spain_la_liga":"Spain La Liga","soccer_germany_bundesliga":"Germany Bundesliga","soccer_italy_serie_a":"Italy Serie A","soccer_france_ligue_one":"France Ligue 1","soccer_usa_mls":"MLS","soccer_uefa_champs_league":"Champions League"}
def utc(s):
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None: raise ValueError("Kickoff must include timezone")
    return d.astimezone(timezone.utc).isoformat()
def manual(text):
    rows=csv.DictReader(io.StringIO(text))
    if not {"kickoff","league","home","away"}.issubset(rows.fieldnames or []): raise ValueError("Expected kickoff,league,home,away")
    out=[]
    for r in rows:
        if len(out)>=2000: raise ValueError("Maximum 2000 fixtures")
        k=utc(r["kickoff"])
        l,h,a=[r[x].strip() for x in ("league","home","away")]
        if not all((l,h,a)) or h==a: raise ValueError("Invalid fixture")
        if k<=datetime.now(timezone.utc).isoformat(): continue
        out.append({"kickoff":k,"league":l,"home":h,"away":a,"bookmakers":[]})
    return {"fixtures":out,"source":"manual","credits_remaining":None}
def fetch(sport):
    if sport not in SPORTS: raise ValueError("Unsupported competition")
    if os.getenv("FIFTEEN_ODDS_ENABLED")!="1": raise ValueError("Live retrieval disabled on server")
    key=os.getenv("ODDS_API_KEY")
    if not key: raise ValueError("API key not configured")
    path=Path.home()/".15games"/"odds_budget.sqlite"
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE IF NOT EXISTS attempts(day TEXT PRIMARY KEY,n INTEGER NOT NULL)")
        c.execute("BEGIN IMMEDIATE")
        day=datetime.now(timezone.utc).date().isoformat()
        n=c.execute("SELECT n FROM attempts WHERE day=?",(day,)).fetchone()
        if n and n[0]>=3: raise ValueError("Daily request cap reached (3 attempts)")
        c.execute("INSERT INTO attempts VALUES(?,1) ON CONFLICT(day) DO UPDATE SET n=n+1",(day,))
    url="https://api.the-odds-api.com/v4/sports/"+sport+"/odds/?"+urlencode({"apiKey":key,"regions":"us","markets":"h2h,totals","oddsFormat":"decimal"})
    try:
        with urlopen(url,timeout=20) as r:
            raw=json.loads(r.read(8*1024*1024+1))
            remaining=r.headers.get("x-requests-remaining")
            last=r.headers.get("x-requests-last")
    except (HTTPError,URLError,TimeoutError,ValueError): raise ValueError("Odds provider request failed; check quota and configuration") from None
    out=[]
    now=datetime.now(timezone.utc).isoformat()
    for e in raw:
        k=utc(e["commence_time"])
        if k<=now: continue
        books=[]
        for b in e.get("bookmakers",[]):
            for m in b.get("markets",[]):
                for o in m.get("outcomes",[]):
                    p=o.get("price")
                    if isinstance(p,(int,float)) and math.isfinite(p) and p>1:
                        books.append({"bookmaker":b["title"],"market":m["key"],"outcome":o["name"],"line":o.get("point"),"decimal":p,"implied_probability":1/p,"updated":m.get("last_update",b.get("last_update"))})
        out.append({"id":e["id"],"kickoff":k,"league":SPORTS[sport],"home":e["home_team"],"away":e["away_team"],"bookmakers":books})
    return {"fixtures":out,"source":"The Odds API","retrieved_at":now,"credits_remaining":remaining,"credits_last":last}
