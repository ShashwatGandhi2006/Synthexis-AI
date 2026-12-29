import json, os, sqlite3, time, uuid, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("SYNTHEXIS_DATA", ROOT / "storage")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
WORK = DATA / "projects"
WORK.mkdir(exist_ok=True)
LOCK = threading.RLock()
DB = DATA / "synthexis.sqlite3"

def connect():
    db = sqlite3.connect(DB, timeout=30)
    db.row_factory = sqlite3.Row
    return db

with connect() as db:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, project TEXT NOT NULL, kind TEXT NOT NULL, created REAL NOT NULL, payload TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS lookup ON records(project,kind,created);
    """)

def put(kind, project, payload, key=None):
    key = key or uuid.uuid4().hex
    obj = {**payload, "id":key, "project":project, "created":time.time()}
    with connect() as db:
        db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,?,?)",(key,project,kind,obj["created"],json.dumps(obj,ensure_ascii=False)))
    return obj

def get(key, kind=None, project=None):
    with connect() as db:
        row=db.execute("SELECT * FROM records WHERE id=?",(key,)).fetchone()
    if not row or (kind and row["kind"]!=kind) or (project is not None and row["project"]!=project):
        raise ValueError("Record not found")
    return json.loads(row["payload"])

def all_records(kind, project=None, limit=100):
    with connect() as db:
        if project is None:
            rows=db.execute("SELECT payload FROM records WHERE kind=? ORDER BY created DESC LIMIT ?",(kind,limit)).fetchall()
        else:
            rows=db.execute("SELECT payload FROM records WHERE kind=? AND project=? ORDER BY created DESC LIMIT ?",(kind,project,limit)).fetchall()
    return [json.loads(r["payload"]) for r in rows]

def remove_project(key):
    with connect() as db:
        db.execute("DELETE FROM records WHERE project=? OR id=?",(key,key))

def project_dir(key):
    get(key,"project")
    return WORK / key

def log(project, action, detail=""):
    return put("activity",project,{"action":action,"detail":detail})
