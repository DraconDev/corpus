#!/usr/bin/env python3
"""Does a 200K-window model look things up, or does it just assert absence?

The single-shot comparison in `context_compare.py` gave a 200K lane a fixed
selection and no way to ask for more, so its "no record states a different
value" answer measured the selection, not the model's curiosity. This script
gives the model a search tool over the same corpus and counts what it does with
it: which queries it writes, and whether it finds the record.

    python3 scripts/lookup_experiment.py --rounds 4

It calls the provider. Each round is small (a question, the standing answer
so far, and the search results), so the whole run costs cents.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

MODEL = "subq-savant-1.4"
ENDPOINT = "https://api.subq.ai/v1/chat/completions"
SYSTEM = """You audit a document corpus. You cannot see the documents directly.
Reply with JSON only, in one of these shapes:
{"action":"search","query":"words to search for"}
{"action":"answer","answer":"what you conclude","citations":["file.md"]}
Search matches literal text anywhere in the corpus and returns matching lines.
Search before you answer. If the corpus does not contain something, say so."""


def key() -> str:
    value = os.getenv("SUBQ_API_KEY", "").strip()
    if value:
        return value
    path = Path.home() / ".config/subq/key"
    if not path.exists():
        raise SystemExit("no SUBQ_API_KEY and no ~/.config/subq/key")
    return path.read_text().strip()


def call(messages: list[dict], token: str) -> dict:
    body = json.dumps({"model": MODEL, "messages": messages, "max_tokens": 2000,
                       "reasoning_effort": "low", "temperature": 1}).encode()
    request = urllib.request.Request(ENDPOINT, data=body, headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + token})
    with urllib.request.urlopen(request, timeout=300) as response:
        payload = json.load(response)
    content = payload["choices"][0]["message"].get("content")
    if not content:
        raise SystemExit("empty response from the provider")
    return parse_reply(content)


def parse_reply(content: str) -> dict:
    """Read one JSON object out of a reply that may add prose or extra objects."""
    decoder = json.JSONDecoder()
    for index, char in enumerate(content):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(content[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict) and "action" in value:
            return value
        if isinstance(value, dict) and "answer" in value:
            return {"action": "answer", **value}
    raise SystemExit(f"no JSON action in reply: {content[:160]!r}")


def search(docs: list[tuple[str, str]], query: str, limit: int = 12) -> str:
    """Literal search that returns distinct matching lines.

    Deduplicating by line text matters: thousands of records share the same
    boilerplate sentence, so a first-match-per-file search fills its budget with
    copies of one baseline line and hides the exception that disagrees with it.
    """
    terms = [t for t in re.findall(r"[A-Za-z0-9][A-Za-z0-9\-]+", query.lower()) if len(t) > 2]
    if not terms:
        return "no usable search terms"
    seen: set[str] = set()
    hits: list[str] = []
    # Walk with a stride so a match late in the corpus is not starved by the
    # alphabet: retrieval bias is the failure mode under test, not a bug to
    # bake into the tool.
    stride = max(1, len(docs) // 40)
    ordered = docs[::stride] + [d for index, d in enumerate(docs) if index % stride == 0]
    for name, text in ordered:
        for line in text.splitlines():
            low = line.lower()
            if not any(term in low for term in terms):
                continue
            body = line.strip()[:220]
            if body in seen:
                break
            seen.add(body)
            hits.append(f"{name}: {body}")
            break
        if len(hits) >= limit:
            break
    return "\n".join(hits) if hits else "no matches anywhere in the corpus"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path("demo/atlas-work-graph"))
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--out", type=Path, default=Path("evidence/lookup-experiment.json"))
    args = parser.parse_args()
    docs = [(p.name, p.read_text(encoding="utf-8", errors="ignore"))
            for p in sorted(args.folder.glob("*.md"))]
    token = key()
    questions = {
        "failover": "Which record names eu-west-1 as a write promotion target, and does that conflict with the platform baseline?",
        "rate-limit": "What is the maximum number of events per request? Report any record that states a different value.",
    }
    results = {}
    for name, question in questions.items():
        messages = [{"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"{question}\nThe corpus has {len(docs)} records."}]
        log = []
        for round_index in range(args.rounds + 1):
            if round_index == args.rounds:
                messages.append({"role": "user", "content":
                                 "No searches left. Answer from what you have, and say what you could not check."})
            reply = call(messages, token)
            action = reply.get("action")
            log.append({"round": round_index + 1, "reply": reply})
            if action != "search":
                break
            query = str(reply.get("query", ""))
            found = search(docs, query)
            log[-1]["results"] = found
            messages.append({"role": "assistant", "content": json.dumps(reply)})
            messages.append({"role": "user", "content": f"Search results for {query!r}:\n{found}"})
        results[name] = {
            "question": question,
            "searches": [entry["reply"].get("query") for entry in log if entry["reply"].get("action") == "search"],
            "answer": next((entry["reply"] for entry in log if entry["reply"].get("action") != "search"), None),
            "log": log,
        }
        print(f"== {name}")
        print("  searches:", results[name]["searches"])
        answer = results[name]["answer"] or {}
        print("  answer:", str(answer.get("answer", ""))[:240])
        print("  citations:", answer.get("citations"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
