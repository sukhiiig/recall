import database
from app import app
from fastapi.testclient import TestClient


def test_search_across_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'db_path', tmp_path / 'local.db')
    monkeypatch.delenv('RECALL_DEMO_MODE', raising=False)
    with TestClient(app) as client:
        for source in ('ChatGPT | Test | user', 'Claude | Test | user', 'Places | Personal restaurant list', 'Market journal: SPY', 'Notes'):
            assert client.post('/api/memories', json={'content':'shared term', 'source':source}).status_code == 201
        assert client.get('/api/memories/summary').json()['total'] == 5
        for source in ('chatgpt', 'claude', 'places', 'markets', 'notes'):
            assert len(client.get('/api/search', params={'q':'shared', 'source':source}).json()) == 1
        assert len(client.get('/api/search', params={'q':'shared', 'k':10}).json()) == 5
        assert len(client.get('/api/memories', params={'limit':2}).json()) == 2
        for page in ('/', '/memory', '/places', '/markets'):
            assert 'href="/connections"' in client.get(page).text


def test_demo_isolated_from_private_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'db_path', tmp_path / 'private.db')
    database.init_db()
    database.add_memory('secret private entry', 'private')
    monkeypatch.setenv('RECALL_DEMO_MODE', '1')
    with TestClient(app) as client:
        assert len(client.get('/api/memories').json()) == 12
        assert 'secret private entry' not in client.get('/api/memories').text
    assert database.get_memories()[0]['content'] == 'secret private entry'
