"""Offline evidence scoring. Only documents actually sent can support a claim."""
from __future__ import annotations

import json
from pathlib import Path

from .context_fixture import MODEL, Docs, Truth


def ratio(a: int, b: int) -> float | None:
    return round(a / b, 4) if b else None


def score(found: list[dict], docs: Docs, truth: Truth) -> dict:
    if not isinstance(found, list):
        raise ValueError('Expected findings array')
    positives = {k for k, v in truth.items() if v['actual'] > v['allowed']}
    hits: set[str] = set()
    supported: set[str] = set()
    claims = []
    correct = total = 0
    for item in found:
        name = item['subject']
        case = truth.get(name, {})
        expected = case.get('evidence', {})
        valid = set()
        citations = item['citations']
        if not isinstance(citations, list):
            raise ValueError('Expected citation array')
        for citation in citations:
            path, quote = citation['path'], citation['quote']
            total += 1
            if path in docs and path in expected and expected[path] == quote and quote in docs[path].splitlines():
                valid.add(path)
                correct += 1
        match = name in positives and name not in hits and all(
            type(item[k]) is int and item[k] == case[k] for k in ('actual', 'allowed'))
        verified = match and valid == set(expected) and len(valid) == len(citations)
        if match:
            hits.add(name)
        if verified:
            supported.add(name)
        claims.append(dict(subject=name, matched=match, verified=verified, citations=citations))
    return dict(recall=ratio(len(hits), len(positives)), precision=ratio(len(hits), len(found)),
                false_positives=len(found)-len(hits), citation_precision=ratio(correct, total),
                citation_coverage=ratio(len(supported), len(found)), verified_recall=ratio(len(supported), len(positives)),
                verified=sorted(supported), claims=claims)


def analyse(row: dict, docs: Docs, truth: Truth, response: tuple | None, rates: list[float]) -> dict:
    selected = {p: docs[p] for p in row['paths']}
    data = {k: v for k, v in row.items() if k != 'paths'}
    data.update(status='not run', documents=len(selected), model=MODEL)
    if response:
        meta, raw = response
        data.update(seconds=meta['seconds'], http=meta['status'], status='request failed')
        if meta['status'] == 200:
            try:
                payload = json.loads(raw)
                usage = payload.get('usage') or {}
                data.update(input_tokens=usage.get('prompt_tokens'), output_tokens=usage.get('completion_tokens'),
                            returned_model=payload.get('model'))
                if all(type(data[k]) is int for k in ('input_tokens', 'output_tokens')):
                    data['cost_usd'] = (data['input_tokens']*rates[0]+data['output_tokens']*rates[1])/1e6
                choice = payload['choices'][0]
                data['finish'] = choice.get('finish_reason')
                if data['returned_model'] != MODEL:
                    data['status'] = 'unverified model'
                elif data['finish'] != 'stop':
                    data['status'] = 'incomplete output'
                else:
                    items = json.loads(choice['message']['content'])['findings']
                    data.update(score(items, selected, truth), status='ok')
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                data['status'] = 'invalid response'
    positions = {p: round(i/max(1, len(selected)-1), 4) for i, p in enumerate(selected)}
    cases = {}
    for name, case in truth.items():
        paths = case['evidence']
        visible = all(p in selected for p in paths)
        passed = None
        if data['status'] == 'ok':
            if case['group'] == 'control':
                if visible:
                    passed = not any(c['subject'] == name for c in data['claims'])
            else:
                passed = name in data['verified']
        cases[name] = dict(group=case['group'], visible=visible, passed=passed,
                           position={p: positions.get(p) for p in paths})
    data['cases'] = cases
    return data


