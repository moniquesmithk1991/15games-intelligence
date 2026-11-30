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
