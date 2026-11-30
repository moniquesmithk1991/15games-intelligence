"""Batch settlement of supplied result evidence; no live provider configured."""
import math
import results_store
from fixture_service import utc
def settle_batch(records):
    out=[]
    for r in records:
        try:
            if r["status"]!="finished" or r["score_type"]!="regulation":
                raise ValueError("Awaiting confirmed regulation result")
            c=results_store.connect()
            try:
                f=c.execute("SELECT * FROM fixtures WHERE id=?",(r["fixture_id"],)).fetchone()
            finally: c.close()
            if not f or any(f[k]!=r[k] for k in ("league","home","away")) or f["kickoff"]!=utc(r["kickoff"]):
                raise ValueError("Fixture identity mismatch")
            if any(type(r[k]) is not int or not 0<=r[k]<=99 for k in ("hg","ag")):
                raise ValueError("Invalid score")
            result=results_store.settle(dict(fixture_id=r["fixture_id"],hg=r["hg"],ag=r["ag"],void=False,source=r["source"]))
            out.append(dict(fixture_id=r["fixture_id"],status=result["status"]))
        except (ValueError,KeyError,TypeError) as e:
            out.append(dict(fixture_id=r.get("fixture_id"),status="blocked",reason=str(e)))
    return {"results":out,"independently_verified":False}
def analytics():
    c=results_store.connect()
    try:
        rows=c.execute("""SELECT p.*,r.hg,r.ag,r.void FROM predictions p LEFT JOIN results r ON r.fixture_id=p.fixture_id WHERE p.model='V12_research'""").fetchall()
        groups={};settled=set();pending=set();void=set()
        for r in rows:
            fid=r["fixture_id"]
            if r["void"] is None: pending.add(fid);continue
            if r["void"]: void.add(fid);continue
            settled.add(fid)
            p=r["probability"];y=int(results_store.outcome(r["market"],r["hg"],r["ag"]))
            g=groups.setdefault(r["market"],{"n":0,"positive":0,"brier_sum":0.,"log_sum":0.,"prob_sum":0.,"bins":{}})
            g["n"]+=1;g["positive"]+=y;g["brier_sum"]+=(p-y)**2;g["prob_sum"]+=p
            q=max(1e-15,min(1-1e-15,p));g["log_sum"]-=y*math.log(q)+(1-y)*math.log(1-q)
            b=g["bins"].setdefault(min(9,int(p*10)),{"n":0,"positive":0,"prob_sum":0.});b["n"]+=1;b["positive"]+=y;b["prob_sum"]+=p
        for g in groups.values():
            n=g["n"];g["event_rate"]=g["positive"]/n;g["mean_probability"]=g.pop("prob_sum")/n;g["brier"]=g.pop("brier_sum")/n;g["log_loss"]=g.pop("log_sum")/n
            for b in g["bins"].values():
                b["observed_rate"]=b["positive"]/b["n"];b["mean_probability"]=b.pop("prob_sum")/b["n"]
        return {"model":"V12_research","settled_unverified":len(settled),"pending":len(pending),"void":len(void),"verified":0,"target":500,"roi":None,"markets":groups}
    finally: c.close()
