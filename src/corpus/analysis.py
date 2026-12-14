"""Savant adapter and validated finding parsing."""

from __future__ import annotations

import json
import os
import ssl
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass

from .packer import PackResult


FOCUS = """
Review only the four settlements listed in 00-review.md. For each, join the named
account through its routing entry to the dated delivery ledger and compare the exact
sample's elapsed seconds with its signed deadline including grace. Do not infer an
individual value from aggregates. Return one high severity finding per proven missed
deadline, using the account name as id. Include the actual and permitted seconds
in the summary. Cite the contract, routing file and ledger by exact path and quote
their relevant lines. If evidence is missing, omit that finding. No other findings.
"""


@dataclass(frozen=True)
class Finding:
    id: str
    severity: str
    category: str
    summary: str
    explanation: str
    paths: tuple[str, ...]
    evidence: tuple[str, ...]
    confidence: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self) | {"paths": list(self.paths), "evidence": list(self.evidence)}


def _json_content(response: dict[str, object]) -> str:
    choices = response.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError("Savant response did not contain choices")
    message = choices[0].get("message") if isinstance(choices[0], dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        raise ValueError("Savant response did not contain text content")
    return content


def parse_findings(content: str, allowed_paths: set[str] | None = None) -> tuple[Finding, ...]:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    payload = json.loads(cleaned)
    raw_findings = payload.get("findings") if isinstance(payload, dict) else None
    if not isinstance(raw_findings, list):
        raise ValueError("Analysis response must contain a findings array")
    findings: list[Finding] = []
    for index, item in enumerate(raw_findings, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Finding {index} is not an object")
        required = ("severity", "category", "summary", "explanation", "paths", "evidence", "confidence")
        if any(key not in item for key in required):
            raise ValueError(f"Finding {index} is missing required fields")
        paths = item["paths"]
        evidence = item["evidence"]
        if not isinstance(paths, list) or not all(isinstance(path, str) for path in paths):
            raise ValueError(f"Finding {index} has invalid paths")
        if not paths:
            raise ValueError(f"Finding {index} must cite at least one path")
        if allowed_paths is not None and any(path not in allowed_paths for path in paths):
            raise ValueError(f"Finding {index} cites a path outside the scanned corpus")
        if not isinstance(evidence, list) or not all(isinstance(line, str) for line in evidence):
            raise ValueError(f"Finding {index} has invalid evidence")
        if not evidence:
            raise ValueError(f"Finding {index} must include evidence")
        findings.append(Finding(
            id=str(item.get("id", f"finding-{index}")),
            severity=str(item["severity"]), category=str(item["category"]),
            summary=str(item["summary"]), explanation=str(item["explanation"]),
            paths=tuple(paths), evidence=tuple(evidence), confidence=str(item["confidence"]),
        ))
    return tuple(findings)


def analyze_with_savant(pack: PackResult, *, usage: dict | None = None, focus: str = "") -> tuple[Finding, ...]:
    if os.environ.get("CORPUS_ANALYZER") == "fixture":
        return fixture_findings(pack)
    api_key = os.environ.get("SUBQ_API_KEY")
    if not api_key:
        raise RuntimeError("SUBQ_API_KEY is not configured")
    endpoint = os.environ.get("SUBQ_API_URL", "https://api.subq.ai/v1/chat/completions")
    model = os.environ.get("SUBQ_MODEL", "subq-savant-1.4")
    instruction = (
        "Return JSON only in this shape: {\"findings\":[{\"id\":\"...\","
        "\"severity\":\"low|medium|high|critical\",\"category\":\"...\","
        "\"summary\":\"...\",\"explanation\":\"...\",\"paths\":[\"...\"],"
        "\"evidence\":[\"short exact excerpts or line references\"],"
        "\"confidence\":\"low|medium|high\"}]}"
    )
    body = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": instruction + focus}, {"role": "user", "content": pack.prompt}],
        "max_tokens": 16000,
    }).encode()
    request = urllib.request.Request(endpoint, data=body, headers={
        "Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
    })
    verify_paths = ssl.get_default_verify_paths()
    cert_candidates = (
        os.environ.get("SSL_CERT_FILE"), verify_paths.openssl_cafile,
        "/etc/ssl/certs/ca-certificates.crt", "/etc/ssl/certs/ca-bundle.crt",
    )
    cert_file = next((candidate for candidate in cert_candidates if candidate and os.path.isfile(candidate)), None)
    ssl_context = ssl.create_default_context(cafile=cert_file) if cert_file else ssl.create_default_context()
    try:
        with urllib.request.urlopen(request, timeout=900, context=ssl_context) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Savant request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Savant request failed: {exc.reason}") from exc
    if usage is not None:
        usage["model"] = payload.get("model") or model
        usage["prompt_tokens"] = (payload.get("usage") or {}).get("prompt_tokens")
    return parse_findings(_json_content(payload), {document.path for document in pack.documents})


def fixture_findings(pack: PackResult) -> tuple[Finding, ...]:
    """Return a deterministic local finding for UI and integration demos."""
    if not pack.documents:
        return ()
    port_documents = {
        document.path: document for document in pack.documents
        if "8080" in document.content or "8081" in document.content
    }
    if any("8080" in document.content for document in port_documents.values()) and any("8081" in document.content for document in port_documents.values()):
        evidence = tuple(
            f"{path}: {next(line.strip() for line in document.content.splitlines() if '8080' in line or '8081' in line)}"
            for path, document in port_documents.items()
        )
        return (Finding(
            id="fixture-port-drift", severity="high", category="contradiction",
            summary="Service port is inconsistent across the corpus",
            explanation="The demo corpus contains both port 8080 and port 8081. A deployment using one value can disagree with its documentation or configuration.",
            paths=tuple(port_documents), evidence=evidence, confidence="high",
        ),)
    document = pack.documents[0]
    first_line = document.content.splitlines()[0][:160] if document.content.splitlines() else "(empty file)"
    return (Finding(
        id="fixture-smoke-1", severity="low", category="demo",
        summary="Fixture analysis completed", explanation="This finding proves the full local scan and report path without making a network request.",
        paths=(document.path,), evidence=(f"{document.path}: {first_line}",), confidence="high",
    ),)
