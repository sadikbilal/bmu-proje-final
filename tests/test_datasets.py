import json
from collections import Counter
from fractions import Fraction

import pytest
from pydantic import ValidationError

from backend.dataset_checks import answer_mismatch, compute_answer
from backend.questions import (
    DEFAULT_DATASET,
    EVALUATION_DATASET,
    GSM8K_DATASET,
    MEB_DATASET,
    YKS_DEVELOPMENT_DATASET,
    YKS_TOPICS,
    QuestionDataset,
    load_dataset,
)
from scripts.build_evaluation_set import build, render


def test_evaluation_set_is_balanced_and_keys_are_exact():
    dataset = load_dataset(EVALUATION_DATASET)
    assert dataset.split == "evaluation" and len(dataset.questions) == 90
    for topic in ("arithmetic", "linear_equation", "polynomial"):
        assert Counter(q.difficulty for q in dataset.questions if q.topic == topic) == {
            "easy": 12,
            "medium": 12,
            "hard": 6,
        }
    for question in dataset.questions:
        assert compute_answer(question) == Fraction(question.answer.value), question.id
        assert len(question.worked_solution) >= 2


def test_evaluation_file_matches_generator():
    assert EVALUATION_DATASET.read_text(encoding="utf-8") == render(build())


def test_evaluation_set_does_not_reuse_development_questions():
    development = load_dataset(DEFAULT_DATASET).questions
    evaluation = load_dataset(EVALUATION_DATASET).questions

    def problems(questions):
        return {json.dumps(q.problem.model_dump(), sort_keys=True) for q in questions}

    def texts(questions):
        return {" ".join(q.text.casefold().split()) for q in questions}

    assert not problems(development) & problems(evaluation)
    assert not texts(development) & texts(evaluation)


def test_gsm8k_sample_keeps_source_and_license():
    dataset = load_dataset(GSM8K_DATASET)
    assert len(dataset.questions) == 100
    assert len({q.id for q in dataset.questions}) == 100
    for question in dataset.questions:
        assert question.topic == "word_problem"
        assert question.source.type == "external" and question.source.license == "MIT"
        assert question.review.method == "source_answer_key"
        assert compute_answer(question) == Fraction(question.answer.value), question.id
    assert (GSM8K_DATASET.parent / "LICENSE").read_text().startswith("MIT License")


def test_dataset_id_and_question_prefix_must_match():
    raw = json.loads(EVALUATION_DATASET.read_text(encoding="utf-8"))
    raw["questions"][0]["id"] = "DEV-ARI-099"
    with pytest.raises(ValidationError, match="uyuşmuyor"):
        QuestionDataset.model_validate(raw)


def test_external_source_is_only_for_word_problems():
    raw = json.loads(EVALUATION_DATASET.read_text(encoding="utf-8"))
    gsm = json.loads(GSM8K_DATASET.read_text(encoding="utf-8"))
    raw["questions"][0]["source"] = gsm["questions"][0]["source"]
    with pytest.raises(ValidationError, match="Dış kaynak"):
        QuestionDataset.model_validate(raw)


def test_yks_development_set_covers_every_topic_with_checked_keys():
    dataset = load_dataset(YKS_DEVELOPMENT_DATASET)
    assert dataset.schema_version == "1.1.0" and dataset.split == "development"
    assert Counter(q.topic for q in dataset.questions) == {
        topic: 2 for topic in YKS_TOPICS if topic != "geometry"
    }
    for question in dataset.questions:
        assert question.problem.kind == "computed"
        assert answer_mismatch(question) is None, question.id
        assert question.source.type == "original"


@pytest.fixture
def yks_raw():
    return json.loads(YKS_DEVELOPMENT_DATASET.read_text(encoding="utf-8"))


def test_yks_wrong_key_is_reported(yks_raw):
    yks_raw["questions"][0]["answer"]["value"] = "55"
    question = QuestionDataset.model_validate(yks_raw).questions[0]
    assert answer_mismatch(question) == "YKSD-PRB-001: anahtar=55, hesaplanan=54"


def test_algebraic_answer_is_compared_symbolically(yks_raw):
    root = next(q for q in yks_raw["questions"] if q["answer"]["type"] == "algebraic")
    root["answer"]["value"] = "sqrt(48)"
    question = next(
        q for q in QuestionDataset.model_validate(yks_raw).questions if q.id == root["id"]
    )
    assert answer_mismatch(question) is None
    root["answer"]["value"] = "5*sqrt(3)"
    question = next(
        q for q in QuestionDataset.model_validate(yks_raw).questions if q.id == root["id"]
    )
    assert answer_mismatch(question) is not None


@pytest.mark.parametrize(
    ("answer", "expression"),
    [
        ({"type": "algebraic", "value": "sqrt(16)"}, "4"),
        ({"type": "algebraic", "value": "x + 1"}, "4"),
        ({"type": "algebraic", "value": "log(8)"}, "4"),
        ({"type": "integer", "value": "4*sqrt(3)"}, "4"),
    ],
)
def test_yks_answer_types_are_enforced(yks_raw, answer, expression):
    yks_raw["questions"][0]["answer"] = answer
    yks_raw["questions"][0]["problem"]["expression"] = expression
    with pytest.raises(ValidationError):
        QuestionDataset.model_validate(yks_raw)


def test_yks_topic_requires_computed_problem(yks_raw):
    yks_raw["questions"][0]["problem"] = {"kind": "arithmetic", "expression": "3*18"}
    with pytest.raises(ValidationError, match="uyuşmuyor"):
        QuestionDataset.model_validate(yks_raw)


def test_yks_computed_expression_must_be_parseable(yks_raw):
    yks_raw["questions"][0]["problem"]["expression"] = "__import__('os')"
    question = QuestionDataset.model_validate(yks_raw).questions[0]
    with pytest.raises(ValueError, match="Desteklenmeyen"):
        compute_answer(question)


def test_meb_set_uses_exam_source_and_answer_keys():
    dataset = load_dataset(MEB_DATASET)
    assert dataset.schema_version == "1.2.0" and dataset.split == "evaluation"
    assert len(dataset.questions) == 996
    for question in dataset.questions:
        assert question.source.type == "exam" and question.problem.kind == "answer_key"
        assert question.review.method == "source_answer_key"
        assert answer_mismatch(question) is None, question.id
