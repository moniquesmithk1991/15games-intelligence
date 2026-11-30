from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
app = FastAPI(title="15GAMES Intelligence", version="0.1.0")
ROOT = Path(__file__).resolve().parent
@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "public" / "index.html")
@app.get("/api/health")
def health():
    return {"status":"ok","mode":"research","model_connected":False,"billing_enabled":False}
@app.get("/api/performance")
def performance():
    return {"status":"not_connected","settled":None,"accuracy":None,"roi":None,"target":500}

# Development-only administrator gate. Production requires HTTPS and managed identity.
import os
import secrets
from fastapi import Depends, HTTPException, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
security = HTTPBasic(auto_error=False)
def require_admin(credentials: HTTPBasicCredentials | None = Depends(security)):
    user = os.environ.get("FIFTEEN_ADMIN_USER", "")
    password = os.environ.get("FIFTEEN_ADMIN_PASSWORD", "")
    if not user or len(password) < 20:
        raise HTTPException(503, "Administrator access not configured")
    if credentials is None:
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": 'Basic realm="15GAMES"'})
    valid_user = secrets.compare_digest(credentials.username.encode(), user.encode())
    valid_password = secrets.compare_digest(credentials.password.encode(), password.encode())
    if not (valid_user and valid_password):
        raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": 'Basic realm="15GAMES"'})
@app.get("/admin", include_in_schema=False, dependencies=[Depends(require_admin)])
def admin():
    return FileResponse(ROOT / "private_ui" / "admin.html", headers={"Cache-Control":"no-store"})
@app.get("/api/admin/status", dependencies=[Depends(require_admin)])
def admin_status(response: Response):
    response.headers["Cache-Control"] = "no-store"
    return integration_status()

from fastapi import Request
from history_store import ingest, summary
from starlette.concurrency import run_in_threadpool
@app.get("/admin/history", include_in_schema=False, dependencies=[Depends(require_admin)])
def history_page():
    return FileResponse(ROOT / "private_ui" / "history.html", headers={"Cache-Control":"no-store"})
@app.get("/api/admin/history", dependencies=[Depends(require_admin)])
def history_summary(response: Response):
    response.headers["Cache-Control"]="no-store"
    return summary()
@app.post("/api/admin/history/import", dependencies=[Depends(require_admin)])
async def history_import(request: Request):
    if request.headers.get("content-type") != "application/octet-stream" or not request.headers.get("x-import-source"):
        raise HTTPException(415,"CSV upload requires explicit import header")
    data=bytearray()
    async for chunk in request.stream():
        if len(data)+len(chunk)>100*1024*1024: raise HTTPException(413,"Maximum upload is 100 MiB")
        data.extend(chunk)
    try:
        return await run_in_threadpool(ingest,bytes(data),request.headers["x-import-source"][:500])
    except (ValueError, UnicodeError) as e:
        raise HTTPException(400,str(e))

from model_engine import analyze, registry
from pydantic import BaseModel, Field
class Scenario(BaseModel):
    home_xg: float = Field(ge=0.15, le=5)
    away_xg: float = Field(ge=0.15, le=5)
@app.get("/admin/models", include_in_schema=False, dependencies=[Depends(require_admin)])
def models_page():
    return FileResponse(ROOT / "private_ui" / "models.html", headers={"Cache-Control":"no-store"})
@app.get("/api/admin/models", dependencies=[Depends(require_admin)])
def models_registry(response: Response):
    response.headers["Cache-Control"]="no-store"
    return registry()
@app.post("/api/admin/models/scenario", dependencies=[Depends(require_admin)])
def model_scenario(scenario: Scenario, response: Response):
    response.headers["Cache-Control"]="no-store"
    try: return analyze(scenario.home_xg,scenario.away_xg)
    except ValueError as e: raise HTTPException(400,str(e))

import fixture_service
from typing import Literal
class ManualFixtures(BaseModel):
    csv: str = Field(max_length=2000000)
class LiveFixtures(BaseModel):
    sport: str
    confirm: Literal[True]
@app.get("/admin/fixtures", include_in_schema=False, dependencies=[Depends(require_admin)])
def fixtures_page():
    return FileResponse(ROOT / "private_ui" / "fixtures.html", headers={"Cache-Control":"no-store"})
