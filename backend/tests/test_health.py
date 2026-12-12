"""Health endpoints. Readiness must report missing services and mocks honestly."""

import redis

from app.api.routes import health as health_module


def test_liveness(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


class _DownEngine:
    def connect(self):
        raise ConnectionRefusedError("database is down")


def test_readiness_reports_unavailable_services_and_mock_ai(client, monkeypatch):
    monkeypatch.setattr(health_module, "engine", _DownEngine())

    def refuse(*args, **kwargs):
        raise redis.ConnectionError("redis is down")

    monkeypatch.setattr(redis.Redis, "from_url", refuse)

    body = client.get("/api/v1/health/ready").json()

    assert body["status"] == "degraded"
    assert body["components"]["database"]["status"] == "unavailable"
    assert body["components"]["redis"]["status"] == "unavailable"
    # Never claim a real AI provider is connected while the mock is active.
    assert body["components"]["ai_provider"]["status"] == "mock"
