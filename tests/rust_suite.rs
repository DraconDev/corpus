use axum::body::Body;
use axum::http::{header, Method, Request, StatusCode};
use axum::routing::get;
use axum::{Json, Router};
use base64::Engine;
use corpus::analysis::{fixture_ask_answer, fixture_findings, parse_ask_answer, parse_findings};
use corpus::oauth::{authorize_url, find_provider, ConnectionStore};
use corpus::packer::{combine_packs, pack_directory};
use corpus::server::{router, AppState};
use corpus::storage::{compare_documents, compare_findings, ProjectSource, ScanStore};
use http_body_util::BodyExt;
use serde_json::{json, Value};
use std::collections::HashSet;
use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::sync::LazyLock;
use tokio::sync::Mutex;
use tower::ServiceExt;
use zip::write::SimpleFileOptions;
use zip::ZipWriter;

static ENV_LOCK: LazyLock<Mutex<()>> = LazyLock::new(|| Mutex::new(()));

fn temp_dir(name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("corpus-rust-test-{name}-{}", std::process::id()));
    let _ = fs::remove_dir_all(&dir);
    fs::create_dir_all(&dir).unwrap();
    dir
}

async fn body_json(resp: axum::response::Response) -> Value {
    let status = resp.status();
    let bytes = resp.into_body().collect().await.unwrap().to_bytes();
    serde_json::from_slice(&bytes).unwrap_or_else(|e| {
        panic!(
            "Expected JSON (status {status}): {e}: {}",
            String::from_utf8_lossy(&bytes)
        )
    })
}

fn make_state(dir: &std::path::Path) -> AppState {
    let store = ScanStore::new(Some(dir.join("scans.sqlite3"))).unwrap();
    let conns = ConnectionStore::new(Some(dir.join("connections.json")));
    AppState::new(store, conns).unwrap()
}

fn req_get(uri: &str) -> Request<Body> {
    Request::builder()
        .method(Method::GET)
        .uri(uri)
        .header(header::HOST, "127.0.0.1:8787")
        .header("x-corpus", "workspace")
        .body(Body::empty())
        .unwrap()
}

fn req_json(method: Method, uri: &str, payload: Value) -> Request<Body> {
    Request::builder()
        .method(method)
        .uri(uri)
        .header(header::HOST, "127.0.0.1:8787")
        .header(header::ORIGIN, "http://127.0.0.1:8787")
        .header(header::CONTENT_TYPE, "application/json")
        .header("x-corpus", "workspace")
        .body(Body::from(payload.to_string()))
        .unwrap()
}

#[test]
fn test_pack_directory_deterministic_and_excludes_artifacts() {
    let dir = temp_dir("pack");
    fs::create_dir_all(dir.join("src")).unwrap();
    fs::write(dir.join("src/main.py"), "print('ok')\n").unwrap();
    fs::create_dir_all(dir.join("node_modules")).unwrap();
    fs::write(dir.join("node_modules/junk.js"), "junk").unwrap();
    fs::create_dir_all(dir.join(".pytest_cache")).unwrap();
    fs::write(dir.join(".pytest_cache/cache.txt"), "cache").unwrap();
    fs::create_dir_all(dir.join("pkg.egg-info")).unwrap();
    fs::write(dir.join("pkg.egg-info/PKG-INFO"), "meta").unwrap();
    fs::write(dir.join(".env"), "SECRET=x").unwrap();

    let first = pack_directory(&dir.to_string_lossy(), "repo").unwrap();
    let second = pack_directory(&dir.to_string_lossy(), "repo").unwrap();

    assert_eq!(
        first
            .documents
            .iter()
            .map(|d| d.path.as_str())
            .collect::<Vec<_>>(),
        vec!["src/main.py"]
    );
    assert_eq!(first.fingerprint, second.fingerprint);
    assert_eq!(first.token_estimate, second.token_estimate);
    assert!(first.ignored.contains(&"node_modules/junk.js".to_string()));
    assert!(first
        .ignored
        .contains(&".pytest_cache/cache.txt".to_string()));
    assert!(first.ignored.contains(&"pkg.egg-info/PKG-INFO".to_string()));
    assert!(first.ignored.contains(&".env".to_string()));
    let _ = fs::remove_dir_all(&dir);
}

