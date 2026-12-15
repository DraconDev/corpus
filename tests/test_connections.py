import base64
import json
from urllib.parse import urlsplit, parse_qs

import pytest
from fastapi.testclient import TestClient

from corpus import app, cloud, oauth
from corpus.storage import ScanStore

HEADERS = {"X-Corpus": "workspace"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "connections", oauth.ConnectionStore(tmp_path / "tokens.json"))
    monkeypatch.setattr(app, "store", ScanStore(tmp_path / "history.sqlite"))
    monkeypatch.setenv("CORPUS_ANALYZER", "fixture")
    monkeypatch.setenv("CORPUS_PUBLIC_URL", "https://localhost")
    for provider in oauth.PROVIDERS:
        monkeypatch.setenv(provider.client_id_env, "test-id")
        monkeypatch.setenv(provider.client_secret_env, "test-secret")
    return TestClient(app.app, base_url="http://127.0.0.1", headers=HEADERS)


@pytest.mark.parametrize("provider", oauth.PROVIDER_MAP)
def test_login(client, monkeypatch, provider):
    config = oauth.PROVIDER_MAP[provider]
    start = client.post(f"/api/connections/{provider}/start").json()
    query = parse_qs(urlsplit(start["authorize_url"]).query)
    assert "test-secret" not in str(start)
    assert query["redirect_uri"] == [oauth.redirect_uri(provider)]
    assert "repo" not in query.get("scope", [""])[0].split()
    url = f"/oauth/{provider}/callback?code=example&state=" + query["state"][0]
    assert TestClient(app.app, base_url="http://127.0.0.1").get(url).status_code == 400
    monkeypatch.setattr(oauth, "fetch", lambda request: json.dumps({
        "access_token": "private-value", "scope": " ".join(config.scopes), "expires_in": 3600}))
    assert client.get(url, follow_redirects=False).headers["location"] == "/?connection=connected"
    assert client.get(url).status_code == 400
    assert app.connections.token(provider) == "private-value"
    assert "private-value" not in client.get("/api/connections").text
    assert app.connections.path.stat().st_mode & 0o777 == 0o600
    assert client.post(f"/api/connections/{provider}/disconnect").is_success
    with pytest.raises(ValueError):
        app.connections.token(provider)


def test_cancel(client):
    start = client.post("/api/connections/github/start").json()
    state = parse_qs(urlsplit(start["authorize_url"]).query)["state"][0]
    url = "/oauth/github/callback?error=access_denied&state=" + state
    assert client.get(url, follow_redirects=False).headers["location"] == "/?connection=cancelled"
    assert client.get(url).status_code == 400


@pytest.mark.parametrize("mode,path", [("github", "test/repo"), ("drive", "abc"), ("gmail", "subject:test")])
def test_preview_and_analyze_snapshot(client, monkeypatch, mode, path):
    provider = cloud.PROVIDERS[mode]
    app.connections.save(provider, {"access_token": "private-value"})

    def fake(request):
        assert request.get_header("Authorization") == "Bearer private-value"
        url = urlsplit(request.full_url).path
        return {
            "/repos/test/repo": b'{"default_branch":"main"}',
            "/repos/test/repo/git/trees/main": b'{"tree":[{"type":"blob","path":"a.txt","mode":"100644","sha":"abc"}]}',
            "/repos/test/repo/git/blobs/abc": json.dumps({"content": base64.b64encode(b"example").decode()}),
            "/drive/v3/files": b'{"files":[{"id":"123","name":"abc","mimeType":"application/vnd.google-apps.document"}]}',
            "/drive/v3/files/123/export": b"example",
            "/gmail/v1/users/me/messages": b'{"messages":[{"id":"msg"}]}',
            "/gmail/v1/users/me/messages/msg": json.dumps({"raw": base64.urlsafe_b64encode(b"Subject: test\n\nexample").decode()}),
        }[url]

    monkeypatch.setattr(cloud, "fetch", fake)
    preview = client.post("/api/cloud/preview", json={"path": path, "mode": mode}).json()
    assert "example" in preview["documents"][0]["content"]
    monkeypatch.setattr(cloud, "fetch", lambda request: pytest.fail("Unexpected second request"))
    query = {"path": preview["snapshot"], "mode": mode}
    result = client.post("/api/analyze", json=query).json()
    assert result["fingerprint"] == preview["fingerprint"]
    assert client.post("/api/report", json=query | {"scan_id": result["scan_id"]}).json() == result
    client.post(f"/api/connections/{provider}/disconnect")
    assert client.post("/api/analyze", json=query).status_code == 400


