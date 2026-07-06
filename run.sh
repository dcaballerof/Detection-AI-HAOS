"""API + panel web (FastAPI) para revisar detecciones y entrenar."""
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
import os

def create_app(store, workers, engine, cfg):
    app = FastAPI(title="Vision AI HA")

    @app.get("/", response_class=HTMLResponse)
    def index():
        return HTML_PAGE

    @app.get("/api/detections")
    def detections(limit: int = 50):
        return store.list_recent(limit)

    @app.post("/api/feedback")
    def feedback(det_id: int = Form(...), verdict: str = Form(...)):
        if verdict not in ("true", "false"):
            raise HTTPException(400, "verdict debe ser 'true' o 'false'")
        ok = store.feedback(det_id, verdict)
        return {"ok": ok}

    @app.post("/api/faces")
    async def add_face(name: str = Form(...), file: UploadFile = File(...)):
        data = await file.read()
        engine.add_known_face(name, data)
        return {"ok": True, "name": name}

    @app.get("/api/snapshot/{det_id}")
    def snapshot(det_id: int):
        rows = [d for d in store.list_recent(1000) if d["id"] == det_id]
        if not rows or not rows[0]["snapshot"] or not os.path.exists(rows[0]["snapshot"]):
            raise HTTPException(404)
        return FileResponse(rows[0]["snapshot"], media_type="image/jpeg")

    @app.get("/api/config")
    def get_cfg(): return {k: v for k, v in cfg.items() if k != "mqtt_password"}

    return app

HTML_PAGE = """<!doctype html><html><head><meta charset="utf-8">
<title>Vision AI</title>
<style>
body{font-family:system-ui;margin:0;background:#0f172a;color:#e2e8f0}
header{padding:16px 24px;background:#1e293b;border-bottom:1px solid #334155}
h1{margin:0;font-size:20px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px;padding:24px}
.card{background:#1e293b;border:1px solid #334155;border-radius:12px;overflow:hidden}
.card img{width:100%;height:180px;object-fit:cover;background:#000}
.meta{padding:12px;font-size:13px}
.tag{display:inline-block;padding:2px 8px;border-radius:999px;background:#334155;font-size:11px;margin-right:4px}
button{background:#334155;color:#e2e8f0;border:none;padding:6px 12px;border-radius:6px;cursor:pointer;margin-right:6px}
button.ok{background:#059669}button.bad{background:#dc2626}
</style></head><body>
<header><h1>Vision AI - detecciones recientes</h1></header>
<div class="grid" id="grid">Cargando…</div>
<script>
async function load(){
  const r=await fetch('/api/detections?limit=60');const d=await r.json();
  const g=document.getElementById('grid');g.innerHTML='';
  for(const x of d){
    const el=document.createElement('div');el.className='card';
    el.innerHTML=`<img src="/api/snapshot/${x.id}" onerror="this.style.display='none'">
      <div class="meta">
        <div><span class="tag">${x.category}</span><span class="tag">${x.label}</span>
          <span class="tag">${(x.confidence*100).toFixed(0)}%</span></div>
        <div style="margin:6px 0;color:#94a3b8">${x.camera} · ${new Date(x.ts*1000).toLocaleString()}</div>
        <div>${x.extra&&x.extra.name?'👤 '+x.extra.name:''}${x.extra&&x.extra.plate?'🚗 '+x.extra.plate:''}</div>
        <div style="margin-top:8px">
          <button class="ok" onclick="fb(${x.id},'true',this)">✓ Correcta</button>
          <button class="bad" onclick="fb(${x.id},'false',this)">✗ Falsa alarma</button>
          <div style="margin-top:6px;color:#64748b;font-size:11px">${x.feedback?'Feedback: '+x.feedback:''}</div>
        </div>
      </div>`;
    g.appendChild(el);
  }
}
async function fb(id,v,btn){
  const f=new FormData();f.append('det_id',id);f.append('verdict',v);
  await fetch('/api/feedback',{method:'POST',body:f});load();
}
load();setInterval(load,10000);
</script></body></html>
"""
