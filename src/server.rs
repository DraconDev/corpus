use crate::analysis::{analyze_with_savant, ask_with_savant, AskMessage, FOCUS};
use crate::cloud::{list_drive_folders, list_github_repos, provider_for_mode, snapshot};
use crate::jobs::JobManager;
use crate::oauth::{authorize_url, exchange_code, find_provider, http_client, ConnectionStore};
use crate::packer::{combine_packs, expand_tilde, pack_directory, PackResult};
use crate::storage::{compare_documents, compare_findings, ProjectSource, ScanRecord, ScanStore};
use axum::body::Body;
use axum::extract::{Path as AxumPath, Query, State};
use axum::http::{header, HeaderMap, HeaderValue, Method, Request, StatusCode};
use axum::middleware::{self, Next};
use axum::response::{Html, IntoResponse, Redirect, Response};
use axum::routing::{get, post, put};
use axum::{Json, Router};
use base64::Engine;
use rand::Rng;
use serde::Deserialize;
use serde_json::{json, Map, Value};
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

const WORKSPACE_HTML: &str = include_str!("corpus/workspace.html");

/// Committed demo corpus: roughly 3.05M estimated tokens across 2,327 records.
pub const DEMO_CORPUS: &str = "demo/atlas-work-graph";
type SnapshotCache = Vec<(String, Vec<String>, Instant, PackResult)>;
type OAuthStateCache = HashMap<String, (String, Instant, String)>;

#[derive(Clone)]
pub struct AppState {
    pub store: ScanStore,
    pub demo_project_id: Option<i64>,
    pub connections: Arc<ConnectionStore>,
    pub jobs: JobManager,
    pub http: reqwest::Client,
    pub snapshots: Arc<Mutex<SnapshotCache>>,
    pub oauth_states: Arc<Mutex<OAuthStateCache>>,
}

impl AppState {
    pub fn new(store: ScanStore, connections: ConnectionStore) -> Result<Self, String> {
        Ok(Self {
            store,
            demo_project_id: None,
            connections: Arc::new(connections),
            jobs: JobManager::new(2),
            http: http_client()?,
            snapshots: Arc::new(Mutex::new(Vec::new())),
            oauth_states: Arc::new(Mutex::new(HashMap::new())),
        })
    }

    fn cache_snapshot(&self, modes: Vec<String>, pack: PackResult) -> String {
        let bytes: [u8; 24] = rand::rng().random();
        let key = base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(bytes);
        let mut snaps = self.snapshots.lock().unwrap();
        while snaps.len() >= 8 {
            snaps.remove(0);
        }
        snaps.push((
            key.clone(),
            modes,
            Instant::now() + Duration::from_secs(1800),
            pack,
        ));
        key
    }

    fn get_snapshot(&self, key: &str, mode: &str) -> Result<PackResult, String> {
        let mut snaps = self.snapshots.lock().unwrap();
        let now = Instant::now();
        if let Some(pos) = snaps.iter().position(|(k, _, _, _)| k == key) {
            if snaps[pos].1.iter().any(|item| item == mode) && snaps[pos].2 >= now {
                return Ok(snaps[pos].3.clone());
            }
            snaps.remove(pos);
        }
        Err("Preview expired. Preview the source again.".to_string())
    }
}

#[derive(Debug)]
struct ApiError(StatusCode, String);

impl ApiError {
    fn bad(msg: impl Into<String>) -> Self {
        Self(StatusCode::BAD_REQUEST, msg.into())
    }
    fn forbidden(msg: impl Into<String>) -> Self {
        Self(StatusCode::FORBIDDEN, msg.into())
    }
    fn not_found(msg: impl Into<String>) -> Self {
        Self(StatusCode::NOT_FOUND, msg.into())
    }
    fn conflict(msg: impl Into<String>) -> Self {
        Self(StatusCode::CONFLICT, msg.into())
    }
    fn bad_gateway(msg: impl Into<String>) -> Self {
        Self(StatusCode::BAD_GATEWAY, msg.into())
    }
    fn unavailable(msg: impl Into<String>) -> Self {
        Self(StatusCode::SERVICE_UNAVAILABLE, msg.into())
    }
}

impl IntoResponse for ApiError {
    fn into_response(self) -> Response {
        (self.0, Json(json!({"detail": self.1}))).into_response()
    }
}

fn host_only(host_header: &str) -> &str {
    if host_header.starts_with('[') {
        host_header
            .split(']')
            .next()
            .map(|s| s.trim_start_matches('['))
            .unwrap_or("")
    } else {
        host_header.split(':').next().unwrap_or("")
    }
}

