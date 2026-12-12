"""Minimal browser-facing Corpus service."""

from __future__ import annotations

import argparse
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .packer import pack_directory
from .analysis import analyze_with_savant

app = FastAPI(title="Corpus", version="0.1.0")


class PreviewRequest(BaseModel):
    path: str


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html><html><head><meta charset='utf-8'><title>Corpus</title>
    <style>body{font:16px system-ui;max-width:900px;margin:3rem auto;padding:0 1rem}input{width:70%;padding:.6rem}button{padding:.6rem 1rem}pre{white-space:pre-wrap;background:#f4f4f4;padding:1rem}</style>
    </head><body><h1>Corpus</h1><p>Preview a local source directory before analysis.</p>
    <input id='path' placeholder='/path/to/repository'><button onclick='preview()'>Preview</button><pre id='out'></pre>
    <script>async function preview(){const out=document.querySelector('#out');out.textContent='Scanning…';const r=await fetch('/api/preview',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({path:document.querySelector('#path').value})});const d=await r.json();out.textContent=r.ok?JSON.stringify({root:d.root,files:d.documents.map(x=>x.path),ignored:d.ignored.length,token_estimate:d.token_estimate,fingerprint:d.fingerprint},null,2):d.detail}</script>
    </body></html>"""


@app.post("/api/preview")
def preview(request: PreviewRequest) -> dict[str, object]:
    try:
        return pack_directory(request.path).to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/analyze")
def analyze(request: PreviewRequest) -> dict[str, object]:
    try:
        findings = analyze_with_savant(pack_directory(request.path))
        return {"findings": [finding.to_dict() for finding in findings]}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="Run the Corpus local web app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)
