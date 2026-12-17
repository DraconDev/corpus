from pathlib import Path

from scripts.rag_benchmark import bm25_score, run, validate_citations


def test_benchmark_reports_full_and_rag_lanes(tmp_path: Path):
    report = run(tmp_path / "report.md", top_k=3)
    assert report["offline"] is True
    assert {case["case"] for case in report["cases"]} == {"settlement", "hidden", "hidden-paraphrase", "low-similarity", "control"}
    assert all("full" in case and "rag" in case and "full_latency_ms" in case and "rag_latency_ms" in case for case in report["cases"])
    text = (tmp_path / "report.md").read_text()
    assert "Full-context vs deterministic RAG benchmark" in text
    assert "Product recommendation" in text and "Ordered follow-up backlog" in text


def test_bm25_uses_term_frequency_idf_and_length_normalization():
    query = {"policy"}
    short = bm25_score(query, ["policy", "policy"], {"policy": 2}, 3, 4)
    long = bm25_score(query, ["policy"] + ["noise"] * 20, {"policy": 2}, 3, 4)
    rare = bm25_score({"rare"}, ["rare"], {"rare": 1}, 3, 4)
    common = bm25_score({"common"}, ["common"], {"common": 3}, 3, 4)
    assert short > long
    assert rare > common


def test_citation_gate_accepts_expected_and_rejects_invented():
    finding = {"id": "x", "paths": ["known.md", "evidence.md"], "evidence": ["exact source line"]}
    assert validate_citations([finding], {"known.md", "evidence.md"}, {"x": ("known.md", "evidence.md")})
    assert not validate_citations([{"id": "x", "paths": ["invented.md"], "evidence": ["made up"]}], {"known.md"}, {"x": ("known.md",)})


def test_benchmark_catches_retrieval_loss(tmp_path: Path):
    report = run(tmp_path / "report.md", top_k=1)
    hidden = next(case for case in report["cases"] if case["case"] == "hidden")
    assert hidden["full"]["recall"] == 1
    assert hidden["rag"]["recall"] < hidden["full"]["recall"]
    assert hidden["full"]["citation_coverage"] == 1
    low = next(case for case in report["cases"] if case["case"] == "low-similarity")
    assert low["full"]["recall"] == 1 and low["rag"]["recall"] < 1
