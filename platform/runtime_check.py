"""Run locally with private artifacts; synthetic future fixtures are never archived."""
from datetime import datetime,timezone,timedelta
import private_inference
def main():
    d,_,_=private_inference.load(str(private_inference.root()))
    print("Verified artifact hashes; historical rows:",len(d))
    day=datetime.now(timezone.utc)+timedelta(days=1)
    recent=d[d.date>=d.date.max()-__import__("pandas").Timedelta(days=30)]
    for r in recent.sort_values("date",ascending=False).itertuples():
        try: p=private_inference.predict(r.league,r.home_key,r.away_key,day.isoformat())
        except ValueError: continue
        assert len(p["markets"])==22 and all(0<=v["probability"]<=1 for v in p["markets"].values())
        print("Synthetic scenario passed:",r.league,r.home_key,r.away_key,"22 markets; not a real fixture")
        return
    raise RuntimeError("No eligible synthetic scenario; check history freshness and model configuration")
if __name__=="__main__": main()
