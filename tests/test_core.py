import os,tempfile,unittest,io,zipfile
from pathlib import Path
TEST_DATA=tempfile.TemporaryDirectory()
os.environ["SYNTHEXIS_DATA"]=TEST_DATA.name
from fastapi.testclient import TestClient
from backend.main import app
from backend import repository as r, repair, ai
from backend.store import project_dir
from unittest.mock import patch

class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client=TestClient(app,base_url="http://localhost")
    def setUp(self):
        response=self.client.post("/api/projects/demo")
        self.assertEqual(response.status_code,200,response.text)
        self.key=response.json()["id"]; self.base="/api/projects/"+self.key
    def tearDown(self):
        self.client.delete(self.base)
    def test_index(self):
        d=self.client.get(self.base+"/index").json()
        self.assertGreaterEqual(d["metrics"]["files"],4)
        self.assertTrue(any(e["source"]=="invoice.py" and e["target"]=="ledger.py" for e in d["edges"]))
        self.assertTrue(any(s["name"]=="total_with_tax" for s in d["symbols"]))
    def test_exact_source(self):
        d=self.client.get(self.base+"/search",params={"q":"def total_with_tax"}).json()
        self.assertEqual(d[0]["file"],"ledger.py")
        self.assertEqual(d[0]["line"],2)
        f=self.client.get(self.base+"/file",params={"path":d[0]["file"]})
        self.assertIn("def total_with_tax",f.json()["content"])
    def test_explicit_line_lookup(self):
        refs,_=ai.retrieve(self.key,"Explain line 2 of ledger.py")
        self.assertEqual(refs[0]["file"],"ledger.py")
        self.assertEqual(refs[0]["line"],2)
    def test_cycle(self):
        root=project_dir(self.key)
        (root/"a.py").write_text("import b\n")
        (root/"b.py").write_text("import a\n")
        self.assertEqual(r.analyze(root)["metrics"]["cycles"],1)
    def test_embedding_fallback_orchestration(self):
        # Mock only Ollama's HTTP response: no real inference is claimed.
        def reply(path,payload=None,timeout=0):
            return {"embeddings":[[1.0,0.0] for _ in payload["input"]]}
        with patch("backend.ai.request",side_effect=reply):
            refs,context=ai.semantic_retrieve(self.key,"invoice",["nomic-embed-text:latest"])
        self.assertTrue(refs)
        self.assertTrue(context)
    def test_no_traversal(self):
        self.assertEqual(self.client.get(self.base+"/file",params={"path":"../../etc/passwd"}).status_code,400)
    def test_impact(self):
        d=self.client.post(self.base+"/impact",json={"file":"ledger.py"}).json()
        paths={x["file"] for x in d["affected"]}
        self.assertIn("invoice.py",paths); self.assertIn("tests/test_ledger.py",paths)
    def test_rule(self):
        self.client.post(self.base+"/rules",json={"name":"demo rule","source_prefix":"invoice","forbidden_target_prefix":"ledger"})
        self.assertEqual(len(self.client.get(self.base+"/rules").json()["violations"]),1)
    def test_persistence(self):
        self.assertIn(self.key,[p["id"] for p in self.client.get("/api/projects").json()])
        self.assertEqual(self.client.patch(self.base,json={"name":"Renamed"}).json()["name"],"Renamed")
        self.assertEqual(self.client.get(self.base+"/index").status_code,200)
    def test_chat_offline(self):
        with patch("backend.ai.models",return_value=[]):
            answer=self.client.post(self.base+"/chat",json={"text":"Where is total_with_tax?"}).json()
        self.assertTrue(answer["references"]); self.assertIn("offline",answer["answer"])
        self.assertEqual(len(self.client.get(self.base+"/chat").json()),1)
    def test_archive_traversal(self):
        z=io.BytesIO()
        with zipfile.ZipFile(z,"w") as f: f.writestr("../escape.py","bad")
        res=self.client.post("/api/projects/zip",files={"file":("bad.zip",z.getvalue())})
        self.assertEqual(res.status_code,400)
    def test_zip_import(self):
        z=io.BytesIO()
        with zipfile.ZipFile(z,"w") as f:
            f.writestr("repo/main.py","def f():\n    return 1\n")
            f.writestr("repo/.env","SECRET=not-for-import")
        res=self.client.post("/api/projects/zip",files={"file":("good.zip",z.getvalue())})
        self.assertEqual(res.status_code,200,res.text)
        k=res.json()["id"]
        try:
            self.assertFalse((project_dir(k)/".env").exists())
            self.assertTrue((project_dir(k)/"main.py").exists())
        finally:self.client.delete("/api/projects/"+k)
    def test_candidate_and_confirmation(self):
        old=(project_dir(self.key)/"ledger.py").read_text()
        d=self.client.post(self.base+"/candidates",json={"file":"ledger.py","replacement":old.replace("amount -","amount +"),"title":"Fix tax"}).json()
        self.assertIn("+    return amount +",d["diff"])
        path=self.base+"/candidates/"+d["id"]
        self.assertEqual(self.client.post(path+"/apply",json={"confirm":False}).status_code,400)
        self.assertEqual(self.client.post(path+"/apply",json={"confirm":True}).status_code,400)
        self.assertEqual((project_dir(self.key)/"ledger.py").read_text(),old)
        # Explicit mock: tests orchestration only, NOT actual Docker execution.
        with patch("backend.repair.run_tests",side_effect=[{"status":"failed","exit_code":1,"output":"mock failure","duration":0},{"status":"passed","exit_code":0,"output":"mock pass","duration":0}]):
            v=self.client.post(path+"/verify",json={"language":"python"}).json()
        self.assertEqual(v["status"],"verified against available tests")
        self.assertEqual(self.client.post(path+"/apply",json={"confirm":True}).status_code,200)
        self.assertIn("amount +",(project_dir(self.key)/"ledger.py").read_text())
        commits=self.client.get(self.base+"/history").json()
        self.assertEqual(self.client.post(self.base+"/restore",json={"commit":commits[-1]["commit"],"confirm":True}).status_code,200)
        self.assertEqual((project_dir(self.key)/"ledger.py").read_text(),old)
    def test_docker_unavailable(self):
        with patch("backend.repair.docker_ready",return_value=False):
            d=self.client.post(self.base+"/tests",json={"language":"python"}).json()
        self.assertEqual(d["status"],"blocked")
    def test_report(self):
        res=self.client.get(self.base+"/report")
        self.assertEqual(res.status_code,200)
        self.assertIn("metrics",res.json())
        self.assertIn("Repository overview",self.client.get(self.base+"/documentation").json()["markdown"])
    def test_origin_guard(self):
        a=self.client.post("/api/projects/demo",headers={"Origin":"https://evil.example"})
        self.assertEqual(a.status_code,403)
    def test_secret_redaction(self):
        s='api_key = "abcd1234"'
        self.assertNotIn("abcd1234",r.redact(s))
    def test_folder_upload(self):
        res=self.client.post("/api/projects/folder",files=[("files",("main.py",b"print('hello')"))],data={"paths":"main.py","name":"Folder"})
        self.assertEqual(res.status_code,200,res.text)
        self.client.delete("/api/projects/"+res.json()["id"])

if __name__=="__main__": unittest.main()
