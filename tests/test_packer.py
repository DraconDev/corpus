from corpus.packer import pack_directory
from corpus.analysis import fixture_findings, parse_findings
from corpus.analysis import analyze_with_savant
from corpus.storage import ScanStore, compare_documents, compare_findings
from corpus.jobs import JobManager
import time
import zipfile
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def test_pack_directory_is_deterministic_and_ignores_build_outputs(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "junk.js").write_text("junk", encoding="utf-8")
    (tmp_path / ".pytest_cache").mkdir()
    (tmp_path / ".pytest_cache" / "junk.txt").write_text("cache", encoding="utf-8")
    (tmp_path / "pkg.egg-info").mkdir()
    (tmp_path / "pkg.egg-info" / "junk.txt").write_text("metadata", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=x", encoding="utf-8")

    first = pack_directory(tmp_path)
    second = pack_directory(tmp_path)

    assert [doc.path for doc in first.documents] == ["src/main.py"]
    assert first.fingerprint == second.fingerprint
    assert first.token_estimate == second.token_estimate
    assert "node_modules/junk.js" in first.ignored
    assert ".pytest_cache/junk.txt" in first.ignored
    assert "pkg.egg-info/junk.txt" in first.ignored
    assert ".env" in first.ignored


def test_pack_directory_does_not_follow_symlinked_files(tmp_path):
    outside = tmp_path.parent / "outside-secret.txt"
    outside.write_text("private", encoding="utf-8")
    link = tmp_path / "linked.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        return
    result = pack_directory(tmp_path)
    assert result.documents == ()
    assert result.ignored == ("linked.txt",)


def test_pack_directory_rejects_symlinked_root(tmp_path):
    real_root = tmp_path / "real"
    real_root.mkdir()
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(real_root, target_is_directory=True)
    except OSError:
        return
    try:
        pack_directory(alias)
    except ValueError as exc:
        assert "symlink" in str(exc)
    else:
        raise AssertionError("symlinked scan root was accepted")


def test_parse_findings_requires_citations_and_preserves_evidence():
    findings = parse_findings('{"findings":[{"id":"f1","severity":"high","category":"drift",'
                              '"summary":"Docs disagree","explanation":"The values differ",'
                              '"paths":["README.md","config.yaml"],"evidence":["README.md:3"],'
                              '"confidence":"high"}]}')
    assert findings[0].paths == ("README.md", "config.yaml")
    assert findings[0].evidence == ("README.md:3",)
    try:
        parse_findings('{"findings":[{"id":"f1","severity":"high","category":"drift",'
                       '"summary":"Docs disagree","explanation":"The values differ",'
                       '"paths":["outside.txt"],"evidence":["outside.txt:3"],"confidence":"high"}]}', {"README.md"})
    except ValueError as exc:
        assert "outside" in str(exc)
    else:
        raise AssertionError("uncited path was accepted")
    try:
        parse_findings('{"findings":[{"id":"f1","severity":"high","category":"drift",'
                       '"summary":"Docs disagree","explanation":"The values differ",'
                       '"paths":[],"evidence":[],"confidence":"high"}]}')
    except ValueError as exc:
        assert "path" in str(exc)
    else:
        raise AssertionError("empty finding citations were accepted")


def test_scan_store_round_trips_findings_and_classifies_rescans(tmp_path):
    pack = pack_directory(tmp_path)
    finding = parse_findings('{"findings":[{"id":"f1","severity":"high","category":"drift",'
                             '"summary":"Docs disagree","explanation":"The values differ",'
                             '"paths":["README.md"],"evidence":["README.md:3"],"confidence":"high"}]}')[0]
    store = ScanStore(tmp_path / "scans.sqlite3")
    saved = store.save(pack, (finding,), "docs")
    loaded = store.latest_for_root(pack.root, "docs")
    assert loaded is not None
    assert loaded.id == saved.id
    assert loaded.mode == "docs"
    assert loaded.findings == (finding,)
    assert store.history_for_root(pack.root, "docs")[0]["id"] == saved.id
    comparison = compare_findings((finding,), ())
    assert comparison["resolved"][0]["id"] == "f1"
    assert compare_documents(({"path": "a.txt", "sha256": "old"},),
                             ({"path": "a.txt", "sha256": "new"}, {"path": "b.txt", "sha256": "new"})) == {
        "added": ["b.txt"], "removed": [], "changed": ["a.txt"], "unchanged": [],
    }


def test_mail_mode_normalizes_eml_and_deduplicates_message_ids(tmp_path):
    message = "Message-ID: <one@example.test>\nSubject: Status\nFrom: a@example.test\n\n> old reply\nThe body.\n"
    (tmp_path / "one.eml").write_text(message, encoding="utf-8")
    (tmp_path / "copy.eml").write_text(message, encoding="utf-8")
    result = pack_directory(tmp_path, mode="mail")
    assert len(result.documents) == 1
    assert result.documents[0].source_type == "mail"
    assert "Subject: Status" in result.documents[0].content
    assert "old reply" not in result.documents[0].content
    assert result.ignored in (("one.eml",), ("copy.eml",))


def test_docs_mode_ignores_unextractable_pdf_without_touching_source(tmp_path):
    (tmp_path / "empty.pdf").write_bytes(b"not a pdf")
    result = pack_directory(tmp_path, mode="docs")
    assert result.documents == ()
    assert result.ignored == ("empty.pdf",)


def test_docs_mode_extracts_docx_text(tmp_path):
    xml = """<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'><w:body><w:p><w:r><w:t>Exported text</w:t></w:r></w:p></w:body></w:document>"""
    with zipfile.ZipFile(tmp_path / "notes.docx", "w") as archive:
        archive.writestr("word/document.xml", xml)
    result = pack_directory(tmp_path, mode="docs")
    assert result.documents[0].content == "Exported text"
    assert result.documents[0].source_type == "document"


def test_docs_mode_extracts_pptx_slide_text(tmp_path):
    xml = """<p:sld xmlns:p='http://schemas.openxmlformats.org/presentationml/2006/main' xmlns:a='http://schemas.openxmlformats.org/drawingml/2006/main'><p:cSld><a:t>Slide title</a:t></p:cSld></p:sld>"""
    with zipfile.ZipFile(tmp_path / "slides.pptx", "w") as archive:
        archive.writestr("ppt/slides/slide1.xml", xml)
    result = pack_directory(tmp_path, mode="docs")
    assert result.documents[0].content == "Slide title"
    assert result.documents[0].source_type == "document"


def test_docs_mode_extracts_odt_text(tmp_path):
    xml = """<office:document-content xmlns:office='urn:oasis:names:tc:opendocument:xmlns:office:1.0' xmlns:text='urn:oasis:names:tc:opendocument:xmlns:text:1.0'><office:body><office:text><text:p>Open document text</text:p></office:text></office:body></office:document-content>"""
    with zipfile.ZipFile(tmp_path / "notes.odt", "w") as archive:
        archive.writestr("content.xml", xml)
    result = pack_directory(tmp_path, mode="docs")
    assert result.documents[0].content == "Open document text"


def test_docs_mode_extracts_rtf_text(tmp_path):
    (tmp_path / "notes.rtf").write_text(r"{\rtf1\ansi Corpus report\par Second line}", encoding="latin-1")
    result = pack_directory(tmp_path, mode="docs")
    assert result.documents[0].content == "Corpus report\nSecond line"


def test_job_manager_completes_and_can_cancel_queued_work():
    manager = JobManager(lambda job: {"ok": True})
    job = manager.start()
    for _ in range(20):
        if manager.get(job.id).status == "completed":
            break
        time.sleep(0.01)
    assert manager.get(job.id).status == "completed"

    blocked = JobManager(lambda job: (time.sleep(0.2), {"ok": True})[1], max_workers=1)
    running = blocked.start()
    queued = blocked.start()
    blocked.cancel(queued.id)
    for _ in range(20):
        if blocked.get(queued.id).status == "cancelled":
            break
        time.sleep(0.01)
    assert blocked.get(queued.id).status == "cancelled"


def test_fixture_findings_are_cited_to_the_packed_document(tmp_path):
    (tmp_path / "README.md").write_text("First line\n", encoding="utf-8")
    finding = fixture_findings(pack_directory(tmp_path))[0]
    assert finding.paths == ("README.md",)
    assert finding.evidence == ("README.md: First line",)


def test_fixture_finds_demo_port_contradiction():
    findings = fixture_findings(pack_directory("demo/port-mismatch", mode="docs"))
    assert findings[0].id == "fixture-port-drift"
    assert set(findings[0].paths) == {"README.md", "config.yaml", "src/service.py"}


def test_mixed_mode_combines_documents_and_mail_exports(tmp_path):
    (tmp_path / "notes.md").write_text("Decision: keep the export window open.\n", encoding="utf-8")
    (tmp_path / "message.eml").write_text(
        "From: ops@example.test\nTo: team@example.test\nSubject: Export review\n"
        "Message-ID: <mixed-1@example.test>\n\nPlease review the export decision.\n",
        encoding="utf-8",
    )
    pack = pack_directory(tmp_path, mode="mixed")
    assert [document.source_type for document in pack.documents] == ["mail", "document"]
    assert pack.documents[0].path.startswith("message.eml#")
    assert pack.documents[1].path == "notes.md"


def test_savant_adapter_sends_chat_request_and_validates_response(tmp_path, monkeypatch):
    monkeypatch.delenv("CORPUS_ANALYZER", raising=False)
    received: dict[str, object] = {}
    response_content = json.dumps({"findings": [{
        "id": "remote-1", "severity": "medium", "category": "drift",
        "summary": "Mismatch", "explanation": "Values differ", "paths": ["README.md"],
        "evidence": ["README.md:1"], "confidence": "high",
    }]})

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            received["authorization"] = self.headers.get("Authorization")
            length = int(self.headers["Content-Length"])
            received["body"] = json.loads(self.rfile.read(length))
            payload = {"choices": [{"message": {"content": response_content}}]}
            encoded = json.dumps(payload).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("SUBQ_API_KEY", "test-key")
    monkeypatch.setenv("SUBQ_API_URL", f"http://127.0.0.1:{server.server_port}/v1/chat/completions")
    try:
        (tmp_path / "README.md").write_text("one\n", encoding="utf-8")
        findings = analyze_with_savant(pack_directory(tmp_path))
    finally:
        server.shutdown()
        thread.join(timeout=2)
    assert findings[0].id == "remote-1"
    assert received["authorization"] == "Bearer test-key"
    assert received["body"]["model"] == "subq-savant-1.4"


def test_report_preserves_provider_usage_and_legacy_estimates(tmp_path):
    from corpus.storage import ScanStore

    (tmp_path / "notes.md").write_text("Atlas records")
    pack = pack_directory(tmp_path, "docs")
    store = ScanStore(tmp_path / "history.sqlite")
    store.save(pack, (), "docs")
    usage = {"model": "test", "prompt_tokens": 1_800_232}
    saved = store.save(pack, (), "docs", usage=usage)
    current, prior = store.report_pair(pack.root, "docs", saved.id)
    assert current.usage == usage
    assert current.token_estimate == prior.token_estimate == pack.token_estimate
    assert prior.usage is None
    assert store.report_pair(pack.root, "repo", saved.id) is None


def test_mixed_counts_only_excluded_files(tmp_path):
    (tmp_path / "notes.md").write_text("review")
    (tmp_path / "inbox.eml").write_text("Subject: Hello\n\nmessage")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "copy.eml").write_text("Subject: Hidden\n\nexcluded")
    pack = pack_directory(tmp_path, "mixed")
    assert len(pack.documents) == 2
    assert pack.ignored == ("node_modules/copy.eml",)
    assert "excluded" not in pack.prompt
    assert not pack_directory(tmp_path, "mail").prompt.count("excluded")


