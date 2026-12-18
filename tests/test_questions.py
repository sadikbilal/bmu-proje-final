import json
import subprocess
import sys
from collections import Counter
from fractions import Fraction

import pytest
from pydantic import ValidationError

from backend.dataset_checks import arithmetic_value, compute_answer
from backend.questions import DEFAULT_DATASET, QuestionDataset, load_dataset


@pytest.fixture
def raw_dataset():
    return json.loads(DEFAULT_DATASET.read_text(encoding="utf-8"))


def test_development_dataset_has_balanced_topics_and_verified_keys():
    dataset = load_dataset()
    assert dataset.version == "1.0.0"
    assert Counter(q.topic for q in dataset.questions) == {
        "arithmetic": 10,
        "linear_equation": 10,
        "polynomial": 10,
    }
    for question in dataset.questions:
        assert compute_answer(question) == Fraction(question.answer.value), question.id
    for topic in ("arithmetic", "linear_equation", "polynomial"):
        assert Counter(q.difficulty for q in dataset.questions if q.topic == topic) == {
            "easy": 4,
            "medium": 4,
            "hard": 2,
        }


@pytest.mark.parametrize("field", ["id", "text", "answer", "source", "review", "assumptions"])
def test_required_fields_cannot_be_omitted(raw_dataset, field):
    del raw_dataset["questions"][0][field]
    with pytest.raises(ValidationError):
        QuestionDataset.model_validate(raw_dataset)


@pytest.mark.parametrize(
    ("field", "value"),
    [("text", "  "), ("difficulty", "unknown"), ("extra_field", True), ("topic", "polynomial")],
)
def test_question_rejects_invalid_metadata(raw_dataset, field, value):
    raw_dataset["questions"][0][field] = value
    with pytest.raises(ValidationError):
        QuestionDataset.model_validate(raw_dataset)


@pytest.mark.parametrize("value", ["1/0", "2/4", "NaN", "1.25", "-0", "1/1", "x", 36])
def test_answer_rejects_noncanonical_or_invalid_values(raw_dataset, value):
    raw_dataset["questions"][0]["answer"]["value"] = value
    with pytest.raises(ValidationError):
        QuestionDataset.model_validate(raw_dataset)


def test_answer_type_must_match_value(raw_dataset):
    raw_dataset["questions"][0]["answer"] = {"type": "integer", "value": "1/2"}
    with pytest.raises(ValidationError, match="Cevap türü"):
        QuestionDataset.model_validate(raw_dataset)


@pytest.mark.parametrize("field", ["id", "text"])
def test_duplicate_ids_and_texts_are_rejected(raw_dataset, field):
    raw_dataset["questions"][1][field] = raw_dataset["questions"][0][field]
    with pytest.raises(ValidationError, match="Tekrarlanan"):
        QuestionDataset.model_validate(raw_dataset)


def test_missing_human_review_date_is_rejected(raw_dataset):
    raw_dataset["questions"][0]["review"]["human_reviewed_by"] = "Reviewer"
    with pytest.raises(ValidationError, match="ad ve tarih"):
        QuestionDataset.model_validate(raw_dataset)


def test_degenerate_equation_is_rejected(raw_dataset):
    question = raw_dataset["questions"][10]
    question["problem"]["c"] = question["problem"]["a"]
    with pytest.raises(ValidationError, match="tek bir çözümü"):
        QuestionDataset.model_validate(raw_dataset)


def test_equation_keys_satisfy_both_sides_and_polynomials_match_direct_substitution():
    for question in load_dataset().questions:
        problem = question.problem
        if question.topic == "linear_equation":
            x = Fraction(question.answer.value)
            assert Fraction(problem.a) * x + Fraction(problem.b) == (
                Fraction(problem.c) * x + Fraction(problem.d)
            )
        elif question.topic == "polynomial":
            degree = len(problem.coefficients) - 1
            expected = sum(
                Fraction(c) * Fraction(problem.x) ** (degree - i)
                for i, c in enumerate(problem.coefficients)
            )
            assert expected == Fraction(question.answer.value)


@pytest.mark.parametrize(
    ("expression", "expected"),
    [("2 + 3 * 4", "14"), ("-(2 + 3) / 4", "-5/4"), ("1/6 + 1/3", "1/2")],
)
def test_arithmetic_checks_precedence_signs_and_exact_fractions(expression, expected):
    assert arithmetic_value(expression) == Fraction(expected)


@pytest.mark.parametrize(
    "expression",
    [
        "1 / 0",
        "1/(2-2)",
        "2 ** 1000000",
        "__import__('os')",
        "x + 1",
        "1.5",
        "True",
        "[1, 2]",
        "1 // 2",
        "2 % 1",
        "1 +",
        "1000000",
        "+".join(["1"] * 30),
        "1" * 201,
    ],
)
def test_arithmetic_rejects_unsupported_or_excessive_input(expression):
    with pytest.raises(ValueError):
        arithmetic_value(expression)


def test_cli_detects_wrong_answer_key(raw_dataset, tmp_path):
    raw_dataset["questions"][0]["answer"]["value"] = "37"
    path = tmp_path / "wrong.json"
    path.write_text(json.dumps(raw_dataset), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "scripts.validate_dataset", str(path)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 1
    assert "DEV-ARI-001: anahtar=37, hesaplanan=36" in result.stderr


def test_cli_reports_valid_dataset_and_missing_human_review():
    result = subprocess.run(
        [sys.executable, "-m", "scripts.validate_dataset", "--show-solutions"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0
    assert "30 cevap doğrulandı" in result.stdout
    assert "İnsan incelemesi kaydı: 0/30" in result.stdout
    assert "DEV-POL-010" in result.stdout
