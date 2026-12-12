from corpus.packer import pack_directory
from corpus.analysis import parse_findings


def test_pack_directory_is_deterministic_and_ignores_build_outputs(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('ok')\n", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "junk.js").write_text("junk", encoding="utf-8")
    (tmp_path / ".env").write_text("SECRET=x", encoding="utf-8")

    first = pack_directory(tmp_path)
    second = pack_directory(tmp_path)

    assert [doc.path for doc in first.documents] == ["src/main.py"]
    assert first.fingerprint == second.fingerprint
    assert first.token_estimate == second.token_estimate
    assert "node_modules/junk.js" in first.ignored
    assert ".env" in first.ignored


def test_parse_findings_requires_citations_and_preserves_evidence():
    findings = parse_findings('{"findings":[{"id":"f1","severity":"high","category":"drift",'
                              '"summary":"Docs disagree","explanation":"The values differ",'
                              '"paths":["README.md","config.yaml"],"evidence":["README.md:3"],'
                              '"confidence":"high"}]}')
    assert findings[0].paths == ("README.md", "config.yaml")
    assert findings[0].evidence == ("README.md:3",)
