# Full-context vs deterministic RAG benchmark

Top-k retrieval: 3

| Case | Full recall | RAG recall | Full FP | RAG FP | Full citation coverage | RAG citation coverage | Full ms | RAG ms | Full tokens | RAG tokens |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| settlement | 1.00 | 0.00 | 0 | 0 | 1.00 | 1.00 | 0.248 | 63.609 | 919665 | 7090 |
| hidden | 1.00 | 0.33 | 0 | 0 | 1.00 | 1.00 | 0.022 | 0.032 | 264 | 73 |
| hidden-paraphrase | 1.00 | 0.67 | 0 | 0 | 1.00 | 1.00 | 0.012 | 0.031 | 264 | 71 |
| control | 1.00 | 1.00 | 0 | 0 | 1.00 | 1.00 | 0.001 | 0.006 | 81 | 24 |

## Interpretation

On this fixture, full-context auditing supports a Corpus advantage for open-ended cross-document discovery: it retains 1.00 recall on the hidden contradiction cases while top-k retrieval loses coverage and uses fewer context tokens. Targeted settlement and no-violation checks are not improved by full context. This does not disprove strong hybrid or agentic RAG systems.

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
      "rag_tokens": 7090,
      "full_latency_ms": 0.248,
      "rag_latency_ms": 63.609,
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
          "retention-conflict"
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
        "recall": 0.3333333333333333,
        "false_positives": 0,
        "citation_precision": 0.0,
        "citation_coverage": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 7,
      "full_tokens": 264,
      "rag_tokens": 73,
      "full_latency_ms": 0.022,
      "rag_latency_ms": 0.032,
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
        ]
      }
    },
    {
      "case": "hidden-paraphrase",
      "full": {
        "ids": [
          "rate-limit-conflict",
          "regional-write-conflict",
          "retention-conflict"
        ],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0,
        "citation_coverage": 1.0
      },
      "rag": {
        "ids": [
          "regional-write-conflict",
          "retention-conflict"
        ],
        "recall": 0.6666666666666666,
        "false_positives": 0,
        "citation_precision": 0.5,
        "citation_coverage": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 7,
      "full_tokens": 264,
      "rag_tokens": 71,
      "full_latency_ms": 0.012,
      "rag_latency_ms": 0.031,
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
      "full_latency_ms": 0.001,
      "rag_latency_ms": 0.006,
      "expected_evidence": {}
    }
  ],
  "limitations": [
    "The lanes use deterministic audit rules rather than an LLM.",
    "This measures retrieval coverage and evidence assembly, not universal model quality."
  ]
}
```