#[cfg(unix)]
#[test]
fn test_pack_rejects_symlinks() {
    use std::os::unix::fs::symlink;
    let dir = temp_dir("symlink");
    let real_dir = dir.join("real");
    let outside = dir.join("outside.txt");
    fs::create_dir_all(&real_dir).unwrap();
    fs::write(&outside, "secret").unwrap();
    let link_file = real_dir.join("linked.txt");
    symlink(&outside, &link_file).unwrap();

    let res = pack_directory(&real_dir.to_string_lossy(), "repo").unwrap();
    assert!(res.documents.is_empty());
    assert_eq!(res.ignored, vec!["linked.txt".to_string()]);

    let alias_dir = dir.join("alias");
    symlink(&real_dir, &alias_dir).unwrap();
    let err = pack_directory(&alias_dir.to_string_lossy(), "repo").unwrap_err();
    assert!(err.contains("symlink"));
    let _ = fs::remove_dir_all(&dir);
}

#[test]
fn test_mail_and_docs_and_combine_packs() {
    let dir = temp_dir("formats");
    let eml = "Message-ID: <one@example.test>\nSubject: Status\nFrom: a@example.test\n\n> old reply\nThe body.\n";
    fs::write(dir.join("one.eml"), eml).unwrap();
    fs::write(dir.join("copy.eml"), eml).unwrap();

    let mail = pack_directory(&dir.to_string_lossy(), "mail").unwrap();
    assert_eq!(mail.documents.len(), 1);
    assert_eq!(mail.documents[0].source_type, "mail");
    assert!(mail.documents[0].content.contains("Subject: Status"));
    assert!(!mail.documents[0].content.contains("old reply"));

    // Create DOCX, PPTX, ODT, RTF, and invalid PDF in a docs folder
    let docs_dir = temp_dir("docs-formats");
    fs::write(docs_dir.join("bad.pdf"), b"not a pdf").unwrap();
    fs::write(
        docs_dir.join("notes.rtf"),
        r"{\rtf1\ansi Corpus report\par Second line}",
    )
    .unwrap();

    {
        let file = fs::File::create(docs_dir.join("notes.docx")).unwrap();
        let mut zip = ZipWriter::new(file);
        zip.start_file("word/document.xml", SimpleFileOptions::default())
            .unwrap();
        zip.write_all(b"<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'><w:body><w:p><w:r><w:t>Exported text</w:t></w:r></w:p></w:body></w:document>").unwrap();
        zip.finish().unwrap();
    }
    {
        let file = fs::File::create(docs_dir.join("slides.pptx")).unwrap();
        let mut zip = ZipWriter::new(file);
        zip.start_file("ppt/slides/slide1.xml", SimpleFileOptions::default())
            .unwrap();
        zip.write_all(b"<p:sld xmlns:p='http://schemas.openxmlformats.org/presentationml/2006/main' xmlns:a='http://schemas.openxmlformats.org/drawingml/2006/main'><p:cSld><a:t>Slide title</a:t></p:cSld></p:sld>").unwrap();
        zip.finish().unwrap();
    }
    {
        let file = fs::File::create(docs_dir.join("notes.odt")).unwrap();
        let mut zip = ZipWriter::new(file);
        zip.start_file("content.xml", SimpleFileOptions::default())
            .unwrap();
        zip.write_all(b"<office:document-content xmlns:office='urn:oasis:names:tc:opendocument:xmlns:office:1.0' xmlns:text='urn:oasis:names:tc:opendocument:xmlns:text:1.0'><office:body><office:text><text:p>Open document text</text:p></office:text></office:body></office:document-content>").unwrap();
        zip.finish().unwrap();
    }

    let docs = pack_directory(&docs_dir.to_string_lossy(), "docs").unwrap();
    assert!(docs.ignored.contains(&"bad.pdf".to_string()));
    let by_path: std::collections::HashMap<_, _> = docs
        .documents
        .iter()
        .map(|d| (d.path.as_str(), d.content.as_str()))
        .collect();
    assert_eq!(by_path["notes.docx"], "Exported text");
    assert_eq!(by_path["slides.pptx"], "Slide title");
    assert_eq!(by_path["notes.odt"], "Open document text");
    assert_eq!(by_path["notes.rtf"], "Corpus report\nSecond line");

    let combined = combine_packs(
        "project://1",
        &[("mail".into(), mail), ("docs".into(), docs)],
        "all",
    );
    assert_eq!(combined.root, "project://1");
    assert!(combined
        .documents
        .iter()
        .any(|d| d.path.starts_with("docs/")));
    assert!(combined
        .documents
        .iter()
        .any(|d| d.path.starts_with("mail/")));

    let first = pack_directory(&docs_dir.to_string_lossy(), "docs").unwrap();
    let second = pack_directory(&docs_dir.to_string_lossy(), "docs").unwrap();
    let collision = combine_packs(
        "project://collision",
        &[
            ("x".into(), first.clone()),
            ("x".into(), second.clone()),
            ("x-2".into(), first),
        ],
        "all",
    );
    let paths: Vec<_> = collision
        .documents
        .iter()
        .map(|d| d.path.as_str())
        .collect();
    let unique: HashSet<_> = paths.iter().copied().collect();
    assert_eq!(paths.len(), unique.len());

    let _ = fs::remove_dir_all(&dir);
    let _ = fs::remove_dir_all(&docs_dir);
}

