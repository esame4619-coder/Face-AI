"""Authenticated dynamic worker registration and heartbeat registry."""
import json, os, re, secrets, sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse

def _db_path():
    path=Path(os.getenv("POOL_DB_PATH","/data/worker_pool.sqlite3")); path.parent.mkdir(parents=True,exist_ok=True); return str(path)

def _connect():
    db=sqlite3.connect(_db_path(),timeout=15)
    db.execute("""CREATE TABLE IF NOT EXISTS worker_registry (
      name TEXT PRIMARY KEY,url TEXT NOT NULL,api_key TEXT NOT NULL DEFAULT '',
      capabilities TEXT NOT NULL,daily_jobs INTEGER NOT NULL DEFAULT 0,
      last_seen TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1)""")
    return db

def _authorized(token):
    expected=os.getenv("WORKER_REGISTRATION_TOKEN","").strip()
    return bool(expected and token and secrets.compare_digest(token,expected))

def _validate(payload):
    name=str(payload.get("name","")).strip(); url=str(payload.get("url","")).strip().rstrip("/")
    parsed=urlparse(url)
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{1,63}",name): raise ValueError("Invalid worker name")
    if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password: raise ValueError("Worker URL must be HTTPS")
    caps=payload.get("capabilities",[])
    allowed={"faceswap-image","faceswap-video","video-detect","enhance","voice","songs","shorts"}
    if not isinstance(caps,list) or not caps or len(caps)>20: raise ValueError("Capabilities must be a non-empty list")
    caps=sorted({str(x).strip().lower() for x in caps})
    if any(x not in allowed for x in caps): raise ValueError("Unsupported capability")
    limit=int(payload.get("daily_jobs",0))
    if limit<1 or limit>10000: raise ValueError("Daily job limit must be between 1 and 10000")
    return {"name":name,"url":url,"api_key":str(payload.get("api_key","")),"capabilities":caps,"daily_jobs":limit}

def register_worker(payload,token):
    if not _authorized(token): raise PermissionError("Worker registration is not authorized")
    item=_validate(payload); now=datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        db.execute("""INSERT INTO worker_registry(name,url,api_key,capabilities,daily_jobs,last_seen,enabled)
        VALUES(?,?,?,?,?,?,1) ON CONFLICT(name) DO UPDATE SET url=excluded.url,api_key=excluded.api_key,
        capabilities=excluded.capabilities,daily_jobs=excluded.daily_jobs,last_seen=excluded.last_seen,enabled=1""",
        (item["name"],item["url"],item["api_key"],json.dumps(item["capabilities"]),item["daily_jobs"],now))
    return {"name":item["name"],"registered":True,"last_seen":now,"capabilities":item["capabilities"]}

def heartbeat_worker(name,token):
    if not _authorized(token): raise PermissionError("Worker heartbeat is not authorized")
    now=datetime.now(timezone.utc).isoformat()
    with _connect() as db:
        cur=db.execute("UPDATE worker_registry SET last_seen=? WHERE name=? AND enabled=1",(now,name))
        if cur.rowcount!=1: raise KeyError("Worker is not registered")
    return {"name":name,"heartbeat":"accepted","last_seen":now}

def registered_workers(capability=None):
    ttl=max(30,int(os.getenv("WORKER_HEARTBEAT_TTL_SECONDS","180")))
    cutoff=(datetime.now(timezone.utc)-timedelta(seconds=ttl)).isoformat()
    with _connect() as db:
        rows=db.execute("SELECT name,url,api_key,daily_jobs,capabilities FROM worker_registry WHERE enabled=1 AND last_seen>=? ORDER BY name",(cutoff,)).fetchall()
    result=[]
    for row in rows:
        capabilities=json.loads(row[4])
        if capability is None or capability in capabilities:
            result.append({"name":row[0],"url":row[1],"api_key":row[2],"daily_jobs":row[3],"rotation":{},"capabilities":capabilities})
    return result

def registry_status():
    ttl=max(30,int(os.getenv("WORKER_HEARTBEAT_TTL_SECONDS","180")))
    cutoff=(datetime.now(timezone.utc)-timedelta(seconds=ttl)).isoformat()
    with _connect() as db:
        rows=db.execute("SELECT name,url,capabilities,daily_jobs,last_seen,CASE WHEN last_seen>=? THEN 1 ELSE 0 END FROM worker_registry WHERE enabled=1 ORDER BY name",(cutoff,)).fetchall()
    return {"registered":len(rows),"online":sum(r[5] for r in rows),"heartbeat_ttl_seconds":ttl,
      "workers":[{"name":r[0],"url":r[1],"capabilities":json.loads(r[2]),"daily_jobs":r[3],"last_seen":r[4],"online":bool(r[5])} for r in rows]}
