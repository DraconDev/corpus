from pathlib import Path

from scripts.context_limit_benchmark import LIMITS, offline_results, preflight


def test_context_conditions_are_stable_and_replayable():
    result = offline_results()
    assert result["conditions"] == [100_000, 500_000, 1_000_000, 2_000_000, 4_000_000, "uncapped"]
    assert len(result["rows"]) == 30
    fingerprints = {row["fixture_fingerprint"] for row in result["rows"]}
    assert len(fingerprints) == len(LIMITS)
    assert all(row["lane"] == "bm25" for row in result["rows"])


def test_live_preflight_refuses_without_key(monkeypatch):
    monkeypatch.delenv("SUBQ_API_KEY", raising=False)
    status = preflight()
    assert status["ready"] is False
    assert "not configured" in status["reason"]
