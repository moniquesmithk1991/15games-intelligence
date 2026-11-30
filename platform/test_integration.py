import os,tempfile,unittest
from pathlib import Path
from datetime import datetime,timezone,timedelta
from fastapi.testclient import TestClient
from app import app
class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        from unittest.mock import patch
        env={k:str(Path(self.tmp.name)/k) for k in ("FIFTEEN_HISTORY_DB","FIFTEEN_RESULTS_DB","FIFTEEN_PUBLISH_DB","FIFTEEN_MEMBERS_DB","FIFTEEN_MODEL_DIR")}
        env.update(FIFTEEN_ADMIN_USER="test",FIFTEEN_ADMIN_PASSWORD="test-password-long-enough",FIFTEEN_ODDS_ENABLED="0",FIFTEEN_MEMBER_REGISTRY_ENABLED="0")
        p=patch.dict(os.environ,env);p.start();self.addCleanup(p.stop)
        self.c=TestClient(app);self.auth=("test","test-password-long-enough")
    def test_routes(self):
        for path in ("/","/analysis","/members","/api/plans","/api/articles"):
            self.assertEqual(self.c.get(path).status_code,200,path)
        for path in ("/admin","/admin/history","/admin/models","/admin/fixtures","/admin/results","/admin/publishing","/admin/members","/api/admin/integration"):
            self.assertEqual(self.c.get(path).status_code,401,path)
            self.assertEqual(self.c.get(path,auth=self.auth).status_code,200,path)
        d=self.c.get("/api/admin/integration",auth=self.auth).json()
        self.assertTrue(all(v["status"]=="reachable" for v in d["checks"].values()),d)
        self.assertFalse(d["production_ready"])
    def test_workflow(self):
        def post(path,data): return self.c.post(path,json=data,auth=self.auth)
        k=(datetime.now(timezone.utc)+timedelta(days=2)).isoformat()
        f=post("/api/admin/fixtures/manual",{"csv":f"kickoff,league,home,away\n{k},Test,A,B\n"})
        self.assertEqual(f.status_code,200,f.text)
        p=post("/api/admin/models/scenario",{"home_xg":1.5,"away_xg":1.1})
        self.assertEqual(p.status_code,200,p.text)
        self.assertFalse(p.json()["publishable"])
        d={"fixture_id":"test","league":"Test","home":"A","away":"B","kickoff":k,"market":"Draw","probability":.25}
        self.assertEqual(post("/api/admin/results/predictions",d).status_code,200)
        self.assertEqual(post("/api/admin/results/predictions",d).status_code,400)
        self.assertEqual(post("/api/admin/fixtures/live",{"sport":"soccer_epl","confirm":True}).status_code,400)
        self.assertEqual(post("/api/admin/members",{"email":"test@example.com"}).status_code,503)
        a=post("/api/admin/articles",{"title":"Test","body":"Research","category":"Methodology"})
        self.assertEqual(a.status_code,200,a.text)
        self.assertEqual(self.c.get("/api/articles").json(),[])
        self.assertEqual(post("/api/admin/articles/"+str(a.json()["id"])+"/publish",{"confirm":True}).status_code,200)
        self.assertEqual(len(self.c.get("/api/articles").json()),1)
if __name__=="__main__": unittest.main()
