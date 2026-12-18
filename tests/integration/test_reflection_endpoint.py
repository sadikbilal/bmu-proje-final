import pytest
from fastapi.testclient import TestClient

from backend.api_models import SolveRequest
from backend.main import create_app
from scripts.seed_questions import seed_questions

pytestmark = pytest.mark.integration


def test_solve_endpoint_reflection_parameter(pg_engine):
    seed_questions(pg_engine)
    with TestClient(create_app(pg_engine)) as client:
        req = SolveRequest(
            question_id="DEV-ARI-001",
            dataset_id="bmu-development",
            provider="mock",
            model_id="mock-v1",
            scenario="correct",
            enable_reflection=True,
        )
        response = client.post("/solve", json=req.model_dump(mode="json"))
    assert response.status_code == 201, response.text
    assert "reflection" in response.json()
