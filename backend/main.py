import asyncio, json, os, re, shutil, uuid, zipfile, subprocess
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import JSONResponse, PlainTextResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from . import repository as repo, ai, repair
from .store import DATA, ROOT, put, get, all_records, project_dir, remove_project, log, LOCK

app=FastAPI(title="Synthexis AI",version="1.0.0")
@app.middleware("http")
async def local_guard(request:Request,call_next):
    # Local single-user app: prevent cross-origin writes and DNS rebinding.
    if request.url.hostname not in ("localhost","127.0.0.1","::1","testserver"):
        return JSONResponse({"detail":"Local host required"},status_code=403)
    origin=request.headers.get("origin")
    if origin and not re.fullmatch(r"http://(?:localhost|127\.0\.0\.1)(?::\d+)?",origin):
        return JSONResponse({"detail":"Cross-origin request denied"},status_code=403)
    length=request.headers.get("content-length","0")
    if length.isdigit() and int(length)>repo.MAX_BYTES+2*1024*1024: return JSONResponse({"detail":"Request too large"},status_code=413)
    return await call_next(request)
@app.exception_handler(ValueError)
async def value_error(r,e): return JSONResponse({"detail":repo.redact(str(e))},status_code=400)
@app.exception_handler(zipfile.BadZipFile)
async def zip_error(r,e): return JSONResponse({"detail":"Invalid ZIP archive"},status_code=400)
@app.exception_handler(subprocess.CalledProcessError)
async def git_error(r,e): return JSONResponse({"detail":"Git operation failed. Verify Git is installed and workspace is writable."},status_code=400)

class Text(BaseModel): text:str=Field(min_length=1,max_length=4000); model:str=""
class ImportURL(BaseModel): url:str
class ProjectName(BaseModel): name:str=Field(min_length=1,max_length=100)
class Impact(BaseModel): file:str; symbol:str=""
class Candidate(BaseModel): file:str; replacement:str=Field(max_length=524288); title:str="Repair"
class Proposal(BaseModel): file:str; problem:str; model:str=""
class Language(BaseModel): language:str="python"
class Confirmation(BaseModel): confirm:bool=False
class Restore(Confirmation): commit:str
class Rule(BaseModel): source_prefix:str; forbidden_target_prefix:str; name:str

@app.get("/api/health")
def health():
    return {"backend":"online","database":"online","models":ai.models(),"docker":repair.docker_ready(),"git":bool(shutil.which("git")),"version":"1.0.0"}
@app.get("/api/projects")
def projects():
    result=[]
    for p in all_records("project",limit=500):
        try: p["metrics"]=repo.index(p["id"])["metrics"]
        except ValueError: p["metrics"]={}
        result.append(p)
    return result
@app.post("/api/projects/demo")
def demo(): return repo.new_project("Ledger · Demo",demo=True)
@app.post("/api/projects/github")
def github(body:ImportURL):
    data,name=repo.github_zip(body.url); return repo.new_project(name,archive=data)
@app.post("/api/projects/zip")
async def upload(file:UploadFile=File(...)):
    data=await file.read(repo.MAX_BYTES+1)
    return await asyncio.to_thread(repo.new_project,Path(file.filename or "project").stem, data)
@app.post("/api/projects/folder")
async def folder(files:list[UploadFile]=File(...),paths:list[str]=Form(...),name:str=Form("Local project")):
    if len(files)!=len(paths) or len(files)>repo.MAX_FILES: raise ValueError("Invalid folder upload")
    inputs=[]; total=0
    for p,f in zip(paths,files):
        b=await f.read(repo.MAX_FILE+1); total+=len(b)
        if total>repo.MAX_BYTES: raise ValueError("Folder exceeds 30 MB limit")
        inputs.append((p,b))
    return await asyncio.to_thread(repo.new_project,name,None,False,inputs)
@app.patch("/api/projects/{key}")
def rename(key:str,body:ProjectName):
    p=get(key,"project"); p["name"]=body.name; return put("project",key,p,key)
@app.delete("/api/projects/{key}")
def delete(key:str):
    with LOCK:
        root=project_dir(key); shutil.rmtree(root); remove_project(key)
    return {"deleted":True}
@app.get("/api/projects/{key}/index")
def index(key:str): return repo.index(key)
@app.post("/api/projects/{key}/index")
def reindex(key:str):
    with LOCK: return repo.index_project(key)
@app.get("/api/projects/{key}/file")
def file(key:str,path:str):
    source=repo.files_at(project_dir(key)).get(path)
    if source is None: raise ValueError("File not indexed")
    return {"path":path,"content":repo.redact(source),"redacted":repo.redact(source)!=source}
