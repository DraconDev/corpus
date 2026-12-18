import contextlib
import io
import json
import sys

import pytest

from scripts import context_limit_benchmark as runner
from scripts.context_fixture import LIMITS, MODEL, encode, fixture, matrix
from scripts.context_report import report, score


def test_context_conditions_are_stable_and_replayable(tmp_path, monkeypatch):
    docs, truth = fixture()
    plan = matrix(docs, truth)
    assert matrix(*fixture()) == plan
    assert [(r['limit'], r['lane']) for r in plan['rows']] == [
        (n or 'uncapped', lane) for n in LIMITS for lane in ('full', 'bm25')]
    for row in plan['rows']:
        if row['limit'] == 'uncapped' and row['lane'] == 'full':
            assert row['paths'] == list(docs)
        elif row['limit'] != 'uncapped':
            assert row['estimated_input'] <= row['limit']
            if row['lane'] == 'full':
                assert row['estimated_input'] >= row['limit'] * .94
    assert plan['rows'][0]['paths'] != plan['rows'][1]['paths']
    monkeypatch.setattr(runner, 'STORE', tmp_path / 'study')
    for name in ('SUBQ_MODEL', 'SUBQ_API_URL'):
        monkeypatch.delenv(name, raising=False)
    sent = []

    def mock(body, key):
        payload = json.loads(body)
        assert payload['model'] == MODEL and payload['temperature'] == 1 and payload['reasoning_effort'] == 'low'
        sent.append(payload['messages'][0]['content'])
        return 200, encode(dict(model=MODEL, usage=dict(prompt_tokens=100, completion_tokens=20),
                                choices=[dict(finish_reason='stop', message=dict(content='{"findings":[]}'))]))

    monkeypatch.setattr(runner, 'submit', mock)
    with pytest.raises(ValueError, match='allowance'):
        runner.collect(docs, plan, 12, [1, 2], 'test')
    assert not sent
    monkeypatch.setattr(runner, 'PRIOR_SUBMISSIONS', 0)
    runner.collect(docs, plan, 10, [1, 2], 'test')
    runner.collect(docs, plan, 10, [1, 2], 'test')
    assert len(sent) == len({r['request_sha'] for r in plan['rows']}) <= 12
    assert len(set(sent)) == 1
    monkeypatch.setattr(runner, 'submit', lambda *_: pytest.fail('network during replay'))
    report(tmp_path, docs, truth, plan, *runner.replay(plan))
    rows = json.loads((tmp_path / 'CONTEXT_LIMIT_RESULTS.json').read_text())['rows']
    assert all(r['status'] == 'ok' and r['cost_usd'] == pytest.approx(.00014) for r in rows)
    next(runner.STORE.glob('*/response.bin')).write_bytes(b'changed')
    with pytest.raises(ValueError, match='Corrupt'):
        runner.replay(plan)


def test_preflight(monkeypatch):
    monkeypatch.setattr(runner, 'PRIOR_SUBMISSIONS', 0)
    monkeypatch.delenv('SUBQ_API_URL', raising=False)
    monkeypatch.delenv('SUBQ_MODEL', raising=False)
    for count, budget, rates, key in [(9, 12, [1, 2], ''), (9, 8, [1, 2], 'test'),
                                      (13, 13, [1, 2], 'test'), (9, 12, [], 'test')]:
        with pytest.raises(ValueError):
            runner.preflight(count, budget, rates, key)
    monkeypatch.setenv('SUBQ_API_URL', 'https://example.org')
    with pytest.raises(ValueError):
        runner.preflight(9, 12, [1, 2], 'test')


def test_live_submission_is_prohibited(monkeypatch):
    with pytest.raises(PermissionError, match='offline review only'):
        runner.submit(b'{}', 'test')
    monkeypatch.setattr(sys, 'argv', ['bench', 'live'])
    with pytest.raises(SystemExit):
        with contextlib.redirect_stderr(io.StringIO()):
            runner.main()


def test_citations_require_all_visible_sources():
    docs, truth = fixture()
    case = truth['Flint']
    citations = [dict(path=p, quote=q) for p, q in case['evidence'].items()]
    claim = dict(subject='Flint', actual=80, allowed=40, citations=citations)
    assert score([claim], docs, truth)['verified'] == ['Flint']
    for bad in [citations[:-1], citations + [dict(path='invented', quote='no')],
                [dict(citations[0], quote='invented'), *citations[1:]]]:
        assert not score([dict(claim, citations=bad)], docs, truth)['verified']
    assert not score([claim], {}, truth)['verified']
    assert score([dict(claim, actual=40)], docs, truth)['false_positives'] == 1
