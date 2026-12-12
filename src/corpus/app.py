"""Minimal browser-facing Corpus service."""

from __future__ import annotations

import argparse
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .packer import pack_directory
from .analysis import analyze_with_savant
from .storage import ScanStore, compare_documents, compare_findings

app = FastAPI(title="Corpus", version="0.1.0")
store = ScanStore()


class PreviewRequest(BaseModel):
    path: str
    mode: str = "repo"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html><html><head><meta charset='utf-8'><title>Corpus</title>
    <style>body{font:16px system-ui;max-width:1100px;margin:3rem auto;padding:0 1rem;color:#202124}input{width:65%;padding:.6rem}button{padding:.6rem 1rem;margin-left:.4rem;cursor:pointer}.grid{display:grid;grid-template-columns:1fr 2fr;gap:1rem;margin-top:1.5rem}.panel{border:1px solid #ddd;border-radius:8px;padding:1rem;min-height:12rem}pre{white-space:pre-wrap;background:#f4f4f4;padding:1rem;overflow:auto}.muted{color:#666}.finding{border-left:4px solid #d97706;padding:.5rem .8rem;margin:.7rem 0;background:#fff7ed}.finding.critical,.finding.high{border-color:#dc2626;background:#fef2f2}ul{padding-left:1.3rem}</style>
    </head><body><h1>Corpus</h1><p>Preview a local source directory before analysis.</p>
    <input id='path' placeholder='/path/to/repository'><select id='mode'><option value='repo'>Repository</option><option value='mail'>Mail export</option><option value='docs'>Documents</option></select><button onclick='preview()'>Preview</button><button id='analyze' onclick='analyze()' disabled>Analyze with Savant</button>
    <div class='grid'><section class='panel'><h2>Corpus</h2><p id='summary' class='muted'>Choose a directory to begin.</p><ul id='files'></ul><h3>Scan history</h3><div id='history' class='muted'>No scans yet.</div></section><section class='panel'><h2>Findings</h2><select id='finding-filter' onchange='filterFindings()' disabled><option value='all'>All severities</option><option value='critical'>Critical</option><option value='high'>High</option><option value='medium'>Medium</option><option value='low'>Low</option></select><div id='findings' class='muted'>No analysis yet.</div></section></div>
    <pre id='out'></pre>
    <script>
    let selectedPath='';
    function showError(message){document.querySelector('#out').textContent=message}
    function filterFindings(){const selected=document.querySelector('#finding-filter').value;document.querySelectorAll('.finding').forEach(item=>{item.style.display=selected==='all'||item.classList.contains(selected)?'block':'none'})}
    async function refreshHistory(path,mode){const r=await fetch('/api/history',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({path,mode})});const d=await r.json();if(!r.ok)return;document.querySelector('#history').innerHTML=d.history.length?d.history.map(x=>`<div>#${x.id} · ${new Date(x.created_at).toLocaleString()} · ~${x.token_estimate.toLocaleString()} tokens</div>`).join(''):'No scans yet.'}
    async function preview(){const out=document.querySelector('#out');out.textContent='Scanning…';document.querySelector('#findings').textContent='No analysis yet.';const path=document.querySelector('#path').value;const mode=document.querySelector('#mode').value;const r=await fetch('/api/preview',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({path,mode})});const d=await r.json();if(!r.ok){showError(d.detail);return}selectedPath=path;document.querySelector('#analyze').disabled=false;document.querySelector('#summary').textContent=`${d.documents.length} files included · ${d.ignored.length} ignored · ~${d.token_estimate.toLocaleString()} tokens`;document.querySelector('#files').innerHTML=d.documents.map(x=>`<li data-path='${x.path}'>${x.path}</li>`).join('');out.textContent=`Fingerprint: ${d.fingerprint}`;refreshHistory(path,mode)}
    async function analyze(){const button=document.querySelector('#analyze');const box=document.querySelector('#findings');button.disabled=true;box.textContent='Sending one request to Savant…';const mode=document.querySelector('#mode').value;const r=await fetch('/api/analyze',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({path:selectedPath,mode})});const d=await r.json();button.disabled=false;if(!r.ok){box.textContent=d.detail;return}document.querySelector('#finding-filter').disabled=false;const fileChanges=d.comparison.files;const findingChanges=d.comparison.findings;const severity={};d.findings.forEach(f=>f.paths.forEach(path=>{severity[path]=severity[path]==='critical'||severity[path]==='high'?severity[path]:f.severity}));document.querySelectorAll('#files li').forEach(item=>{const level=severity[item.dataset.path];if(level)item.textContent=`${level.toUpperCase()} · ${item.dataset.path}`});const change=`<p class='muted'>Files: +${fileChanges.added.length} added · ~${fileChanges.changed.length} changed · −${fileChanges.removed.length} removed. Findings: ${findingChanges.new.length} new · ${findingChanges.changed.length} changed · ${findingChanges.resolved.length} resolved.</p>`;box.innerHTML=change+(d.findings.length?d.findings.map(f=>`<article class='finding ${f.severity}'><strong>${f.severity} · ${f.category}</strong><p>${f.summary}</p><p>${f.explanation}</p><small>${f.paths.join(', ')}</small><pre>${f.evidence.join('\\n')}</pre></article>`).join(''):'No findings returned.');refreshHistory(selectedPath,mode)}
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
