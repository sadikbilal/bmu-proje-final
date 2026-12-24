import json

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import cascade, live, translation
from backend.cascade import CascadeConfig
from backend.main import app
from backend.providers.models import QuestionInput

QUESTION = QuestionInput(id="CUSTOM-001", text="2 + 2 kaçtır?", domain="real", assumptions=())


def stream_lines(answer: str) -> str:
    content = f'{{"restatement": "r", "steps": ["2+2=4"], "final_answer": "{answer}"}}'
    parts = [{"message": {"thinking": "düşün"}}, {"message": {"content": content[:20]}}]
    parts += [{"message": {"content": content[20:]}}]
    parts += [{"message": {"content": ""}, "done": True, "done_reason": "stop"}]
    parts[-1] |= {"prompt_eval_count": 10, "eval_count": 20}
    return "\n".join(json.dumps(p) for p in parts)


@pytest.fixture
def session():
    token = live.current.set(live.start("deneme-0001"))
    yield live.current.get()
    live.current.reset(token)


def test_stream_is_merged_like_a_normal_reply(session):
    track = session.track("m")
    transport = httpx.MockTransport(lambda r: httpx.Response(200, text=stream_lines("4")))
    with httpx.Client(transport=transport) as client:
        reply = live.stream_chat(client, "http://x/api/chat", {"model": "m"}, 5, track)
    data = reply.json()
    assert json.loads(data["message"]["content"])["final_answer"] == "4"
    assert data["message"]["thinking"] == "düşün" and data["eval_count"] == 20
    assert track.info().text == "düşün\n\nr\n2+2=4\n4"


def test_cut_stream_and_cancel_are_not_success(session):
    cut = stream_lines("4").rsplit("\n", 1)[0]
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=cut))) as c:
        with pytest.raises(httpx.RemoteProtocolError):
            live.stream_chat(c, "http://x", {}, 5, session.track("m"))
        track = session.track("m")
        track.cancel()
        with pytest.raises(live.Cancelled):
            live.stream_chat(c, "http://x", {}, 5, track)


def test_cascade_reports_tracks_and_escalation(session, monkeypatch):
    config = CascadeConfig()

    def reply(request):
        body = json.loads(request.content)
        assert body["stream"] is True
        first = body["model"] == config.stage1.model
        return httpx.Response(
            200, text=stream_lines(str(body["options"]["seed"]) if first else "1")
        )

    real = httpx.Client
    monkeypatch.setattr(cascade.httpx, "Client", lambda: real(transport=httpx.MockTransport(reply)))
    result = cascade.solve(QUESTION, config)
    info = live.snapshot("deneme-0001")
    assert result.escalated and result.final_answer == "1"
    assert [t.model for t in info.tracks] == [config.stage1.model] * 3 + [config.stage2.model]
    assert info.tracks[3].state == "done" and info.tracks[3].answer == "1"


def test_warm_up_uses_the_solving_context_length(monkeypatch):
    sent = {}

    def post(url, json, timeout):
        sent.update(json)
        return httpx.Response(200, json={}, request=httpx.Request("POST", url))

    monkeypatch.setattr(cascade.httpx, "post", post)
    config = CascadeConfig()
    assert cascade.warm_up(config)
    assert sent["model"] == config.stage1.model and sent["messages"] == []
    assert sent["options"] == {"num_ctx": config.stage1.num_ctx}


def test_live_endpoint_and_header_validation():
    client = TestClient(app)
    assert client.get("/live/bilinmeyen-1").json() == {"tracks": []}
    client.get("/health", headers={"X-Canli-Id": "gecerli-kimlik"})
    client.get("/health", headers={"X-Canli-Id": "../kotu kimlik"})
    assert "gecerli-kimlik" in live._sessions and "../kotu kimlik" not in live._sessions
    assert live.current.get() is None


def test_turkish_solution_is_shown_when_answers_are_equal():
    english = ["Let w be the weight of one lemon.", "Thus B is 120."]
    attempts = [
        cascade.Attempt("m", 0, 1.0, "success", "240", steps=english),
        cascade.Attempt(
            "m", 1, 1.0, "success", "240.0", steps=["Bir limon w gram olsun.", "B=120"]
        ),
    ]
    result = cascade.CascadeResult("240", "yüksek", False, attempts, None, 1.0)
    assert result.solution is attempts[1]


def test_translation_keeps_steps_whose_numbers_change(monkeypatch):
    english = ["Let the basket be B and the lemon w.", "Thus B is 120.", "So the total is 240."]
    turkish = ["Sepet B, limon w olsun.", "Buna göre B = 120.", "Toplam 241 olur."]

    def post(url, json, timeout):
        content = translation.json.dumps({"steps": turkish})
        request = httpx.Request("POST", url)
        return httpx.Response(200, json={"message": {"content": content}}, request=request)

    translation._translate.cache_clear()
    monkeypatch.setattr(translation.httpx, "post", post)
    assert translation.turkish_steps(english, None) == ([*turkish[:2], english[2]], True)
    assert translation.turkish_steps(turkish, None) == (turkish, False)


def test_translation_failure_keeps_original_steps(monkeypatch):
    english = ["Let the answer be x.", "Then the value of x is 5 and we are done."]

    def post(url, json, timeout):
        raise httpx.ConnectError("kapalı")

    translation._translate.cache_clear()
    monkeypatch.setattr(translation.httpx, "post", post)
    assert translation.turkish_steps(english, None) == (english, False)
