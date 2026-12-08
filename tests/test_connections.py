import database
from app import app
from fastapi.testclient import TestClient
import pytest


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, 'db_path', tmp_path / 'test.db')
    monkeypatch.delenv('RECALL_DEMO_MODE', raising=False)
    with TestClient(app) as client:
        yield client


def test_import_chatgpt(client):
    chats = [{'id': 'chat1', 'title': 'Architecture', 'current_node': 'm', 'mapping': {
        'm': {'parent': None, 'message': {'id': 'message1', 'author': {'role': 'user'},
               'content': {'content_type': 'text', 'parts': ['SQLite persistence for Recall']}, 'create_time': 1700000000}},
        'alternate': {'message': {'author': {'role': 'assistant'}, 'content': {'parts': ['alternate branch']}}}
    }}]
    for expected in [{'added': 1, 'skipped': 0}, {'added': 0, 'skipped': 1}]:
        response = client.post('/api/connections/import/chatgpt', json=chats)
        assert response.json() == expected
    results = client.get('/api/search', params={'q': 'SQLite persistence'}).json()
    assert len(results) == 1 and 'ChatGPT | Architecture | user' in results[0]['source']
    assert len(client.get('/api/memories').json()) == 1


def test_import_claude(client):
    chats = [{'uuid': 'c', 'name': 'Study', 'chat_messages': [{'uuid': 'm', 'sender': 'human', 'text': 'Fourier analysis'}]}]
    assert client.post('/api/connections/import/claude', json=chats).json()['added'] == 1
    assert 'Claude | Study' in client.get('/api/memories').json()[0]['source']


def test_invalid_import(client):
    assert client.post('/api/connections/import/chatgpt', json=[{}]).status_code == 422
    assert client.post('/api/connections/import/gemini', json=[]).status_code == 422
    assert client.get('/api/memories').json() == []


def test_demo_and_key_privacy(client, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'secret-test-value')
    response = client.get('/api/connections')
    assert response.json()['configured']['OpenAI'] is True
    assert 'secret-test-value' not in response.text
    monkeypatch.setenv('RECALL_DEMO_MODE', '1')
    assert client.post('/api/connections/import/claude', json=[]).status_code == 403
    assert client.get('/api/connections').json()['configured']['OpenAI'] is False