@app.get("/api/admin/fixtures/config", dependencies=[Depends(require_admin)])
def fixtures_config():
    return {"sports":fixture_service.SPORTS,"enabled":os.getenv("FIFTEEN_ODDS_ENABLED")=="1" and bool(os.getenv("ODDS_API_KEY"))}
@app.post("/api/admin/fixtures/manual", dependencies=[Depends(require_admin)])
def fixtures_manual(data: ManualFixtures):
    try: return fixture_service.manual(data.csv)
    except (ValueError,TypeError,AttributeError) as e: raise HTTPException(400,str(e))
@app.post("/api/admin/fixtures/live", dependencies=[Depends(require_admin)])
def fixtures_live(data: LiveFixtures):
    try: return fixture_service.fetch(data.sport)
    except ValueError as e: raise HTTPException(400,str(e))

import publishing_store
class ArticleDraft(BaseModel):
    title: str = Field(min_length=1,max_length=160)
    body: str = Field(min_length=1,max_length=20000)
    category: Literal["Daily analysis","Research update","Methodology"]
class PublishConfirmation(BaseModel):
    confirm: Literal[True]
@app.get("/analysis",include_in_schema=False)
def public_analysis():
    return FileResponse(ROOT/"public"/"analysis.html")
@app.get("/api/articles")
def public_articles():
    return publishing_store.listing(public=True)
@app.get("/admin/publishing",include_in_schema=False,dependencies=[Depends(require_admin)])
def publishing_page():
    return FileResponse(ROOT/"private_ui"/"publishing.html",headers={"Cache-Control":"no-store"})
@app.get("/api/admin/articles",dependencies=[Depends(require_admin)])
def admin_articles(response: Response):
    response.headers["Cache-Control"]="no-store"
    return publishing_store.listing()
@app.post("/api/admin/articles",dependencies=[Depends(require_admin)])
def create_article(draft: ArticleDraft):
    try: return publishing_store.create(draft.title,draft.body,draft.category)
    except ValueError as e: raise HTTPException(400,str(e))
@app.post("/api/admin/articles/{article_id}/publish",dependencies=[Depends(require_admin)])
def publish_article(article_id:int,confirmation:PublishConfirmation):
    try: return publishing_store.publish(article_id)
    except ValueError as e: raise HTTPException(409,str(e))

import results_store
from model_engine import MARKETS
class ResearchPrediction(BaseModel):
    fixture_id: str = Field(min_length=1,max_length=160)
    league: str = Field(min_length=1,max_length=160)
    home: str = Field(min_length=1,max_length=160)
    away: str = Field(min_length=1,max_length=160)
    kickoff: str = Field(max_length=64)
    market: str = Field(max_length=40)
    probability: float = Field(ge=0,le=1)
class ManualResult(BaseModel):
    fixture_id: str = Field(min_length=1,max_length=160)
    hg: int | None = Field(default=None,ge=0,le=99)
    ag: int | None = Field(default=None,ge=0,le=99)
    void: bool = False
    source: str = Field(min_length=1,max_length=500)
@app.get("/admin/results",include_in_schema=False,dependencies=[Depends(require_admin)])
def results_page():
    return FileResponse(ROOT/"private_ui"/"results.html",headers={"Cache-Control":"no-store"})
@app.get("/api/admin/results",dependencies=[Depends(require_admin)])
def results_report(response: Response):
    response.headers["Cache-Control"]="no-store"
    return results_store.report()
@app.get("/api/admin/results/markets",dependencies=[Depends(require_admin)])
def results_markets(): return MARKETS
@app.post("/api/admin/results/predictions",dependencies=[Depends(require_admin)])
def archive_prediction(data:ResearchPrediction):
    try: return results_store.record(data.model_dump())
    except ValueError as e: raise HTTPException(400,str(e))
@app.post("/api/admin/results/settle",dependencies=[Depends(require_admin)])
def archive_result(data:ManualResult):
    try: return results_store.settle(data.model_dump())
    except ValueError as e: raise HTTPException(400,str(e))

import membership_store
class MemberInvitation(BaseModel):
    email: str = Field(min_length=3,max_length=254)
@app.get("/members",include_in_schema=False)
def members_page():
    return FileResponse(ROOT/"public"/"members.html")
