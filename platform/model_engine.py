"""Research-only Poisson baseline; trained artifacts are never loaded from uploads."""
import math
from pathlib import Path
import os
MARKETS=["Over 1.5","Over 2.5","Over 3.5","Over 4.5","Under 1.5","Under 2.5","Under 3.5","Under 4.5","Home 1+","Home 2+","Home 3+","Away 1+","Away 2+","Away 3+","Home win","Draw","Away win","1X","X2","12","BTTS yes","BTTS no"]
def distribution(mu):
    if not math.isfinite(mu) or not 0.15<=mu<=5: raise ValueError("Expected goals must be between 0.15 and 5")
    p=[math.exp(-mu)]
    for k in range(1,41): p.append(p[-1]*mu/k)
    s=sum(p)
    return [v/s for v in p]
def analyze(home_xg,away_xg):
    h,a=distribution(home_xg),distribution(away_xg)
    grid=[(i,j,x*y) for i,x in enumerate(h) for j,y in enumerate(a)]
    over=[sum(p for i,j,p in grid if i+j>k) for k in range(1,5)]
    win=sum(p for i,j,p in grid if i>j)
    draw=sum(p for i,j,p in grid if i==j)
    away=sum(p for i,j,p in grid if i<j)
    btts=(1-h[0])*(1-a[0])
    values=over+[1-v for v in over]+[sum(h[k:]) for k in range(1,4)]+[sum(a[k:]) for k in range(1,4)]+[win,draw,away,win+draw,away+draw,win+away,btts,1-btts]
    return {"mode":"manual_scenario_not_fixture_prediction","model":"independent_poisson","markets":dict(zip(MARKETS,values)),"scores":[{"score":f"{i}-{j}","probability":p} for i,j,p in sorted(grid,key=lambda x:x[2],reverse=True)[:10]],"publishable":False}
def registry():
    root=Path(os.environ.get("FIFTEEN_MODEL_DIR",str(Path.home()/".15games"/"models")))
    return {"models":[{"name":"Independent Poisson","status":"manual scenario only"},{"name":"V11 gradient boosting","status":"artifact present; not loaded" if (root/"models.joblib").is_file() else "artifact missing"},{"name":"V12 calibration","status":"artifact present; not loaded" if (root/"selection_rules.joblib").is_file() else "artifact missing"},{"name":"Dixon-Coles","status":"pending independent validation"}],"fixture_inference_enabled":False,"publishing_enabled":False}
