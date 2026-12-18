import json
from unittest.mock import patch

import httpx
import pytest
from pydantic import ValidationError

from backend.api_models import SolveRequest
from backend.experiments import AttemptOutcome, outcome_of, summarize_model
from backend.providers import question_input
from backend.providers.models import GenerationSettings, ProviderRequest
from backend.providers.ollama import (
    DEFAULT_MODELS,
    OllamaProvider,
    model_digests,
    ollama_models,
)
from backend.questions import Answer, load_dataset

URL = "http://ollama.test:11434"
SOLUTION = {"steps": ["Payda 12 olur.", "9/12 + 10/12 = 19/12"], "final_answer": "19/12"}


@pytest.fixture
def request_():
    question = load_dataset().questions[4]
    question = question.model_copy(update={"answer": Answer(type="integer", value="999999")})
    settings = GenerationSettings(temperature=0, seed=7, max_output_tokens=512, timeout_seconds=45)
    return ProviderRequest(
        question=question_input(question), model_id="qwen2.5:7b", settings=settings
    )


def ollama_reply(status: int = 200, **kwargs) -> httpx.Response:
    return httpx.Response(status, request=httpx.Request("POST", f"{URL}/api/chat"), **kwargs)


def chat(content: str, **extra) -> dict:
    return {
        "message": {"role": "assistant", "content": content},
        "done_reason": "stop",
        "prompt_eval_count": 120,
        "eval_count": 80,
        **extra,
    }


def generate(request, result):
    with patch("httpx.post", side_effect=[result]) as post:
        response = OllamaProvider(URL).generate(request)
    return response, post


def test_success_sends_versioned_prompt_without_answer_key(request_):
    response, post = generate(request_, ollama_reply(json=chat(json.dumps(SOLUTION))))
    (url,), kwargs = post.call_args
    assert url == f"{URL}/api/chat"
    assert kwargs["timeout"] == 45
    body = kwargs["json"]
    assert body["model"] == "qwen2.5:7b"
    assert body["stream"] is False
    assert body["options"] == {
        "temperature": 0,
        "seed": 7,
        "num_predict": 512,
        "repeat_penalty": 1.1,
    }
    assert "999999" not in json.dumps(body)
    assert response.status == "success"
    assert response.is_mock is False
    assert response.provider_id == "ollama"
    assert response.solution.final_answer == "19/12"
    assert response.usage.input_tokens == 120 and response.usage.output_tokens == 80


@pytest.mark.parametrize(
    ("result", "status", "code"),
    [
        (httpx.ReadTimeout("slow"), "timeout", "provider_timeout"),
        (httpx.ConnectError("refused"), "provider_error", "ollama_unreachable"),
        (ollama_reply(404, json={"error": "model not found"}), "provider_error", "model_not_found"),
        (ollama_reply(500, text="boom"), "provider_error", "http_500"),
        (ollama_reply(text="not json"), "provider_error", "invalid_ollama_payload"),
        (ollama_reply(json={"message": {}}), "provider_error", "invalid_ollama_payload"),
        (ollama_reply(json=chat("cevap 19/12")), "invalid_response", "invalid_response_format"),
        (
            ollama_reply(json=chat('{"steps": ["a"], "final_answer": "1"}', done_reason="length")),
            "invalid_response",
            "output_truncated",
        ),
    ],
)
def test_failures_are_classified_without_solution(request_, result, status, code):
    response, _ = generate(request_, result)
    assert response.status == status
    assert response.error_code == code
    assert response.solution is None


def test_missing_usage_is_not_invented(request_):
    data = chat(json.dumps(SOLUTION))
    del data["eval_count"]
    response, _ = generate(request_, ollama_reply(json=data))
    assert response.usage is None


def test_model_list_comes_from_environment(monkeypatch):
    monkeypatch.delenv("BMU_OLLAMA_MODELS", raising=False)
    assert ollama_models() == DEFAULT_MODELS
    monkeypatch.setenv("BMU_OLLAMA_MODELS", " qwen3:8b , gemma3:4b ,")
    assert ollama_models() == ("qwen3:8b", "gemma3:4b")


@pytest.mark.parametrize(
    "body",
    [
        {"question_id": "DEV-ARI-005", "provider": "mock", "model_id": "qwen2.5:7b"},
        {"question_id": "DEV-ARI-005", "provider": "ollama"},
        {"question_id": "DEV-ARI-005", "provider": "ollama", "model_id": "gpt-4o"},
    ],
)
def test_solve_request_rejects_unsupported_models(monkeypatch, body):
    monkeypatch.delenv("BMU_OLLAMA_MODELS", raising=False)
    with pytest.raises(ValidationError):
        SolveRequest.model_validate(body)


def test_solve_request_accepts_configured_ollama_model(monkeypatch):
    monkeypatch.delenv("BMU_OLLAMA_MODELS", raising=False)
    body = {"question_id": "DEV-ARI-005", "provider": "ollama", "model_id": "llama3.1:8b"}
    assert SolveRequest.model_validate(body).model_id == "llama3.1:8b"


def outcome(name: str, topic: str = "arithmetic", ms: float = 1000) -> AttemptOutcome:
    return AttemptOutcome(
        question_id="Q", model_id="m", topic=topic, difficulty="easy", outcome=name, elapsed_ms=ms
    )


def test_outcome_separates_provider_failures_from_math_results():
    assert outcome_of({"status": "timeout"}, None) == "timeout"
    assert outcome_of({"status": "success"}, {"status": "incorrect"}) == "incorrect"


def test_summary_keeps_failures_in_denominator():
    rows = [
        outcome("correct", ms=1000),
        outcome("correct", "polynomial", ms=2000),
        outcome("incorrect", ms=3000),
        outcome("timeout", "polynomial", ms=4000),
    ]
    summary = summarize_model("m", rows)
    assert summary.attempts == 4
    assert summary.accuracy == 0.5
    assert summary.accuracy_valid_only == pytest.approx(2 / 3)
    assert summary.outcomes["timeout"] == 1 and summary.outcomes["provider_error"] == 0
    assert summary.by_topic["polynomial"].correct == 1
    assert summary.by_topic["polynomial"].attempts == 2
    assert summary.median_ms == 2500


def test_summary_without_valid_answers_has_no_valid_only_accuracy():
    summary = summarize_model("m", [outcome("provider_error")])
    assert summary.accuracy == 0
    assert summary.accuracy_valid_only is None
    assert summary.p95_ms == 1000


def test_model_digests_record_installed_versions():
    tags = httpx.Response(
        200,
        json={"models": [{"name": "qwen2.5:7b", "digest": "abc123"}, {"name": "other:1b"}]},
        request=httpx.Request("GET", f"{URL}/api/tags"),
    )
    with patch("httpx.get", return_value=tags) as get:
        assert model_digests(["qwen2.5:7b", "llama3.1:8b"], URL) == {
            "qwen2.5:7b": "abc123",
            "llama3.1:8b": None,
        }
    assert get.call_args.args[0] == f"{URL}/api/tags"


def test_model_digests_tolerate_unreachable_server():
    with patch("httpx.get", side_effect=httpx.ConnectError("refused")):
        assert model_digests(["qwen2.5:7b"], URL) == {"qwen2.5:7b": None}