def test_recent_scans_returns_latest_per_root_and_mode(tmp_path):
    first_dir = tmp_path / "one"
    second_dir = tmp_path / "two"
    first_dir.mkdir()
    second_dir.mkdir()
    (first_dir / "a.txt").write_text("alpha")
    (second_dir / "b.txt").write_text("beta")
    pack_one = pack_directory(first_dir, "docs")
    pack_two = pack_directory(second_dir, "repo")
    finding = fixture_findings(pack_one)[0]

    store = ScanStore(tmp_path / "recent.sqlite3")
    store.save(pack_one, (), "docs")
    latest_one = store.save(pack_one, (finding,), "docs")
    latest_two = store.save(pack_two, (), "repo")

    recent = store.recent_scans()
    assert [(item["id"], item["mode"], item["finding_count"], item["document_count"]) for item in recent] == [
        (latest_two.id, "repo", 0, 1),
        (latest_one.id, "docs", 1, 1),
    ]


def test_combine_packs_prefixes_sources_without_collisions(tmp_path):
    from corpus.packer import combine_packs

    left = tmp_path / "left"
    right = tmp_path / "right"
    left.mkdir()
    right.mkdir()
    (left / "README.md").write_text("left readme")
    (right / "README.md").write_text("right readme")

    combined = combine_packs(
        "project://1",
        [("github-org/repo", pack_directory(left, "repo")), ("drive-specs", pack_directory(right, "docs"))],
    )
    assert combined.root == "project://1"
    assert [doc.path for doc in combined.documents] == [
        "drive-specs/README.md",
        "github-org-repo/README.md",
    ]
    assert "left readme" in combined.prompt and "right readme" in combined.prompt