#[test]
fn test_parse_findings_and_demo_fixture() {
    let raw = r#"{"findings":[{"id":"f1","severity":"high","category":"drift","summary":"Docs disagree","explanation":"Values differ","paths":["README.md"],"evidence":["README.md:3"],"confidence":"high"}]}"#;
    let parsed = parse_findings(raw, None).unwrap();
    assert_eq!(parsed[0].paths, vec!["README.md".to_string()]);

    let allowed: HashSet<String> = ["README.md".to_string()].into_iter().collect();
    let outside = r#"{"findings":[{"id":"f1","severity":"high","category":"drift","summary":"s","explanation":"e","paths":["outside.txt"],"evidence":["x"],"confidence":"high"}]}"#;
    let withheld = parse_findings(outside, Some(&allowed)).unwrap();
    assert!(
        withheld.is_empty(),
        "a finding citing an unverifiable path must never reach the report"
    );

    // A model that cites a bare filename for a packed path is resolved when the
    // basename is unambiguous, and withheld when it is not.
    let nested: HashSet<String> = ["src/service.py".to_string(), "other/service.py".to_string()]
        .into_iter()
        .collect();
    let bare = r#"{"findings":[{"id":"f1","severity":"high","category":"drift","summary":"s","explanation":"e","paths":["service.py"],"evidence":["port 8081"],"confidence":"high"}]}"#;
    assert!(
        parse_findings(bare, Some(&nested)).unwrap().is_empty(),
        "an ambiguous basename must not be guessed"
    );
    let unique: HashSet<String> = ["src/service.py".to_string()].into_iter().collect();
    let resolved = parse_findings(bare, Some(&unique)).unwrap();
    assert_eq!(resolved[0].paths, vec!["src/service.py".to_string()]);

    let demo_pack = pack_directory("demo/port-mismatch", "docs").unwrap();
    let demo_findings = fixture_findings(&demo_pack);
    assert_eq!(demo_findings[0].id, "fixture-port-drift");
}

