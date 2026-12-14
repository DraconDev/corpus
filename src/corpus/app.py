"""Minimal browser-facing Corpus service."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .packer import pack_directory
from .analysis import FOCUS, analyze_with_savant
from .storage import ScanStore, compare_documents, compare_findings
from .jobs import Job, JobManager

app = FastAPI(title="Corpus", version="0.1.0")
store = ScanStore()
job_requests: dict[str, tuple[str, str]] = {}


def audit(pack):
    scoped = Path(pack.root) == Path("generated/atlas-operations").resolve() and os.getenv("CORPUS_ANALYZER") != "fixture"
    usage = {"scope": "Settlement review"} if scoped else {}
    findings = analyze_with_savant(pack, usage=usage, focus=FOCUS if scoped else "")
    return usage, findings


def _run_analysis(job: Job) -> dict[str, object]:
    path, mode = job_requests[job.id]
    pack = pack_directory(path, mode)
    previous = store.latest_for_root(pack.root, mode)
    usage, findings = audit(pack)
    if job.cancel_requested:
        return {}
    saved = store.save(pack, findings, mode, usage=usage)
    return report_data(saved, previous)


def report_data(saved, previous):
    comparison = {
        "files": compare_documents(previous.documents if previous else None, saved.documents),
        "findings": compare_findings(previous.findings if previous else None, saved.findings),
    }
    baseline = None
    if (saved.usage or {}).get("scope") == "Settlement review":
        path = Path("generated/trial/overview.json")
        if path.is_file():
            try:
                trial = json.loads(path.read_text())
            except (OSError, ValueError):
                trial = {}
            if (isinstance(trial, dict) and trial.get("source_fingerprint") == saved.fingerprint
                    and isinstance(trial.get("usage"), dict) and trial["usage"].get("model") == saved.usage.get("model")
                    and trial["usage"].get("prompt_tokens") and saved.usage.get("prompt_tokens")
                    and isinstance(trial.get("findings"), list)):
                baseline = {"usage": trial["usage"], "count": len(trial["findings"])}
    return {"usage": saved.usage, "overview": baseline, "scan_id": saved.id, "fingerprint": saved.fingerprint,
            "document_count": len(saved.documents), "token_estimate": saved.token_estimate,
            "findings": [finding.to_dict() for finding in saved.findings], "comparison": comparison}


jobs = JobManager(_run_analysis)


class PreviewRequest(BaseModel):
    path: str
    mode: str = "repo"


@app.get("/", response_class=HTMLResponse)
def index() -> str:

    offline = os.getenv("CORPUS_ANALYZER") == "fixture"
    analyzer = "Offline fixture" if offline else "SubQ Savant"
    savant_status = "Demo mode · no login" if offline else (
        "Server API key loaded" if os.getenv("SUBQ_API_KEY") else "Needs key · set SUBQ_API_KEY"
    )
    savant_pill = "Demo" if offline else ("Configured" if os.getenv("SUBQ_API_KEY") else "Needs setup")
    return (Path(__file__).with_name("workspace.html").read_text(encoding="utf-8")
            .replace("__ENGINE__", analyzer)
            .replace("__ATLAS__", "yes" if Path("generated/atlas-knowledge/01-product-overview.md").is_file() else "no")
            .replace("__OPS__", "yes" if Path("generated/atlas-operations/00-review.md").is_file() else "no")
            .replace("__MEGA__", "yes" if Path("generated/atlas-megacorpus").is_dir() else "no")
            .replace("__SAVANT_STATUS__", savant_status)
            .replace("__SAVANT_PILL__", savant_pill))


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
        usage, findings = audit(pack)
        saved = store.save(pack, findings, request.mode, usage=usage)
        return report_data(saved, previous)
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


class ReportRequest(PreviewRequest):
    scan_id: int


@app.post("/api/report")
def report(request: ReportRequest):
    try:
        root = pack_directory(request.path, request.mode).root
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    pair = store.report_pair(root, request.mode, request.scan_id)
    if pair is None:
        raise HTTPException(status_code=404, detail="Unknown scan for this source")
    return report_data(*pair)


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="Run the Corpus local web app")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8787, type=int)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)
