import difflib, os, subprocess, tempfile, time, uuid, shutil, threading
from .repository import safe_path, files_at, fingerprint, copy_filtered, snapshot, git, index_project, redact, analyze
from .store import DATA, get, put, all_records, project_dir, log, LOCK

def docker_ready():
    if not shutil.which("docker"): return False
    try: return subprocess.run(["docker","info","--format","{{.ServerVersion}}"],capture_output=True,timeout=5).returncode==0
    except (OSError,subprocess.TimeoutExpired): return False

def run_tests(root,language="python"):
    if language not in {"python","javascript"}: raise ValueError("Unsupported sandbox language")
    if not docker_ready(): return {"status":"blocked","exit_code":None,"output":"Docker Desktop is unavailable. Start Docker and build the sandbox images.","duration":0}
    image="synthexis-python:1.0" if language=="python" else "synthexis-node:1.0"
    if subprocess.run(["docker","image","inspect",image],capture_output=True,timeout=10).returncode:
        return {"status":"blocked","exit_code":None,"output":f"Sandbox image {image} not installed. Run setup-sandbox.bat.","duration":0}
    name="synthexis-"+uuid.uuid4().hex
    start=time.monotonic()
    with tempfile.TemporaryDirectory(dir=DATA) as temp:
        from pathlib import Path
        copy=Path(temp)/"repo"; copy.mkdir(); copy_filtered(root,copy)
        # Fixed commands; never run arbitrary host commands or project-provided npm scripts.
        if language=="python":
            command=["python","-m","pytest","-q","-p","no:cacheprovider","--tb=short"]
        else: command=["node","--test"]
        cmd=["docker","run","--rm","--name",name,"--network","none","--memory","512m","--cpus","1.5","--pids-limit","128","--cap-drop","ALL","--security-opt","no-new-privileges","--read-only","--tmpfs","/tmp:rw,nosuid,nodev,size=64m","--user","1000:1000","--mount",f"type=bind,source={copy},target=/repo,readonly","-w","/repo","-e","PYTHONDONTWRITEBYTECODE=1","-e","PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",image,*command]
        proc=None; chunks=bytearray(); too_large=threading.Event()
        def drain():
            while True:
                block=proc.stdout.read(4096)
                if not block: break
                remaining=65536-len(chunks)
                if remaining>0: chunks.extend(block[:remaining])
                if len(block)>remaining: too_large.set()
        status="failed"; code=None
        try:
            proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            thread=threading.Thread(target=drain,daemon=True); thread.start()
            deadline=time.monotonic()+90
            while proc.poll() is None and time.monotonic()<deadline and not too_large.is_set(): time.sleep(.15)
            if proc.poll() is None:
                status="output_limit" if too_large.is_set() else "timeout"
                subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10)
                proc.kill()
            else:
                code=proc.returncode; status="passed" if code==0 else "failed"
            proc.wait(timeout=10); thread.join(timeout=2)
        except (OSError,subprocess.TimeoutExpired) as e:
            status="blocked"; chunks.extend(str(e).encode()[:1000])
        finally:
            try: subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=10)
            except Exception: pass
        return {"status":status,"exit_code":code,"output":redact(chunks.decode("utf-8","replace")),"duration":round(time.monotonic()-start,3)}
def test_project(key,language):
    result=run_tests(project_dir(key),language)
    return put("test",key,{"language":language,**result})
def candidate(key,file,replacement,title):
    root=project_dir(key); old=files_at(root).get(file)
    if old is None: raise ValueError("Select an existing indexed source file")
    if redact(old)!=old: raise ValueError("Source contains potential secrets; sanitize the original before importing a repairable copy")
    if not file.endswith((".py",".js",".jsx",".ts",".tsx")) or any(x in file.lower().split("/") for x in ["tests","test","__tests__"]) or file.split("/")[-1].startswith("test_") or any(x in file for x in [".test.",".spec."]): raise ValueError("Repair source files only; tests are held constant")
    if len(replacement.encode())>512*1024 or "\x00" in replacement or old==replacement: raise ValueError("Invalid or unchanged replacement")
    diff="".join(difflib.unified_diff(old.splitlines(True),replacement.splitlines(True),fromfile="a/"+file,tofile="b/"+file))
    return put("candidate",key,{"file":file,"replacement":replacement,"title":title[:100],"diff":redact(diff),"base":fingerprint(root),"status":"proposed","changed_lines":sum(l.startswith(("+","-")) and not l.startswith(("+++","---")) for l in diff.splitlines())})
