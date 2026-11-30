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
    return {"mode":"research","database":"not_connected","models":"not_connected","odds":"disabled","publishing":"disabled","billing":"disabled"}
