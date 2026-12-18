"""Tekrarlı deneylerde soru düzeyinde belirsizlik: tekrarlar bağımsız soru sayılmaz."""

import random
from collections import defaultdict
from itertools import combinations
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db_models import ExperimentRow
from backend.experiments import AttemptOutcome, load_outcomes

BOOTSTRAP_SAMPLES = 10_000
BOOTSTRAP_SEED = 2026


class Interval(BaseModel):
    estimate: float
    low: float
    high: float


class ModelAnalysis(BaseModel):
    model_id: str
    accuracy: Interval
    consistent_questions: int
    all_correct_questions: int
    none_correct_questions: int


class PairedDifference(BaseModel):
    model_a: str
    model_b: str
    difference: Interval
    a_better_questions: int
    b_better_questions: int


class ExperimentAnalysis(BaseModel):
    is_mock: bool = False
    questions: int
    repeats: int
    samples: int
    seed: int
    models: list[ModelAnalysis]
    differences: list[PairedDifference]


def question_rates(
    outcomes: list[AttemptOutcome], models: list[str], question_ids: list[str], repeats: int
) -> dict[str, dict[str, float]]:
    """Soru başına doğru / planlanan tekrar; kaydı olmayan deneme doğru sayılmaz."""
    correct: dict[tuple[str, str], int] = defaultdict(int)
    for o in outcomes:
        correct[o.model_id, o.question_id] += o.outcome == "correct"
    return {m: {q: correct[m, q] / repeats for q in question_ids} for m in models}


def percentile(sorted_values: list[float], p: float) -> float:
    index = p * (len(sorted_values) - 1)
    lower = int(index)
    upper = min(lower + 1, len(sorted_values) - 1)
    return sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * (index - lower)


def interval(estimate: float, samples: list[float]) -> Interval:
    ordered = sorted(samples)
    return Interval(
        estimate=estimate, low=percentile(ordered, 0.025), high=percentile(ordered, 0.975)
    )


def analyze(
    outcomes: list[AttemptOutcome],
    models: list[str],
    question_ids: list[str],
    repeats: int,
    samples: int = BOOTSTRAP_SAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> ExperimentAnalysis:
    rates = question_rates(outcomes, models, question_ids, repeats)
    by_attempt: dict[tuple[str, str], list[str]] = defaultdict(list)
    for o in outcomes:
        by_attempt[o.model_id, o.question_id].append(o.outcome)

    # Eşleştirilmiş bootstrap: her örnekte aynı sorular tüm modeller için birlikte seçilir.
    rng = random.Random(seed)
    n = len(question_ids)
    means: dict[str, list[float]] = {m: [] for m in models}
    for _ in range(samples):
        picked = [question_ids[rng.randrange(n)] for _ in range(n)]
        for m in models:
            means[m].append(sum(rates[m][q] for q in picked) / n)

    def mean(m: str) -> float:
        return sum(rates[m].values()) / n

    model_results = [
        ModelAnalysis(
            model_id=m,
            accuracy=interval(mean(m), means[m]),
            consistent_questions=sum(
                len(by_attempt[m, q]) == repeats and len(set(by_attempt[m, q])) == 1
                for q in question_ids
            ),
            all_correct_questions=sum(rates[m][q] == 1 for q in question_ids),
            none_correct_questions=sum(rates[m][q] == 0 for q in question_ids),
        )
        for m in models
    ]
    differences = [
        PairedDifference(
            model_a=a,
            model_b=b,
            difference=interval(
                mean(a) - mean(b), [x - y for x, y in zip(means[a], means[b], strict=True)]
            ),
            a_better_questions=sum(rates[a][q] > rates[b][q] for q in question_ids),
            b_better_questions=sum(rates[a][q] < rates[b][q] for q in question_ids),
        )
        for a, b in combinations(models, 2)
    ]
    return ExperimentAnalysis(
        questions=n,
        repeats=repeats,
        samples=samples,
        seed=seed,
        models=model_results,
        differences=differences,
    )


def analyze_experiment(
    session: Session, experiment_id: UUID, samples: int = BOOTSTRAP_SAMPLES
) -> ExperimentAnalysis | None:
    experiment = session.get(ExperimentRow, experiment_id)
    if experiment is None or experiment.kind != "batch":
        return None
    config = experiment.configuration
    result = analyze(
        load_outcomes(session, experiment_id),
        config["models"],
        config["question_ids"],
        config["repeats"],
        samples,
    )
    return result.model_copy(update={"is_mock": bool(config.get("is_mock"))})