@app.get("/api/plans")
def membership_plans():
    return {"plans":membership_store.plans(),"billing_enabled":False}
@app.get("/admin/members",include_in_schema=False,dependencies=[Depends(require_admin)])
def admin_members_page():
    return FileResponse(ROOT/"private_ui"/"members.html",headers={"Cache-Control":"no-store"})
@app.get("/api/admin/members",dependencies=[Depends(require_admin)])
def admin_members(response:Response):
    response.headers["Cache-Control"]="no-store"
    return membership_store.listing()
@app.post("/api/admin/members",dependencies=[Depends(require_admin)])
def invite_member(data:MemberInvitation):
    if os.getenv("FIFTEEN_MEMBER_REGISTRY_ENABLED")!="1": raise HTTPException(503,"Invitation registry disabled")
    try: return membership_store.invite(data.email)
    except ValueError as e: raise HTTPException(400,str(e))
@app.post("/api/admin/members/{member_id}/deactivate",dependencies=[Depends(require_admin)])
def deactivate_member(member_id:int,confirmation:PublishConfirmation):
    try: return membership_store.deactivate(member_id)
    except ValueError as e: raise HTTPException(400,str(e))

@app.get("/api/admin/integration",dependencies=[Depends(require_admin)])
def integration_status():
    checks={}
    for name,fn in (("history",summary),("models",registry),("results",results_store.report),("publishing",lambda: {"articles":len(publishing_store.listing(public=True))}),("membership",lambda: {"counts":membership_store.listing()["counts"]})):
        try:
            d=fn()
            if name=="results": d={k:v for k,v in d.items() if k!="archive"}
            checks[name]={"status":"reachable","data":d}
        except Exception:
            checks[name]={"status":"unavailable"}
    return {"mode":"research","checks":checks,"odds_enabled":os.getenv("FIFTEEN_ODDS_ENABLED")=="1" and bool(os.getenv("ODDS_API_KEY")),"fixture_inference_enabled":False,"billing_enabled":False,"production_ready":False}

import private_inference
class PrivateFixture(BaseModel):
    league: str = Field(min_length=1,max_length=160)
    home: str = Field(min_length=1,max_length=160)
    away: str = Field(min_length=1,max_length=160)
    kickoff: str = Field(max_length=64)
@app.get("/api/admin/v12/status",dependencies=[Depends(require_admin)])
def v12_status(): return private_inference.status()
@app.post("/api/admin/v12/predict",dependencies=[Depends(require_admin)])
def v12_predict(data:PrivateFixture):
    try: return private_inference.predict(**data.model_dump())
    except (ValueError,ImportError) as e: raise HTTPException(400,str(e))

import fixture_predictions
class FixtureBatch(BaseModel):
    fixtures: list[PrivateFixture] = Field(min_length=1,max_length=50)
@app.post("/api/admin/fixtures/analyze",dependencies=[Depends(require_admin)])
def analyze_fixtures(data:FixtureBatch):
    return fixture_predictions.preview([f.model_dump() for f in data.fixtures])

import prospective
@app.post("/api/admin/fixtures/archive",dependencies=[Depends(require_admin)])
def archive_model_fixture(data:PrivateFixture):
    try: return prospective.archive(data.model_dump())
    except (ValueError,ImportError) as e: raise HTTPException(400,str(e))

import settlement_engine
class ResultEvidence(BaseModel):
    fixture_id: str = Field(max_length=160)
    league: str = Field(max_length=160)
    home: str = Field(max_length=160)
    away: str = Field(max_length=160)
    kickoff: str = Field(max_length=64)
    status: Literal["finished","postponed","abandoned","cancelled","pending"]
    score_type: Literal["regulation","other"]
    hg: int | None = Field(default=None,ge=0,le=99)
    ag: int | None = Field(default=None,ge=0,le=99)
    source: str = Field(min_length=1,max_length=500)
class ResultBatch(BaseModel):
    records: list[ResultEvidence] = Field(min_length=1,max_length=100)
@app.post("/api/admin/results/batch",dependencies=[Depends(require_admin)])
def settle_batch(data:ResultBatch):
    return settlement_engine.settle_batch([r.model_dump() for r in data.records])
@app.get("/api/admin/results/analytics",dependencies=[Depends(require_admin)])
def model_analytics(): return settlement_engine.analytics()