#[test]
fn offline_findings_quote_the_packed_corpus() {
    // The offline demo must never invent an excerpt: every evidence line has to
    // be readable in the cited document of the same pack.
    let dir = temp_dir("fixture-quotes");
    let docs: [(&str, &str); 6] = [
        (
            "support-retention-customer-call-0001.md",
            "Customer statement to verify: the account team quoted a 60-day retention window.",
        ),
        (
            "analytics-retention-audit-evidence-0002.md",
            "Standard event retention is 30 days.",
        ),
        (
            "risk-regional-failover-runbook-0003.md",
            "Exception under review: this runbook still names eu-west-1 as a write promotion target.",
        ),
        (
            "risk-regional-failover-design-review-0004.md",
            "The primary region is us-east-1 with eu-west-1 read replica.",
        ),
        (
            "developer-experience-rate-limits-requirements-0005.md",
            "Compatibility note: an older SDK example uses 12,000 events per request.",
        ),
        (
            "developer-experience-rate-limits-test-plan-0006.md",
            "The normal event limit is 10,000 events per request.",
        ),
    ];
    for (name, body) in docs {
        fs::write(dir.join(name), body).unwrap();
    }
    let pack = pack_directory(dir.to_str().unwrap(), "docs").unwrap();
    let findings = fixture_findings(&pack);
    let ids: Vec<&str> = findings.iter().map(|f| f.id.as_str()).collect();
    assert_eq!(
        ids,
        vec![
            "fixture-atlas-retention",
            "fixture-atlas-failover",
            "fixture-atlas-rate-limit"
        ]
    );
    for finding in &findings {
        assert_eq!(finding.paths.len(), 2, "{} cites two records", finding.id);
        for line in &finding.evidence {
            let (path, quote) = line.split_once(": ").expect("path and quote");
            let source = fs::read_to_string(dir.join(path)).unwrap();
            assert!(
                source.contains(quote),
                "{} quotes text missing from {path}",
                finding.id
            );
        }
    }
}

#[test]
fn test_storage_scans_and_projects_and_comparisons() {
    let dir = temp_dir("storage");
    let pack = pack_directory("demo/port-mismatch", "docs").unwrap();
    let finding = fixture_findings(&pack);
    let store = ScanStore::new(Some(dir.join("scans.sqlite3"))).unwrap();

    let saved = store.save(&pack, &finding, "docs", None).unwrap();
    let loaded = store.latest_for_root(&pack.root, "docs").unwrap().unwrap();
    assert_eq!(loaded.id, saved.id);
    assert_eq!(loaded.findings, finding);
    assert_eq!(store.recent_scans(8).unwrap().len(), 1);

    let comp_f = compare_findings(Some(&finding), &[]);
    assert_eq!(comp_f["resolved"][0]["id"], "fixture-port-drift");
    let comp_d = compare_documents(
        Some(&[json!({"path": "a.txt", "sha256": "old"})]),
        &[
            json!({"path": "a.txt", "sha256": "new"}),
            json!({"path": "b.txt", "sha256": "new"}),
        ],
    );
    assert_eq!(comp_d["added"], json!(["b.txt"]));
    assert_eq!(comp_d["changed"], json!(["a.txt"]));

    let proj = store
        .create_project(
            "Acme",
            "Desc",
            &[ProjectSource {
                id: "".into(),
                label: "".into(),
                mode: "docs".into(),
                path: "demo/port-mismatch".into(),
            }],
        )
        .unwrap();
    assert_eq!(proj.name, "Acme");
    assert_eq!(proj.sources.len(), 1);
    assert!(store.delete_project(proj.id).unwrap());

    let _ = fs::remove_dir_all(&dir);
}

