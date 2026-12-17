# Full-context vs deterministic RAG benchmark

Top-k retrieval: 3

| Case | Full recall | RAG recall | Full tokens | RAG tokens | RAG false positives |
|---|---:|---:|---:|---:|---:|
| settlement | 1.00 | 1.00 | 371 | 84 | 0 |
| hidden | 0.67 | 0.00 | 371 | 73 | 0 |
| control | 0.00 | 0.00 | 371 | 77 | 1 |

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
          "Tern",
          "rate-limit-conflict",
          "retention-conflict"
        ],
        "recall": 1.0,
        "false_positives": 2,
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
        "citation_precision": 0.0
      },
      "retrieved_documents": 3,
      "full_documents": 10,
      "full_tokens": 371,
      "rag_tokens": 84,
      "latency_ms": 0.229
    },
    {
      "case": "hidden",
      "full": {
        "ids": [
          "rate-limit-conflict",
          "retention-conflict"
        ],
        "recall": 0.6666666666666666,
        "false_positives": 0,
        "citation_precision": 1.0
      },
      "rag": {
        "ids": [],
        "recall": 0.0,
        "false_positives": 0,
        "citation_precision": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 10,
      "full_tokens": 371,
      "rag_tokens": 73,
      "latency_ms": 0.07
    },
    {
      "case": "control",
      "full": {
        "ids": [
          "rate-limit-conflict",
          "retention-conflict"
        ],
        "recall": 0.0,
        "false_positives": 2,
        "citation_precision": 1.0
      },
      "rag": {
        "ids": [
          "retention-conflict"
        ],
        "recall": 0.0,
        "false_positives": 1,
        "citation_precision": 1.0
      },
      "retrieved_documents": 3,
      "full_documents": 10,
      "full_tokens": 371,
      "rag_tokens": 77,
      "latency_ms": 0.064
    }
  ],
  "limitations": [
    "The lanes use deterministic audit rules rather than an LLM.",
    "This measures retrieval coverage and evidence assembly, not universal model quality."
  ]
}
```
