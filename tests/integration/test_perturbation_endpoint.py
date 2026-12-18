import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.questions import DEFAULT_DATASET
from scripts.seed_questions import seed_questions

pytestmark = pytest.mark.integration


def test_perturb_solve_endpoint(pg_engine):
    seed_questions(pg_engine, DEFAULT_DATASET)
    with TestClient(create_app(pg_engine)) as client:
        response = client.post(
            "/questions/DEV-ARI-001/perturb-solve",
            json={
                "dataset_id": "bmu-development",
                "dataset_version": "1.0.0",
                "provider": "mock",
                "model_id": "mock-v1",
                "delta": 2,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["question_id"] == "DEV-ARI-001"
        assert data["can_perturb"] is True
        assert data["original_expected"] == "36"
        assert data["perturbed_expected"] == "38"
        assert data["original_correct"] is True
        # mock-v1 ezberci model gibi davrandığı için orijinali bilir ama pertürbeyi bilemez:
        assert data["perturbed_correct"] is False
        assert data["memorization_detected"] is True
        assert data["verdict"] == "memorization_detected"
        assert "Ezber / Kirlenme Tespit Edildi" in data["verdict_message"]
