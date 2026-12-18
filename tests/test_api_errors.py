from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from backend.database import get_session
from backend.main import create_app


def test_database_error_is_sanitized_and_health_stays_available():
    app = create_app()

    def broken_session():
        raise OperationalError("SELECT secret", {}, Exception("password=PRIVATE_SECRET"))

    app.dependency_overrides[get_session] = broken_session
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        response = client.get("/questions")
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "database_unavailable"
    assert "PRIVATE_SECRET" not in response.text
    assert "SELECT" not in response.text
