import json
from uuid import uuid4

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import event, func, inspect, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from backend.db_models import AttemptRow, ExperimentRow, QuestionRow, VerificationRow
from backend.main import create_app
from backend.questions import DEFAULT_DATASET
from scripts.seed_questions import seed_questions

from .conftest import alembic_config

pytestmark = pytest.mark.integration


def test_migration_roundtrip_and_schema_matches_models(pg_engine):
    assert set(inspect(pg_engine).get_table_names()) == {
        "alembic_version",
        "questions",
        "experiments",
        "attempts",
        "verifications",
    }
    with pg_engine.begin() as connection:
        command.check(alembic_config(connection))
        command.downgrade(alembic_config(connection), "base")
        command.upgrade(alembic_config(connection), "head")
    assert seed_questions(pg_engine) == 30


def test_seed_is_repeatable_but_existing_version_cannot_change(pg_engine, tmp_path):
    assert seed_questions(pg_engine) == seed_questions(pg_engine) == 30
    data = json.loads(DEFAULT_DATASET.read_text())
    data["questions"][0]["worked_solution"][0] = "Farklı açıklama"
    path = tmp_path / "changed.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="değiştirilemez"):
        seed_questions(pg_engine, path)
    with Session(pg_engine) as session:
        assert session.scalar(select(func.count()).select_from(QuestionRow)) == 30
        assert (
            session.get(QuestionRow, ("bmu-development", "1.0.0", "DEV-ARI-001")).payload[
                "worked_solution"
            ][0]
            != "Farklı açıklama"
        )


def test_questions_do_not_expose_answer_keys(pg_engine):
    seed_questions(pg_engine)
    with TestClient(create_app(pg_engine)) as client:
        response = client.get("/questions")
        assert response.status_code == 200
        questions = response.json()
        assert len(questions) == 30
        assert all(
            not {"answer", "worked_solution", "problem", "review"} & q.keys() for q in questions
        )
        assert client.get("/questions?dataset_version=9.0.0").json() == []


@pytest.mark.parametrize(
    "scenario", ["correct", "incorrect", "unverifiable", "malformed", "timeout"]
)
def test_solve_persists_all_scenarios_after_app_restart(pg_engine, scenario):
    seed_questions(pg_engine)
    with TestClient(create_app(pg_engine)) as client:
        response = client.post("/solve", json={"question_id": "DEV-ARI-005", "scenario": scenario})
        assert response.status_code == 201, response.text
        saved = response.json()
    pg_engine.dispose()  # Bağlantılar ve uygulama yeniden oluşturulur.
    with TestClient(create_app(pg_engine)) as restarted:
        fetched = restarted.get(f"/attempts/{saved['id']}")
    assert fetched.json() == saved
    assert saved["provider"]["is_mock"] is True
    assert saved["question"]["dataset_version"] == "1.0.0"
    assert len(saved["question"]["dataset_sha256"]) == 64
    if scenario in {"correct", "incorrect", "unverifiable"}:
        assert saved["verification"]["status"] == scenario
        assert saved["provider"]["raw_response"]
    else:
        assert saved["verification"] is None
        assert saved["provider"]["error_code"]
    with Session(pg_engine) as session:
        assert session.scalar(select(func.count()).select_from(ExperimentRow)) == 1
        assert session.scalar(select(func.count()).select_from(AttemptRow)) == 1
        assert session.scalar(select(func.count()).select_from(VerificationRow)) == (
            1 if saved["verification"] else 0
        )


def test_invalid_requests_and_missing_records_do_not_create_attempts(pg_engine):
    seed_questions(pg_engine)
    with TestClient(create_app(pg_engine)) as client:
        assert client.post("/solve", json={"question_id": "DEV-ARI-999"}).status_code == 404
        assert client.get(f"/attempts/{uuid4()}").status_code == 404
        assert client.get("/attempts/not-a-uuid").status_code == 422
        for body in [
            {},
            {"question_id": "DEV-ARI-001", "provider": "unknown"},
            {"question_id": "DEV-ARI-001", "scenario": "random"},
            {"question_id": "DEV-ARI-001", "answer": "36"},
        ]:
            assert client.post("/solve", json=body).status_code == 422
    with Session(pg_engine) as session:
        assert session.scalar(select(func.count()).select_from(AttemptRow)) == 0


def test_unexpected_provider_failure_is_saved(pg_engine, monkeypatch):
    seed_questions(pg_engine)

    def broken(*args):
        raise RuntimeError("secret upstream failure")

    monkeypatch.setattr("backend.attempts.MockProvider.generate", broken)
    with TestClient(create_app(pg_engine)) as client:
        response = client.post("/solve", json={"question_id": "DEV-ARI-001"})
    assert response.status_code == 201
    assert response.json()["provider"]["error_code"] == "unexpected_provider_error"
    assert "secret upstream failure" not in response.text


def test_write_failure_rolls_back_whole_attempt(pg_engine):
    seed_questions(pg_engine)

    def fail_verification(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO verifications"):
            raise OperationalError(statement, {}, Exception("deliberate write failure"))

    event.listen(pg_engine, "before_cursor_execute", fail_verification)
    try:
        with TestClient(create_app(pg_engine)) as client:
            response = client.post("/solve", json={"question_id": "DEV-ARI-001"})
        assert response.status_code == 503
    finally:
        event.remove(pg_engine, "before_cursor_execute", fail_verification)
    with Session(pg_engine) as session:
        for model in (ExperimentRow, AttemptRow, VerificationRow):
            assert session.scalar(select(func.count()).select_from(model)) == 0


def test_all_datasets_seed_and_list_separately(pg_engine):
    from backend.questions import DATASET_FILES

    counts = {name: seed_questions(pg_engine, path) for name, path in DATASET_FILES.items()}
    assert counts == {
        "bmu-development": 30,
        "bmu-evaluation": 90,
        "gsm8k-sample": 100,
        "bmu-yks-development": 24,
        "meb-yks": 996,
    }
    with TestClient(create_app(pg_engine)) as client:
        evaluation = client.get("/questions?dataset_id=bmu-evaluation").json()
        default = client.get("/questions").json()
        invalid = client.get("/questions?dataset_id=other")
    assert len(evaluation) == 90 and evaluation[0]["id"] == "EVAL-ARI-001"
    assert len(default) == 30
    assert "answer" not in evaluation[0]
    assert invalid.status_code == 422