async fn local_access(req: Request<Body>, next: Next) -> Response {
    let path = req.uri().path().to_string();
    if path.starts_with("/api/") || path.starts_with("/oauth/") {
        let host = req
            .headers()
            .get(header::HOST)
            .and_then(|v| v.to_str().ok())
            .unwrap_or("");
        let hostname = host_only(host);
        let public_url = std::env::var("CORPUS_PUBLIC_URL")
            .unwrap_or_default()
            .trim_end_matches('/')
            .to_string();
        let host_allowed = matches!(hostname, "127.0.0.1" | "localhost" | "::1")
            || (!public_url.is_empty() && public_url == format!("https://{host}"));
        if !host_allowed {
            return StatusCode::FORBIDDEN.into_response();
        }
        if *req.method() != Method::GET {
            if let Some(origin_val) = req
                .headers()
                .get(header::ORIGIN)
                .and_then(|v| v.to_str().ok())
            {
                let valid = origin_val == format!("http://{host}")
                    || origin_val == format!("https://{host}")
                    || (!public_url.is_empty() && origin_val == public_url);
                if !valid {
                    return StatusCode::FORBIDDEN.into_response();
                }
            }
        }
    }

    let mut response = next.run(req).await;
    let headers = response.headers_mut();
    headers.insert(
        header::REFERRER_POLICY,
        HeaderValue::from_static("no-referrer"),
    );
    headers.insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    headers.insert(header::X_FRAME_OPTIONS, HeaderValue::from_static("DENY"));
    response
}

fn load_pack(state: &AppState, path: &str, mode: &str) -> Result<PackResult, String> {
    if provider_for_mode(mode).is_none() && mode != "all" {
        return pack_directory(path, mode);
    }
    state.get_snapshot(path, mode)
}

fn preview_value(pack: &PackResult) -> Result<Value, ApiError> {
    let mut value = serde_json::to_value(pack).map_err(|e| ApiError::bad(e.to_string()))?;
    if let Some(object) = value.as_object_mut() {
        object.remove("prompt");
    }
    Ok(value)
}

#[derive(Deserialize)]
pub struct PreviewRequest {
    pub path: String,
    #[serde(default = "default_repo_mode")]
    pub mode: String,
    pub fingerprint: Option<String>,
    #[serde(default)]
    pub focus: String,
}

fn default_repo_mode() -> String {
    "repo".to_string()
}

fn reviewed_pack(state: &AppState, req: &PreviewRequest) -> Result<PackResult, ApiError> {
    if req.focus.chars().count() > 500 {
        return Err(ApiError::bad("Audit focus must be at most 500 characters."));
    }
    let pack = load_pack(state, &req.path, &req.mode).map_err(ApiError::bad)?;
    if let Some(expected) = &req.fingerprint {
        if &pack.fingerprint != expected {
            return Err(ApiError::conflict(
                "Input changed after preview. Preview again before analyzing.",
            ));
        }
    }
    if pack.documents.is_empty() {
        return Err(ApiError::bad(
            "The selected source contains no readable documents.",
        ));
    }
    Ok(pack)
}

async fn audit_pack(
    pack: &PackResult,
    topic: &str,
) -> Result<(Option<Value>, Vec<crate::analysis::Finding>), String> {
    let is_ops = fs::canonicalize(&pack.root).ok()
        == fs::canonicalize("generated/atlas-operations").ok()
        && fs::canonicalize("generated/atlas-operations").is_ok();
    let scoped = topic.trim().is_empty()
        && is_ops
        && std::env::var("CORPUS_ANALYZER").ok().as_deref() != Some("fixture");
    let mut usage = Map::new();
    usage.insert(
        "analyzer".to_string(),
        Value::String(
            if std::env::var("CORPUS_ANALYZER").ok().as_deref() == Some("fixture") {
                "fixture"
            } else {
                "savant"
            }
            .to_string(),
        ),
    );
    if scoped {
        usage.insert(
            "scope".to_string(),
            Value::String("Settlement review".to_string()),
        );
    }
    let focus = if scoped { FOCUS } else { "" };
    if !topic.trim().is_empty() {
        usage.insert("audit_focus".into(), json!(topic.trim()));
    }
    let findings = analyze_with_savant(pack, &mut usage, focus).await?;
    let usage_val = if usage.is_empty() {
        None
    } else {
        Some(Value::Object(usage))
    };
    Ok((usage_val, findings))
}