#[tokio::test]
async fn test_router_serves_html_projects_jobs_security_and_browsers() {
    let _guard = ENV_LOCK.lock().await;
    std::env::set_var("CORPUS_ANALYZER", "fixture");
    let dir = temp_dir("router");
    let app = router(make_state(&dir));

    // HTML home page
    let home_resp = app.clone().oneshot(req_get("/")).await.unwrap();
    assert_eq!(home_resp.status(), StatusCode::OK);
    let html = String::from_utf8(
        home_resp
            .into_body()
            .collect()
            .await
            .unwrap()
            .to_bytes()
            .to_vec(),
    )
    .unwrap();
    assert!(html.contains("id=\"home-open\""));
    assert!(html.contains("id=\"home-projects\""));
    assert!(html.contains("id=\"home-ask-form\""));
    assert!(!html.contains("assistant-mode"));
    assert!(html.contains("id=\"home-local-items\""));
    assert!(html.contains("id=\"ask-tab\""));
    assert!(html.contains("id=\"ask-panel\""));
    assert!(!html.contains("A source is a collection of files"));

    // Security middleware blocks untrusted host
    let bad_host = Request::builder()
        .method(Method::GET)
        .uri("/api/recent")
        .header(header::HOST, "evil.example:8787")
        .body(Body::empty())
        .unwrap();
    assert_eq!(
        app.clone().oneshot(bad_host).await.unwrap().status(),
        StatusCode::FORBIDDEN
    );

    // Local directory browse
    let sub = dir.join("notes");
    fs::create_dir_all(&sub).unwrap();
    fs::write(sub.join("a.txt"), "hello 8080\n").unwrap();
    fs::write(sub.join("b.txt"), "hello 8081\n").unwrap();
    let browse = body_json(
        app.clone()
            .oneshot(req_get(&format!("/api/fs/browse?path={}", dir.display())))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(browse["dirs"][0]["name"], "notes");

    // Project create -> preview all -> analyze -> 409 on stale fingerprint -> history & report
    let created = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/projects",
                json!({
                    "name": "DemoProj",
                    "sources": [{"label": "notes", "mode": "docs", "path": sub.to_string_lossy()}]
                }),
            ))
            .await
            .unwrap(),
    )
    .await;
    let pid = created["project"]["id"].as_i64().unwrap();

    let preview = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                &format!("/api/projects/{pid}/preview"),
                json!({"source_id": "all"}),
            ))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(preview["documents"].as_array().unwrap().len(), 2);

    // Stale fingerprint returns 409
    let stale = app
        .clone()
        .oneshot(req_json(
            Method::POST,
            "/api/analyze",
            json!({"path": preview["snapshot"], "mode": "all", "fingerprint": "wrong"}),
        ))
        .await
        .unwrap();
    assert_eq!(stale.status(), StatusCode::CONFLICT);

    // Background job start + poll
    let started = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/analyze/start",
                json!({"path": preview["snapshot"], "mode": "all", "fingerprint": preview["fingerprint"]}),
            ))
            .await
            .unwrap(),
    )
    .await;
    let job_id = started["job_id"].as_str().unwrap().to_string();
    let mut final_job = Value::Null;
    for _ in 0..40 {
        let j = body_json(
            app.clone()
                .oneshot(req_get(&format!("/api/analyze/{job_id}")))
                .await
                .unwrap(),
        )
        .await;
        if j["status"] == "completed" {
            final_job = j;
            break;
        }
        tokio::time::sleep(std::time::Duration::from_millis(20)).await;
    }
    assert_eq!(final_job["status"], "completed");
    let scan_id = final_job["result"]["scan_id"].as_i64().unwrap();

    // History and report work via project:// URI
    let hist = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/history",
                json!({"path": format!("project://{pid}"), "mode": "all"}),
            ))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(hist["history"][0]["id"], scan_id);

    let rep = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/report",
                json!({"path": format!("project://{pid}"), "mode": "all", "scan_id": scan_id}),
            ))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(rep["scan_id"], scan_id);

    // Ask endpoint works in fixture mode with grounded citations and rejects empty/stale requests
    let empty_q = app
        .clone()
        .oneshot(req_json(
            Method::POST,
            "/api/ask",
            json!({"path": format!("project://{pid}"), "mode": "all", "question": "   "}),
        ))
        .await
        .unwrap();
    assert_eq!(empty_q.status(), StatusCode::BAD_REQUEST);

    let ask_bad_fp = app
        .clone()
        .oneshot(req_json(Method::POST, "/api/ask", json!({"path": "demo/port-mismatch", "mode": "docs", "fingerprint": "wrong", "question": "What port?"})))
        .await
        .unwrap();
    assert_eq!(ask_bad_fp.status(), StatusCode::CONFLICT);

    let asked = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/ask",
                json!({
                    "path": "demo/port-mismatch",
                    "mode": "docs",
                    "question": "Which port disagrees?",
                    "history": [{"role": "user", "content": "Hello"}, {"role": "assistant", "content": "Ready."}]
                }),
            ))
            .await
            .unwrap(),
    )
    .await;
    assert!(asked["answer"]
        .as_str()
        .unwrap()
        .contains("Offline fixture response"));
    assert!(!asked["paths"].as_array().unwrap().is_empty());
    assert!(!asked["citations"].as_array().unwrap().is_empty());

    let demo_pack = pack_directory("demo/port-mismatch", "docs").unwrap();
    let (fx_ans, fx_paths, _) = fixture_ask_answer(&demo_pack, "port 8080");
    assert!(fx_ans.contains("Offline fixture response"));
    assert!(!fx_paths.is_empty());

    let allowed: HashSet<String> = ["a.txt".to_string()].into_iter().collect();
    let (ans, paths, cites) = parse_ask_answer(
        r#"{"answer":"Yes","paths":["a.txt","outside.txt"],"citations":["a.txt: ok"]}"#,
        Some(&allowed),
    )
    .unwrap();
    assert_eq!(ans, "Yes");
    assert_eq!(paths, vec!["a.txt".to_string()]);
    assert_eq!(cites, vec!["a.txt: ok".to_string()]);

    let _ = fs::remove_dir_all(&dir);
}

