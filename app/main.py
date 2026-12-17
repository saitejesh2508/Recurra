import json, os, sqlite3, uuid, logging
from collections import Counter
from fastapi import FastAPI, Header, HTTPException, Depends
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from dotenv import load_dotenv
from groq import Groq, GroqError
from .agent import Incident, Resolution, investigate, redact, llm
from .memory import Memory, MemoryDown

load_dotenv(); log = logging.getLogger("recurra")
app = FastAPI(title="RECURRA"); memory = Memory(); complete = llm

def db(sql, *args):
    c = sqlite3.connect(os.getenv("DB_PATH", "recurra.db"))
    try:
        with c:
            c.execute("create table if not exists inc(id text primary key, team text, data text)")
            return c.execute(sql, args).fetchall()
    finally: c.close()

def team(x_api_key: str = Header()):
    keys = dict(p.split(":", 1) for p in os.getenv("TEAM_KEYS", "").split(",") if ":" in p)
    if x_api_key not in keys: raise HTTPException(401, "Invalid API key")
    return keys[x_api_key]

def get(t, i):
    r = db("select data from inc where id=? and team=?", i, t)
    if not r: raise HTTPException(404, "Not found")
    return json.loads(r[0][0])

def save(t, d): db("insert or replace into inc values(?,?,?)", d["id"], t, json.dumps(d))
def fail(code, msg):
    log.warning(msg); return JSONResponse({"detail": msg}, code)

@app.exception_handler(MemoryDown)
def _m(r, e): return fail(503, str(e))
@app.exception_handler(GroqError)
def _g(r, e): return fail(502, f"Groq failed: {type(e).__name__}")
@app.exception_handler(ValidationError)
def _v(r, e): return fail(502, "Model returned invalid output")

def query(i): return redact(f"{i.service}: {i.title}. {i.description} {i.logs[:600]}")

@app.post("/incidents")
def create(i: Incident, t=Depends(team)):
    d = {"id": "INC-" + uuid.uuid4().hex[:8], "status": "open", **{k: redact(v) for k, v in i.model_dump().items()}}
    save(t, d); return d

@app.get("/incidents")
def listing(t=Depends(team)):
    return [json.loads(r[0]) for r in db("select data from inc where team=? order by rowid desc", t)]

@app.post("/incidents/{iid}/investigate")
def run(iid: str, t=Depends(team)):
    d = get(t, iid); i = Incident(**d); m = memory.recall(t, query(i))
    d["diagnosis"] = investigate(i, m, complete); d["memories"] = m
    save(t, d); return d

def experience(d):
    return (f"Incident {d['id']} on {d['service']}: {d['title']}. {d['description']}\n"
            + "\n".join(f"{k}: {v}" for k, v in d["resolution"].items()))

@app.post("/incidents/{iid}/resolve")
def resolve(iid: str, r: Resolution, t=Depends(team)):
    d = get(t, iid); d["resolution"] = {k: redact(v) for k, v in r.model_dump().items()}
    memory.retain(t, iid, experience(d), d["service"])   # retain first: never claim learning that failed
    d["status"] = "resolved"; save(t, d); return d

@app.post("/benchmark")
def bench(i: Incident, t=Depends(team)):
    m = memory.recall(t, query(i))
    return {"no_memory": investigate(i, [], complete), "with_memory": investigate(i, m, complete), "memories": m}

@app.get("/memory")
def mem(q: str, t=Depends(team)): return memory.recall(t, q)

@app.get("/analytics")
def analytics(t=Depends(team)):
    x = listing(t); causes = Counter(d["resolution"]["root_cause"] for d in x if "resolution" in d)
    return {"total": len(x), "open": sum(d["status"] == "open" for d in x), "resolved": sum(d["status"] == "resolved" for d in x),
            "services": Counter(d["service"] for d in x), "causes": causes,
            "recurring": {c: n for c, n in causes.items() if n > 1}}

@app.get("/health")
def health(t=Depends(team)):
    out = {"backend": "ok"}
    for n, f in {"database": lambda: db("select 1"), "hindsight": lambda: memory.recall(t, "health"),
                 "groq": lambda: Groq(timeout=10).models.list()}.items():
        try: f(); out[n] = "ok"
        except Exception as e: out[n] = f"down ({type(e).__name__})"
    return out
