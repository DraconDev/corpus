"""Minimal browser-facing Corpus service."""

from __future__ import annotations

import argparse
import threading
import json
from pathlib import Path
import os
import secrets
import shutil
import subprocess
import time


from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel

from .packer import combine_packs, pack_directory
from .analysis import FOCUS, analyze_with_savant
from .storage import ScanStore, compare_documents, compare_findings
from .jobs import Job, JobManager
from .cloud import PROVIDERS as SOURCES, list_drive_folders, list_github_repos, snapshot
from .oauth import ConnectionStore, PROVIDER_MAP, authorize_url, exchange_code

app = FastAPI(title="Corpus", version="0.1.0")
store = ScanStore()
job_requests: dict[str, "PreviewRequest"] = {}
connections = ConnectionStore()
oauth_states = {}
snapshots = {}
guard = threading.Lock()


@app.middleware("http")
async def local_access(request: Request, call_next):
    if request.url.path.startswith(("/api/", "/oauth/")):
        host = request.headers.get("host", "")
        origin = os.getenv("CORPUS_PUBLIC_URL", "").rstrip("/")
        if (request.url.hostname not in {"127.0.0.1", "localhost", "::1"}
                and origin != f"https://{host}"):
            return Response(status_code=403)
        if request.method != "GET" and request.headers.get("origin", f"http://{host}") not in {
                f"http://{host}", f"https://{host}", origin}:
            return Response(status_code=403)
    response = await call_next(request)
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


def load_pack(path, mode):
    if mode not in SOURCES and mode != "all":
        return pack_directory(path, mode)
    with guard:
        entry = snapshots.get(path)
        if not entry or entry[0] != mode or entry[1] < time.monotonic():
            snapshots.pop(path, None)
            raise ValueError("Preview expired. Preview the source again.")
        return entry[2]


def _cache_snapshot(mode: str, pack) -> str:
    key = secrets.token_urlsafe(32)
    with guard:
        while len(snapshots) >= 8:
            snapshots.pop(next(iter(snapshots)))
        snapshots[key] = (mode, time.monotonic() + 1800, pack)
    return key


def _pack_source(mode: str, path: str):
    if mode in SOURCES:
        return snapshot(mode, path.strip(), connections.token(SOURCES[mode]))
    return pack_directory(path, mode)


def audit(pack):
    scoped = Path(pack.root) == Path("generated/atlas-operations").resolve() and os.getenv("CORPUS_ANALYZER") != "fixture"
    usage = {"scope": "Settlement review"} if scoped else {}
    findings = analyze_with_savant(pack, usage=usage, focus=FOCUS if scoped else "")
    return usage, findings


def _run_analysis(job: Job) -> dict[str, object]:
    request = job_requests.pop(job.id)
    mode = request.mode
    pack = reviewed_pack(request)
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
    fingerprint: str | None = None


def reviewed_pack(request: PreviewRequest):
    pack = load_pack(request.path, request.mode)
    if request.fingerprint is not None and pack.fingerprint != request.fingerprint:
        raise HTTPException(409, "Input changed after preview. Preview again before analyzing.")
    return pack


@app.get("/", response_class=HTMLResponse)
def index() -> str:

    offline = os.getenv("CORPUS_ANALYZER") == "fixture"
    analyzer = "Offline fixture" if offline else "Whole-corpus audit"
    savant_status = "Demo mode · no login" if offline else (
        "Server API key loaded" if os.getenv("SUBQ_API_KEY") else "Needs key · set SUBQ_API_KEY"
    )
    savant_pill = "Demo mode" if offline else ("AI ready" if os.getenv("SUBQ_API_KEY") else "Needs setup")
    return (Path(__file__).with_name("workspace.html").read_text(encoding="utf-8")
            .replace("__PLANNER__", "disabled")
            .replace("__ENGINE__", analyzer)
            .replace("__ATLAS__", "yes" if Path("generated/atlas-knowledge/01-product-overview.md").is_file() else "no")
            .replace("__OPS__", "yes" if Path("generated/atlas-operations/00-review.md").is_file() else "no")
            .replace("__MEGA__", "yes" if Path("generated/atlas-megacorpus").is_dir() else "no")
            .replace("__SAVANT_STATUS__", savant_status)
            .replace("__SAVANT_PILL__", savant_pill))


@app.get("/api/connections")
def connection_status() -> dict[str, object]:
    try:
        return {"connections": connections.statuses()}
    except ValueError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/api/connections/{provider}/start")