#[tokio::test]
async fn test_oauth_cloud_and_savant_http_mocks() {
    let _guard = ENV_LOCK.lock().await;
    let dir = temp_dir("cloud-mock");
    let state = make_state(&dir);

    // Verify ConnectionStore permissions and corrupt store preservation
    state
        .connections
        .save("github", &json!({"access_token": "gh-tok"}))
        .unwrap();
    state
        .connections
        .save("google", &json!({"access_token": "gg-tok"}))
        .unwrap();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(
            fs::metadata(&state.connections.path)
                .unwrap()
                .permissions()
                .mode()
                & 0o777,
            0o600
        );
    }

    // Verify GitHub App OAuth URL omits write repo scope
    std::env::set_var("CORPUS_GITHUB_CLIENT_ID", "id");
    std::env::set_var("CORPUS_GITHUB_CLIENT_SECRET", "sec");
    let url = authorize_url(find_provider("github").unwrap(), "st").unwrap();
    assert!(!url.contains("scope="));

    // Mock GitHub, Google Drive, and Savant HTTP endpoints locally
    let mock_router = Router::new()
        .route("/user/repos", get(|| async {
            Json(json!([
                {"full_name": "acme/api", "private": false, "default_branch": "main"},
                {"full_name": "acme/docs", "private": true, "default_branch": "main"}
            ]))
        }))
        .route("/repos/acme/api", get(|| async { Json(json!({"default_branch": "main"})) }))
        .route("/repos/acme/api/git/trees/main", get(|| async {
            Json(json!({"tree": [{"type": "blob", "path": "main.py", "mode": "100644", "sha": "s1", "size": 15}]}))
        }))
        .route("/repos/acme/api/git/blobs/s1", get(|| async {
            Json(json!({"content": base64::engine::general_purpose::STANDARD.encode("PORT = 8080\n")}))
        }))
        .route("/repos/acme/docs", get(|| async { Json(json!({"default_branch": "main"})) }))
        .route("/repos/acme/docs/git/trees/main", get(|| async {
            Json(json!({"tree": [{"type": "blob", "path": "README.md", "mode": "100644", "sha": "s2", "size": 15}]}))
        }))
        .route("/repos/acme/docs/git/blobs/s2", get(|| async {
            Json(json!({"content": base64::engine::general_purpose::STANDARD.encode("PORT = 8081\n")}))
        }))
        .route("/drive/v3/files", get(|| async {
            Json(json!({"files": [{"id": "f1", "name": "Specs"}]}))
        }))
        .route("/v1/chat/completions", axum::routing::post(|Json(body): Json<Value>| async move {
            let sys = body["messages"][0]["content"].as_str().unwrap_or("");
            if sys.starts_with("Plan a Corpus") {
                assert_eq!(body["messages"].as_array().unwrap().len(),2);
                if body["messages"][1]["content"]=="What port is configured?"{
                    return Json(json!({"choices":[{"message":{"content":r#"{"action":"ask"}"#}}]}));
                }
                assert_eq!(body["messages"][1]["content"],"Create project Alpha and scan it");
                return Json(json!({"choices":[{"message":{"content":r#"{"action":"create_scan","name":"Alpha","focus":"port drift"}"#}}]}));
            }
            if sys.contains("Answer the user's question") {
                return Json(json!({
                    "model": "subq-savant-1.4",
                    "usage": {"prompt_tokens": 55},
                    "choices": [{
                        "message": {
                            "content": json!({
                                "answer": "acme/api uses 8080 while acme/docs says 8081.",
                                "paths": ["acme/api/main.py", "evil/outside.py"],
                                "citations": ["acme/api/main.py: PORT = 8080"]
                            }).to_string()
                        }
                    }]
                }));
            }
            assert!(body["messages"][1]["content"].as_str().unwrap().contains("Audit focus requested by the user: port drift"));
            Json(json!({
                "model": "subq-savant-1.4",
                "usage": {"prompt_tokens": 42},
                "choices": [{
                    "message": {
                        "content": json!({"findings": [{
                            "id": "sav-1",
                            "severity": "high",
                            "category": "drift",
                            "summary": "Port mismatch",
                            "explanation": "8080 vs 8081",
                            "paths": ["acme/api/main.py", "acme/docs/README.md"],
                            "evidence": ["PORT = 8080"],
                            "confidence": "high"
                        }]}).to_string()
                    }
                }]
            }))
        }));

    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let mock_handle = tokio::spawn(async move {
        axum::serve(listener, mock_router).await.unwrap();
    });

    let base = format!("http://{addr}");
    std::env::set_var("CORPUS_GITHUB_API", &base);
    std::env::set_var("CORPUS_DRIVE_API", &base);
    std::env::set_var("CORPUS_ANALYZER", "");
    std::env::set_var("SUBQ_API_KEY", "test-key");
    std::env::set_var("SUBQ_API_URL", format!("{base}/v1/chat/completions"));

    let app = router(state.clone());
    let plan = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/plan",
                json!({"prompt":"Create project Alpha and scan it"}),
            ))
            .await
            .unwrap(),
    )
    .await;
    let question = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/plan",
                json!({"prompt":"What port is configured?"}),
            ))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(question["action"], "ask");
    assert_eq!(question["sources"], json!([]));
    assert_eq!(plan["action"], "create_scan");
    assert_eq!(plan["focus"], "port drift");
    assert!(state.store.list_projects().unwrap().is_empty());
    assert!(state.store.recent_scans(1).unwrap().is_empty());
    let repos = body_json(
        app.clone()
            .oneshot(req_get("/api/github/repos"))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(repos["repos"].as_array().unwrap().len(), 2);

    let folders = body_json(
        app.clone()
            .oneshot(req_get("/api/drive/folders"))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(folders["folders"][0]["name"], "Specs");

    // Entire GitHub (*) preview + Savant analyze
    let preview = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/cloud/preview",
                json!({"path": "*", "mode": "github"}),
            ))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(preview["root"], "github://*");

    let analyzed = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/analyze",
                json!({"path": preview["snapshot"], "mode": "github","focus":"port drift"}),
            ))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(analyzed["findings"][0]["id"], "sav-1");
    assert_eq!(analyzed["usage"]["prompt_tokens"], 42);
    assert_eq!(analyzed["usage"]["audit_focus"], "port drift");

    let asked = body_json(
        app.clone()
            .oneshot(req_json(
                Method::POST,
                "/api/ask",
                json!({
                    "path": preview["snapshot"],
                    "mode": "github",
                    "question": "Compare the ports across these repos."
                }),
            ))
            .await
            .unwrap(),
    )
    .await;
    assert_eq!(
        asked["answer"],
        "acme/api uses 8080 while acme/docs says 8081."
    );
    assert_eq!(asked["paths"], json!(["acme/api/main.py"]));
    assert_eq!(asked["usage"]["prompt_tokens"], 55);

    // Unreadable connection store returns 503 and preserves bytes
    fs::write(&state.connections.path, "{").unwrap();
    assert_eq!(
        app.clone()
            .oneshot(req_get("/api/connections"))
            .await
            .unwrap()
            .status(),
        StatusCode::SERVICE_UNAVAILABLE
    );
    assert_eq!(fs::read_to_string(&state.connections.path).unwrap(), "{");

    mock_handle.abort();
    let _ = fs::remove_dir_all(&dir);
}
