import json
import socket
import subprocess
import sys

import pytest
from pydantic import ValidationError

from backend.providers import question_input
from backend.providers.mock import SCENARIOS, MockProvider
from backend.providers.models import GenerationSettings, ProviderRequest, Solution
from backend.providers.parsing import parse_solution
from backend.providers.prompts import build_messages
from backend.questions import Answer, load_dataset
from backend.verification import VerificationRequest
from backend.verification.engine import evaluate


@pytest.fixture
def question():
    return load_dataset().questions[4]


def test_projection_and_prompt_exclude_answer_and_internal_fields(question):
    question = question.model_copy(
        update={
            "answer": Answer(type="integer", value="999999"),
            "worked_solution": ["PRIVATE_SOLUTION", "PRIVATE_SOLUTION"],
        }
    )
    request = ProviderRequest(question=question_input(question))
    assert set(request.question.model_dump()) == {"id", "text", "domain", "assumptions"}
    serialized = request.model_dump_json() + json.dumps(build_messages(request))
    assert "999999" not in serialized
    assert "PRIVATE_SOLUTION" not in serialized
    with pytest.raises(ValidationError):
        ProviderRequest(question=question.model_dump())


def test_mock_does_not_read_dataset_or_use_network(question, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Dataset/network access forbidden")

    monkeypatch.setattr("backend.questions.load_dataset", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    changed = question.model_copy(update={"answer": Answer(type="integer", value="999999")})
    response = MockProvider().generate(ProviderRequest(question=question_input(changed)))
    assert response.solution.final_answer == "19/12"


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_repeat_calls_are_deterministic_except_measured_time(question, scenario):
    settings = GenerationSettings(temperature=0.5, seed=42, max_output_tokens=256)
    request = ProviderRequest(question=question_input(question), settings=settings)
    provider = MockProvider(scenario)
    first, second = provider.generate(request), provider.generate(request)
    assert first.model_dump(exclude={"elapsed_ms"}) == second.model_dump(exclude={"elapsed_ms"})
    assert first.is_mock is True
    assert first.provider_id == "mock"
    assert first.model_id == "mock-v1"
    assert first.prompt_version == "math-solution-v1"
    assert first.settings == settings
    assert first.usage is None  # Gerçek token kullanımı uydurulmaz.
    assert first.elapsed_ms >= 0


@pytest.mark.parametrize("scenario", ["correct", "incorrect", "unverifiable"])
def test_all_fixtures_produce_expected_verification_class(scenario):
    for question in load_dataset().questions:
        response = MockProvider(scenario).generate(
            ProviderRequest(question=question_input(question))
        )
        assert response.status == "success", question.id
        actual = evaluate(
            VerificationRequest(
                candidate=response.solution.final_answer,
                expected=question.answer.value,
            )
        )
        assert actual.status == scenario, question.id


def test_invalid_format_has_raw_response_but_no_solution(question):
    response = MockProvider("malformed").generate(
        ProviderRequest(question=question_input(question))
    )
    assert response.status == "invalid_response"
    assert response.error_code == "invalid_response_format"
    assert response.raw_response
    assert response.solution is None


def test_timeout_is_a_provider_failure_without_fake_solution(question):
    response = MockProvider("timeout").generate(ProviderRequest(question=question_input(question)))
    assert response.status == "timeout"
    assert response.error_code == "provider_timeout"
    assert response.solution is None
    assert response.raw_response is None


@pytest.mark.parametrize("change", [{"text": "Yeni soru"}, {"assumptions": ("Yeni varsayım",)}])
def test_same_id_with_changed_prompt_is_rejected(question, change):
    item = question_input(question).model_copy(update=change)
    response = MockProvider().generate(ProviderRequest(question=item))
    assert response.error_code == "fixture_prompt_mismatch"


def test_unknown_question_and_model_are_controlled_errors(question):
    item = question_input(question).model_copy(update={"id": "UNKNOWN"})
    assert MockProvider().generate(ProviderRequest(question=item)).error_code == "unknown_question"
    response = MockProvider().generate(
        ProviderRequest(
            question=question_input(question),
            model_id="real-model",
        )
    )
    assert response.error_code == "unsupported_model"


def test_missing_fixture_is_a_controlled_error(question, tmp_path, monkeypatch):
    monkeypatch.setattr("backend.providers.mock.FIXTURES", tmp_path / "absent.json")
    response = MockProvider().generate(ProviderRequest(question=question_input(question)))
    assert response.error_code == "fixture_error"


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        '{"steps": [], "final_answer": "1"}',
        '{"steps": ["ok"], "final_answer": true}',
        '{"steps": ["ok"], "final_answer": " "}',
        '{"steps": ["ok"]}',
        '{"steps": ["ok"], "final_answer": "1", "answer_key": "1"}',
        '{"steps": ["ok"], "final_answer": "1", "final_answer": "2"}',
        '```json\n{"steps": ["ok"], "final_answer": "1"}\n```',
        "x" * 65537,
    ],
    ids=lambda raw: raw if len(raw) < 80 else f"{len(raw)}-karakter",
)
def test_parser_rejects_invalid_responses(raw):
    with pytest.raises(ValueError):
        parse_solution(raw)


def test_parser_returns_steps_and_final_answer_separately():
    solution = parse_solution('{"steps": ["1+1=2"], "final_answer": "2"}')
    assert solution == Solution(steps=["1+1=2"], final_answer="2")


def test_parser_coerces_numeric_final_answer_to_string():
    solution_int = parse_solution('{"steps": ["1+1=2"], "final_answer": 42}')
    assert solution_int.final_answer == "42"
    solution_float = parse_solution('{"steps": ["1+1=2"], "final_answer": 2.5}')
    assert solution_float.final_answer == "2.5"
    with pytest.raises(ValueError):
        parse_solution('{"steps": ["1+1=2"], "final_answer": true}')


@pytest.mark.parametrize(
    ("raw_answer", "expected"),
    [
        (r"\frac{1}{512}", "1/512"),
        (r"$\frac{1}{2}$", "1/2"),
        (r"\boxed{\frac{1}{2}}", "1/2"),
        ("f'(1) = 0", "0"),
        ("P = 1/512", "1/512"),
        ("1/512.", "1/512"),
        ("(1/512)", "1/512"),
        ("x = 3", "x = 3"),
        (r"\dfrac{-1}{2}", "-1/2"),
        (r"\text{Sonuç: } 42", "42"),
    ],
)
def test_solution_normalizes_latex_and_prefixes(raw_answer, expected):
    sol = Solution(steps=["Adım 1"], final_answer=raw_answer)
    assert sol.final_answer == expected


@pytest.mark.parametrize(
    "settings",
    [
        {"temperature": float("nan")},
        {"timeout_seconds": 0},
        {"max_output_tokens": True},
        {"max_output_tokens": -1},
        {"seed": -1},
    ],
)
def test_invalid_generation_settings_are_rejected(settings):
    with pytest.raises(ValidationError):
        GenerationSettings(**settings)


@pytest.mark.parametrize(
    "scenario", ["malformed", "timeout", "correct", "incorrect", "unverifiable"]
)
def test_demo_keeps_provider_errors_separate_from_verification(scenario):
    process = subprocess.run(
        [sys.executable, "-m", "scripts.demo_provider", "--scenario", scenario],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert process.returncode == 0, process.stderr
    payload = json.loads(process.stdout)
    assert payload["provider"]["is_mock"] is True
    if scenario in {"malformed", "timeout"}:
        assert payload["verification"] is None
    else:
        assert payload["verification"]["status"] == scenario
