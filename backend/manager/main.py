import asyncio, json, os, sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import Response

DATA=Path(os.getenv('MANAGER_DATA_DIR','/data')); DATA.mkdir(parents=True,exist_ok=True)
DB=DATA/'quotas.sqlite3'; LIMIT=int(os.getenv('DAILY_JOBS_PER_WORKER','7')); MAX=int(os.getenv('MAX_BODY_MB','220'))*1024*1024
KEY=os.getenv('MANAGER_API_KEY',''); WORKERS=json.loads(os.getenv('WORKERS_JSON','[]'))
ROUTES={'/api/faceswap','/api/faceswap-video','/api/video-faces','/api/enhance','/api/change-voice','/api/voice-clone','/api/music'}
app=FastAPI(title='Face AI Processing Manager',version='1.0.0'); lock=asyncio.Lock(); cursor=0
def day(): return datetime.now(ZoneInfo('Asia/Riyadh')).date().isoformat()
def connect():
 c=sqlite3.connect(DB,timeout=30); c.execute('CREATE TABLE IF NOT EXISTS quota(worker TEXT, day TEXT, used INTEGER NOT NULL, PRIMARY KEY(worker,day))'); return c
def used(name):
 with connect() as c:
  r=c.execute('SELECT used FROM quota WHERE worker=? AND day=?',(name,day())).fetchone(); return r[0] if r else 0
def reserve(name):
 with connect() as c:
  c.execute('BEGIN IMMEDIATE'); r=c.execute('SELECT used FROM quota WHERE worker=? AND day=?',(name,day())).fetchone(); n=r[0] if r else 0
  if n>=LIMIT: c.rollback(); return False
  c.execute('INSERT INTO quota VALUES(?,?,1) ON CONFLICT(worker,day) DO UPDATE SET used=used+1',(name,day())); c.commit(); return True
def release(name):
 with connect() as c: c.execute('UPDATE quota SET used=MAX(0,used-1) WHERE worker=? AND day=?',(name,day()))
def authorize(req):
 if KEY and req.headers.get('authorization')!='Bearer '+KEY: raise HTTPException(401,detail='مفتاح الوصول غير صحيح.')
async def select_worker():
 global cursor
 async with lock:
  if not WORKERS: raise HTTPException(503,detail='لم يتم تسجيل أي خادم معالجة.')
  for off in range(len(WORKERS)):
   i=(cursor+off)%len(WORKERS); w=WORKERS[i]; name=w.get('name','worker-'+str(i+1))
   if used(name)<LIMIT and reserve(name): cursor=(i+1)%len(WORKERS); return w
 raise HTTPException(503,detail='اكتملت الحصة اليومية لكل خوادم المعالجة المتاحة.')
@app.get('/health')
async def health(): return {'status':'online','service':'Face AI Processing Manager','worker_pool_configured':bool(WORKERS),'configured_workers':len(WORKERS),'daily_jobs_per_worker':LIMIT}
@app.get('/pool/status')
async def status(req:Request):
 authorize(req)
 async with httpx.AsyncClient(timeout=8) as client:
  async def check(i,w):
   name=w.get('name','worker-'+str(i+1)); online=False
   try: online=(await client.get(w['url'].rstrip('/')+'/health')).status_code==200
   except Exception: pass
   return {'name':name,'online':online,'jobs_used_today':used(name),'daily_jobs_limit':LIMIT}
  workers=await asyncio.gather(*(check(i,w) for i,w in enumerate(WORKERS)))
 return {'configured':len(WORKERS),'workers':workers,'quota_timezone':'Asia/Riyadh'}
@app.api_route('/{path:path}',methods=['POST'])
async def dispatch(path:str,req:Request):
 route='/'+path
 if route not in ROUTES: raise HTTPException(404,detail='مسار المعالجة غير مدعوم.')
 authorize(req); body=await req.body()
 if len(body)>MAX: raise HTTPException(413,detail='حجم الملف أكبر من الحد المسموح به.')
 worker=await select_worker(); name=worker.get('name','worker'); headers={}
 if req.headers.get('content-type'): headers['content-type']=req.headers['content-type']
 if worker.get('api_key'): headers['authorization']='Bearer '+worker['api_key']
 try:
  async with httpx.AsyncClient(timeout=httpx.Timeout(3900,connect=30)) as client: res=await client.post(worker['url'].rstrip('/')+route,content=body,headers=headers)
  return Response(content=res.content,status_code=res.status_code,media_type=res.headers.get('content-type','application/octet-stream'),headers={k:v for k,v in res.headers.items() if k.lower().startswith('x-')})
 except httpx.HTTPError as exc:
  release(name); raise HTTPException(502,detail='تعذر الوصول إلى خادم المعالجة '+name+': '+str(exc))
