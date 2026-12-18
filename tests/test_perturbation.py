from backend.dataset_checks import answer_mismatch
from backend.perturbation import (
    QuestionComparison,
    can_perturb,
    compute_contamination_report,
    perturb_question,
)
from backend.questions import DEFAULT_DATASET, EVALUATION_DATASET, load_dataset


def test_can_perturb():
    dataset = load_dataset(DEFAULT_DATASET)
    ari_q = next(q for q in dataset.questions if q.problem.kind == "arithmetic")
    lin_q = next(q for q in dataset.questions if q.problem.kind == "linear_equation")
    pol_q = next(q for q in dataset.questions if q.problem.kind == "polynomial")

    assert can_perturb(ari_q) is True
    assert can_perturb(lin_q) is True
    assert can_perturb(pol_q) is True


def test_perturb_arithmetic():
    dataset = load_dataset(DEFAULT_DATASET)
    q = next(q for q in dataset.questions if q.id == "DEV-ARI-001")
    # Orijinal: 18 + 27 - 9 = 36
    assert q.answer.value == "36"

    perturbed = perturb_question(q, delta=2)
    # 20 + 29 - 11 = 38
    assert perturbed.answer.value == "38"
    assert "20 + 29 - 11" in perturbed.text
    assert perturbed.problem.expression == "20 + 29 - 11"


def test_perturb_linear_equation():
    dataset = load_dataset(DEFAULT_DATASET)
    q = next(q for q in dataset.questions if q.id == "DEV-LIN-001")
    # Orijinal: x + 7 = 19 => x = 12
    assert q.answer.value == "12"

    perturbed = perturb_question(q, delta=3)
    # Yeni: x = 12 + 3 = 15
    assert perturbed.answer.value == "15"
    assert perturbed.problem.b == "10"
    assert perturbed.problem.d == "25"


def test_perturb_polynomial():
    dataset = load_dataset(DEFAULT_DATASET)
    q = next(q for q in dataset.questions if q.id == "DEV-POL-001")
    orig_val = int(q.answer.value)

    perturbed = perturb_question(q, delta=1)
    # x değiştiği için değer de değişir
    assert perturbed.problem.x != q.problem.x
    assert int(perturbed.answer.value) != orig_val
    assert f"P({perturbed.problem.x})" in perturbed.text


def test_perturb_fractional_linear_and_polynomial():
    dataset = load_dataset(DEFAULT_DATASET)
    # DEV-LIN-009: (2/3)x - 5/6 = (1/4)x + 7/12 => x = 17/5
    lin_q = next(q for q in dataset.questions if q.id == "DEV-LIN-009")
    p_lin = perturb_question(lin_q, delta=2)
    assert p_lin.answer.type == "rational"
    assert p_lin.answer.value == "27/5"
    assert answer_mismatch(p_lin) is None

    # DEV-POL-010: P(x) = (3/2)x^3 - (5/4)x^2 + (1/2)x - 1, P(2/3) = -7/9
    pol_q = next(q for q in dataset.questions if q.id == "DEV-POL-010")
    p_pol = perturb_question(pol_q, delta=1)
    assert p_pol.problem.x == "5/3"
    assert "P(5/3)" in p_pol.text
    assert answer_mismatch(p_pol) is None


def test_all_dev_and_eval_questions_perturb_validly():
    for path in (DEFAULT_DATASET, EVALUATION_DATASET):
        dataset = load_dataset(path)
        for q in dataset.questions:
            assert can_perturb(q), q.id
            perturbed = perturb_question(q, delta=2)
            assert answer_mismatch(perturbed) is None, q.id
            assert perturbed.text != q.text, q.id


def test_compute_contamination_report():
    comparisons = [
        QuestionComparison(
            question_id="Q1",
            topic="arithmetic",
            original_expected="10",
            perturbed_expected="12",
            original_answer="10",
            perturbed_answer="12",
            original_correct=True,
            perturbed_correct=True,
            memorization_detected=False,
        ),
        QuestionComparison(
            question_id="Q2",
            topic="arithmetic",
            original_expected="20",
            perturbed_expected="24",
            original_answer="20",
            perturbed_answer="15",
            original_correct=True,
            perturbed_correct=False,
            memorization_detected=True,
        ),
        QuestionComparison(
            question_id="Q3",
            topic="linear_equation",
            original_expected="5",
            perturbed_expected="7",
            original_answer="0",
            perturbed_answer="0",
            original_correct=False,
            perturbed_correct=False,
            memorization_detected=False,
        ),
    ]

    report = compute_contamination_report(
        model_id="mock-model",
        dataset_id="bmu-development",
        comparisons=comparisons,
    )

    # 3 sorudan:
    # Orijinal: 2 doğru (Q1, Q2) -> %66.67 (0.6667)
    # Pertürbe: 1 doğru (Q1) -> %33.33 (0.3333)
    # Düşüş: 0.3334
    # Contamination Index: 0.3334 / 0.6667 ~ 0.50
    assert report.total_evaluated == 3
    assert report.original_correct == 2
    assert report.perturbed_correct == 1
    assert abs(report.accuracy_drop - 0.3334) < 1e-3
    assert abs(report.contamination_index - 0.5) < 1e-2
    assert len(report.details) == 3
