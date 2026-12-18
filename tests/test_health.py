from fastapi.testclient import TestClient

from backend.main import app


def test_health_returns_json_without_external_services():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {"status": "ok"}
