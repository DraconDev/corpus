# Full-context vs deterministic RAG benchmark

Top-k retrieval: 3

| Case | Full recall | RAG recall | Full FP | RAG FP | Full citation precision | RAG citation precision | Full citation coverage | RAG citation coverage | Full ms | RAG ms | Full tokens | RAG tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| settlement | 1.00 | 0.00 | 0 | 0 | 1.00 | 1.00 | 1.00 | 1.00 | 0.332 | 283.871 | 919665 | 226 |
| hidden | 1.00 | 0.25 | 0 | 0 | 1.00 | 0.00 | 1.00 | 1.00 | 0.056 | 0.108 | 338 | 73 |
| low-similarity | 1.00 | 0.00 | 0 | 0 | 1.00 | 1.00 | 1.00 | 1.00 | 0.007 | 0.030 | 222 | 49 |
| hidden-paraphrase | 1.00 | 0.25 | 0 | 0 | 1.00 | 0.00 | 1.00 | 1.00 | 0.018 | 0.091 | 338 | 73 |
| control | 1.00 | 1.00 | 0 | 0 | 1.00 | 1.00 | 1.00 | 1.00 | 0.002 | 0.370 | 81 | 24 |

## Interpretation

The retrieval lane uses BM25 term frequency, inverse document frequency, document-length normalization, and deterministic tie-breaking. On this fixture, full-context auditing supports a Corpus advantage for open-ended cross-document discovery: it retains 1.00 recall on the hidden contradiction cases while top-k retrieval loses coverage and uses fewer context tokens. Targeted settlement and no-violation checks are not improved by full context. This does not disprove strong hybrid or agentic RAG systems.

## Product recommendation

1. Keep full-context Corpus audits for unknown contradictions, terminology drift, and multi-document joins. 2. Add a bounded deterministic or hybrid retrieval path for cheap targeted questions. 3. Benchmark hybrid and agentic retrieval next on the same ground truth before changing production routing.

## Ordered follow-up backlog

1. Add hybrid BM25 plus embeddings with a fixed retrieval budget. 2. Add live-model evaluation with identical prompts and citation validation. 3. Add recurring contradiction monitoring and evidence lineage to saved reports.

## Raw results

```json
{
  "benchmark": "full-context-vs-deterministic-retrieval",
  "top_k": 3,
  "offline": true,
  "cases": [
    {
      "case": "settlement",
      "full": {
        "ids": [
          "Kestrel",
          "Plover",
          "Swift",
          "Tern"
        ],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "rag": {
        "ids": [],
        "recall": 0.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 290,
      "full_tokens": 919665,
      "rag_tokens": 226,
      "full_latency_ms": 0.332,
      "rag_latency_ms": 283.871,
      "expected_evidence": {
        "Kestrel": [
          "routing.md",
          "terms-Kestrel.md"
        ],
        "Plover": [
          "routing.md",
          "terms-Plover.md"
        ],
        "Swift": [
          "routing.md",
          "terms-Swift.md"
        ],
        "Tern": [
          "routing.md",
          "terms-Tern.md"
        ]
      }
    },
    {
      "case": "hidden",
      "full": {
        "ids": [
          "rate-limit-conflict",
          "regional-write-conflict",
          "retention-conflict",
          "three-document-archive"
        ],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "rag": {
        "ids": [
          "regional-write-conflict"
        ],
        "recall": 0.25,
        "false_positives": 0,
        "citation_precision": 0.0,
        "citation_coverage": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 10,
      "full_tokens": 338,
      "rag_tokens": 73,
      "full_latency_ms": 0.056,
      "rag_latency_ms": 0.108,
      "expected_evidence": {
        "retention-conflict": [
          "canonical-policy.md",
          "customer-call.md"
        ],
        "regional-write-conflict": [
          "architecture.md",
          "legacy-runbook.md"
        ],
        "rate-limit-conflict": [
          "canonical-policy.md",
          "sdk-example.md"
        ],
        "three-document-archive": [
          "contract-archive.md",
          "legal-archive.md",
          "owner-archive.md"
        ]
      }
    },
    {
      "case": "low-similarity",
      "full": {
        "ids": [
          "low-similarity-vault"
        ],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "rag": {
        "ids": [],
        "recall": 0.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 7,
      "full_tokens": 222,
      "rag_tokens": 49,
      "full_latency_ms": 0.007,
      "rag_latency_ms": 0.03,
      "expected_evidence": {
        "low-similarity-vault": [
          "vault-memo.md",
          "vault-policy.md"
        ]
      }
    },
    {
      "case": "hidden-paraphrase",
      "full": {
        "ids": [
          "rate-limit-conflict",
          "regional-write-conflict",
          "retention-conflict",
          "three-document-archive"
        ],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "rag": {
        "ids": [
          "regional-write-conflict"
        ],
        "recall": 0.25,
        "false_positives": 0,
        "citation_precision": 0.0,
        "citation_coverage": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 10,
      "full_tokens": 338,
      "rag_tokens": 73,
      "full_latency_ms": 0.018,
      "rag_latency_ms": 0.091,
      "expected_evidence": {
        "retention-conflict": [
          "canonical-policy.md",
          "customer-call.md"
        ],
        "regional-write-conflict": [
          "architecture.md",
          "legacy-runbook.md"
        ],
        "rate-limit-conflict": [
          "canonical-policy.md",
          "sdk-example.md"
        ],
        "three-document-archive": [
          "contract-archive.md",
          "legal-archive.md",
          "owner-archive.md"
        ]
      }
    },
    {
      "case": "control",
      "full": {
        "ids": [],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "rag": {
        "ids": [],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "retrieved_documents": 1,
      "full_documents": 1,
      "full_tokens": 81,
      "rag_tokens": 24,
      "full_latency_ms": 0.002,
      "rag_latency_ms": 0.37,
      "expected_evidence": {}
    }
  ],
  "limitations": [
    "The lanes use deterministic audit rules rather than an LLM.",
    "This measures retrieval coverage and evidence assembly, not universal model quality."
  ]
}
```
