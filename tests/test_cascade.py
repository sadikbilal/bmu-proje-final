from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend import cascade
from backend.cascade import Attempt, CascadeConfig, CascadeResult, decide, final_answer
from backend.database import get_session
from backend.main import app
from backend.providers.models import QuestionInput

QUESTION = QuestionInput(id="CUSTOM-001", text="2 + 2 kaçtır?", domain="real", assumptions=())


def test_unanimous_equivalent_answers_are_accepted():
    decision = decide(["16", "16.0", "32/2"])
    assert decision.unanimous and decision.answer == "16" and decision.votes == 3


def test_missing_or_different_answers_break_unanimity():
    assert not decide(["3", None, "3"]).unanimous
    assert not decide(["3", "4", "3"]).unanimous
    assert decide([None, None, None]).answer is None


def test_confidence_after_escalation():
    decision = decide(["3", None, "4"])
    assert final_answer(decision, ["3", None, "4"], "4") == ("4", "orta")
    assert final_answer(decision, ["3", None, "4"], "7") == ("7", "düşük")
    # Aşama 2 de cevap veremezse aşama 1 çoğunluk adayı, güven düşük.
    assert final_answer(decision, ["3", None, "4"], None) == ("3", "düşük")


def fake_ollama(answers: dict[str, list[str]]):
    """Model adına göre sırayla cevap dönen sahte Ollama."""
    calls: list[dict] = []

    def post(self, url, json, timeout):
        calls.append(json)
        answer = answers[json["model"]][json["options"]["seed"]]
        content = f'{{"restatement": "r", "steps": ["s"], "final_answer": "{answer}"}}'
        return httpx.Response(
            200,
            json={
                "message": {"content": content},
                "done_reason": "stop",
                "prompt_eval_count": 10,
                "eval_count": 20,
            },
            request=httpx.Request("POST", url),
        )

    return calls, patch.object(httpx.Client, "post", post)


def test_solve_stops_after_unanimous_stage1():
    config = CascadeConfig()
    calls, patcher = fake_ollama({config.stage1.model: ["4", "4", "4"]})
    with patcher:
        result = cascade.solve(QUESTION, config)
    assert (result.final_answer, result.confidence, result.escalated) == ("4", "yüksek", False)
    assert len(calls) == 3 and all(c["model"] == config.stage1.model for c in calls)
    assert calls[0]["think"] == "medium" and calls[0]["options"]["num_predict"] == 8192


def test_solve_escalates_without_unanimity():
    config = CascadeConfig()
    calls, patcher = fake_ollama({config.stage1.model: ["4", "5", "4"], config.stage2.model: ["4"]})
    with patcher:
        result = cascade.solve(QUESTION, config)
    assert (result.final_answer, result.confidence, result.escalated) == ("4", "orta", True)
    assert calls[-1]["model"] == config.stage2.model
    assert result.solution is result.stage2


def test_solve_v3_endpoint_scores_with_expected_answer():
    result = CascadeResult(
        final_answer="19/12",
        confidence="yüksek",
        escalated=False,
        stage1=[
            Attempt("m", s, 1.0, "success", "19/12", "r", ["3/4 + 5/6 = 19/12"], 5)
            for s in range(3)
        ],
        stage2=None,
        elapsed_s=1.0,
    )

    class NoDb:
        def commit(self):
            pass

    app.dependency_overrides[get_session] = lambda: NoDb()
    try:
        with patch.object(cascade, "solve", return_value=result), TestClient(app) as client:
            reply = client.post(
                "/solve_v3", json={"text": "3/4 + 5/6 kaçtır?", "expected": "19/12"}
            )
            missing = client.post("/solve_v3", json={})
    finally:
        app.dependency_overrides.clear()
    body = reply.json()
    assert reply.status_code == 200
    assert body["final_answer"] == "19/12" and body["confidence"] == "yüksek"
    assert body["verification"]["status"] == "correct"
    assert body["steps"] == ["3/4 + 5/6 = 19/12"] and len(body["stage1"]) == 3
    assert missing.status_code == 422


def test_cascade_config_from_env(monkeypatch):
    monkeypatch.setenv("BMU_V3_STAGE1_MODEL", "gemma4:12b")
    monkeypatch.setenv("BMU_V3_STAGE1_THINK", "true")
    monkeypatch.setenv("BMU_V3_STAGE1_SAMPLES", "2")
    monkeypatch.setenv("BMU_V3_STAGE2_MODEL", "nemotron-3.5-lightning:latest")
    monkeypatch.setenv("BMU_V3_STAGE2_THINK", "medium")
    monkeypatch.setenv("BMU_V3_EARLY_STOP", "false")
    cfg = CascadeConfig.from_env()
    assert cfg.stage1.model == "gemma4:12b"
    assert cfg.stage1.think is True
    assert cfg.stage1.samples == 2
    assert cfg.stage2.model == "nemotron-3.5-lightning:latest"
    assert cfg.stage2.think == "medium"
    assert cfg.early_stop is False


