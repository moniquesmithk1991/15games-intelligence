"""Private V12 inference. Only original, hash-pinned research artifacts are accepted."""
import os, hashlib
from pathlib import Path
from functools import lru_cache
from datetime import datetime,timezone
HASHES={"conservative_training.csv":"a5fdd33cba09cc31572276b4b6754455742d562787e49997bde6c05008c4724d","models.joblib":"e8f798a251ba462c6ba22ebe5803e25c104419044b41ae7b56a0fa1116d140dd","selection_rules.joblib":"2638ea300412e7457e9744e8efa969c9ec3ffe64fce958f7c195588ce92f5345"}
def root(): return Path(os.getenv("FIFTEEN_MODEL_DIR",str(Path.home()/".15games"/"models")))
def status():
    return {"files":{n:(root()/n).is_file() for n in HASHES},"enabled":os.getenv("FIFTEEN_V12_ENABLED")=="1","research_only":True}
@lru_cache(maxsize=1)
def load(directory):
    import pandas as pd
    import sklearn,joblib
    if sklearn.__version__!="1.8.0": raise ValueError("Requires scikit-learn 1.8.0")
    p=Path(directory)
    for n,h in HASHES.items():
        if not (p/n).is_file() or hashlib.sha256((p/n).read_bytes()).hexdigest()!=h: raise ValueError("Missing or mismatched private artifact: "+n)
    cols=["date","league","home_key","away_key","home_goals","away_goals"]
    d=pd.read_csv(p/"conservative_training.csv",usecols=cols)
    d.date=pd.to_datetime(d.date,errors="coerce")
    d=d.dropna();d=d[(d.home_goals>=0)&(d.away_goals>=0)&(d.home_key!=d.away_key)]
    conflict=d.groupby(cols[:4])[cols[4:]].transform("nunique").max(axis=1)>1
    d=d[~conflict].drop_duplicates(cols[:4]).sort_values("date")
    return d,joblib.load(p/"models.joblib"),joblib.load(p/"selection_rules.joblib")
def predict(league,home,away,kickoff):
    if os.getenv("FIFTEEN_V12_ENABLED")!="1": raise ValueError("Private inference disabled")
    import numpy as np,pandas as pd
    from collections import defaultdict,deque
    from scipy.stats import poisson,skellam
    d,m,rules=load(str(root()))
    dt=datetime.fromisoformat(kickoff.replace("Z","+00:00"))
    if dt.tzinfo is None or dt<=datetime.now(timezone.utc): raise ValueError("Future timezone-aware kickoff required")
    day=pd.Timestamp(dt.astimezone(timezone.utc).date())
    if day<=d.date.max(): raise ValueError("Fixture must follow historical cutoff")
    hist=defaultdict(lambda:deque(maxlen=20));elo=defaultdict(lambda:1500.);base=deque(maxlen=500)
    for date,g in d[d.league==league].groupby("date"):
        pending=[(r,elo[r.home_key]-elo[r.away_key]) for r in g.itertuples(index=False)]
        for r,diff in pending:
            h,a=r.home_key,r.away_key;x,y=r.home_goals,r.away_goals
            hist[h].append((date,x,y));hist[a].append((date,y,x));base.append((x,y))
            delta=20*((1 if x>y else .5 if x==y else 0)-1/(1+10**(-(diff+60)/400)));elo[h]+=delta;elo[a]-=delta
    H,A=hist[home],hist[away]
    if home==away or min(len(H),len(A))<10 or len(base)<100 or max((day-H[-1][0]).days,(day-A[-1][0]).days)>90: raise ValueError("Unknown team, insufficient history or stale data")
    bh,ba=np.maximum(.3,np.mean(base,axis=0))
    def rate(z):
        w=np.exp(-np.array([(day-t[0]).days for t in z])/90);return np.average(np.array([t[1:] for t in z]),axis=0,weights=w)
    hs,hc=rate(H);ass,ac=rate(A)
    mu=np.clip([(.65*hs+.35*bh)*(.65*ac+.35*bh)/bh,(.65*ass+.35*ba)*(.65*hc+.35*ba)/ba],.15,5)
    X=np.array([[bh,ba,hs,hc,ass,ac,elo[home]-elo[away],*mu]])
    h,a=np.clip([v.predict(X)[0] for v in m["models"]],.15,5)
    t=poisson.sf(np.arange(1,5),h+a);hg=poisson.sf(np.arange(3),h);ag=poisson.sf(np.arange(3),a);w=skellam.sf(0,h,a);l=skellam.cdf(-1,h,a);dr=1-w-l;b=(1-np.exp(-h))*(1-np.exp(-a))
    names=["Over 1.5","Over 2.5","Over 3.5","Over 4.5","Under 1.5","Under 2.5","Under 3.5","Under 4.5","Home 1+","Home 2+","Home 3+","Away 1+","Away 2+","Away 3+","Home win","Draw","Away win","1X","X2","12","BTTS yes","BTTS no"]
    out={}
    for n,p in zip(names,[*t,*(1-t),*hg,*ag,w,dr,l,1-l,1-w,1-dr,b,1-b]):
        rule=rules[n]
        if rule["model"]!="ml": raise ValueError("Unsupported model rule")
        q=float(rule["calibrator"].predict([p])[0]) if rule["calibrator"] is not None else float(p)
        out[n]={"probability":q,"historical_threshold":rule["threshold"]}
    return {"mode":"V12_research","publishable":False,"history_cutoff":str(d.date.max().date()),"home_xg":float(h),"away_xg":float(a),"markets":out}