fn report_data(saved: &ScanRecord, previous: Option<&ScanRecord>) -> Value {
    let prev_docs = previous.map(|p| p.documents.as_slice());
    fn scope(scan: &ScanRecord) -> Option<&Value> {
        scan.usage
            .as_ref()
            .and_then(|u| u.get("audit_focus").or_else(|| u.get("scope")))
    }
    let scope_changed = previous.is_some_and(|p| scope(p) != scope(saved));
    let prev_findings = previous.map(|p| p.findings.as_slice());
    let comparison = json!({
        "files": compare_documents(prev_docs, &saved.documents),
        "scope_changed": scope_changed,
        "findings": if scope_changed {compare_findings(None,&[])} else {compare_findings(prev_findings, &saved.findings)},
    });

    let mut baseline = Value::Null;
    let is_settlement = saved
        .usage
        .as_ref()
        .and_then(|u| u.get("scope"))
        .and_then(|v| v.as_str())
        == Some("Settlement review");
    if is_settlement {
        if let Ok(raw) = fs::read_to_string("generated/trial/overview.json") {
            if let Ok(trial) = serde_json::from_str::<Value>(&raw) {
                let saved_model = saved
                    .usage
                    .as_ref()
                    .and_then(|u| u.get("model"))
                    .and_then(|v| v.as_str());
                let saved_tokens = saved
                    .usage
                    .as_ref()
                    .and_then(|u| u.get("prompt_tokens"))
                    .and_then(|v| v.as_u64());
                let trial_fp = trial.get("source_fingerprint").and_then(|v| v.as_str());
                let trial_usage = trial.get("usage");
                let trial_model = trial_usage
                    .and_then(|u| u.get("model"))
                    .and_then(|v| v.as_str());
                let trial_tokens = trial_usage
                    .and_then(|u| u.get("prompt_tokens"))
                    .and_then(|v| v.as_u64());
                let trial_findings = trial.get("findings").and_then(|v| v.as_array());
                if trial_fp == Some(saved.fingerprint.as_str())
                    && trial_model.is_some()
                    && trial_model == saved_model
                    && trial_tokens.is_some_and(|t| t > 0)
                    && saved_tokens.is_some_and(|t| t > 0)
                    && trial_findings.is_some()
                {
                    baseline = json!({
                        "usage": trial_usage.unwrap(),
                        "count": trial_findings.as_ref().map_or(0, |items| items.len()),
                    });
                }
            }
        }
    }

    json!({
        "usage": saved.usage,
        "overview": baseline,
        "scan_id": saved.id,
        "fingerprint": saved.fingerprint,
        "document_count": saved.documents.len(),
        "token_estimate": saved.token_estimate,
        "findings": saved.findings,
        "comparison": comparison,
    })
}

async fn index(State(state): State<AppState>) -> Html<String> {
    let offline = std::env::var("CORPUS_ANALYZER").ok().as_deref() == Some("fixture");
    let has_key = std::env::var("SUBQ_API_KEY").is_ok_and(|s| !s.trim().is_empty());
    let analyzer = if offline {
        "Offline fixture"
    } else {
        "Whole-corpus audit"
    };
    let savant_status = if offline {
        "Demo mode · no login"
    } else if has_key {
        "Server API key loaded"
    } else {
        "Needs key · set SUBQ_API_KEY"
    };
    let savant_pill = if offline {
        "Demo mode"
    } else if has_key {
        "AI ready"
    } else {
        "Needs setup"
    };
    let html = WORKSPACE_HTML
        .replace("__PLANNER__", "enabled")
        .replace("__ENGINE__", analyzer)
        .replace(
            "__ATLAS__",
            if Path::new("generated/atlas-knowledge/01-product-overview.md").is_file() {
                "yes"
            } else {
                "no"
            },
        )
        .replace(
            "__OPS__",
            if Path::new("generated/atlas-operations/00-review.md").is_file() {
                "yes"
            } else {
                "no"
            },
        )
        .replace(
            "__MEGA__",
            if Path::new(DEMO_CORPUS).is_dir() {
                "yes"
            } else {
                "no"
            },
        )
        .replace("__SAVANT_STATUS__", savant_status)
        .replace("__SAVANT_PILL__", savant_pill)
        .replace(
            "__AUTO_DEMO__",
            &state.demo_project_id.unwrap_or_default().to_string(),
        );

    Html(html)
}

async fn connection_status(State(state): State<AppState>) -> Result<Json<Value>, ApiError> {
    let statuses = state
        .connections
        .statuses()
        .map_err(ApiError::unavailable)?;
    Ok(Json(json!({"connections": statuses})))
}

async fn connection_start(
    State(state): State<AppState>,
    AxumPath(provider_id): AxumPath<String>,
    headers: HeaderMap,
) -> Result<Response, ApiError> {
    let provider =
        find_provider(&provider_id).ok_or_else(|| ApiError::not_found("Unknown connection"))?;
    if headers.get("x-corpus").and_then(|v| v.to_str().ok()) != Some("workspace") {
        return Err(ApiError::forbidden("Start from the workspace"));
    }
    let state_bytes: [u8; 24] = rand::rng().random();
    let browser_bytes: [u8; 24] = rand::rng().random();
    let oauth_state = base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(state_bytes);
    let browser = base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(browser_bytes);
    let url = authorize_url(provider, &oauth_state).map_err(ApiError::bad)?;
    {
        let mut map = state.oauth_states.lock().unwrap();
        let now = Instant::now();
        map.retain(|_, (_, exp, _)| *exp > now);
        map.insert(
            oauth_state,
            (
                provider_id.clone(),
                now + Duration::from_secs(600),
                browser.clone(),
            ),
        );
    }
    let cookie = format!(
        "corpus_state={browser}; HttpOnly; SameSite=Lax; Max-Age=600; Path=/oauth/{provider_id}/callback"
    );
    let mut resp = Json(json!({"authorize_url": url})).into_response();
    if let Ok(val) = HeaderValue::from_str(&cookie) {
        resp.headers_mut().insert(header::SET_COOKIE, val);
    }
    Ok(resp)
}

