"""Private local staging store; never automatically promotes imported records."""
import sqlite3, os, csv, io, hashlib
from pathlib import Path
from datetime import date, datetime, timezone
def connect():
    path=Path(os.environ.get("FIFTEEN_HISTORY_DB", str(Path.home()/".15games"/"history.sqlite")))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    c=sqlite3.connect(path, timeout=30)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS imports(id INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL, source TEXT NOT NULL, imported_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS staging(id INTEGER PRIMARY KEY, import_id INTEGER NOT NULL REFERENCES imports(id), row_no INTEGER NOT NULL, raw TEXT NOT NULL, match_date TEXT, league TEXT, home TEXT, away TEXT, hg INTEGER, ag INTEGER, status TEXT NOT NULL, reason TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS staging_fixture ON staging(match_date,league,home,away);
    """)
    return c
def ingest(payload, source):
    import json
    digest=hashlib.sha256(payload).hexdigest()
    reader=csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
    required={"date","league","home_key","away_key","home_goals","away_goals"}
    if not required.issubset(reader.fieldnames or []): raise ValueError("Required columns: "+", ".join(sorted(required)))
    c=connect()
    try:
        with c:
            c.execute("BEGIN IMMEDIATE")
            old=c.execute("SELECT id FROM imports WHERE digest=?",(digest,)).fetchone()
            if old: return {"status":"already_imported","import_id":old[0]}
            batch=c.execute("INSERT INTO imports(digest,source,imported_at) VALUES(?,?,?)",(digest,source,datetime.now(timezone.utc).isoformat())).lastrowid
            counts={}
            for n,row in enumerate(reader,2):
                d=l=h=a=hg=ag=None
                status,reason="staged","requires source verification"
                try:
                    d=date.fromisoformat(row["date"]).isoformat()
                    l,h,a=(row[k].strip() for k in ("league","home_key","away_key"))
                    hg,ag=int(row["home_goals"]),int(row["away_goals"])
                    if not all((l,h,a)) or h==a or min(hg,ag)<0 or d>=datetime.now(timezone.utc).date().isoformat(): raise ValueError("invalid fixture or date")
                    prior=c.execute("SELECT hg,ag FROM staging WHERE match_date=? AND league=? AND home=? AND away=? AND status!='invalid'",(d,l,h,a)).fetchall()
                    if any((p[0],p[1])!=(hg,ag) for p in prior):
                        status,reason="conflict","different scores for same fixture"
                        c.execute("UPDATE staging SET status='conflict',reason=? WHERE match_date=? AND league=? AND home=? AND away=? AND status!='invalid'",(reason,d,l,h,a))
                    elif prior: status,reason="duplicate","same fixture and score; retained for audit"
                except (ValueError,TypeError,AttributeError,KeyError) as e: status,reason="invalid",str(e)
                c.execute("INSERT INTO staging(import_id,row_no,raw,match_date,league,home,away,hg,ag,status,reason) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(batch,n,json.dumps(row),d,l,h,a,hg,ag,status,reason))
                counts[status]=counts.get(status,0)+1
            return {"status":"imported","import_id":batch,"row_dispositions_at_ingest":counts}
    finally: c.close()
def summary():
    c=connect()
    try:
        return {"imports":c.execute("SELECT count(*) FROM imports").fetchone()[0],"counts":dict(c.execute("SELECT status,count(*) FROM staging GROUP BY status").fetchall()),"coverage":[dict(r) for r in c.execute("SELECT league,count(*) AS rows,min(match_date) AS first_date,max(match_date) AS last_date FROM staging WHERE status='staged' GROUP BY league ORDER BY rows DESC")],"approved_training_rows":0}
    finally: c.close()
