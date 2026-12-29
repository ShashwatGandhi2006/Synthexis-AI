import ast, hashlib, io, json, re, shutil, stat, subprocess, tempfile, urllib.request, zipfile, os
from pathlib import Path, PurePosixPath
from .store import ROOT, WORK, DATA, put, get, all_records, project_dir, log

MAX_BYTES=30*1024*1024
MAX_FILES=2500
MAX_FILE=512*1024
IGNORE={".git","node_modules",".venv","venv","__pycache__","dist","build",".next",".pytest_cache",".mypy_cache",".idea",".vscode","coverage"}
EXT={".py"," .js".strip(),".jsx",".ts",".tsx",".json",".md",".txt",".html",".css",".scss",".yaml",".yml",".toml",".ini",".sql",".c",".cpp",".h",".java",".go",".rs",".sh",".bat",".ps1",".xml",".vue",".svelte",".gitignore"}
SECRET=re.compile(r'(?i)(\b(?:api[_-]?key|secret(?:[_-]?key)?|password|token|access[_-]?key)\b\s*[:=]\s*)(["\'])([^"\'\n]{4,})(["\'])')
TOKEN=re.compile(r'gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|AKIA[A-Z0-9]{16}')
def redact(s):
    return TOKEN.sub("[REDACTED]",SECRET.sub(lambda m:m[1]+m[2]+"[REDACTED]"+m[4],s))
def ignored(p):
    return any(x.lower() in IGNORE or x.lower()==".env" or x.lower().startswith(".env.") or x.lower().endswith((".pem",".key",".p12",".pfx")) for x in p.parts)
def safe_name(s):
    s=s.replace("\\","/")
    p=PurePosixPath(s)
    if not s or p.is_absolute() or any(x in ("..",".","") or ":" in x or x.endswith((" ",".")) or x.split(".")[0].upper() in {"CON","PRN","AUX","NUL",*[f"COM{i}" for i in range(1,10)],*[f"LPT{i}" for i in range(1,10)]} for x in s.split("/")):
        raise ValueError("Unsafe or Windows-incompatible path")
    return p
def safe_path(root,name):
    p=safe_name(name)
    if ignored(p): raise ValueError("Protected path")
    f=(root / Path(*p.parts)).resolve()
    if not f.is_relative_to(root.resolve()): raise ValueError("Path outside workspace")
    return f
def copy_filtered(src,dst):
    count=0; size=0
    for f in sorted(src.rglob("*")):
        if f.is_symlink() or not f.is_file(): continue
        rel=f.relative_to(src)
        if ignored(rel) or f.stat().st_size>MAX_FILE: continue
        count+=1; size+=f.stat().st_size
        if count>MAX_FILES or size>MAX_BYTES: raise ValueError("Repository exceeds limits")
        target=safe_path(dst,rel.as_posix()); target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(f,target)
def extract(data,dst):
    if len(data)>MAX_BYTES: raise ValueError("Archive exceeds 30 MB")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files=[]; total=0; seen=set()
        for i in z.infolist():
            if i.is_dir(): continue
            p=safe_name(i.filename)
            if stat.S_ISLNK(i.external_attr>>16): raise ValueError("Archive symlink rejected")
            if ignored(p): continue
            total+=i.file_size
            if total>MAX_BYTES or len(files)>=MAX_FILES: raise ValueError("Archive exceeds extraction limits")
            if i.file_size>MAX_FILE: continue
            if str(p).casefold() in seen: raise ValueError("Duplicate archive path")
            seen.add(str(p).casefold()); files.append((i,p))
        if not files: raise ValueError("No supported files in archive")
        prefix=files[0][1].parts[0] if all(len(p.parts)>1 and p.parts[0]==files[0][1].parts[0] for _,p in files) else None
        for i,p in files:
            if prefix: p=PurePosixPath(*p.parts[1:])
            f=safe_path(dst,str(p)); f.parent.mkdir(parents=True,exist_ok=True)
            with z.open(i) as stream: f.write_bytes(stream.read(MAX_FILE+1))
