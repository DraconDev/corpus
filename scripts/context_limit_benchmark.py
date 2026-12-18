"""Run as python -m scripts.context_limit_benchmark. Default: no network."""
from __future__ import annotations

import argparse
import http.client
import json
import math
import ssl
import os
import time
from pathlib import Path

from .context_fixture import MODEL, ROOT, digest, encode, fixture, matrix, request

STORE = ROOT / 'generated/context-study'
ENDPOINT = 'https://api.subq.ai/v1/chat/completions'
CAP = 12
# Historical submissions include discarded runs. Never reset this with the cache.
PRIOR_SUBMISSIONS = 25


def preflight(count: int, budget: int, rates: list[float], key: str) -> None:
    if os.getenv('SUBQ_API_URL', ENDPOINT) != ENDPOINT or os.getenv('SUBQ_MODEL', MODEL) != MODEL:
        raise ValueError('Unexpected endpoint or model')
    if not key.strip() or not key.isascii() or any(c.isspace() for c in key):
        raise ValueError('Missing or invalid credential')
    if not 0 < count <= budget <= CAP or PRIOR_SUBMISSIONS + count > CAP:
        raise ValueError('Missing or insufficient call allowance')
    if len(rates) != 2 or not all(math.isfinite(r) and r >= 0 for r in rates):
        raise ValueError('Supply confirmed input and output USD per million')


def submit(body: bytes, key: str) -> tuple[int, bytes]:
    connection = http.client.HTTPSConnection('api.subq.ai', timeout=900, context=ssl.create_default_context(cafile='/etc/static/ssl/certs/ca-bundle.crt'))
    try:
        connection.request('POST', '/v1/chat/completions', body,
                           {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def collect(docs: dict, manifest: dict, budget: int, rates: list[float], key: str) -> None:
    unique = {r['request_sha']: r for r in manifest['rows']}
    preflight(len(unique), budget, rates, key)
    # Fixed store and exclusive reservations: even a timeout consumes its slot.
    STORE.mkdir(parents=True, exist_ok=True)
    plan = encode(dict(manifest=manifest, rates=rates, endpoint=ENDPOINT))
    plan_file = STORE / 'plan.json'
    if not plan_file.exists():
        with plan_file.open('xb') as file:
            file.write(plan)
    if plan_file.read_bytes() != plan:
        raise ValueError('Live plan changed; refusing a second experiment')
    for sha, row in unique.items():
        slot = STORE / sha
        if slot.exists():
            if not (slot / 'metadata.json').exists():
                raise ValueError('Uncertain prior submission; not retrying')
            if json.loads((slot / 'metadata.json').read_bytes())['status'] != 200:
                break
            continue
        body = request(docs, row['paths'])
        if digest(body) != sha:
            raise ValueError('Request changed')
        slot.mkdir()
        start = time.monotonic()
        try:
            status, raw = submit(body, key)
        except (OSError, http.client.HTTPException) as exc:
            status, raw = 0, encode({'error': type(exc).__name__})
        metadata = dict(status=status, seconds=time.monotonic()-start, request_sha=sha, raw_sha=digest(raw))
        (slot / 'response.bin').write_bytes(raw)
        (slot / 'metadata.json').write_bytes(encode(metadata))
        if status != 200:
            break


def replay(manifest: dict) -> tuple[dict, list[float]]:
    plan = json.loads((STORE / 'plan.json').read_bytes())
    if plan['manifest'] != manifest or plan['endpoint'] != ENDPOINT:
        raise ValueError('Replay inputs changed')
    results = {}
    for sha in {r['request_sha'] for r in manifest['rows']}:
        slot = STORE / sha
        if not slot.exists():
            continue
        meta = json.loads((slot / 'metadata.json').read_bytes())
        raw = (slot / 'response.bin').read_bytes()
        if meta['request_sha'] != sha or digest(raw) != meta['raw_sha']:
            raise ValueError('Corrupt response binding')
        results[sha] = meta, raw
    return results, plan['rates']


def main() -> None:
    from .context_report import report
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['plan', 'preflight', 'live', 'replay'], default='plan', nargs='?')
    parser.add_argument('--calls', type=int, default=0)
    parser.add_argument('--rates', type=float, nargs=2, default=[])
    parser.add_argument('--out', type=Path, default=Path.cwd())
    args = parser.parse_args()
    docs, truth = fixture()
    manifest = matrix(docs, truth)
    count = len({r['request_sha'] for r in manifest['rows']})
    print(f'{count} distinct requests; {len(manifest["rows"])} paired lane records')
    if args.mode in ('live', 'preflight'):
        key_file = Path.home() / '.config/subq/key'
        key = os.getenv('SUBQ_API_KEY') or (key_file.read_text().strip() if key_file.exists() else '')
        preflight(count, args.calls, args.rates, key)
        if args.mode == 'preflight':
            return
        collect(docs, manifest, args.calls, args.rates, key)
    responses, rates = ({}, []) if args.mode == 'plan' else replay(manifest)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'CONTEXT_MANIFEST.json').write_bytes(encode(manifest) + b'\n')
    report(args.out, docs, truth, manifest, responses, rates)


if __name__ == '__main__':
    main()