async fn connection_github_cli(
    State(state): State<AppState>,
    headers: HeaderMap,
) -> Result<Json<Value>, ApiError> {
    if headers.get("x-corpus").and_then(|v| v.to_str().ok()) != Some("workspace") {
        return Err(ApiError::forbidden("Start from the workspace"));
    }
    let output = Command::new("gh")
        .args(["auth", "token", "--hostname", "github.com"])
        .output()
        .map_err(|e| {
            if e.kind() == std::io::ErrorKind::NotFound {
                ApiError::bad("GitHub CLI is not installed. Use OAuth setup instead.")
            } else {
                ApiError::bad("No active GitHub CLI login. Run `gh auth login` first.")
            }
        })?;
    if !output.status.success() {
        return Err(ApiError::bad(
            "No active GitHub CLI login. Run `gh auth login` first.",
        ));
    }
    let token = String::from_utf8_lossy(&output.stdout).trim().to_string();
    if token.is_empty() || token.chars().any(char::is_whitespace) {
        return Err(ApiError::bad(
            "No active GitHub CLI login. Run `gh auth login` first.",
        ));
    }
    state
        .connections
        .save("github", &json!({"access_token": token}))
        .map_err(|_| ApiError::unavailable("Could not save the local GitHub connection."))?;
    Ok(Json(json!({"connected": true, "source": "github-cli"})))
}

async fn disconnect(
    State(state): State<AppState>,
    AxumPath(provider_id): AxumPath<String>,
    headers: HeaderMap,
) -> Result<Json<Value>, ApiError> {
    if headers.get("x-corpus").and_then(|v| v.to_str().ok()) != Some("workspace")
        || find_provider(&provider_id).is_none()
    {
        return Err(ApiError::forbidden("Invalid request"));
    }
    state
        .connections
        .remove(&provider_id)
        .map_err(|_| ApiError::unavailable("Could not update the local connection store."))?;
    {
        let mut snaps = state.snapshots.lock().unwrap();
        snaps.retain(|(_, modes, _, _)| {
            !modes
                .iter()
                .any(|mode| provider_for_mode(mode) == Some(provider_id.as_str()))
        });
    }
    Ok(Json(json!({"disconnected": true})))
}

#[derive(Deserialize)]
struct CallbackQuery {
    #[serde(default)]
    code: String,
    #[serde(default)]
    state: String,
    #[serde(default)]
    error: String,
}

fn cookie_value(headers: &HeaderMap, name: &str) -> Option<String> {
    let raw = headers.get(header::COOKIE)?.to_str().ok()?;
    for part in raw.split(';') {
        let (k, v) = part.trim().split_once('=')?;
        if k.trim() == name {
            return Some(v.trim().to_string());
        }
    }
    None
}

async fn connection_callback(
    State(state): State<AppState>,
    AxumPath(provider_id): AxumPath<String>,
    headers: HeaderMap,
    Query(q): Query<CallbackQuery>,
) -> Result<Response, ApiError> {
    let cookie_state = cookie_value(&headers, "corpus_state");
    {
        let mut map = state.oauth_states.lock().unwrap();
        let now = Instant::now();
        let valid = map.get(&q.state).is_some_and(|(p, exp, b)| {
            p == &provider_id && *exp > now && Some(b.clone()) == cookie_state
        });
        if !valid {
            return Err(ApiError::bad(
                "Sign-in expired or invalid. Start again from Connections.",
            ));
        }
        map.remove(&q.state);
    }

    let mut outcome = "cancelled";
    if !q.code.is_empty() && q.error.is_empty() {
        if let Some(provider) = find_provider(&provider_id) {
            match exchange_code(&state.http, provider, &q.code).await {
                Ok(tok) if state.connections.save(&provider_id, &tok).is_ok() => {
                    outcome = "connected"
                }
                _ => outcome = "failed",
            }
        }
    }

    let mut resp = Redirect::to(&format!("/?connection={outcome}")).into_response();
    let clear = format!("corpus_state=; Max-Age=0; Path=/oauth/{provider_id}/callback");
    if let Ok(val) = HeaderValue::from_str(&clear) {
        resp.headers_mut().insert(header::SET_COOKIE, val);
    }
    Ok(resp)
}

async fn github_repos(State(state): State<AppState>) -> Result<Json<Value>, ApiError> {
    let token = state.connections.token("github").map_err(ApiError::bad)?;
    let repos = list_github_repos(&state.http, &token, 100)
        .await
        .map_err(ApiError::bad_gateway)?;
    Ok(Json(json!({"repos": repos})))
}

async fn drive_folders(State(state): State<AppState>) -> Result<Json<Value>, ApiError> {
    let token = state.connections.token("google").map_err(ApiError::bad)?;
    let folders = list_drive_folders(&state.http, &token)
        .await
        .map_err(ApiError::bad_gateway)?;
    Ok(Json(json!({"folders": folders})))
}

#[derive(Deserialize)]
struct BrowseQuery {
    #[serde(default)]
    path: String,
}

