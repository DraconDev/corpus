"""Minimal browser-facing Corpus service."""

from __future__ import annotations

import argparse

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .packer import pack_directory
from .analysis import analyze_with_savant
from .storage import ScanStore, compare_documents, compare_findings
from .jobs import Job, JobManager

app = FastAPI(title="Corpus", version="0.1.0")
store = ScanStore()
job_requests: dict[str, tuple[str, str]] = {}


def _run_analysis(job: Job) -> dict[str, object]:
    path, mode = job_requests[job.id]
    pack = pack_directory(path, mode)
    previous = store.latest_for_root(pack.root, mode)
    findings = analyze_with_savant(pack)
    if job.cancel_requested:
        return {}
    saved = store.save(pack, findings, mode)
    comparison = {
        "files": compare_documents(previous.documents if previous else None,
                                    tuple(document.to_dict() for document in pack.documents)),
        "findings": compare_findings(previous.findings if previous else None, findings),
    }
    return {"scan_id": saved.id, "fingerprint": saved.fingerprint,
            "findings": [finding.to_dict() for finding in findings], "comparison": comparison}


jobs = JobManager(_run_analysis)


class PreviewRequest(BaseModel):
    path: str
    mode: str = "repo"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html><html><head><meta charset='utf-8'><title>Corpus</title>
    <style>
      :root{color-scheme:dark;font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;background:#071114;color:#e6f4f3}
      *{box-sizing:border-box}body{margin:0;min-height:100vh;background:radial-gradient(circle at 15% 0%,#12353a 0,#071114 42%),#071114;color:#e6f4f3}
      .shell{max-width:1280px;margin:0 auto;padding:34px 28px 56px}.topbar{display:flex;align-items:center;justify-content:space-between;margin-bottom:34px}.brand{display:flex;align-items:center;gap:12px}.mark{width:38px;height:38px;border-radius:12px;background:#19c5bb;color:#061214;display:grid;place-items:center;font-weight:900;box-shadow:0 0 32px #19c5bb44}.brand h1{font-size:20px;letter-spacing:.08em;text-transform:uppercase;margin:0}.eyebrow{color:#78aaa8;font-size:12px;letter-spacing:.16em;text-transform:uppercase;margin:0 0 8px}.hero{max-width:760px;margin-bottom:28px}.hero h2{font-size:clamp(30px,5vw,56px);line-height:1.02;letter-spacing:-.045em;margin:0 0 14px}.hero p{color:#9ab8b7;font-size:16px;line-height:1.6;margin:0}.workspace{background:#0b1b1fbb;border:1px solid #214247;border-radius:20px;box-shadow:0 24px 80px #0008;overflow:hidden}.controls{display:flex;gap:10px;align-items:center;padding:18px;border-bottom:1px solid #214247;background:#0d2226}.controls input{flex:1;min-width:180px}.controls input,.controls select{background:#071517;border:1px solid #31565a;color:#e6f4f3;border-radius:10px;padding:12px 13px;font:inherit;outline:none}.controls input:focus,.controls select:focus{border-color:#19c5bb;box-shadow:0 0 0 3px #19c5bb22}.button{border:1px solid #19c5bb;background:#19c5bb;color:#061214;border-radius:10px;padding:12px 16px;font-weight:750;cursor:pointer;transition:.18s ease}.button:hover{background:#6be3d9;transform:translateY(-1px)}.button.secondary{background:transparent;color:#9cebe5;border-color:#2c6667}.button:disabled{opacity:.45;cursor:not-allowed;transform:none}.grid{display:grid;grid-template-columns:minmax(260px,.8fr) minmax(0,1.7fr);gap:1px;background:#214247}.panel{background:#0b1b1f;padding:24px;min-height:420px}.panel h3{font-size:12px;color:#78aaa8;letter-spacing:.14em;text-transform:uppercase;margin:34px 0 12px}.panel-head{display:flex;align-items:center;justify-content:space-between;gap:12px}.panel h2{font-size:18px;margin:0}.muted{color:#789695}.summary{color:#9ab8b7;line-height:1.5}.file-list{list-style:none;padding:0;margin:18px 0 0;display:grid;gap:7px}.file-list li{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;color:#a7c9c7;padding:9px 10px;border-radius:8px;background:#071517;border:1px solid #17383c;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.history{display:grid;gap:8px;color:#779594;font-size:12px}.history div{padding:8px 10px;background:#071517;border-radius:8px;border:1px solid #17383c}.filter{background:#071517;border:1px solid #31565a;border-radius:8px;color:#9cebe5;padding:7px 9px}.finding{border:1px solid #25484c;border-left:4px solid #19c5bb;border-radius:12px;padding:15px 16px;margin:14px 0;background:#0d2428}.finding.critical{border-left-color:#ff6b8a}.finding.high{border-left-color:#ffb86b}.finding.medium{border-left-color:#e7d36b}.finding strong{color:#d9fffb;font-size:12px;letter-spacing:.08em;text-transform:uppercase}.finding p{color:#bdd1d0;line-height:1.5;margin:9px 0}.finding small{color:#76c4bf}.finding pre{background:#071517;border:1px solid #17383c;color:#9fe5df;border-radius:8px;padding:10px;white-space:pre-wrap;overflow:auto;font-size:12px}.status{margin-top:18px;background:#071517;border:1px solid #17383c;border-radius:10px;padding:12px;color:#79a8a6;font:12px ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;word-break:break-word}.pill{color:#9cebe5;border:1px solid #286b6a;border-radius:999px;padding:5px 9px;font-size:11px}.job-actions{display:flex;gap:10px;align-items:center}.job-actions button{font:inherit}
      @media(max-width:800px){.shell{padding:22px 14px}.controls{flex-wrap:wrap}.controls input{flex-basis:100%}.grid{grid-template-columns:1fr}.panel{min-height:0}.topbar{margin-bottom:25px}}
    </style>
    </head><body><main class='shell'><header class='topbar'><div class='brand'><div class='mark'>C</div><h1>Corpus</h1></div><span class='pill'>local workspace</span></header><section class='hero'><p class='eyebrow'>Whole-corpus intelligence</p><h2>See what your files disagree about.</h2><p>Scan a repository, mail export, or document folder in one context and turn cross-file contradictions into cited findings.</p></section>
    <section class='workspace'><div class='controls'><input id='path' placeholder='/path/to/repository'><select id='mode'><option value='repo'>Repository</option><option value='mail'>Mail export</option><option value='docs'>Documents</option></select><button class='button secondary' onclick='preview()'>Preview corpus</button><button class='button' id='analyze' onclick='analyze()' disabled>Analyze</button></div>
    <div class='grid'><section class='panel'><div class='panel-head'><h2>Corpus</h2><span class='pill' id='mode-label'>ready</span></div><p id='summary' class='summary'>Choose a directory to begin.</p><ul id='files' class='file-list'></ul><h3>Scan history</h3><div id='history' class='history muted'>No scans yet.</div></section><section class='panel'><div class='panel-head'><h2>Findings</h2><select class='filter' id='finding-filter' onchange='filterFindings()' disabled><option value='all'>All severities</option><option value='critical'>Critical</option><option value='high'>High</option><option value='medium'>Medium</option><option value='low'>Low</option></select></div><div id='findings' class='muted'>No analysis yet.</div></section></div></section><pre id='out' class='status'></pre></main>
    <script>
    let selectedPath='';
    function esc(value){return String(value).replace(/[&<>\"']/g, character=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',"'":'&#39;'}[character]))}
    function showError(message){document.querySelector('#out').textContent=message}
    function filterFindings(){const selected=document.querySelector('#finding-filter').value;document.querySelectorAll('.finding').forEach(item=>{item.style.display=selected==='all'||item.classList.contains(selected)?'block':'none'})}
    async function refreshHistory(path,mode){const r=await fetch('/api/history',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({path,mode})});const d=await r.json();if(!r.ok)return;document.querySelector('#history').innerHTML=d.history.length?d.history.map(x=>`<div>#${x.id} · ${new Date(x.created_at).toLocaleString()} · ~${x.token_estimate.toLocaleString()} tokens</div>`).join(''):'No scans yet.'}
    async function preview(){const out=document.querySelector('#out');out.textContent='Scanning…';document.querySelector('#findings').textContent='No analysis yet.';const path=document.querySelector('#path').value;const mode=document.querySelector('#mode').value;const r=await fetch('/api/preview',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({path,mode})});const d=await r.json();if(!r.ok){showError(d.detail);return}selectedPath=path;document.querySelector('#analyze').disabled=false;document.querySelector('#summary').textContent=`${d.documents.length} files included · ${d.ignored.length} ignored · ~${d.token_estimate.toLocaleString()} tokens`;document.querySelector('#files').innerHTML=d.documents.map(x=>`<li data-path='${esc(x.path)}'>${esc(x.path)}</li>`).join('');out.textContent=`Fingerprint: ${d.fingerprint}`;refreshHistory(path,mode)}
    async function analyze(){const button=document.querySelector('#analyze');const box=document.querySelector('#findings');button.disabled=true;box.textContent='Queueing one request to Savant…';const mode=document.querySelector('#mode').value;const r=await fetch('/api/analyze/start',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({path:selectedPath,mode})});const started=await r.json();if(!r.ok){button.disabled=false;box.textContent=esc(started.detail);return}box.innerHTML=`<p>Analysis job ${esc(started.job_id)} is running.</p><button onclick="cancelJob('${esc(started.job_id)}')">Cancel</button>`;pollJob(started.job_id,mode)}
    async function cancelJob(id){await fetch('/api/analyze/'+id+'/cancel',{method:'POST'});document.querySelector('#findings').textContent='Cancellation requested.'}
    async function pollJob(id,mode){const r=await fetch('/api/analyze/'+encodeURIComponent(id));const d=await r.json();if(d.status==='queued'||d.status==='running'){setTimeout(()=>pollJob(id,mode),750);return}const button=document.querySelector('#analyze');button.disabled=false;const box=document.querySelector('#findings');if(d.status!=='completed'){box.textContent=esc(d.error||`Analysis ${d.status}.`);return}const result=d.result;document.querySelector('#finding-filter').disabled=false;const fileChanges=result.comparison.files;const findingChanges=result.comparison.findings;const severity={};result.findings.forEach(f=>f.paths.forEach(path=>{severity[path]=severity[path]==='critical'||severity[path]==='high'?severity[path]:f.severity}));document.querySelectorAll('#files li').forEach(item=>{const level=severity[item.dataset.path];if(level)item.textContent=`${esc(level.toUpperCase())} · ${esc(item.dataset.path)}`});const change=`<p class='muted'>Files: +${fileChanges.added.length} added · ~${fileChanges.changed.length} changed · −${fileChanges.removed.length} removed. Findings: ${findingChanges.new.length} new · ${findingChanges.changed.length} changed · ${findingChanges.resolved.length} resolved.</p>`;box.innerHTML=change+(result.findings.length?result.findings.map(f=>`<article class='finding ${esc(f.severity)}'><strong>${esc(f.severity)} · ${esc(f.category)}</strong><p>${esc(f.summary)}</p><p>${esc(f.explanation)}</p><small>${f.paths.map(esc).join(', ')}</small><pre>${f.evidence.map(esc).join('\\n')}</pre></article>`).join(''):'No findings returned.');refreshHistory(selectedPath,mode)}
    </script>
    </body></html>"""


@app.post("/api/preview")
def preview(request: PreviewRequest) -> dict[str, object]:
    try:
        return pack_directory(request.path, request.mode).to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/analyze")
def analyze(request: PreviewRequest) -> dict[str, object]:
    try:
        pack = pack_directory(request.path, request.mode)
        previous = store.latest_for_root(pack.root, request.mode)
        findings = analyze_with_savant(pack)
        saved = store.save(pack, findings, request.mode)
        comparison = {
            "files": compare_documents(previous.documents if previous else None,
                                        tuple(document.to_dict() for document in pack.documents)),
            "findings": compare_findings(previous.findings if previous else None, findings),
        }
        return {"scan_id": saved.id, "fingerprint": saved.fingerprint,
                "findings": [finding.to_dict() for finding in findings], "comparison": comparison}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/analyze/start")
def start_analysis(request: PreviewRequest) -> dict[str, str]:
    try:
        pack_directory(request.path, request.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    job = jobs.start(lambda item: job_requests.__setitem__(item.id, (request.path, request.mode)))
    return {"job_id": job.id, "status": job.status}


@app.get("/api/analyze/{job_id}")
def analysis_status(job_id: str) -> dict[str, object]:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Unknown analysis job")
    result: dict[str, object] = {"job_id": job.id, "status": job.status}
    if job.result is not None:
        result["result"] = job.result
    if job.error:
        result["error"] = job.error
    return result


@app.post("/api/analyze/{job_id}/cancel")
def cancel_analysis(job_id: str) -> dict[str, object]:
    job = jobs.cancel(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Unknown analysis job")
    return {"job_id": job.id, "status": job.status, "cancel_requested": job.cancel_requested}


@app.post("/api/history")
def history(request: PreviewRequest) -> dict[str, object]:
    try:
        root = pack_directory(request.path, request.mode).root
        return {"history": store.history_for_root(root, request.mode)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="Run the Corpus local web app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)
