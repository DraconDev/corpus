//! Browser regression check using the real router with a temporary fixture store.
use axum::{
    body::Body,
    extract::Request,
    middleware::{self, Next},
    response::Response,
};
use corpus::{
    oauth::ConnectionStore,
    server::{router, AppState},
    storage::ScanStore,
};
use std::fs;

async fn instrument(request: Request, next: Next) -> Response {
    let index = request.uri().path() == "/";
    let response = next.run(request).await;
    if !index {
        return response;
    }
    let bytes = axum::body::to_bytes(response.into_body(), 1_000_000)
        .await
        .unwrap();
    let html = std::str::from_utf8(&bytes).unwrap().replace(
        "</script>",
        &format!("\n{}\n</script>", include_str!("workspace.js")),
    );
    Response::builder()
        .header("content-type", "text/html; charset=utf-8")
        .body(Body::from(html))
        .unwrap()
}

#[tokio::test]
#[ignore = "requires Chromium"]
async fn unified_workspace() {
    std::env::set_var("CORPUS_ANALYZER", "fixture");
    let dir = std::env::temp_dir().join(format!("corpus-browser-{}", rand::random::<u64>()));
    fs::create_dir(&dir).unwrap();
    let state = AppState::new(
        ScanStore::new(Some(dir.join("test.sqlite"))).unwrap(),
        ConnectionStore::new(Some(dir.join("connections.json"))),
    )
    .unwrap();
    let app = router(state).layer(middleware::from_fn(instrument));
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let url = format!("http://{}/", listener.local_addr().unwrap());
    let server = tokio::spawn(async move { axum::serve(listener, app).await.unwrap() });
    let result = tokio::time::timeout(
        std::time::Duration::from_secs(45),
        tokio::process::Command::new("chromium")
            .args([
                "--headless",
                "--disable-gpu",
                "--disable-background-networking",
                "--virtual-time-budget=26000",
                "--dump-dom",
            ])
            .arg(format!("--user-data-dir={}", dir.join("profile").display()))
            .arg(url)
            .kill_on_drop(true)
            .output(),
    )
    .await;
    server.abort();
    let _ = fs::remove_dir_all(dir);
    let output = result.unwrap().unwrap();
    let dom = String::from_utf8_lossy(&output.stdout);
    let title = dom
        .split("<title>")
        .nth(1)
        .unwrap_or_default()
        .split("</title>")
        .next()
        .unwrap_or_default();
    assert_eq!(
        title,
        "PASSED",
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
}