async fn browse_folders(Query(q): Query<BrowseQuery>) -> Result<Json<Value>, ApiError> {
    let raw = if q.path.trim().is_empty() {
        std::env::current_dir().map_err(|e| ApiError::bad(e.to_string()))?
    } else {
        expand_tilde(q.path.trim())
    };
    let meta = fs::symlink_metadata(&raw)
        .map_err(|_| ApiError::bad(format!("Not a directory: {}", raw.display())))?;
    if meta.file_type().is_symlink() {
        return Err(ApiError::bad("Folder must not be a symlink"));
    }
    let target = fs::canonicalize(&raw)
        .map_err(|_| ApiError::bad(format!("Not a directory: {}", raw.display())))?;
    if !target.is_dir() {
        return Err(ApiError::bad(format!("Not a directory: {}", raw.display())));
    }

    let mut entries = Vec::new();
    let read_dir =
        fs::read_dir(&target).map_err(|e| ApiError::bad(format!("Cannot read directory: {e}")))?;
    for entry in read_dir.flatten() {
        let name = entry.file_name().to_string_lossy().into_owned();
        if name.starts_with('.') {
            continue;
        }
        let Ok(ft) = entry.file_type() else {
            continue;
        };
        if ft.is_symlink() || !ft.is_dir() {
            continue;
        }
        entries.push((name, entry.path().to_string_lossy().into_owned()));
    }
    entries.sort_by_key(|a| a.0.to_lowercase());
    entries.truncate(80);
    let dirs: Vec<Value> = entries
        .into_iter()
        .map(|(name, path)| json!({"name": name, "path": path}))
        .collect();

    let mut candidates: Vec<(&str, PathBuf)> = Vec::new();
    if let Ok(cwd) = std::env::current_dir() {
        candidates.push(("Workspace", cwd));
    }
    if let Some(home) = std::env::var_os("HOME") {
        let home_path = PathBuf::from(home);
        candidates.push(("Home", home_path.clone()));
        candidates.push(("Dev", home_path.join("Dev")));
    }
    candidates.push(("demo", PathBuf::from("demo")));

    let mut seen = HashSet::new();
    let mut bookmarks = Vec::new();
    for (label, cand) in candidates {
        let Ok(meta) = fs::symlink_metadata(&cand) else {
            continue;
        };
        if meta.file_type().is_symlink() {
            continue;
        }
        if let Ok(resolved) = fs::canonicalize(&cand) {
            if resolved.is_dir() {
                let s = resolved.to_string_lossy().into_owned();
                if seen.insert(s.clone()) {
                    bookmarks.push(json!({"label": label, "path": s}));
                }
            }
        }
    }
    let parent = target
        .parent()
        .filter(|p| *p != target)
        .map(|p| p.to_string_lossy().into_owned())
        .unwrap_or_default();

    Ok(Json(json!({
        "current": target.to_string_lossy(),
        "parent": parent,
        "bookmarks": bookmarks,
        "dirs": dirs,
    })))
}

async fn projects_list(State(state): State<AppState>) -> Result<Json<Value>, ApiError> {
    let projects = state.store.list_projects().map_err(ApiError::bad)?;
    Ok(Json(json!({"projects": projects})))
}

#[derive(Deserialize)]
struct ProjectPayload {
    name: String,
    #[serde(default)]
    description: String,
    #[serde(default)]
    sources: Vec<ProjectSource>,
}

async fn project_create(
    State(state): State<AppState>,
    Json(payload): Json<ProjectPayload>,
) -> Result<Json<Value>, ApiError> {
    let project = state
        .store
        .create_project(&payload.name, &payload.description, &payload.sources)
        .map_err(ApiError::bad)?;
    Ok(Json(json!({"project": project})))
}

#[derive(Deserialize)]
struct ProjectUpdatePayload {
    name: Option<String>,
    description: Option<String>,
    sources: Option<Vec<ProjectSource>>,
}

async fn project_update(
    State(state): State<AppState>,
    AxumPath(project_id): AxumPath<i64>,
    Json(payload): Json<ProjectUpdatePayload>,
) -> Result<Json<Value>, ApiError> {
    let project = state
        .store
        .update_project(
            project_id,
            payload.name.as_deref(),
            payload.description.as_deref(),
            payload.sources.as_deref(),
        )
        .map_err(ApiError::bad)?
        .ok_or_else(|| ApiError::not_found("Unknown project"))?;
    Ok(Json(json!({"project": project})))
}

async fn project_delete(
    State(state): State<AppState>,
    AxumPath(project_id): AxumPath<i64>,
) -> Result<Json<Value>, ApiError> {
    let deleted = state
        .store
        .delete_project(project_id)
        .map_err(ApiError::bad)?;
    if !deleted {
        return Err(ApiError::not_found("Unknown project"));
    }
    Ok(Json(json!({"deleted": true})))
}

#[derive(Deserialize)]
struct ProjectPreviewRequest {
    #[serde(default = "default_all")]
    source_id: String,
}

fn default_all() -> String {
    "all".to_string()
}

async fn pack_source(state: &AppState, mode: &str, path: &str) -> Result<PackResult, String> {
    if let Some(provider) = provider_for_mode(mode) {
        let token = state.connections.token(provider)?;
        snapshot(&state.http, mode, path.trim(), &token).await
    } else {
        pack_directory(path, mode)
    }
}

