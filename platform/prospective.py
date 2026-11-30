"""Archive server-generated research predictions atomically, never client probabilities."""
import hashlib,json,math,sqlite3
import private_inference,team_identity,results_store
from fixture_service import utc
from model_engine import MARKETS
def archive(f):
    d,_,_=private_inference.load(str(private_inference.root()))
    canonical=team_identity.resolve(d,f)
    canonical["kickoff"]=utc(canonical["kickoff"])
    p=private_inference.predict(**canonical)
    if set(p["markets"])!=set(MARKETS): raise ValueError("Market schema mismatch")
    identity=tuple(canonical[k] for k in ("league","home","away","kickoff"))
    fid="v12-"+hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    c=results_store.connect()
    try:
        c.execute("CREATE TABLE IF NOT EXISTS model_snapshots(fixture_id TEXT PRIMARY KEY REFERENCES fixtures(id),payload TEXT NOT NULL,created_at TEXT NOT NULL)")
        for action in ("UPDATE","DELETE"):
            c.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_snapshots_{action} BEFORE {action} ON model_snapshots BEGIN SELECT RAISE(ABORT,'Immutable snapshot'); END")
        with c:
            c.execute("BEGIN IMMEDIATE")
            stamp=results_store.now()
            if canonical["kickoff"]<=stamp: raise ValueError("Kickoff passed")
            c.execute("INSERT OR IGNORE INTO fixtures VALUES(?,?,?,?,?)",(fid,*identity))
            old=c.execute("SELECT id FROM fixtures WHERE league=? AND home=? AND away=? AND kickoff=?",identity).fetchone()
            if old is None: raise ValueError("Identity conflict")
            fid=old[0]
            payload={"input":f,"canonical":canonical,"prediction":p,"artifact_hashes":private_inference.HASHES,"kickoff_verification":"unverified","odds":None}
            c.execute("INSERT INTO model_snapshots VALUES(?,?,?)",(fid,json.dumps(payload,allow_nan=False),stamp))
            for market,v in p["markets"].items():
                q=v["probability"]
                if not math.isfinite(q) or not 0<=q<=1: raise ValueError("Invalid probability")
                c.execute("INSERT INTO predictions(fixture_id,market,probability,model,created_at) VALUES(?,?,?,?,?)",(fid,market,q,"V12_research",stamp))
        return {"fixture_id":fid,"created_at":stamp,"markets":len(p["markets"]),"verified":False}
    except sqlite3.IntegrityError: raise ValueError("Duplicate or conflicting snapshot") from None
    finally: c.close()