def test_cascade_cache_hits_on_repeated_question():
    cascade.clear_cache()
    config = CascadeConfig()
    calls, patcher = fake_ollama({config.stage1.model: ["4", "4", "4"]})
    with patcher:
        first = cascade.solve(QUESTION, config, use_cache=True)
        second = cascade.solve(
            QuestionInput(
                id="CUSTOM-002", text="  2 + 2   kaçtır? ", domain="real", assumptions=()
            ),
            config,
            use_cache=True,
        )
    assert first.cache_hit is False
    assert second.cache_hit is True
    assert second.final_answer == "4"
    assert len(calls) == 3  # İkinci çağrı Ollama'ya gitmedi.
    assert cascade.cache_stats()["hits"] == 1
    cascade.clear_cache()


def test_solution_prefers_attempt_without_step_errors():
    result = CascadeResult(
        final_answer="4",
        confidence="yüksek",
        escalated=False,
        stage1=[
            Attempt("m", 0, 1.0, "success", "4", "r", ["2 + 2 = 5", "Sonuç 4"], 5),
            Attempt("m", 1, 1.0, "success", "4", "r", ["2 + 2 = 4"], 5),
        ],
        stage2=None,
        elapsed_s=1.0,
    )
    assert result.solution is not None
    assert result.solution.seed == 1


def test_v3_status_endpoint():
    with (
        patch("backend.providers.ollama.model_digests", return_value={"gpt-oss:latest": "abc"}),
        TestClient(app) as client,
    ):
        reply = client.get("/v3/status")
    assert reply.status_code == 200
    body = reply.json()
    assert body["stage1"]["model"] == "gpt-oss:latest"
    assert body["stage1"]["installed"] is True
    assert "cache" in body


def test_solve_subject_endpoint():
    content = (
        '{"restatement": "Kuvvet hesaplanır.", '
        '"steps": ["F = m * a = 2 * 5 = 10 N"], "final_answer": "10 N"}'
    )
    fake_reply = httpx.Response(
        200,
        json={
            "message": {"content": content},
            "done_reason": "stop",
            "prompt_eval_count": 20,
            "eval_count": 30,
        },
        request=httpx.Request("POST", "http://127.0.0.1:11434/api/chat"),
    )
    with patch("httpx.post", return_value=fake_reply), TestClient(app) as client:
        reply = client.post(
            "/solve_subject",
            json={
                "text": "2 kg kütleli cisme 5 m/s^2 ivme kazandıran kuvvet kaç N'dur?",
                "subject": "physics",
            },
        )
    assert reply.status_code == 200
    body = reply.json()
    assert body["status"] == "success"
    assert body["subject"] == "physics"
    assert body["final_answer"] == "10 N"
    assert body["output_tokens"] == 30


def test_cross_model_stage1_verifier_from_env(monkeypatch):
    monkeypatch.setenv("BMU_V3_STAGE1_MODEL", "gpt-oss:latest")
    monkeypatch.setenv("BMU_V3_STAGE1_SAMPLES", "2")
    monkeypatch.setenv("BMU_V3_STAGE1_VERIFIER_MODEL", "nemotron-3.5-lightning:latest")
    monkeypatch.setenv("BMU_V3_STAGE1_VERIFIER_THINK", "medium")
    cfg = CascadeConfig.from_env()
    plan = cfg.stage1_calls()
    assert [(s.model, seed) for s, seed in plan] == [
        ("gpt-oss:latest", 0),
        ("gpt-oss:latest", 1),
        ("nemotron-3.5-lightning:latest", 0),
    ]


def test_cross_model_stage1_escalates_on_disagreement():
    config = CascadeConfig(
        stage1=cascade.StageConfig("gpt-oss:latest", "medium", 8192, 12288, 2),
        stage1_verifiers=(
            cascade.StageConfig("nemotron-3.5-lightning:latest", "medium", 8192, 12288, 1),
        ),
        stage2=cascade.StageConfig("qwen3.6:35b-a3b", True, 12288, 16384, 1),
    )
    calls, patcher = fake_ollama(
        {
            "gpt-oss:latest": ["1", "1"],
            "nemotron-3.5-lightning:latest": ["3"],
            "qwen3.6:35b-a3b": ["3"],
        }
    )
    with patcher:
        result = cascade.solve(QUESTION, config)
    assert result.escalated is True
    assert result.final_answer == "3"
    assert result.confidence == "orta"
    assert calls[-1]["model"] == "qwen3.6:35b-a3b"


def test_solve_vision_endpoint_strips_data_url_prefix():
    content = (
        '{"restatement": "Dik üçgen hipotenüsü.", '
        '"steps": ["6^2 + 8^2 = 100", "x = 10"], "final_answer": "10"}'
    )
    fake_reply = httpx.Response(
        200,
        json={
            "message": {"content": content},
            "done_reason": "stop",
            "prompt_eval_count": 50,
            "eval_count": 40,
        },
        request=httpx.Request("POST", "http://127.0.0.1:11434/api/chat"),
    )
    with patch("httpx.post", return_value=fake_reply) as mock_post, TestClient(app) as client:
        reply = client.post(
            "/solve_vision",
            json={
                "image_base64": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUg==",
                "subject": "math",
            },
        )
    assert reply.status_code == 200
    body = reply.json()
    assert body["status"] == "success"
    assert body["model"] == "gemma4:12b"
    assert body["final_answer"] == "10"
    sent_images = mock_post.call_args.kwargs["json"]["messages"][1]["images"]
    assert sent_images == ["iVBORw0KGgoAAAANSUhEUg=="]
