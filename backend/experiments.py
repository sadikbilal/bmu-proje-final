"""Deney denemelerini model, konu ve zorluk bazında özetler."""

from collections import Counter, defaultdict
from datetime import datetime
from statistics import median, quantiles
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db_models import AttemptRow, ExperimentRow, QuestionRow, VerificationRow

OUTCOMES = (
    "correct",
    "incorrect",
    "unverifiable",
    "invalid_response",
    "timeout",
    "provider_error",
)


class AttemptOutcome(BaseModel):
    attempt_id: UUID | None = None
    question_id: str
    model_id: str
    topic: str
    difficulty: str
    outcome: str
    elapsed_ms: float
    final_answer: str | None = None


class GroupAccuracy(BaseModel):
    attempts: int
    correct: int
    accuracy: float


class ModelSummary(BaseModel):
    model_id: str
    attempts: int
    outcomes: dict[str, int]
    # Birincil ölçüm: doğru / tüm denemeler; hatalı ve doğrulanamayanlar paydada kalır.
    accuracy: float
    accuracy_valid_only: float | None
    by_topic: dict[str, GroupAccuracy]
    by_difficulty: dict[str, GroupAccuracy]
    median_ms: float
    p95_ms: float


class ExperimentInfo(BaseModel):
    id: UUID
    created_at: datetime
    kind: str
    dataset_id: str | None
    provider: str | None
    models: list[str]
    is_mock: bool
    question_count: int
    repeats: int
    planned_attempts: int | None
    completed_attempts: int
    verifier_version: str | None
    reverified_from: UUID | None


class ExperimentSummary(BaseModel):
    experiment_id: UUID
    kind: str
    configuration: dict
    planned_attempts: int | None
    completed_attempts: int
    models: list[ModelSummary]


def outcome_of(provider: dict, verification: dict | None) -> str:
    if provider["status"] != "success":
        return provider["status"]
    return verification["status"] if verification else "unverifiable"


def group(rows: list[AttemptOutcome], key: str) -> dict[str, GroupAccuracy]:
    grouped: dict[str, list[AttemptOutcome]] = defaultdict(list)
    for row in rows:
        grouped[getattr(row, key)].append(row)
    return {
        name: GroupAccuracy(
            attempts=len(items),
            correct=sum(r.outcome == "correct" for r in items),
            accuracy=sum(r.outcome == "correct" for r in items) / len(items),
        )
        for name, items in sorted(grouped.items())
    }


def summarize_model(model_id: str, rows: list[AttemptOutcome]) -> ModelSummary:
    counts = Counter(r.outcome for r in rows)
    valid = counts["correct"] + counts["incorrect"]
    times = sorted(r.elapsed_ms for r in rows)
    return ModelSummary(
        model_id=model_id,
        attempts=len(rows),
        outcomes={name: counts[name] for name in OUTCOMES},
        accuracy=counts["correct"] / len(rows),
        accuracy_valid_only=counts["correct"] / valid if valid else None,
        by_topic=group(rows, "topic"),
        by_difficulty=group(rows, "difficulty"),
        median_ms=median(times),
        p95_ms=quantiles(times, n=20, method="inclusive")[-1] if len(times) > 1 else times[0],
    )


def load_outcomes(session: Session, experiment_id: UUID) -> list[AttemptOutcome]:
    rows = session.execute(
        select(AttemptRow, VerificationRow, QuestionRow)
        .outerjoin(VerificationRow, VerificationRow.attempt_id == AttemptRow.id)
        .join(
            QuestionRow,
            (QuestionRow.dataset_id == AttemptRow.dataset_id)
            & (QuestionRow.dataset_version == AttemptRow.dataset_version)
            & (QuestionRow.question_id == AttemptRow.question_id),
        )
        .where(AttemptRow.experiment_id == experiment_id)
        .order_by(AttemptRow.created_at)
    ).all()
    return [
        AttemptOutcome(
            attempt_id=attempt.id,
            question_id=attempt.question_id,
            model_id=attempt.provider_response["model_id"],
            topic=question.payload["topic"],
            difficulty=question.payload["difficulty"],
            outcome=outcome_of(
                attempt.provider_response, verification.payload if verification else None
            ),
            elapsed_ms=attempt.provider_response["elapsed_ms"],
            final_answer=(attempt.provider_response.get("solution") or {}).get("final_answer"),
        )
        for attempt, verification, question in rows
    ]


def summarize_experiment(session: Session, experiment_id: UUID) -> ExperimentSummary | None:
    experiment = session.get(ExperimentRow, experiment_id)
    if experiment is None:
        return None
    outcomes = load_outcomes(session, experiment_id)
    by_model: dict[str, list[AttemptOutcome]] = defaultdict(list)
    for row in outcomes:
        by_model[row.model_id].append(row)
    return ExperimentSummary(
        experiment_id=experiment.id,
        kind=experiment.kind,
        configuration=experiment.configuration,
        planned_attempts=experiment.configuration.get("planned_attempts"),
        completed_attempts=len(outcomes),
        models=[summarize_model(model, rows) for model, rows in by_model.items()],
    )


def list_experiments(session: Session, kind: str | None = None) -> list[ExperimentInfo]:
    completed = (
        select(AttemptRow.experiment_id, func.count().label("n"))
        .group_by(AttemptRow.experiment_id)
        .subquery()
    )
    query = (
        select(ExperimentRow, func.coalesce(completed.c.n, 0))
        .outerjoin(completed, completed.c.experiment_id == ExperimentRow.id)
        .order_by(ExperimentRow.created_at.desc())
    )
    if kind is not None:
        query = query.where(ExperimentRow.kind == kind)
    result = []
    for experiment, count in session.execute(query).all():
        config = experiment.configuration
        result.append(
            ExperimentInfo(
                id=experiment.id,
                created_at=experiment.created_at,
                kind=experiment.kind,
                dataset_id=config.get("dataset_id"),
                provider=config.get("provider"),
                models=config.get("models") or [config["model_id"]] * ("model_id" in config),
                is_mock=config.get("is_mock", True),
                question_count=len(config.get("question_ids") or []),
                repeats=config.get("repeats", 1),
                planned_attempts=config.get("planned_attempts"),
                completed_attempts=count,
                verifier_version=config.get("verifier_version"),
                reverified_from=config.get("reverified_from"),
            )
        )
    return result
