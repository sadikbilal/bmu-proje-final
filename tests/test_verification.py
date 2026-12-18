import json
import subprocess
from decimal import Decimal
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from backend.questions import load_dataset
from backend.verification import VerificationRequest, verify_answer, verify_question
from backend.verification.engine import evaluate


@pytest.mark.parametrize(
    ("candidate", "expected", "status", "reason"),
    [
        ("2/4", "1/2", "correct", "exact_match"),
        ("−3/6", "-1/2", "correct", "exact_match"),
        ("0.5", "1/2", "correct", "exact_match"),
        ("1e-3", "1/1000", "correct", "exact_match"),
        ("0.1 + 0.2", "0.3", "correct", "exact_match"),
        ("sqrt(8)/2", "sqrt(2)", "correct", "exact_match"),
        ("72*2^(1/3)", "72*cbrt(2)", "correct", "exact_match"),
        ("72*2^{1/3}", "72*2**(1/3)", "correct", "exact_match"),
        ("∛8", "2", "correct", "exact_match"),
        ("cbrt(-8)", "-2", "correct", "exact_match"),
        (r"\sqrt[3]{27}", "3", "correct", "exact_match"),
        ("15,6", "15.6", "correct", "exact_match"),
        ("0,24", "6/25", "correct", "exact_match"),
        ("x = 1,5", "3/2", "correct", "exact_match"),
        ("8^(2/3)", "4", "correct", "exact_match"),
        ("2**(-1/3)", "1/cbrt(2)", "correct", "exact_match"),
        ("√16", "4", "correct", "exact_match"),
        ("-1/2", "1/2", "incorrect", "value_mismatch"),
        ("0.333333", "1/3", "incorrect", "value_mismatch"),
        ("1/0", "1", "unverifiable", "undefined_answer"),
        ("0/0", "0", "unverifiable", "undefined_answer"),
        ("0**0", "1", "unverifiable", "undefined_answer"),
        ("sqrt(-1)", "1", "unverifiable", "undefined_answer"),
        ("x-x+1", "1", "unverifiable", "unexpected_variable"),
        ("x = 3", "3", "correct", "exact_match"),
        ("x=17/5", "17/5", "correct", "exact_match"),
        ("x = -2", "2", "incorrect", "value_mismatch"),
        ("x = x + 1", "1", "unverifiable", "unexpected_variable"),
        ("x =", "1", "unverifiable", "empty_answer"),
        ("x == 3", "3", "unverifiable", "unsupported_syntax"),
        ("y = 3", "3", "unverifiable", "invalid_syntax"),
        ("x = 3 = 3", "3", "unverifiable", "invalid_syntax"),
        ("x=2 için P(x) = 5", "5", "unverifiable", "invalid_syntax"),
        ("", "1", "unverifiable", "empty_answer"),
        ("1", "1/0", "unverifiable", "invalid_reference"),
        ("1", "x", "unverifiable", "invalid_reference"),
    ],
)
def test_numeric_answers(candidate, expected, status, reason):
    actual = evaluate(VerificationRequest(candidate=candidate, expected=expected))
    assert (actual.status, actual.reason) == (status, reason)


@pytest.mark.parametrize(
    ("candidate", "expected", "absolute", "relative", "status"),
    [
        ("0.333333", "1/3", "0.000001", "0", "correct"),
        ("1.001", "1", "0.001", "0", "correct"),
        ("1.0010001", "1", "0.001", "0", "incorrect"),
        ("0.001", "0", "0.001", "0.1", "correct"),
        ("0.001001", "0", "0.001", "0.1", "incorrect"),
        ("1001", "1000", "0", "0.001", "correct"),
        ("1001.01", "1000", "0", "0.001", "incorrect"),
        ("-1001", "-1000", "0", "0.001", "correct"),
        ("1.01", "1", "0", "0", "incorrect"),
    ],
)
def test_tolerance_boundaries(candidate, expected, absolute, relative, status):
    actual = evaluate(
        VerificationRequest(
            candidate=candidate,
            expected=expected,
            numeric_mode="tolerant",
            absolute_tolerance=Decimal(absolute),
            relative_tolerance=Decimal(relative),
        )
    )
    assert actual.status == status
    assert actual.absolute_tolerance == absolute
    assert actual.relative_tolerance == relative


@pytest.mark.parametrize(
    ("candidate", "expected", "domain", "status", "reason"),
    [
        ("(x+1)^2", "x^2+2*x+1", "real", "correct", "symbolic_match"),
        ("x+2", "x+1", "real", "incorrect", "expression_mismatch"),
        ("(x^2-1)/(x-1)", "x+1", "real", "incorrect", "domain_mismatch"),
        ("x/x", "1", "real", "incorrect", "domain_mismatch"),
        ("x/x", "1", "positive", "correct", "symbolic_match"),
        ("x/x", "1", "nonnegative", "incorrect", "domain_mismatch"),
        ("0*(1/x)", "0", "real", "incorrect", "domain_mismatch"),
        ("1/(1/x)", "x", "real", "incorrect", "domain_mismatch"),
        ("x^0", "1", "real", "incorrect", "domain_mismatch"),
        ("x^0", "1", "positive", "correct", "symbolic_match"),
        ("x**-1", "1/x", "real", "correct", "symbolic_match"),
        ("(x^2-1)/(x-1)", "(x+1)*(x-1)/(x-1)", "real", "correct", "symbolic_match"),
        ("1/(x^2+1)", "1/(1+x^2)", "real", "correct", "symbolic_match"),
        ("(x+1)/(x+1)", "1", "positive", "correct", "symbolic_match"),
        ("sqrt(x^2)", "x", "real", "unverifiable", "unsupported_symbolic_root"),
        ("sqrt(x)", "x", "positive", "unverifiable", "unsupported_symbolic_root"),
        ("sin(x)", "x", "real", "unverifiable", "unsupported_syntax"),
        ("sqrt(2)*x", "x", "real", "unverifiable", "unsupported_expression"),
        ("x", "sqrt(x)", "real", "unverifiable", "invalid_reference"),
        ("1.000001*x", "x", "real", "incorrect", "expression_mismatch"),
    ],
)
def test_symbolic_equivalence_and_domains(candidate, expected, domain, status, reason):
    actual = evaluate(
        VerificationRequest(
            candidate=candidate,
            expected=expected,
            domain=domain,
            answer_type="expression",
        )
    )
    assert (actual.status, actual.reason) == (status, reason)


