"""
Testy jednostkowe – bez prawdziwej bazy.
Funkcje z modułu `db` podmieniamy (monkeypatch), więc testujemy tylko logikę endpointów.
"""
import pytest

from app import VERSION, create_app, db


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "APP_ENV": "test"})
    return app.test_client()


def test_health_ok_when_db_connected(client, monkeypatch):
    monkeypatch.setattr(db, "check_connection", lambda: True)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body.pop("version")
    assert body == {"status": "ok", "database": "connected", "app_env": "test"}


def test_health_503_when_db_down(client, monkeypatch):
    monkeypatch.setattr(db, "check_connection", lambda: False)
    resp = client.get("/health")
    assert resp.status_code == 503
    assert resp.get_json()["database"] == "disconnected"


def test_create_note_requires_text(client):
    resp = client.post("/api/notes", json={})
    assert resp.status_code == 400


def test_metrics_endpoint(client):
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert b"app_requests_total" in resp.data


def test_version_and_color_in_body_and_headers(monkeypatch):
    monkeypatch.setenv("APP_COLOR", "green")
    client = create_app({"TESTING": True, "APP_ENV": "test"}).test_client()
    resp = client.get("/version")
    assert resp.get_json()["version"] == VERSION          # numer z pliku VERSION
    assert resp.headers["X-App-Version"] == VERSION
    assert resp.headers["X-App-Color"] == "green"


def test_index_page_contains_version(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "wersja" in resp.get_data(as_text=True)


def test_notes_count(client, monkeypatch):
    monkeypatch.setattr(db, "count_notes", lambda: 7)
    assert client.get("/api/notes/count").get_json() == {"count": 7}
