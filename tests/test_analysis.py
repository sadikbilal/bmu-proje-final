from uuid import uuid4

import pytest

from backend.analysis import analyze, percentile, question_rates
from backend.experiments import AttemptOutcome
from scripts.analyze_experiment import format_analysis


def outcome(model: str, question: str, result: str) -> AttemptOutcome:
    return AttemptOutcome(
        question_id=question,
        model_id=model,
        topic="arithmetic",
        difficulty="easy",
        outcome=result,
        elapsed_ms=1000,
    )


def test_missing_attempts_stay_in_denominator():
    rates = question_rates(
        [outcome("a", "Q1", "correct"), outcome("a", "Q1", "correct")], ["a"], ["Q1", "Q2"], 3
    )
    assert rates == {"a": {"Q1": pytest.approx(2 / 3), "Q2": 0}}


def test_percentile_interpolates():
    assert percentile([0.0, 1.0], 0.5) == 0.5
    assert percentile([0.0, 0.5, 1.0], 0.975) == pytest.approx(0.975)


def test_identical_models_have_zero_difference_and_consistency_counts():
    rows = []
    for model in ("a", "b"):
        rows += [outcome(model, "Q1", "correct")] * 3
        rows += [outcome(model, "Q2", "correct"), outcome(model, "Q2", "incorrect")] * 1
        rows += [outcome(model, "Q2", "invalid_response")]
        rows += [outcome(model, "Q3", "unverifiable")] * 3
    result = analyze(rows, ["a", "b"], ["Q1", "Q2", "Q3"], 3, samples=500)
    a = result.models[0]
    assert a.accuracy.estimate == pytest.approx((1 + 1 / 3 + 0) / 3)
    assert a.accuracy.low <= a.accuracy.estimate <= a.accuracy.high
    assert (a.consistent_questions, a.all_correct_questions, a.none_correct_questions) == (2, 1, 1)
    diff = result.differences[0].difference
    assert diff.estimate == diff.low == diff.high == 0


def test_bootstrap_is_paired_and_reproducible():
    rows = [outcome("a", f"Q{i}", "correct") for i in range(20)]
    rows += [outcome("b", f"Q{i}", "correct" if i < 10 else "incorrect") for i in range(20)]
    ids = [f"Q{i}" for i in range(20)]
    first = analyze(rows, ["a", "b"], ids, 1, samples=1000)
    assert first == analyze(rows, ["a", "b"], ids, 1, samples=1000)
    d = first.differences[0]
    assert d.difference.estimate == pytest.approx(0.5)
    assert 0 < d.difference.low < 0.5 < d.difference.high <= 1
    assert (d.a_better_questions, d.b_better_questions) == (10, 0)
    assert first.models[0].accuracy.low == first.models[0].accuracy.high == 1


def test_format_mentions_interval_and_difference():
    rows = [outcome("a", "Q1", "correct"), outcome("b", "Q1", "incorrect")]
    text = format_analysis(uuid4(), analyze(rows, ["a", "b"], ["Q1"], 1, samples=10))
    assert "%95 GA" in text
    assert "a − b: +100.0%" in text