@pytest.mark.parametrize(
    "candidate",
    [
        "__import__('os').system('true')",
        "x.__class__",
        "[1,2]",
        "True",
        "lambda: 1",
        "sqrt(1, 2)",
        "sqrt(x=1)",
        "sum([1])",
        "pi",
        "y",
        "1//2",
        "1%2",
        "'1'",
        "1 # comment",
        "nan",
        "inf",
        "0x10",
        "1_000",
        "2x",
        r"\frac{1}{2}",
    ],
)
def test_unsupported_input_is_not_marked_incorrect(candidate):
    actual = evaluate(VerificationRequest(candidate=candidate, expected="1"))
    assert actual.status == "unverifiable"


@pytest.mark.parametrize(
    "candidate",
    [
        "1" * 257,
        "2**999999",
        "((2**6)**6)**6",
        "1e9999",
        "1234567890123",
        "+".join(["1"] * 40),
        "-" * 20 + "1",
    ],
)
def test_complexity_limits(candidate):
    actual = evaluate(VerificationRequest(candidate=candidate, expected="1"))
    assert actual.status == "unverifiable"
    assert actual.reason in {"input_too_long", "complexity_limit"}


def test_all_dataset_answers_match_exactly():
    for question in load_dataset().questions:
        actual = evaluate(
            VerificationRequest(
                candidate=question.answer.value,
                expected=question.answer.value,
            )
        )
        assert actual.status == "correct", question.id


def test_public_service_runs_in_worker_and_supports_question_adapter():
    question = load_dataset().questions[4]
    actual = verify_question(question, "38/24")
    assert (actual.status, actual.reason) == ("correct", "exact_match")
    assert actual.normalized_candidate == "19/12"


def test_public_symbolic_service_preserves_domain_holes():
    actual = verify_answer(
        VerificationRequest(
            candidate="x/x",
            expected="1",
            answer_type="expression",
        )
    )
    assert (actual.status, actual.reason) == ("incorrect", "domain_mismatch")
    assert actual.candidate_domain != actual.expected_domain


def test_real_worker_timeout_and_next_call_recovers():
    request = VerificationRequest(candidate="1", expected="1")
    actual = verify_answer(request, timeout_seconds=0.001)
    assert (actual.status, actual.reason) == ("unverifiable", "timeout")
    assert verify_answer(request).status == "correct"


@pytest.mark.parametrize(
    "failure", [OSError("start failed"), subprocess.TimeoutExpired("worker", 3)]
)
def test_worker_failures_are_unverifiable(failure):
    with patch("backend.verification.subprocess.run", side_effect=failure):
        actual = verify_answer(VerificationRequest(candidate="1", expected="1"))
    assert actual.status == "unverifiable"
    assert actual.reason in {"worker_error", "timeout"}


@pytest.mark.parametrize("output", ["not json", json.dumps({"status": "correct"})])
def test_corrupted_worker_response_is_unverifiable(output):
    with patch(
        "backend.verification.subprocess.run",
        return_value=subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=output,
        ),
    ):
        actual = verify_answer(VerificationRequest(candidate="1", expected="1"))
    assert actual.reason == "worker_error"


def test_oversized_input_never_starts_worker():
    with patch("backend.verification.subprocess.run") as run:
        actual = verify_answer(VerificationRequest(candidate="1" * 257, expected="1"))
    assert actual.reason == "input_too_long"
    run.assert_not_called()


@pytest.mark.parametrize("tolerance", ["-1", "NaN", "Infinity"])
def test_invalid_tolerances_are_rejected(tolerance):
    with pytest.raises(ValidationError):
        VerificationRequest(candidate="1", expected="1", absolute_tolerance=tolerance)


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf"), 31])
def test_invalid_time_budget_is_rejected(timeout):
    with pytest.raises(ValueError):
        verify_answer(VerificationRequest(candidate="1", expected="1"), timeout_seconds=timeout)


def test_assignment_is_flagged_and_versioned():
    plain = evaluate(VerificationRequest(candidate="3", expected="3"))
    assigned = evaluate(VerificationRequest(candidate="x = 3", expected="3"))
    assert not plain.accepted_assignment
    assert assigned.accepted_assignment
    assert assigned.verifier_version == plain.verifier_version == "3"


def test_unverifiable_answer_still_reports_expected_value():
    actual = evaluate(VerificationRequest(candidate="x=2 için P(x) = 5", expected="10/2"))
    assert actual.status == "unverifiable"
    assert actual.normalized_expected == "5"
