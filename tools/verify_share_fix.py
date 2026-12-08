"""Real local model check for network-log proposals; changes temporary files only."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch

from fastapi.testclient import TestClient
from app.api import app
from app.config import get_settings


def main():
    with TemporaryDirectory(prefix='share-fix-') as directory:
        root = Path(directory)
        repo = root / 'repo'
        repo.mkdir()
        share = root / 'logs'
        share.mkdir()
        source = repo / 'calculator.py'
        original = 'def subtract(left, right):\n    return left + right\n'
        source.write_text(original, encoding='utf-8')
        (share / 'directum.log').write_text(json.dumps({
            'level': 'ERROR', 'message': 'AssertionError: subtract(7, 2) returned 9; expected 5',
            'file': 'calculator.py', 'symbol': 'subtract'
        }), encoding='utf-8')
        settings = get_settings().model_copy(update={'log_share_path': str(share)})
        with patch('app.config.get_settings', return_value=settings):
            client = TestClient(app)
            start = perf_counter()
            response = client.post('/logs/share/analyze', params={'name': 'directum.log', 'repo': str(repo)})
            assert response.status_code == 200, response.text
            body = response.json()
            assert body['proposal'], body['fix_message']
            proposal = body['proposal']
            assert proposal['path'] == 'calculator.py', proposal
            assert source.read_text() == original
            assert client.post('/apply-fix', params={'repo': str(repo)}, json=proposal).status_code == 403
            response = client.post('/apply-fix', params={'repo': str(repo)}, json={**proposal, 'approved': True})
            assert response.status_code == 200, response.text
            assert source.read_text() == original.replace(proposal['old_text'], proposal['new_text'], 1)
            assert list(repo.iterdir()) == [source]
            print(f'PASS real share analysis, preview, consent, apply, no backups: {perf_counter()-start:.1f}s')


if __name__ == '__main__':
    main()
