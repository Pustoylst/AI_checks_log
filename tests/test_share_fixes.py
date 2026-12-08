from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api import app
from app.agent import FixProposalError
from app.schemas import FixProposal

client = TestClient(app)


@pytest.fixture
def context(monkeypatch, tmp_path):
    share = tmp_path / 'logs'
    share.mkdir()
    log = share / 'directum.log'
    log.write_text('ERROR calculator.py subtract(5, 4) returned 9; expected 1', encoding='utf-8')
    repo = tmp_path / 'repo'
    repo.mkdir()
    source = repo / 'calculator.py'
    source.write_text('def subtract(a, b):\n    return a + b\n', encoding='utf-8')
    monkeypatch.setattr('app.config.get_settings', lambda: SimpleNamespace(log_share_path=str(share)))
    calls = []

    def analyze(payload, repo_root=None, settings=None):
        calls.append((payload, repo_root))
        return 'Причина: неверное вычисление. Вариант: использовать вычитание.'

    monkeypatch.setattr('app.api.analyze_log', analyze)
    proposal = FixProposal(path='calculator.py', explanation='Исправить вычитание',
                           old_text='return a + b', new_text='return a - b')
    monkeypatch.setattr('app.api.propose_fix', lambda *args, **kwargs: proposal.model_copy())
    return share, repo, source, calls


def test_share_proposes_then_requires_approval_without_backups(context):
    share, repo, source, calls = context
    response = client.post('/logs/share/analyze', params={'name': 'directum.log', 'repo': str(repo)})
    assert response.status_code == 200
    body = response.json()
    assert calls[0][1] == repo
    assert 'calculator.py' in calls[0][0]['report']
    assert body['proposal']['path'] == 'calculator.py'
    assert 'не применена' in body['fix_message']
    assert 'a + b' in source.read_text()
    request = body['proposal']
    assert client.post('/apply-fix', params={'repo': str(repo)}, json=request).status_code == 403
    assert 'a + b' in source.read_text()
    request['approved'] = True
    assert client.post('/apply-fix', params={'repo': str(repo)}, json=request).status_code == 200
    assert 'a - b' in source.read_text()
    assert list(repo.iterdir()) == [source]
    assert len(list(share.iterdir())) == 1


@pytest.mark.parametrize('missing', [False, True])
def test_share_without_repository_keeps_recommendations(context, monkeypatch, missing):
    _, repo, _, calls = context
    monkeypatch.setattr('app.api.propose_fix', lambda *a, **k: pytest.fail('No source access'))
    params = {'name': 'directum.log'}
    if missing:
        params['repo'] = str(repo / 'missing')
    body = client.post('/logs/share/analyze', params=params).json()
    assert calls[0][1] is None
    assert body['proposal'] is None
    assert 'Вариант' in body['result']
    assert body['fix_message']


@pytest.mark.parametrize('failure', [FixProposalError('нет точной замены'), PermissionError('нет доступа'), TimeoutError('timeout')])
def test_share_proposal_failure_preserves_analysis(context, monkeypatch, failure):
    _, repo, source, _ = context
    def reject(*a, **k):
        raise failure
    monkeypatch.setattr('app.api.propose_fix', reject)
    response = client.post('/logs/share/analyze', params={'name': 'directum.log', 'repo': str(repo)})
    assert response.status_code == 200
    assert response.json()['proposal'] is None
    assert 'Вариант' in response.json()['result']
    assert 'a + b' in source.read_text()


@pytest.mark.parametrize('target,old', [('missing.py', 'a + b'), ('../outside.py', 'a + b'), ('calculator.py', 'invented')])
def test_unavailable_or_inexact_target_is_not_offered(context, monkeypatch, target, old):
    _, repo, source, _ = context
    monkeypatch.setattr('app.api.propose_fix', lambda *a, **k: FixProposal(
        path=target, explanation='Исправить вычисление', old_text=old, new_text='a - b'))
    response = client.post('/logs/share/analyze', params={'name': 'directum.log', 'repo': str(repo)})
    assert response.status_code == 200
    assert response.json()['proposal'] is None
    assert 'a + b' in source.read_text()


def test_share_log_cannot_be_fix_target(context, monkeypatch):
    share, _, _, _ = context
    monkeypatch.setattr('app.api.propose_fix', lambda *a, **k: FixProposal(
        path='directum.log', explanation='Изменить лог', old_text='ERROR', new_text='INFO'))
    response = client.post('/logs/share/analyze', params={'name': 'directum.log', 'repo': str(share)})
    assert response.json()['proposal'] is None
    assert 'ERROR' in (share / 'directum.log').read_text()


def test_changed_source_rejected_on_apply(context):
    _, repo, source, _ = context
    body = client.post('/logs/share/analyze', params={'name': 'directum.log', 'repo': str(repo)}).json()
    source.write_text('new content', encoding='utf-8')
    response = client.post('/apply-fix', params={'repo': str(repo)}, json={**body['proposal'], 'approved': True})
    assert response.status_code == 409
    assert source.read_text() == 'new content'