def test_local_preview_excludes_token_store(tmp_path, monkeypatch):
    from corpus.packer import pack_directory

    monkeypatch.setenv("CORPUS_CONNECTIONS", str(tmp_path / "credentials-store.json"))
    oauth.ConnectionStore().save("github", {"access_token": "private-value"})
    assert "private-value" not in pack_directory(tmp_path, "mixed").prompt


def test_github_app_uses_installation_permissions(client):
    url = client.post("/api/connections/github/start").json()["authorize_url"]
    assert "scope" not in parse_qs(urlsplit(url).query)


@pytest.mark.parametrize("raw", ["{", "[]", '{"github":null}'])
def test_unreadable_connections_are_preserved(client, raw):
    app.connections.path.write_text(raw)
    assert client.get("/api/connections").status_code == 503
    assert client.post("/api/connections/github/disconnect").status_code == 503
    assert app.connections.path.read_text() == raw


@pytest.mark.parametrize("route", ["/api/analyze", "/api/analyze/start"])
def test_local_input_change_requires_preview(client, tmp_path, route, monkeypatch):
    root = tmp_path / "notes"
    root.mkdir()
    note = root / "note.txt"
    note.write_text("reviewed")
    source = {"path": str(root), "mode": "mixed"}
    preview = client.post("/api/preview", json=source).json()
    note.write_text("new content")
    monkeypatch.setattr(app, "audit", lambda pack: pytest.fail("Unexpected analysis"))
    assert client.post(route, json=source | {"fingerprint": preview["fingerprint"]}).status_code == 409


def test_home_view_and_recent_scans_endpoint(client, tmp_path):
    html = client.get("/").text
    assert 'id="home-open"' in html
    assert 'id="home-nav"' not in html
    assert 'id="home-view"' in html
    assert 'id="home-hooks"' in html
    assert 'id="home-recent"' in html

    root = tmp_path / "sample"
    root.mkdir()
    (root / "notes.txt").write_text("alpha")
    analyzed = client.post("/api/analyze", json={"path": str(root), "mode": "docs"}).json()
    recent = client.get("/api/recent").json()["scans"]
    assert len(recent) == 1
    assert recent[0]["id"] == analyzed["scan_id"]
    assert recent[0]["finding_count"] == len(analyzed["findings"])
    assert "A source is a collection of files" not in html
    assert 'id="brand-sub"' not in html
    assert 'id="home-projects"' in html


def test_project_combines_github_drive_gmail_and_local_in_all_mode(client, tmp_path, monkeypatch):
    app.connections.save("github", {"access_token": "gh-token"})
    app.connections.save("google", {"access_token": "google-token"})

    def fake_cloud(request):
        url = urlsplit(request.full_url).path
        return {
            "/user/repos": json.dumps([{"full_name": "acme/web", "private": False, "default_branch": "main"}]).encode(),
            "/repos/acme/web": b'{"default_branch":"main"}',
            "/repos/acme/web/git/trees/main": b'{"tree":[{"type":"blob","path":"app.py","mode":"100644","sha":"abc"}]}',
            "/repos/acme/web/git/blobs/abc": json.dumps({"content": base64.b64encode(b"PORT = 8080\n").decode()}).encode(),
            "/drive/v3/files": b'{"files":[{"id":"123","name":"spec","mimeType":"application/vnd.google-apps.document"}]}',
            "/drive/v3/files/123/export": b"Use port 9090\n",
            "/gmail/v1/users/me/messages": b'{"messages":[{"id":"msg1"}]}',
            "/gmail/v1/users/me/messages/msg1": json.dumps({"raw": base64.urlsafe_b64encode(b"Subject: Port\n\nShip 8080").decode()}).encode(),
        }[url]

    monkeypatch.setattr(cloud, "fetch", fake_cloud)
    repos = client.get("/api/github/repos").json()["repos"]
    assert repos[0]["full_name"] == "acme/web"

    local_dir = tmp_path / "notes"
    local_dir.mkdir()
    (local_dir / "README.md").write_text("Runs on 8080")

    created = client.post("/api/projects", json={
        "name": "Acme Launch",
        "description": "Code, Drive, Gmail, and notes",
        "sources": [
            {"label": "acme/web", "mode": "github", "path": "acme/web"},
            {"label": "Specs", "mode": "drive", "path": "folder-1"},
            {"label": "Ops mail", "mode": "gmail", "path": "subject:Port"},
            {"label": "Local notes", "mode": "docs", "path": str(local_dir)},
        ],
    }).json()["project"]

    preview = client.post(f"/api/projects/{created['id']}/preview", json={"source_id": "all"}).json()
    paths = [doc["path"] for doc in preview["documents"]]
    assert len(paths) == 4
    assert any(p.startswith("github-acme-web/") for p in paths)
    assert any(p.startswith("drive-Specs/") for p in paths)
    assert any(p.startswith("gmail-Ops-mail/") for p in paths)
    assert any(p.startswith("docs-Local-notes/") for p in paths)

    analyzed = client.post("/api/analyze", json={"path": preview["snapshot"], "mode": "all"}).json()
    assert analyzed["scan_id"]
    listed = client.get("/api/projects").json()["projects"]
    assert listed[0]["last_scan"]["id"] == analyzed["scan_id"]
    assert client.post("/api/history", json={"path": f"project://{created['id']}", "mode": "all"}).json()["history"][0]["id"] == analyzed["scan_id"]
    assert client.delete(f"/api/projects/{created['id']}").json()["deleted"] is True