async fn project_preview(
    State(state): State<AppState>,
    AxumPath(project_id): AxumPath<i64>,
    Json(req): Json<ProjectPreviewRequest>,
) -> Result<Json<Value>, ApiError> {
    let project = state
        .store
        .get_project(project_id)
        .map_err(ApiError::bad)?
        .ok_or_else(|| ApiError::not_found("Unknown project"))?;
    if project.sources.is_empty() {
        return Err(ApiError::bad(
            "Add at least one source to this project first.",
        ));
    }
    if req.source_id != "all" {
        let matched = project
            .sources
            .iter()
            .find(|s| s.id == req.source_id)
            .ok_or_else(|| ApiError::not_found("Unknown source in project"))?;
        let pack = pack_source(&state, &matched.mode, &matched.path)
            .await
            .map_err(ApiError::bad)?;
        let mut val = preview_value(&pack)?;
        let obj = val.as_object_mut().unwrap();
        if provider_for_mode(&matched.mode).is_some() {
            let snap = state.cache_snapshot(vec![matched.mode.clone()], pack);
            obj.insert("snapshot".to_string(), Value::String(snap));
        }
        obj.insert(
            "project".to_string(),
            serde_json::to_value(&project).unwrap(),
        );
        obj.insert("source_id".to_string(), Value::String(matched.id.clone()));
        obj.insert("mode".to_string(), Value::String(matched.mode.clone()));
        return Ok(Json(val));
    }

    let mut labeled = Vec::with_capacity(project.sources.len());
    for item in &project.sources {
        let p = pack_source(&state, &item.mode, &item.path)
            .await
            .map_err(ApiError::bad)?;
        labeled.push((format!("{}-{}", item.mode, item.label), p));
    }
    let combined = combine_packs(&format!("project://{project_id}"), &labeled, "all");
    let mut val = preview_value(&combined)?;
    let mut modes: Vec<String> = project
        .sources
        .iter()
        .map(|source| source.mode.clone())
        .collect();
    modes.push("all".to_string());
    let snap = state.cache_snapshot(modes, combined);
    let obj = val.as_object_mut().unwrap();
    obj.insert("snapshot".to_string(), Value::String(snap));
    obj.insert(
        "project".to_string(),
        serde_json::to_value(&project).unwrap(),
    );
    obj.insert("source_id".to_string(), Value::String("all".to_string()));
    obj.insert("mode".to_string(), Value::String("all".to_string()));
    Ok(Json(val))
}

async fn cloud_preview(
    State(state): State<AppState>,
    headers: HeaderMap,
    Json(req): Json<PreviewRequest>,
) -> Result<Json<Value>, ApiError> {
    if headers.get("x-corpus").and_then(|v| v.to_str().ok()) != Some("workspace")
        || provider_for_mode(&req.mode).is_none()
        || req.path.trim().is_empty()
    {
        return Err(ApiError::bad("Choose a cloud source"));
    }
    let pack = pack_source(&state, &req.mode, &req.path)
        .await
        .map_err(ApiError::bad)?;
    let mut val = preview_value(&pack)?;
    let snap = state.cache_snapshot(vec![req.mode.clone()], pack);
    val.as_object_mut()
        .unwrap()
        .insert("snapshot".to_string(), Value::String(snap));
    Ok(Json(val))
}

async fn preview(
    State(state): State<AppState>,
    Json(req): Json<PreviewRequest>,
) -> Result<Json<Value>, ApiError> {
    let pack = load_pack(&state, &req.path, &req.mode).map_err(ApiError::bad)?;
    Ok(Json(preview_value(&pack)?))
}

#[derive(Deserialize)]
struct PlanRequest {
    prompt: String,
}

async fn plan(
    State(state): State<AppState>,
    Json(req): Json<PlanRequest>,
) -> Result<Json<crate::planner::Plan>, ApiError> {
    let prompt = req.prompt.trim();
    if prompt.is_empty() || prompt.chars().count() > 2000 {
        return Err(ApiError::bad("Enter a request of up to 2,000 characters."));
    }
    crate::planner::propose(&state.http, prompt)
        .await
        .map(Json)
        .map_err(ApiError::bad_gateway)
}

async fn analyze(
    State(state): State<AppState>,
    Json(req): Json<PreviewRequest>,
) -> Result<Json<Value>, ApiError> {
    let pack = reviewed_pack(&state, &req)?;
    let previous = state
        .store
        .latest_for_root(&pack.root, &req.mode)
        .map_err(ApiError::bad)?;
    let (usage, findings) = audit_pack(&pack, &req.focus)
        .await
        .map_err(ApiError::bad_gateway)?;
    let saved = state
        .store
        .save(&pack, &findings, &req.mode, usage.as_ref())
        .map_err(ApiError::bad)?;
    Ok(Json(report_data(&saved, previous.as_ref())))
}

#[derive(Deserialize)]
struct AskRequest {
    path: String,
    #[serde(default = "default_repo_mode")]
    mode: String,
    fingerprint: Option<String>,
    question: String,
    #[serde(default)]
    history: Vec<AskMessage>,
}

