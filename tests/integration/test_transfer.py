import gzip
import json

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.db_models import AttemptRow, ExperimentRow, QuestionRow, VerificationRow
from backend.experiments import summarize_experiment
from backend.providers.models import GenerationSettings
from scripts.run_experiment import run_experiment
from scripts.seed_questions import seed_questions
from scripts.transfer_experiment import export_experiment, import_experiment

pytestmark = pytest.mark.integration


def mock_experiment(engine):
    seed_questions(engine)
    return run_experiment(
        engine,
        provider_id="mock",
        models=["mock-v1"],
        settings=GenerationSettings(),
        repeats=2,
        question_ids=["DEV-ARI-005", "DEV-POL-001"],
        scenario="incorrect",
        log=lambda _: None,
    )


def drop_experiment(engine, experiment_id):
    with Session(engine) as session, session.begin():
        ids = select(AttemptRow.id).where(AttemptRow.experiment_id == experiment_id)
        session.execute(delete(VerificationRow).where(VerificationRow.attempt_id.in_(ids)))
        session.execute(delete(AttemptRow).where(AttemptRow.experiment_id == experiment_id))
        session.execute(delete(ExperimentRow).where(ExperimentRow.id == experiment_id))


def count(engine, model):
    with Session(engine) as session:
        return session.scalar(select(func.count()).select_from(model))


def test_export_then_import_restores_identical_summary(pg_engine, tmp_path):
    experiment_id = mock_experiment(pg_engine)
    with Session(pg_engine) as session:
        before = summarize_experiment(session, experiment_id).model_dump(mode="json")
    path = tmp_path / "deney.jsonl.gz"
    assert export_experiment(pg_engine, experiment_id, path) == 4
    drop_experiment(pg_engine, experiment_id)
    assert count(pg_engine, AttemptRow) == 0

    result = import_experiment(pg_engine, path)
    assert (result.attempts, result.added, result.skipped) == (4, 4, 0)
    assert count(pg_engine, VerificationRow) == 4
    with Session(pg_engine) as session:
        assert summarize_experiment(session, experiment_id).model_dump(mode="json") == before

    again = import_experiment(pg_engine, path)
    assert (again.added, again.skipped) == (0, 4)
    assert count(pg_engine, AttemptRow) == 4


def test_import_merges_partial_export(pg_engine, tmp_path):
    experiment_id = mock_experiment(pg_engine)
    full = tmp_path / "tam.jsonl.gz"
    export_experiment(pg_engine, experiment_id, full)
    with gzip.open(full, "rt", encoding="utf-8") as f:
        lines = f.readlines()
    partial = tmp_path / "yarim.jsonl.gz"
    with gzip.open(partial, "wt", encoding="utf-8") as f:
        f.writelines(lines[:3])
    drop_experiment(pg_engine, experiment_id)

    assert import_experiment(pg_engine, partial).added == 2
    assert import_experiment(pg_engine, full).added == 2
    assert count(pg_engine, AttemptRow) == 4


def test_import_rejects_different_configuration(pg_engine, tmp_path):
    experiment_id = mock_experiment(pg_engine)
    path = tmp_path / "deney.jsonl.gz"
    export_experiment(pg_engine, experiment_id, path)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        header, *rest = f.readlines()
    changed = json.loads(header)
    changed["configuration"]["repeats"] = 3
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.writelines([json.dumps(changed) + "\n", *rest])

    with pytest.raises(SystemExit, match="farklı yapılandırmayla"):
        import_experiment(pg_engine, path)


def test_import_requires_same_dataset(pg_engine, tmp_path):
    experiment_id = mock_experiment(pg_engine)
    path = tmp_path / "deney.jsonl.gz"
    export_experiment(pg_engine, experiment_id, path)
    drop_experiment(pg_engine, experiment_id)
    with Session(pg_engine) as session, session.begin():
        session.execute(delete(QuestionRow).where(QuestionRow.dataset_id == "bmu-development"))

    with pytest.raises(SystemExit, match="seed_questions"):
        import_experiment(pg_engine, path)
