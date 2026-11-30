"""Append-only research publication store; no model picks or paid access."""
import os, sqlite3
from pathlib import Path
from datetime import datetime, timezone
def now(): return datetime.now(timezone.utc).isoformat()
def connect():
    path=Path(os.getenv("FIFTEEN_PUBLISH_DB",str(Path.home()/".15games"/"publishing.sqlite")))
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    c=sqlite3.connect(path,timeout=30)
    c.row_factory=sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS articles(id INTEGER PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL,category TEXT NOT NULL,created_at TEXT NOT NULL,published_at TEXT);
    CREATE TRIGGER IF NOT EXISTS immutable_publication BEFORE UPDATE ON articles WHEN OLD.published_at IS NOT NULL BEGIN SELECT RAISE(ABORT,'Published article immutable'); END;
    CREATE TRIGGER IF NOT EXISTS no_publication_delete BEFORE DELETE ON articles WHEN OLD.published_at IS NOT NULL BEGIN SELECT RAISE(ABORT,'Published article immutable'); END;
    """)
    return c
def create(title,body,category):
    title,body=title.strip(),body.strip()
    if not title or not body: raise ValueError("Title and body required")
    c=connect()
    try:
        with c:
            i=c.execute("INSERT INTO articles(title,body,category,created_at) VALUES(?,?,?,?)",(title,body,category,now())).lastrowid
        return {"id":i,"status":"draft"}
    finally: c.close()
def publish(i):
    c=connect()
    try:
        with c:
            stamp=now()
            result=c.execute("UPDATE articles SET published_at=? WHERE id=? AND published_at IS NULL",(stamp,i))
            if result.rowcount!=1: raise ValueError("Draft missing or already published")
        return {"id":i,"published_at":stamp}
    finally: c.close()
def listing(public=False):
    c=connect()
    try:
        q="SELECT id,title,body,category,created_at,published_at FROM articles"
        if public: q+=" WHERE published_at IS NOT NULL"
        q+=" ORDER BY "+("published_at" if public else "id")+" DESC LIMIT 100"
        return [dict(r) for r in c.execute(q)]
    finally: c.close()
