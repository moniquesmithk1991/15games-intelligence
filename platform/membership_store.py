"""Membership catalog and private customer registry. No billing or public signup."""
import os, sqlite3, re
from pathlib import Path
from datetime import datetime, timezone
def plans():
    return [{"id":"free","name":"Free research","price":0,"currency":"USD","available":False,"features":["Public research articles","Public methodology"]},{"id":"pro","name":"15GAMES Pro","price":None,"currency":"USD","available":False,"features":["Future advanced research access"]}]
def connect():
    p=Path(os.getenv("FIFTEEN_MEMBERS_DB",str(Path.home()/".15games"/"members.sqlite")))
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    c=sqlite3.connect(p,timeout=30)
    c.row_factory=sqlite3.Row
    c.execute("CREATE TABLE IF NOT EXISTS members(id INTEGER PRIMARY KEY,email TEXT UNIQUE NOT NULL,created_at TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN ('invited','inactive')))")
    return c
def invite(email):
    email=email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email): raise ValueError("Invalid email")
    c=connect()
    try:
        with c:
            i=c.execute("INSERT INTO members(email,created_at,status) VALUES(?,?,'invited')",(email,datetime.now(timezone.utc).isoformat())).lastrowid
        return {"id":i,"status":"invited","email_sent":False}
    except sqlite3.IntegrityError: raise ValueError("Member already exists") from None
    finally: c.close()
def deactivate(i):
    c=connect()
    try:
        with c:
            if c.execute("UPDATE members SET status='inactive' WHERE id=?",(i,)).rowcount!=1: raise ValueError("Member not found")
        return {"id":i,"status":"inactive"}
    finally: c.close()
def listing():
    c=connect()
    try: return {"members":[dict(r) for r in c.execute("SELECT * FROM members ORDER BY id DESC LIMIT 500")],"counts":dict(c.execute("SELECT status,count(*) FROM members GROUP BY status")),"billing_enabled":False,"signup_enabled":False}
    finally: c.close()