async fn ask(
    State(state): State<AppState>,
    Json(req): Json<AskRequest>,
) -> Result<Json<Value>, ApiError> {
    if req.question.trim().is_empty() {
        return Err(ApiError::bad("Enter a question to ask about this corpus."));
    }
    let pack = reviewed_pack(
        &state,
        &PreviewRequest {
            path: req.path,
            mode: req.mode,
            fingerprint: req.fingerprint,
            focus: String::new(),
        },
    )?;
    let mut usage = Map::new();
    let (answer, paths, citations) =
        ask_with_savant(&pack, &req.question, &req.history, &mut usage)
            .await
            .map_err(ApiError::bad_gateway)?;
    let usage_val = if usage.is_empty() {
        Value::Null
    } else {
        Value::Object(usage)
    };
    Ok(Json(json!({
        "answer": answer,
        "paths": paths,
        "citations": citations,
        "usage": usage_val,
        "fingerprint": pack.fingerprint,
        "token_estimate": pack.token_estimate,
    })))
}

async fn start_analysis(
    State(state): State<AppState>,
    Json(req): Json<PreviewRequest>,
) -> Result<Json<Value>, ApiError> {
    let _ = reviewed_pack(&state, &req)?;
    let st = state.clone();
    let job = state.jobs.start(move |job_id| async move {
        let pack = load_pack(&st, &req.path, &req.mode)?;
        if let Some(expected) = &req.fingerprint {
            if &pack.fingerprint != expected {
                return Err(
                    "Input changed after preview. Preview again before analyzing.".to_string(),
                );
            }
        }
        let previous = st.store.latest_for_root(&pack.root, &req.mode)?;
        let (usage, findings) = audit_pack(&pack, &req.focus).await?;
        if st.jobs.get(&job_id).is_some_and(|j| j.cancel_requested) {
            return Ok(json!({}));
        }
        let saved = st.store.save(&pack, &findings, &req.mode, usage.as_ref())?;
        Ok(report_data(&saved, previous.as_ref()))
    });
    Ok(Json(json!({"job_id": job.id, "status": job.status})))
}

async fn analysis_status(
    State(state): State<AppState>,
    AxumPath(job_id): AxumPath<String>,
) -> Result<Json<Value>, ApiError> {
    let job = state
        .jobs
        .get(&job_id)
        .ok_or_else(|| ApiError::not_found("Unknown analysis job"))?;
    let mut obj = Map::new();
    obj.insert("job_id".to_string(), Value::String(job.id));
    obj.insert("status".to_string(), Value::String(job.status));
    if let Some(res) = job.result {
        obj.insert("result".to_string(), res);
    }
    if let Some(err) = job.error {
        obj.insert("error".to_string(), Value::String(err));
    }
    Ok(Json(Value::Object(obj)))
}

async fn cancel_analysis(
    State(state): State<AppState>,
    AxumPath(job_id): AxumPath<String>,
) -> Result<Json<Value>, ApiError> {
    let job = state
        .jobs
        .cancel(&job_id)
        .ok_or_else(|| ApiError::not_found("Unknown analysis job"))?;
    Ok(Json(json!({
        "job_id": job.id,
        "status": job.status,
        "cancel_requested": job.cancel_requested,
    })))
}

async fn recent(State(state): State<AppState>) -> Result<Json<Value>, ApiError> {
    let scans = state.store.recent_scans(8).map_err(ApiError::bad)?;
    Ok(Json(json!({"scans": scans})))
}

fn history_root(state: &AppState, path: &str, mode: &str) -> Result<String, String> {
    if mode == "all" {
        if let Some(rest) = path.strip_prefix("project://") {
            let project_id: i64 = rest
                .parse()
                .map_err(|_| "Invalid project reference".to_string())?;
            if state.store.get_project(project_id)?.is_none() {
                return Err("Unknown project".to_string());
            }
            return Ok(path.to_string());
        }
    }
    Ok(load_pack(state, path, mode)?.root)
}

async fn history(
    State(state): State<AppState>,
    Json(req): Json<PreviewRequest>,
) -> Result<Json<Value>, ApiError> {
    let root = history_root(&state, &req.path, &req.mode).map_err(ApiError::bad)?;
    let list = state
        .store
        .history_for_root(&root, &req.mode)
        .map_err(ApiError::bad)?;
    Ok(Json(json!({"history": list})))
}

#[derive(Deserialize)]
struct ReportRequest {
    path: String,
    #[serde(default = "default_repo_mode")]
    mode: String,
    scan_id: i64,
}

async fn report(
    State(state): State<AppState>,
    Json(req): Json<ReportRequest>,
) -> Result<Json<Value>, ApiError> {
    let root = history_root(&state, &req.path, &req.mode).map_err(ApiError::bad)?;
    let (current, prev) = state
        .store
        .report_pair(&root, &req.mode, req.scan_id)
        .map_err(ApiError::bad)?
        .ok_or_else(|| ApiError::not_found("Unknown scan for this source"))?;
    Ok(Json(report_data(&current, prev.as_ref())))
}