def verify(key,cid,language="python"):
    root=project_dir(key); c=get(cid,"candidate",key)
    if c["status"] in {"applied","rejected","rolled_back"}: raise ValueError("Candidate is no longer pending")
    if fingerprint(root)!=c["base"]: raise ValueError("Project changed. Create a new candidate.")
    with tempfile.TemporaryDirectory(dir=DATA) as td:
        from pathlib import Path
        copy=Path(td)/"candidate"; copy.mkdir(); copy_filtered(root,copy)
        base=run_tests(root,language)
        safe_path(copy,c["file"]).write_text(c["replacement"],encoding="utf-8")
        before=analyze(root); after=analyze(copy)
        old_high={(i["file"],i["title"]) for i in before["issues"] if i["severity"]=="high"}
        new_high=[i for i in after["issues"] if i["severity"]=="high" and (i["file"],i["title"]) not in old_high]
        rules=all_records("rule",key)
        old_pairs={(e["source"],e["target"]) for e in before["edges"]}
        rule_violations=[{"rule":r["name"],**e} for r in rules for e in after["edges"] if (e["source"],e["target"]) not in old_pairs and e["source"].startswith(r["source_prefix"]) and e["target"].startswith(r["forbidden_target_prefix"])]
        patched=run_tests(copy,language)
        if base["status"]=="failed" and base.get("exit_code")==1 and patched["status"]=="passed" and not new_high and not rule_violations: status="verified against available tests"
        elif patched["status"]=="passed" and not new_high and not rule_violations: status="partially verified"
        elif patched["status"]=="failed" or new_high or rule_violations: status="verification failed"
        else: status="inconclusive"
        if fingerprint(root)!=c["base"]: raise ValueError("Project changed during verification")
        report={"baseline":base,"modified":patched,"new_high_findings":new_high,"new_rule_violations":rule_violations,"status":status,"limitations":"Same available tests executed before and after; no guarantee of correctness. Exit code 1 may include errors other than assertion failures."}
        c.update(status=status,verification=report)
        put("candidate",key,c,cid)
        log(key,"Candidate verified",status)
        return c
def apply(key,cid):
    with LOCK:
        root=project_dir(key); c=get(cid,"candidate",key)
        if c["status"]!="verified against available tests": raise ValueError("Only candidates verified against available tests may be applied")
        if fingerprint(root)!=c["base"]: raise ValueError("Project changed. Recreate candidate.")
        snapshot(root,"Before Synthexis repair")
        f=safe_path(root,c["file"]); old=f.read_bytes()
        try:
            f.write_text(c["replacement"],encoding="utf-8")
            commit=snapshot(root,"Synthexis repair: "+c["title"])
        except Exception:
            f.write_bytes(old); raise
        c.update(status="applied",commit=commit); put("candidate",key,c,cid); index_project(key); log(key,"Applied repair",c["title"])
        return c
def reject(key,cid):
    c=get(cid,"candidate",key)
    if c["status"]=="applied": raise ValueError("Applied candidates require rollback")
    c["status"]="rejected"; return put("candidate",key,c,cid)
def ranked(key):
    items=all_records("candidate",key)
    priority={"verified against available tests":0,"applied":0,"partially verified":1,"proposed":2,"inconclusive":3,"verification failed":4,"rejected":5}
    return sorted(items,key=lambda c:(priority.get(c["status"],6),c["changed_lines"]))
def history(key):
    return [{"commit":a,"message":b} for line in git(project_dir(key),"log","-30","--format=%H%x09%s").splitlines() for a,b in [line.split("\t",1)]]
def restore(key,commit):
    with LOCK:
        root=project_dir(key)
        if commit not in {x["commit"] for x in history(key)}: raise ValueError("Unknown snapshot")
        snapshot(root,"Before restore")
        git(root,"restore","--source="+commit,"--staged","--worktree","--",".")
        new=snapshot(root,"Restore "+commit[:8]); index_project(key); log(key,"Restored snapshot",commit[:8]); return {"commit":new}
