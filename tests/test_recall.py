import pytest
from fastapi.testclient import TestClient
import database
from retrieval import rank_memories
from app import app


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "db_path", tmp_path / "test.db")
    monkeypatch.delenv("RECALL_DEMO_MODE", raising=False)
    database.init_db()


def test_persistent_insert(isolated_db):
    memory_id = database.add_memory("  SQLite stores notes. ", " notes.md ")
    assert database.get_memories()[0]["id"] == memory_id
    assert database.get_memories()[0]["content"] == "SQLite stores notes."
    assert database.get_memories()[0]["source"] == "notes.md"
    assert database.get_memories()[0]["created_at"]
    database.init_db()
    assert len(database.get_memories()) == 1


@pytest.mark.parametrize("content,source", [("", "x"), ("x", " ")])
def test_empty_input(isolated_db, content, source):
    with pytest.raises(ValueError):
        database.add_memory(content, source)


def test_sql_as_data(isolated_db):
    text = "'); DROP TABLE memories; --"
    database.add_memory(text, "test")
    assert database.get_memories()[0]["content"] == text


def test_rank_and_provenance(isolated_db):
    database.add_memory("TCP reliable network transmission", "net.md")
    expected = database.add_memory("SQLite persistent storage", "db.md")
    result = rank_memories("SQLite storage", database.get_memories())
    assert result[0]["id"] == expected
    assert result[0]["source"] == "db.md"
    assert result[0]["score"] > 0


def test_no_match():
    assert rank_memories("unrelated", [{"id": 1, "content": "SQLite"}]) == []
    assert rank_memories("x", []) == []
    assert rank_memories("x", [{"id": 1, "content": "the and"}]) == []


def test_api(isolated_db):
    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        response = client.post("/api/memories", json={"content": "SQLite storage", "source": "db.md"})
        assert response.status_code == 201
        assert client.get("/api/search", params={"q": "SQLite"}).json()[0]["source"] == "db.md"
        assert client.post("/api/memories", json={"content": " ", "source": "x"}).status_code == 422
        assert client.get("/api/search", params={"q": " "}).status_code == 422
        assert client.get("/api/search", params={"q": "x", "k": 0}).status_code == 422


def test_public_demo_read_only(isolated_db, monkeypatch):
    monkeypatch.setenv("RECALL_DEMO_MODE", "1")
    with TestClient(app) as client:
        assert len(client.get("/api/memories").json()) == 12
        assert client.post("/api/memories", json={"content": "test", "source": "x"}).status_code == 403


def test_dashboard_pages_and_market_memory(isolated_db):
    with TestClient(app) as client:
        assert 'id="clock"' in client.get('/').text
        assert 'id="timer"' in client.get('/').text
        assert 'Find a memory' in client.get('/memory').text
        assert 'Stock heatmap' in client.get('/markets').text
        assert client.get('/places').status_code == 200
        result = client.post('/api/memories', json={
            'content': 'Technology sector observation',
            'source': 'Market journal: Heatmap'
        })
        assert result.status_code == 201
        matches = client.get('/api/search', params={'q': 'technology sector'}).json()
        assert matches[0]['source'] == 'Market journal: Heatmap'
