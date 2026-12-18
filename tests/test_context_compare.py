"""The 200K-versus-full comparison is quoted in the README, so pin its selection."""

from pathlib import Path

from scripts.context_compare import (
    GROUND_TRUTH,
    bm25_selection,
    load,
    score,
    spread_selection,
    tokens_of,
)


def corpus(tmp_path: Path, count: int = 40) -> Path:
    folder = tmp_path / "corpus"
    folder.mkdir()
    for index in range(count):
        (folder / f"record-{index:03d}.md").write_text(
            f"retention policy record {index}\n" * 40, encoding="utf-8"
        )
    (folder / "record-999.md").write_text(
        "Customer statement: the account team quoted a 60-day retention window. "
        "Standard event retention is 30 days.",
        encoding="utf-8",
    )
    return folder


def test_selections_respect_the_budget(tmp_path: Path):
    folder = corpus(tmp_path)
    docs = load(folder)
    for selection in (
        bm25_selection(docs, "retention policy", 2000),
        spread_selection(docs, 2000),
    ):
        assert selection, "selection must return records"
        assert sum(size for _, _, size in selection) <= 2000
        assert len(selection) < len(docs), "a 200K budget cannot hold the whole corpus"


def test_selection_is_deterministic(tmp_path: Path):
    docs = load(corpus(tmp_path))
    first = [name for name, _, _ in bm25_selection(docs, "retention policy", 2000)]
    second = [name for name, _, _ in bm25_selection(docs, "retention policy", 2000)]
    assert first == second


def test_score_requires_both_sides_of_a_contradiction(tmp_path: Path):
    docs = load(corpus(tmp_path))
    exception = next(name for name, text, _ in docs if GROUND_TRUTH[0][1] in text)

    both = {"findings": [{"severity": "high", "summary": "quote breaks policy",
                          "explanation": "60-day promise against 30 days",
                          "paths": [exception], "evidence": ["Standard event retention is 30 days."]}]}
    assert score(both, {"docs": docs})["both_sides"] == 1

    # Citing the record without ever naming the baseline is not a finding about
    # a contradiction, and must not count.
    one_side = {"findings": [{"severity": "high", "summary": "a quote exists",
                              "explanation": "someone mentioned 60 days",
                              "paths": [exception], "evidence": ["quoted a 60-day retention window"]}]}
    assert score(one_side, {"docs": docs})["both_sides"] == 0


def test_token_estimate_matches_the_app(tmp_path: Path):
    folder = corpus(tmp_path, count=1)
    (folder / "tiny.md").write_text("x" * 400, encoding="utf-8")
    assert tokens_of("x" * 400) == 100
    assert any(name == "tiny.md" for name, _, _ in load(folder))
