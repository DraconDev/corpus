"""The distance claim in the README is load-bearing, so pin its arithmetic."""

from pathlib import Path

from scripts.finding_spans import estimate, offsets, span


def test_offsets_follow_sorted_pack_order(tmp_path: Path):
    (tmp_path / "b.md").write_text("x" * 400, encoding="utf-8")
    (tmp_path / "a.md").write_text("x" * 40, encoding="utf-8")
    starts, total = offsets(tmp_path)
    assert starts["a.md"] == 0
    assert starts["b.md"] == estimate("x" * 40) == 10
    assert total == 10 + 100


def test_span_uses_the_widest_cited_pair(tmp_path: Path):
    (tmp_path / "a.md").write_text("x" * 40, encoding="utf-8")
    (tmp_path / "b.md").write_text("x" * 400, encoding="utf-8")
    (tmp_path / "c.md").write_text("x" * 4000, encoding="utf-8")
    starts, _ = offsets(tmp_path)
    low, high, width = span(["a.md", "c.md"], starts)
    assert (low, high) == (0, 110)
    assert width == 110
    # Paths carry a source label when a project packs them; match on basename.
    assert span(["docs-demo/c.md", "docs-demo/b.md"], starts)[2] == 100
    # A single resolved record cannot span anything, and unknown paths are not
    # guessed.
    assert span(["a.md"], starts) is None
    assert span(["missing.md", "a.md"], starts) is None