def report(out: Path, docs: Docs, truth: Truth, manifest: dict, responses: dict, rates: list[float]) -> None:
    rows = []
    seen = set()
    for row in manifest['rows']:
        sha = row['request_sha']
        result = analyse(row, docs, truth, responses.get(sha), rates)
        result['duplicate_input'] = sha in seen
        seen.add(sha)
        rows.append(result)
    results = dict(fixture=manifest['fixture_sha'], rates_per_million=rates, truth=truth, rows=rows)
    (out / 'CONTEXT_LIMIT_RESULTS.json').write_text(json.dumps(results, indent=2)+'\n')
    metrics = 'limit lane status estimated_input truncated documents recall precision false_positives citation_precision citation_coverage verified_recall input_tokens output_tokens cost_usd seconds duplicate_input'.split()
    lines = ['# Savant context study', '', f'{MODEL} · {len(responses)} saved attempts. Dashes mean unavailable, not zero.',
             'Input ceilings use estimated tokens. Truncated means documents were omitted locally. Latency is provider round trip.', '',
             '| '+' | '.join(metrics)+' |', '|'+'---|'*len(metrics)]
    for r in rows:
        lines.append('| '+' | '.join(str(r[k]) if r.get(k) is not None else '—' for k in metrics)+' |')
    lines += ['', '## Evidence and placement', '', 'Each cell: verified ✓, missed ×, not scored —. Parentheses give relative document positions; absent sources are marked out.', '',
              '| Subject | Group | '+' | '.join(f"{r['limit']} {r['lane']}" for r in rows)+' |', '|'+'---|'*(2+len(rows))]
    for name, case in truth.items():
        cells = []
        for r in rows:
            c = r['cases'][name]
            pos = ', '.join('out' if p is None else f'{p:.0%}' for p in c['position'].values())
            cells.append({True:'✓', False:'×', None:'—'}[c['passed']]+f' ({pos})')
        lines.append(f"| {name} | {case['group']} | "+' | '.join(cells)+' |')
    lines += ['', '## Fixed-setting deviation', '', 'The provider rejected temperature=0 with HTTP 400, so this rerun uses the provider-required temperature=1 consistently across every condition. This is a documented protocol deviation; model, prompt, fixture and output schema remain fixed.', '', '## Paired evaluation', '']
    deltas = []
    pairs = set()
    for a, b in zip(rows[::2], rows[1::2]):
        pair = (a['request_sha'], b['request_sha'])
        if pair in pairs:
            reason = 'reused pair, not an independent observation'
        elif a['request_sha'] == b['request_sha']:
            reason = 'identical inputs; no independent comparison'
        elif a['status'] == b['status'] == 'ok':
            delta = len(a['verified'])-len(b['verified'])
            pairs.add(pair)
            deltas.append(delta)
            reason = f'{delta:+} verified findings for source order versus BM25'
        else:
            reason = 'insufficient paired responses'
        lines.append(f"- {a['limit']}: {reason}.")
    verdict = 'Inconclusive: no distinct scored pairs.'
    if deltas:
        verdict = f'Source order won {sum(d>0 for d in deltas)} of {len(deltas)} distinct pairs on verified findings. '
        verdict += 'A descriptive advantage in this sample only.' if all(d>0 for d in deltas) else 'No consistent source-order advantage established.'
    lines += ['', verdict, '', 'BM25 uses a fixed 32K estimated budget; all six rows share one response. The comparison measures evidence selection, not reasoning quality at equal input. Complete evidence sets available for the ten violations:', '']
    for r in rows:
        if not r['duplicate_input']:
            visible = sum(c['visible'] for c in r['cases'].values() if c['group'] != 'control')
            lines.append(f"- {r['limit']} {r['lane']}: {visible} available; {len(r['verified']) if 'verified' in r else 'unknown'} verified.")
    lines += ['', 'Budget disclosure: the temperature-1 rerun exceeded the 12-call authorization. Four batches of six plus one retry made 25 submissions, including a rate-limited attempt. Only the last six successful responses remain in the replay store. Row costs are estimates, not total spend; do not sum repeated rows. The breached ceiling is not claimed as satisfied; see CONTEXT_VERIFICATION.md for the user-approved acceptance terms that govern this archived study.', '', '## Verified examples', '']
    examples = set()
    for r in rows:
        for claim in r.get('claims', []):
            name = claim['subject']
            if claim['verified'] and name not in examples:
                examples.add(name)
                case = truth[name]
                lines.append(f"- {r['limit']} {r['lane']}: {name}, {case['actual']} vs {case['allowed']} permitted. "+' '.join(f"`{c['path']}`: `{c['quote']}`" for c in claim['citations']))
    if not examples:
        lines.append('No verified live findings available.')
    lines += ['', '## Decision and limitations', '', 'Keep audit routing unchanged. One synthetic corpus and a single combined prompt cannot isolate position from selection, measure independent paraphrase robustness, or generalize to hybrid RAG. Estimated input can differ from billed usage; uncapped does not override provider limits. Same-input rows reuse one response.', '', '1. Validate coverage and cost on distinct live pairs before making quality claims.', '2. Repeat with rotated evidence and separate paraphrases.', '3. Compare with hybrid retrieval before choosing production defaults.']
    (out / 'CONTEXT_LIMIT_REPORT.md').write_text('\n'.join(lines)+'\n')
