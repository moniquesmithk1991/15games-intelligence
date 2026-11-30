"""Research previews only; no network calls or automatic publishing."""
import private_inference
from fixture_service import utc
def preview(fixtures, predictor=None):
    predictor=predictor or private_inference.predict
    if len(fixtures)>50: raise ValueError("Maximum 50 fixtures per analysis")
    out=[]
    for f in fixtures:
        row=dict(f)
        try:
            result=predictor(f["league"],f["home"],f["away"],utc(f["kickoff"]))
            row.update(status="research_preview",prediction=result)
        except (ValueError,ImportError,KeyError,TypeError,AttributeError):
            row.update(status="blocked",reason="Model unavailable, identity mismatch, invalid fixture or insufficient history")
        out.append(row)
    return {"fixtures":out,"analyzed":sum(r["status"]=="research_preview" for r in out),"blocked":sum(r["status"]=="blocked" for r in out),"archived":False,"publishable":False}