def github_zip(url):
    m=re.fullmatch(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?",url.strip())
    if not m or any(x in (".","..") for x in m.groups()): raise ValueError("Use a public https://github.com/owner/repo URL")
    req=urllib.request.Request(f"https://codeload.github.com/{m[1]}/{m[2]}/zip/HEAD",headers={"User-Agent":"SynthexisAI"})
    with urllib.request.urlopen(req,timeout=30) as r: data=r.read(MAX_BYTES+1)
    return data,m[2]
def git(root,*args):
    env={**os.environ,"GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull,"GIT_TERMINAL_PROMPT":"0"}
    return subprocess.run(["git","-c","core.hooksPath="+os.devnull,"-c","core.autocrlf=false","-c","user.name=Synthexis AI","-c","user.email=local@synthexis.invalid","-C",str(root),*args],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=30,env=env,check=True).stdout.strip()
def snapshot(root,message):
    git(root,"add","-f","-A","--",".")
    git(root,"commit","--allow-empty","-m",message)
    return git(root,"rev-parse","HEAD")
def new_project(name, archive=None, demo=False, inputs=None):
    import uuid
    key=uuid.uuid4().hex; root=WORK/key; root.mkdir()
    try:
        if demo: copy_filtered(ROOT/"demo-projects"/"ledger",root)
        elif archive is not None: extract(archive,root)
        elif inputs:
            total=0
            for n,b in inputs:
                total+=len(b)
                if total>MAX_BYTES or len(inputs)>MAX_FILES: raise ValueError("Upload exceeds limits")
                if ignored(PurePosixPath(n)) or len(b)>MAX_FILE: continue
                f=safe_path(root,n); f.parent.mkdir(parents=True,exist_ok=True); f.write_bytes(b)
        else: raise ValueError("No files supplied")
        if not any(root.iterdir()): raise ValueError("Empty project")
        git(root,"init","--quiet")
        snap=snapshot(root,"Initial managed import")
        p=put("project",key,{"name":name[:100] or "Project","snapshot":snap},key)
        index_project(key); log(key,"Imported",name)
        return p
    except Exception:
        shutil.rmtree(root,ignore_errors=True)
        from .store import remove_project
        remove_project(key); raise
def files_at(root):
    files={}
    for f in sorted(root.rglob("*")):
        if not f.is_file() or f.is_symlink(): continue
        rel=f.relative_to(root)
        if ignored(rel) or f.stat().st_size>MAX_FILE: continue
        if f.suffix.lower() not in EXT and f.name not in {"Dockerfile","Makefile","README","LICENSE","requirements.txt"}: continue
        try: s=f.read_text(encoding="utf-8")
        except (UnicodeError,OSError): continue
        if "\x00" in s: continue
        files[rel.as_posix()]=s
    return files
def fingerprint(root):
    h=hashlib.sha256()
    for f in sorted(root.rglob("*")):
        if f.is_file() and not f.is_symlink() and not ignored(f.relative_to(root)):
            h.update(f.relative_to(root).as_posix().encode()); h.update(hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()
def analyze(root):
    files=files_at(root); nodes=[]; edges=[]; symbols=[]; issues=[]; metrics={"files":len(files),"lines":0,"symbols":0,"complexity":0,"languages":{}}
    def finding(file,line,title,severity="warning",source="Static",detail=""):
        issues.append({"file":file,"line":line,"title":title,"severity":severity,"source":source,"detail":detail})
    modules={}
    for name in files:
        if name.endswith(".py"):
            mod=name[:-3].replace("/",".")
            modules[mod]=name
            if mod.endswith(".__init__"): modules[mod[:-9]]=name
    def edge(a,b,line,kind):
        if a!=b and b in files and not any(e["source"]==a and e["target"]==b for e in edges):
            edges.append({"source":a,"target":b,"line":line,"kind":kind})
    for name,s in files.items():
        ext=Path(name).suffix or "other"; lines=s.splitlines(); metrics["lines"]+=len(lines)
        metrics["languages"][ext]=metrics["languages"].get(ext,0)+1
        nodes.append({"id":name,"label":name.split("/")[-1],"language":ext,"lines":len(lines)})
        for i,line in enumerate(lines,1):
            if SECRET.search(line) or TOKEN.search(line): finding(name,i,"Possible hardcoded secret","high","Secret scanner","Value redacted; review and rotate if real.")
            if len(line)>160: finding(name,i,"Long source line","info","Quality","Line exceeds 160 characters.")
        if name.endswith(".py"):
            try: tree=ast.parse(s)
            except SyntaxError as e:
                finding(name,e.lineno or 1,"Python syntax error","high","Python AST",e.msg); continue
            for n in ast.walk(tree):
                if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                    symbols.append({"file":name,"name":n.name,"line":n.lineno,"end":n.end_lineno,"kind":"class" if isinstance(n,ast.ClassDef) else "function"})
                if isinstance(n,(ast.If,ast.For,ast.While,ast.ExceptHandler,ast.IfExp,ast.BoolOp,ast.Match)): metrics["complexity"]+=1
                if isinstance(n,ast.ExceptHandler) and n.type is None: finding(name,n.lineno,"Bare except clause","warning","Python AST","Catch specific exceptions.")
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in {"eval","exec"}: finding(name,n.lineno,"Dynamic code execution","high","Python AST","Review whether untrusted input can reach this call.")
                if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in {"run","Popen","call"} and any(k.arg=="shell" and isinstance(k.value,ast.Constant) and k.value.value is True for k in n.keywords):
                    finding(name,n.lineno,"Shell execution enabled","high","Python AST","Prefer explicit argument arrays.")
                imports=[]
                if isinstance(n,ast.Import): imports=[a.name for a in n.names]
                elif isinstance(n,ast.ImportFrom):
                    base=n.module or ""
                    if n.level:
                        pkg=name[:-3].replace("/",".").split(".")[:-1]
                        pkg=pkg[:max(0,len(pkg)-n.level+1)]
                        base=".".join(pkg+([base] if base else []))
                    imports=[base]+[base+"."+a.name for a in n.names]
                for mod in imports:
                    if mod in modules: edge(name,modules[mod],n.lineno,"Python import")
            # Undefined names and unused imports are handled by optional Ruff.
        elif ext in {".js",".jsx",".ts",".tsx",".vue",".svelte"}:
            for i,line in enumerate(lines,1):
                for match in re.finditer(r"(?:function|class|const|let)\s+([A-Za-z_$][\w$]*)",line):
                    symbols.append({"file":name,"name":match[1],"line":i,"end":i,"kind":"symbol"})
                for match in re.finditer(r"(?:from\s*|import\s*\(?\s*|require\s*\(\s*)[\x22\x27]([^\x22\x27]+)[\x22\x27]",line):
                    spec=match[1]
                    if spec.startswith("."):
                        import posixpath
                        base=posixpath.normpath(posixpath.join(posixpath.dirname(name),spec))
                        for candidate in [base,*[base+x for x in (".js",".jsx",".ts",".tsx",".json")],*[base+"/index"+x for x in (".js",".jsx",".ts",".tsx")]]:
                            if candidate in files: edge(name,candidate,i,"JS import (heuristic)"); break
    try:
        import subprocess, sys
        result=subprocess.run([sys.executable,"-m","ruff","check","--isolated","--no-cache","--output-format=json","--select","E9,F",str(root)],capture_output=True,text=True,timeout=25,cwd=str(DATA))
        for f in json.loads(result.stdout):
            rel=Path(f["filename"]).relative_to(root).as_posix()
            if rel in files: finding(rel,f["location"]["row"],f["message"],"warning","Ruff",f["code"])
    except Exception: pass
    # Detect import cycles using DFS on the indexed graph.
    adjacency={n["id"]:[] for n in nodes}
    for e in edges: adjacency[e["source"]].append(e["target"])
    color={}; cycles=[]
    for start in adjacency:
        if color.get(start): continue
        color[start]=1; stack=[(start,iter(adjacency[start]))]
        while stack:
            node,children=stack[-1]
            try: target=next(children)
            except StopIteration: color[node]=2; stack.pop(); continue
            if color.get(target)==1:
                cycle=[n for n,_ in stack]; cycle=cycle[cycle.index(target):]+[target]
                cycles.append(cycle)
                edge_line=next((e["line"] for e in edges if e["source"]==node and e["target"]==target),1)
                finding(node,edge_line,"Circular import","warning","Dependency graph"," → ".join(cycle))
            elif not color.get(target): color[target]=1; stack.append((target,iter(adjacency[target])))
    metrics["cycles"]=len(cycles)
    metrics["symbols"]=len(symbols); metrics["dependencies"]=len(edges); metrics["findings"]=len(issues)
    return {"files":[{"path":n,"lines":len(s.splitlines()),"size":len(s.encode()),"hash":hashlib.sha256(s.encode()).hexdigest()} for n,s in files.items()],"nodes":nodes,"edges":edges,"cycles":cycles,"symbols":symbols,"issues":issues,"metrics":metrics,"fingerprint":fingerprint(root)}
def index_project(key):
    root=project_dir(key); idx=analyze(root)
    return put("index",key,idx,"index-"+key)
def index(key):
    project_dir(key)
    return get("index-"+key,"index",key)
def search(key,query,limit=60):
    query=query.strip()
    if not query: return []
    root=project_dir(key); matches=[]
    for name,s in files_at(root).items():
        for i,line in enumerate(s.splitlines(),1):
            if query.casefold() in line.casefold() or (i==1 and query.casefold() in name.casefold()):
                matches.append({"file":name,"line":i,"text":redact(line)[:800]})
                if len(matches)>=limit: return matches
    return matches
def impact(key,name,symbol=""):
    idx=index(key); known={n["id"] for n in idx["nodes"]}
    if name not in known: raise ValueError("Select an indexed source file")
    visited={name:0}; queue=[name]
    while queue:
        target=queue.pop(0)
        for e in idx["edges"]:
            if e["target"]==target and e["source"] not in visited:
                visited[e["source"]]=visited[target]+1; queue.append(e["source"])
    refs=search(key,symbol) if symbol else []
    for ref in refs: visited.setdefault(ref["file"],1)
    tests=[n for n in visited if re.search(r"(^|/)(tests?/|test_)|\.(test|spec)\.",n)]
    return {"changed":name,"affected":[{"file":n,"distance":d} for n,d in sorted(visited.items(),key=lambda x:x[1])],"tests":tests,"references":refs,"risk":"high" if len(visited)>8 else "medium" if len(visited)>2 else "low","limitations":"Static imports and text references; dynamic dispatch and runtime behavior may be missed. Run full regression tests."}
