from pathlib import Path

from scripts.rag_benchmark import run


def test_benchmark_reports_full_and_rag_lanes(tmp_path: Path):
    report = run(tmp_path / "report.md", top_k=3)
    assert report["offline"] is True
    assert {case["case"] for case in report["cases"]} == {"settlement", "hidden", "control"}
    assert all("full" in case and "rag" in case for case in report["cases"])
    assert "Full-context vs deterministic RAG benchmark" in (tmp_path / "report.md").read_text()


def test_benchmark_catches_retrieval_loss(tmp_path: Path):
    report = run(tmp_path / "report.md", top_k=1)
    hidden = next(case for case in report["cases"] if case["case"] == "hidden")
    assert hidden["full"]["recall"] == 1
    assert hidden["rag"]["recall"] < hidden["full"]["recall"]