@app.get("/api/projects/{key}/search")
def search(key:str,q:str): return repo.search(key,q)
@app.post("/api/projects/{key}/impact")
def impact(key:str,body:Impact): return repo.impact(key,body.file,body.symbol)
@app.get("/api/projects/{key}/chat")
def chats(key:str): project_dir(key); return list(reversed(all_records("chat",key)))
@app.post("/api/projects/{key}/chat")
def chat(key:str,body:Text): return ai.chat(key,body.text,body.model)
@app.get("/api/projects/{key}/agents")
def agents(key:str): project_dir(key); return all_records("agent",key)
@app.post("/api/projects/{key}/agents")
def run_agents(key:str,body:Text): return ai.agents(key,body.text,body.model)
@app.get("/api/projects/{key}/tests")
def tests(key:str): project_dir(key); return all_records("test",key)
@app.post("/api/projects/{key}/tests")
def test(key:str,body:Language): return repair.test_project(key,body.language)
@app.get("/api/projects/{key}/candidates")
def candidates(key:str):
    project_dir(key)
    return [{k:v for k,v in c.items() if k!="replacement"} for c in repair.ranked(key)]
@app.post("/api/projects/{key}/candidates")
def candidate(key:str,body:Candidate): return repair.candidate(key,body.file,body.replacement,body.title)
@app.post("/api/projects/{key}/propose")
def proposal(key:str,body:Proposal):
    replacement=ai.propose(key,body.file,body.problem,body.model)
    return repair.candidate(key,body.file,replacement,body.problem)
@app.post("/api/projects/{key}/candidates/{cid}/verify")
def verify(key:str,cid:str,body:Language):
    with LOCK: return repair.verify(key,cid,body.language)
@app.post("/api/projects/{key}/candidates/{cid}/apply")
def apply(key:str,cid:str,body:Confirmation):
    if not body.confirm: raise ValueError("Explicit confirmation required")
    return repair.apply(key,cid)
@app.post("/api/projects/{key}/candidates/{cid}/reject")
def reject(key:str,cid:str): return repair.reject(key,cid)
@app.get("/api/projects/{key}/history")
def history(key:str): return repair.history(key)
@app.post("/api/projects/{key}/restore")
def restore(key:str,body:Restore):
    if not body.confirm: raise ValueError("Explicit confirmation required")
    return repair.restore(key,body.commit)
@app.get("/api/projects/{key}/activity")
def activity(key:str): project_dir(key); return all_records("activity",key)
@app.get("/api/projects/{key}/rules")
def rules(key:str):
    idx=repo.index(key); rules=all_records("rule",key)
    return {"rules":rules,"violations":[{"rule":r["name"],**e} for r in rules for e in idx["edges"] if e["source"].startswith(r["source_prefix"]) and e["target"].startswith(r["forbidden_target_prefix"])]}
@app.post("/api/projects/{key}/rules")
def rule(key:str,body:Rule):
    project_dir(key)
    if not body.source_prefix or not body.forbidden_target_prefix: raise ValueError("Prefixes required")
    return put("rule",key,body.model_dump())
@app.delete("/api/projects/{key}/rules/{rid}")
def delete_rule(key:str,rid:str):
    get(rid,"rule",key)
    from .store import connect
    with connect() as db: db.execute("DELETE FROM records WHERE id=?",(rid,))
    return {"deleted":True}
def documentation(key):
    p=get(key,"project"); idx=repo.index(key)
    return "# "+p["name"]+"\n\n## Repository overview\n"+str(idx["metrics"]["files"])+" indexed files, "+str(idx["metrics"]["lines"])+" lines.\n\n## Files\n"+"\n".join("- "+f["path"] for f in idx["files"])+"\n\n## Symbols\n"+"\n".join(f"- {s['name']} — {s['file']}:{s['line']}" for s in idx["symbols"])+"\n\n## Dependencies\n"+"\n".join(f"- {e['source']} → {e['target']} ({e['kind']})" for e in idx["edges"])+"\n\n## Limitations\nStatic relationships may be incomplete. Review README and configuration before running imported code."
@app.get("/api/projects/{key}/documentation")
def docs(key:str): return {"markdown":documentation(key)}
@app.get("/api/projects/{key}/report")
def report(key:str,format:str="json"):
    p=get(key,"project"); idx=repo.index(key)
    data={"project":p["name"],"metrics":idx["metrics"],"issues":idx["issues"],"tests":all_records("test",key),"candidates":candidates(key),"rules":rules(key),"limitations":"Static analysis and available tests only; no completeness guarantee."}
    if format=="md":
        text=documentation(key)+"\n\n## Findings\n"+"\n".join(f"- {i['severity']}: {i['title']} ({i['file']}:{i['line']})" for i in idx["issues"])+"\n\n## Verification\n```json\n"+json.dumps(data["candidates"],indent=2)+"\n```"
        return PlainTextResponse(text,headers={"Content-Disposition":"attachment; filename=synthexis-report.md"})
    return JSONResponse(data,headers={"Content-Disposition":"attachment; filename=synthexis-report.json"})

# Built frontend is served on the same local origin, so no separate dev server is needed.
DIST=ROOT/"frontend"/"dist"
if DIST.exists():
    app.mount("/assets",StaticFiles(directory=DIST/"assets"),name="assets")
    @app.get("/{path:path}")
    def frontend(path:str):
        if path.startswith("api/"): raise HTTPException(404)
        f=(DIST/path).resolve()
        if f.is_relative_to(DIST.resolve()) and f.is_file(): return FileResponse(f)
        return FileResponse(DIST/"index.html")