def connection_start(provider: str, response: Response, request: Request):
    config = PROVIDER_MAP.get(provider)
    if config is None:
        raise HTTPException(404, "Unknown connection")
    if request.headers.get("x-corpus") != "workspace":
        raise HTTPException(403, "Start from the workspace")
    state = secrets.token_urlsafe(32)
    browser = secrets.token_urlsafe(32)
    try:
        url = authorize_url(config, state)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    now = time.monotonic()
    with guard:
        for key in list(oauth_states):
            if oauth_states[key][1] <= now:
                del oauth_states[key]
        oauth_states[state] = (provider, now + 600, browser)
    response.set_cookie("corpus_state", browser, httponly=True, samesite="lax",
                        max_age=600, path=f"/oauth/{provider}/callback")
    return {"authorize_url": url}


@app.post("/api/connections/github/cli")
def connection_github_cli(request: Request):
    """Reuse an existing local GitHub CLI login for repository previews."""
    if request.headers.get("x-corpus") != "workspace":
        raise HTTPException(403, "Start from the workspace")
    if not shutil.which("gh"):
        raise HTTPException(400, "GitHub CLI is not installed. Use OAuth setup instead.")
    try:
        result = subprocess.run(
            ["gh", "auth", "token", "--hostname", "github.com"],
            check=True, capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise HTTPException(400, "No active GitHub CLI login. Run `gh auth login` first.") from exc
    token = result.stdout.strip()
    if not token or any(char.isspace() for char in token):
        raise HTTPException(400, "No active GitHub CLI login. Run `gh auth login` first.")
    try:
        connections.save("github", {"access_token": token})
    except (ValueError, OSError) as exc:
        raise HTTPException(503, "Could not save the local GitHub connection.") from exc
    return {"connected": True, "source": "github-cli"}


@app.post("/api/connections/{provider}/disconnect")
def disconnect(provider: str, request: Request):
    if request.headers.get("x-corpus") != "workspace" or provider not in PROVIDER_MAP:
        raise HTTPException(403, "Invalid request")
    try:
        connections.remove(provider)
    except (ValueError, OSError) as exc:
        raise HTTPException(503, "Could not update the local connection store.") from exc
    with guard:
        for key in list(snapshots):
            if SOURCES[snapshots[key][0]] == provider:
                del snapshots[key]
    return {"disconnected": True}


@app.get("/oauth/{provider}/callback")
def connection_callback(provider: str, request: Request, code: str = "", state: str = "", error: str = ""):
    with guard:
        pending = oauth_states.get(state)
        if (not pending or pending[0] != provider or pending[1] <= time.monotonic()
                or pending[2] != request.cookies.get("corpus_state")):
            raise HTTPException(400, "Sign-in expired or invalid. Start again from Connections.")
        del oauth_states[state]
    outcome = "cancelled"
    if code and not error:
        try:
            connections.save(provider, exchange_code(PROVIDER_MAP[provider], code))
            outcome = "connected"
        except (ValueError, OSError):
            outcome = "failed"
    response = RedirectResponse("/?connection=" + outcome, status_code=303)
    response.delete_cookie("corpus_state", path=f"/oauth/{provider}/callback")
    return response


@app.post("/api/cloud/preview")
def cloud_preview(request: Request, source: PreviewRequest):
    if request.headers.get("x-corpus") != "workspace" or source.mode not in SOURCES or not source.path.strip():
        raise HTTPException(400, "Choose a cloud source")
    try:
        pack = _pack_source(source.mode, source.path)
    except (ValueError, OSError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return pack.to_dict() | {"snapshot": _cache_snapshot(source.mode, pack)}


class ProjectSourcePayload(BaseModel):
    id: str = ""
    label: str = ""
    mode: str
    path: str


class ProjectPayload(BaseModel):
    name: str
    description: str = ""
    sources: list[ProjectSourcePayload] = []


class ProjectUpdatePayload(BaseModel):
    name: str | None = None
    description: str | None = None
    sources: list[ProjectSourcePayload] | None = None


class ProjectPreviewRequest(BaseModel):
    source_id: str = "all"


@app.get("/api/github/repos")
def github_repos() -> dict[str, object]:
    try:
        token = connections.token("github")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        return {"repos": list_github_repos(token)}
    except (ValueError, OSError) as exc:
        raise HTTPException(502, str(exc)) from exc


@app.get("/api/drive/folders")
def drive_folders() -> dict[str, object]:
    try:
        token = connections.token("google")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        return {"folders": list_drive_folders(token)}
    except (ValueError, OSError) as exc:
        raise HTTPException(502, str(exc)) from exc


@app.get("/api/fs/browse")
def browse_folders(path: str = "") -> dict[str, object]:
    raw = Path(path).expanduser() if path.strip() else Path.cwd()
    if raw.is_symlink():
        raise HTTPException(400, "Folder must not be a symlink")
    target = raw.resolve()
    if not target.is_dir():
        raise HTTPException(400, f"Not a directory: {raw}")
    dirs: list[dict[str, str]] = []
    try:
        for entry in sorted(os.scandir(target), key=lambda item: item.name.lower()):
            if entry.name.startswith(".") or entry.is_symlink():
                continue
            if entry.is_dir(follow_symlinks=False):
                dirs.append({"name": entry.name, "path": str(Path(entry.path))})
                if len(dirs) >= 80:
                    break
    except OSError as exc:
        raise HTTPException(400, f"Cannot read directory: {exc}") from exc
    candidates = [
        ("Workspace", Path.cwd().resolve()),
        ("Home", Path.home().resolve()),
        ("Dev", (Path.home() / "Dev").resolve()),
        ("demo", Path("demo").resolve()),
    ]
    seen_paths: set[str] = set()
    bookmarks: list[dict[str, str]] = []
    for label, candidate in candidates:
        resolved = str(candidate)
        if resolved not in seen_paths and candidate.is_dir() and not candidate.is_symlink():
            seen_paths.add(resolved)
            bookmarks.append({"label": label, "path": resolved})
    parent = str(target.parent) if target.parent != target else ""
    return {"current": str(target), "parent": parent, "bookmarks": bookmarks, "dirs": dirs}


@app.get("/api/projects")
def projects_list() -> dict[str, object]:
    return {"projects": store.list_projects()}


@app.post("/api/projects")
def project_create(payload: ProjectPayload) -> dict[str, object]:
    try:
        project = store.create_project(
            payload.name,
            payload.description,
            [item.model_dump() for item in payload.sources],
        )
        return {"project": project}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.put("/api/projects/{project_id}")
def project_update(project_id: int, payload: ProjectUpdatePayload) -> dict[str, object]:
    try:
        sources = None if payload.sources is None else [item.model_dump() for item in payload.sources]
        project = store.update_project(
            project_id, name=payload.name, description=payload.description, sources=sources
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if project is None:
        raise HTTPException(404, "Unknown project")
    return {"project": project}


@app.delete("/api/projects/{project_id}")
def project_delete(project_id: int) -> dict[str, bool]:
    if not store.delete_project(project_id):
        raise HTTPException(404, "Unknown project")
    return {"deleted": True}


@app.post("/api/projects/{project_id}/preview")
def project_preview(project_id: int, request: ProjectPreviewRequest) -> dict[str, object]:
    project = store.get_project(project_id)
    if project is None:
        raise HTTPException(404, "Unknown project")
    sources = project["sources"]
    if not sources:
        raise HTTPException(400, "Add at least one source to this project first.")
    if request.source_id != "all":
        match = next((item for item in sources if item["id"] == request.source_id), None)
        if match is None:
            raise HTTPException(404, "Unknown source in project")
        try:
            pack = _pack_source(match["mode"], match["path"])
        except (ValueError, OSError, KeyError) as exc:
            raise HTTPException(400, str(exc)) from exc
        extra = {"snapshot": _cache_snapshot(match["mode"], pack)} if match["mode"] in SOURCES else {}
        return pack.to_dict() | extra | {"project": project, "source_id": match["id"], "mode": match["mode"]}

    labeled: list[tuple[str, object]] = []
    try:
        for item in sources:
            labeled.append((f"{item['mode']}-{item['label']}", _pack_source(item["mode"], item["path"])))
    except (ValueError, OSError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc
    combined = combine_packs(f"project://{project_id}", labeled, mode="all")
    return combined.to_dict() | {"snapshot": _cache_snapshot("all", combined), "project": project, "source_id": "all", "mode": "all"}


@app.post("/api/preview")
def preview(request: PreviewRequest) -> dict[str, object]:
    try:
        return load_pack(request.path, request.mode).to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/analyze")
def analyze(request: PreviewRequest) -> dict[str, object]:
    try:
        pack = reviewed_pack(request)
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
        reviewed_pack(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    job = jobs.start(lambda item: job_requests.__setitem__(item.id, request))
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


@app.get("/api/recent")
def recent() -> dict[str, object]:
    return {"scans": store.recent_scans()}


def _history_root(path: str, mode: str) -> str:
    if mode == "all" and path.startswith("project://"):
        try:
            project_id = int(path.removeprefix("project://"))
        except ValueError as exc:
            raise ValueError("Invalid project reference") from exc
        if store.get_project(project_id) is None:
            raise ValueError("Unknown project")
        return path
    return load_pack(path, mode).root


@app.post("/api/history")
def history(request: PreviewRequest) -> dict[str, object]:
    try:
        root = _history_root(request.path, request.mode)
        return {"history": store.history_for_root(root, request.mode)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class ReportRequest(PreviewRequest):
    scan_id: int


@app.post("/api/report")
def report(request: ReportRequest):
    try:
        root = _history_root(request.path, request.mode)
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
    os.environ["CORPUS_PORT"] = str(args.port)
    uvicorn.run(app, host=args.host, port=args.port, access_log=False)
