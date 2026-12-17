# Full-context vs deterministic RAG benchmark

Top-k retrieval: 3

| Case | Full recall | RAG recall | Full tokens | RAG tokens | RAG false positives |
|---|---:|---:|---:|---:|---:|
| settlement | 1.00 | 1.00 | 157 | 82 | 0 |
| hidden | 1.00 | 0.33 | 264 | 73 | 0 |
| control | 1.00 | 1.00 | 81 | 24 | 0 |

## Interpretation

This offline benchmark evaluates retrieval coverage with identical deterministic rules in both lanes. It is evidence for the tested fixture only; it does not disprove strong hybrid or agentic RAG systems.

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
        "citation_precision": 1.0
      },
      "rag": {
        "ids": [
          "Kestrel",
          "Plover",
          "Swift",
          "Tern"
        ],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 3,
      "full_tokens": 157,
      "rag_tokens": 82,
      "latency_ms": 0.126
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
        "citation_precision": 1.0
      },
      "rag": {
        "ids": [
          "regional-write-conflict"
        ],
        "recall": 0.3333333333333333,
        "false_positives": 0,
        "citation_precision": 0.0
      },
      "retrieved_documents": 3,
      "full_documents": 7,
      "full_tokens": 264,
      "rag_tokens": 73,
      "latency_ms": 0.07
    },
    {
      "case": "control",
      "full": {
        "ids": [],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0
      },
      "rag": {
        "ids": [],
        "recall": 1.0,
        "false_positives": 0,
        "citation_precision": 1.0
      },
      "retrieved_documents": 1,
      "full_documents": 1,
      "full_tokens": 81,
      "rag_tokens": 24,
      "latency_ms": 0.014
    }
  ],
  "limitations": [
    "The lanes use deterministic audit rules rather than an LLM.",
    "This measures retrieval coverage and evidence assembly, not universal model quality."
  ]
}
```
