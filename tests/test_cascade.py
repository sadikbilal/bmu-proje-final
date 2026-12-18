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