def test_source_browsers_list_local_dirs_and_drive_folders(client, tmp_path, monkeypatch):
    sub = tmp_path / "docs-folder"
    sub.mkdir()
    (tmp_path / ".hidden-dir").mkdir()
    browsed = client.get("/api/fs/browse", params={"path": str(tmp_path)}).json()
    assert [d["name"] for d in browsed["dirs"]] == ["docs-folder"]

    app.connections.save("google", {"access_token": "google-token"})
    monkeypatch.setattr(
        cloud,
        "fetch",
        lambda req: b'{"files":[{"id":"folder-99","name":"Product Specs"}]}',
    )
    folders = client.get("/api/drive/folders").json()["folders"]
    assert folders == [{"id": "folder-99", "name": "Product Specs"}]


def test_github_all_star_packs_multiple_repos_within_context_budget(client, monkeypatch):
    app.connections.save("github", {"access_token": "gh-token"})

    def fake_cloud(request):
        url = urlsplit(request.full_url).path
        return {
            "/user/repos": json.dumps([
                {"full_name": "acme/api", "private": False, "default_branch": "main"},
                {"full_name": "acme/docs", "private": True, "default_branch": "main"},
            ]).encode(),
            "/repos/acme/api": b'{"default_branch":"main"}',
            "/repos/acme/api/git/trees/main": b'{"tree":[{"type":"blob","path":"main.py","mode":"100644","sha":"sha1","size":20}]}',
            "/repos/acme/api/git/blobs/sha1": json.dumps({"content": base64.b64encode(b"print('api')\n").decode()}).encode(),
            "/repos/acme/docs": b'{"default_branch":"main"}',
            "/repos/acme/docs/git/trees/main": b'{"tree":[{"type":"blob","path":"README.md","mode":"100644","sha":"sha2","size":20},{"type":"blob","path":"huge.txt","mode":"100644","sha":"sha3","size":900000}]}',
            "/repos/acme/docs/git/blobs/sha2": json.dumps({"content": base64.b64encode(b"# Docs\n").decode()}).encode(),
        }[url]

    monkeypatch.setattr(cloud, "fetch", fake_cloud)
    preview = client.post("/api/cloud/preview", json={"path": "*", "mode": "github"}).json()
    assert preview["root"] == "github://*"
    assert [doc["path"] for doc in preview["documents"]] == [
        "acme/api/main.py",
        "acme/docs/README.md",
    ]
    assert any("acme/docs/huge.txt" in item for item in preview["ignored"])

    # Also verify context-budget cap stops cleanly instead of failing
    monkeypatch.setattr(cloud, "GITHUB_CONTEXT_BYTES", 15)
    capped = client.post("/api/cloud/preview", json={"path": "*", "mode": "github"}).json()
    assert [doc["path"] for doc in capped["documents"]] == ["acme/api/main.py"]
    assert any("context budget" in item for item in capped["ignored"])