pub fn router(state: AppState) -> Router {
    Router::new()
        .route("/", get(index))
        .route("/api/connections", get(connection_status))
        .route("/api/connections/{provider}/start", post(connection_start))
        .route("/api/connections/github/cli", post(connection_github_cli))
        .route("/api/connections/{provider}/disconnect", post(disconnect))
        .route("/oauth/{provider}/callback", get(connection_callback))
        .route("/api/github/repos", get(github_repos))
        .route("/api/drive/folders", get(drive_folders))
        .route("/api/fs/browse", get(browse_folders))
        .route("/api/projects", get(projects_list).post(project_create))
        .route(
            "/api/projects/{project_id}",
            put(project_update).delete(project_delete),
        )
        .route("/api/projects/{project_id}/preview", post(project_preview))
        .route("/api/cloud/preview", post(cloud_preview))
        .route("/api/preview", post(preview))
        .route("/api/analyze", post(analyze))
        .route("/api/plan", post(plan))
        .route("/api/ask", post(ask))
        .route("/api/analyze/start", post(start_analysis))
        .route("/api/analyze/{job_id}", get(analysis_status))
        .route("/api/analyze/{job_id}/cancel", post(cancel_analysis))
        .route("/api/recent", get(recent))
        .route("/api/history", post(history))
        .route("/api/report", post(report))
        .layer(middleware::from_fn(local_access))
        .with_state(state)
}

pub fn ensure_demo_project(store: &ScanStore) -> Result<i64, String> {
    let name = "Atlas heavy demo";
    let path = DEMO_CORPUS;
    if !Path::new(path).is_dir() {
        return Err(format!(
            "The demo corpus is missing. Restore {path} from the repository."
        ));
    }
    // Never auto-open additional sources a user attached to a project.
    let projects = store.list_projects()?;
    if let Some(project) = projects.iter().find(|p| {
        p.name == name && matches!(p.sources.as_slice(), [s] if s.mode == "docs" && s.path == path)
    }) {
        return Ok(project.id);
    }
    let project = store.create_project(
        name,
        "Compare the retention period promised to customers with the standard Atlas policy.",
        &[ProjectSource {
            id: "atlas".into(),
            label: "Atlas work graph".into(),
            mode: "docs".into(),
            path: path.into(),
        }],
    )?;
    Ok(project.id)
}

fn load_default_subq_key() {
    let missing = std::env::var("SUBQ_API_KEY")
        .map(|s| s.trim().is_empty())
        .unwrap_or(true);
    if missing {
        let key_path = expand_tilde("~/.config/subq/key");
        if let Ok(key) = fs::read_to_string(key_path) {
            let trimmed = key.trim();
            if !trimmed.is_empty() {
                std::env::set_var("SUBQ_API_KEY", trimmed);
            }
        }
    }
}

pub async fn run_cli() {
    load_default_subq_key();

    let mut host = std::env::var("CORPUS_HOST").unwrap_or_else(|_| "127.0.0.1".to_string());
    let mut port: u16 = std::env::var("CORPUS_PORT")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(8787);
    let mut smoke_target: Option<String> = None;
    let mut offline_demo = false;

    let mut args = std::env::args().skip(1);
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--host" => {
                if let Some(v) = args.next() {
                    host = v;
                }
            }
            "--port" => {
                if let Some(v) = args.next() {
                    port = v.parse().expect("invalid --port");
                }
            }
            "--smoke" => {
                smoke_target = Some(args.next().unwrap_or_else(|| DEMO_CORPUS.to_string()));
            }
            "--demo" => offline_demo = true,
            _ => {}
        }
    }

    if offline_demo {
        std::env::set_var("CORPUS_ANALYZER", "fixture");
    }

    if let Some(target) = smoke_target {
        let pack = match pack_directory(&target, "docs") {
            Ok(p) => p,
            Err(e) => {
                eprintln!("smoke test failed: {e}");
                std::process::exit(2);
            }
        };
        let mut usage = Map::new();
        match analyze_with_savant(&pack, &mut usage, "").await {
            Ok(findings) => {
                println!("scanned={}", pack.root);
                println!(
                    "documents={} tokens~={} fingerprint={}",
                    pack.documents.len(),
                    pack.token_estimate,
                    pack.fingerprint
                );
                println!("findings={}", findings.len());
                for f in findings {
                    println!("[{}] {}", f.severity, f.summary);
                    println!("  paths: {}", f.paths.join(", "));
                    for ev in f.evidence {
                        println!("  evidence: {ev}");
                    }
                }
            }
            Err(e) => {
                eprintln!("smoke test failed: {e}");
                std::process::exit(2);
            }
        }
        return;
    }

    std::env::set_var("CORPUS_PORT", port.to_string());
    let store = ScanStore::new(None).expect("failed to initialize SQLite scan store");
    let connections = ConnectionStore::new(None);
    let mut state = AppState::new(store, connections).expect("failed to initialize app state");
    if Path::new(DEMO_CORPUS).is_dir() {
        match ensure_demo_project(&state.store) {
            Ok(id) => state.demo_project_id = Some(id),
            Err(e) => eprintln!("demo project unavailable: {e}"),
        }
    }
    let app = router(state);

    let addr = format!("{host}:{port}");
    let listener = tokio::net::TcpListener::bind(&addr)
        .await
        .unwrap_or_else(|e| panic!("failed to bind {addr}: {e}"));
    println!("Corpus (Rust) listening on http://{addr}");
    axum::serve(listener, app)
        .await
        .expect("server terminated with error");
}
