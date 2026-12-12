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
    <style>body{font:16px system-ui;max-width:1100px;margin:3rem auto;padding:0 1rem;color:#202124}input{width:65%;padding:.6rem}button{padding:.6rem 1rem;margin-left:.4rem;cursor:pointer}.grid{display:grid;grid-template-columns:1fr 2fr;gap:1rem;margin-top:1.5rem}.panel{border:1px solid #ddd;border-radius:8px;padding:1rem;min-height:12rem}pre{white-space:pre-wrap;background:#f4f4f4;padding:1rem;overflow:auto}.muted{color:#666}.finding{border-left:4px solid #d97706;padding:.5rem .8rem;margin:.7rem 0;background:#fff7ed}.finding.critical,.finding.high{border-color:#dc2626;background:#fef2f2}ul{padding-left:1.3rem}</style>
    </head><body><h1>Corpus</h1><p>Preview a local source directory before analysis.</p>
    <input id='path' placeholder='/path/to/repository'><select id='mode'><option value='repo'>Repository</option><option value='mail'>Mail export</option><option value='docs'>Documents</option></select><button onclick='preview()'>Preview</button><button id='analyze' onclick='analyze()' disabled>Analyze</button>
    <div class='grid'><section class='panel'><h2>Corpus</h2><p id='summary' class='muted'>Choose a directory to begin.</p><ul id='files'></ul><h3>Scan history</h3><div id='history' class='muted'>No scans yet.</div></section><section class='panel'><h2>Findings</h2><select id='finding-filter' onchange='filterFindings()' disabled><option value='all'>All severities</option><option value='critical'>Critical</option><option value='high'>High</option><option value='medium'>Medium</option><option value='low'>Low</option></select><div id='findings' class='muted'>No analysis yet.</div></section></div>
    <pre id='out'></pre>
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
