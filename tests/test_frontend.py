from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "frontend" / "app.py"
QUESTIONS = [
    {
        "id": qid,
        "text": text,
        "topic": topic,
        "difficulty": "easy",
        "domain": "real",
        "assumptions": ["Gerçek sayılarda çözülür."],
        "dataset_id": "bmu-development",
        "dataset_version": "1.0.0",
        "dataset_sha256": "0" * 64,
    }
    for qid, text, topic in [
        ("DEV-ARI-005", "3/4 + 5/6 işleminin sonucunu bulunuz.", "arithmetic"),
        ("DEV-LIN-001", "x + 7 = 19 denklemini çözünüz.", "linear_equation"),
        ("DEV-POL-001", "P(x) = 2x + 3 için P(4) değerini bulunuz.", "polynomial"),
    ]
]
PROVIDERS = [
    {"id": "mock", "label": "Sahte model", "models": ["mock-v1"], "is_mock": True},
    {
        "id": "ollama",
        "label": "Yerel model (Ollama)",
        "models": ["qwen2.5:7b", "llama3.1:8b"],
        "is_mock": False,
    },
]
VERIFICATION = {
    "domain": "real",
    "numeric_mode": "exact",
    "absolute_tolerance": "0.000001",
    "relative_tolerance": "0.000001",
    "normalized_expected": "19/12",
}


def attempt(scenario: str, provider_status: str = "success", verification=None) -> dict:
    provider = {
        "status": provider_status,
        "provider_id": "mock",
        "model_id": "mock-v1",
        "prompt_version": "math-solution-v1",
        "settings": {},
        "is_mock": True,
        "scenario": scenario,
        "elapsed_ms": 1.5,
    }
    if provider_status == "success":
        provider["raw_response"] = "{}"
        provider["solution"] = {
            "steps": ["Payda 12 olur.", "9/12 + 10/12 = 19/12"],
            "final_answer": "19/12",
        }
    else:
        provider["error_code"] = "provider_timeout"
    return {
        "id": "5756006d-7d73-4f2f-ba56-6a8d682f9d6e",
        "experiment_id": "c7c1f5a8-2f0e-4b8e-9d55-1f3c4a9f1a10",
        "created_at": "2026-10-12T10:00:00Z",
        "question": QUESTIONS[0],
        "provider": provider,
        "verification": verification and {**VERIFICATION, **verification},
    }


def reply(method: str, url: str, status: int = 200, **kwargs) -> httpx.Response:
    return httpx.Response(status, request=httpx.Request(method, url), **kwargs)


class FakeApi:
    def __init__(self, solve: httpx.Response | Exception | None = None, questions=None):
        self.solve = solve
        self.questions = questions if questions is not None else QUESTIONS
        self.calls: list[tuple[str, str, dict]] = []

    def __call__(self, method: str, url: str, **kwargs):
        self.calls.append((method, url, kwargs))
        if url.endswith("/providers"):
            return reply(method, url, json=PROVIDERS)
        if url.endswith("/questions"):
            if isinstance(self.questions, Exception):
                raise self.questions
            return reply(method, url, json=self.questions)
        if isinstance(self.solve, Exception):
            raise self.solve
        return self.solve


def dev_app() -> AppTest:
    # Varsayılan küme MEB; sahte sağlayıcı testleri geliştirme kümesinde çalışır.
    page = AppTest.from_file(str(APP))
    page.session_state["dataset"] = "bmu-development"
    return page.run()


def run(api: FakeApi, scenario: str | None = None, solve: bool = False) -> AppTest:
    with patch("httpx.request", side_effect=api):
        page = dev_app()
        if scenario:
            page.selectbox(key="scenario").set_value(scenario).run()
        if solve:
            page.button(key="solve").click().run()
    assert not page.exception
    return page


def texts(elements) -> str:
    return " ".join(e.value for e in elements)


def verdict(page: AppTest) -> str:
    """Karar bandı HTML olarak çizilir: "ok|bad|warn başlık açıklama"."""
    for markup in (e.value for e in page.markdown):
        if 'class="verdict' in markup:
            return markup
    return ""


def test_questions_load_from_configured_api_and_mock_is_labeled(monkeypatch):
    monkeypatch.setenv("BMU_API_URL", "http://localhost:9000/")
    api = FakeApi()
    page = run(api)
    assert api.calls[0][:2] == ("GET", "http://localhost:9000/questions")
    assert page.selectbox(key="question").options == [f"{q['id']} · Kolay" for q in QUESTIONS]
    assert "Sahte model" in texts(page.warning)
    assert not page.error


def test_topic_filter_limits_questions():
    with patch("httpx.request", side_effect=FakeApi()):
        page = dev_app()
        page.selectbox(key="topic").set_value("polynomial").run()
    assert page.selectbox(key="question").options == ["DEV-POL-001 · Kolay"]


def test_correct_solution_shows_steps_answer_and_request_body():
    api = FakeApi(
        reply(
            "POST",
            "http://x/solve",
            201,
            json=attempt(
                "correct",
                verification={
                    "status": "correct",
                    "reason": "exact_match",
                    "normalized_candidate": "19/12",
                },
            ),
        )
    )
    page = run(api, solve=True)
    method, url, kwargs = api.calls[-1]
    assert (method, url.endswith("/solve")) == ("POST", True)
    assert kwargs["json"] == {
        "question_id": "DEV-ARI-005",
        "dataset_id": "bmu-development",
        "provider": "mock",
        "model_id": "mock-v1",
        "scenario": "correct",
    }
    assert "verdict ok" in verdict(page) and "Kesin sayısal eşitlik" in verdict(page)
    assert texts(page.markdown).count(">19/12<") == 2
    assert "Payda 12 olur" in texts(page.markdown)


def test_incorrect_solution_is_shown_as_error():
    api = FakeApi(
        reply(
            "POST",
            "http://x/solve",
            201,
            json=attempt(
                "incorrect", verification={"status": "incorrect", "reason": "value_mismatch"}
            ),
        )
    )
    page = run(api, scenario="incorrect", solve=True)
    assert api.calls[-1][2]["json"]["scenario"] == "incorrect"
    assert "verdict bad" in verdict(page) and "Yanlış" in verdict(page)


def test_unverifiable_is_neither_correct_nor_incorrect():
    api = FakeApi(
        reply(
            "POST",
            "http://x/solve",
            201,
            json=attempt(
                "unverifiable",
                verification={"status": "unverifiable", "reason": "unsupported_symbolic_root"},
            ),
        )
    )
    page = run(api, scenario="unverifiable", solve=True)
    assert "verdict warn" in verdict(page)
    assert "doğru ya da yanlış olarak sayılmaz" in verdict(page)


@pytest.mark.parametrize("status", ["timeout", "invalid_response", "provider_error"])
def test_provider_failure_is_not_a_math_error(status):
    api = FakeApi(reply("POST", "http://x/solve", 201, json=attempt("timeout", status)))
    page = run(api, scenario="timeout", solve=True)
    assert "verdict warn" in verdict(page) and "Sağlayıcı hatası" in verdict(page)
    assert "matematik hatası sayılmaz" in verdict(page)


@pytest.mark.parametrize(
    ("questions", "message"),
    [
        (httpx.ConnectError("refused"), "bağlanılamadı"),
        (httpx.ReadTimeout("slow"), "zamanında yanıt vermedi"),
        ([{"id": "eksik"}], "beklenen biçimde değil"),
    ],
)
def test_question_load_failures_offer_retry(questions, message):
    page = run(FakeApi(questions=questions))
    assert message in texts(page.error)
    assert page.button(key="retry")


def test_empty_question_list_explains_seeding():
    page = run(FakeApi(questions=[]))
    assert "seed_questions" in texts(page.info)


@pytest.mark.parametrize(
    ("solve", "message"),
    [
        (reply("POST", "http://x/solve", 503), "veritabanına erişemedi"),
        (reply("POST", "http://x/solve", 404), "bulunamadı"),
        (reply("POST", "http://x/solve", 422), "geçersiz"),
        (reply("POST", "http://x/solve", 500), "HTTP 500"),
        (reply("POST", "http://x/solve", 201, text="not JSON"), "JSON değil"),
        (reply("POST", "http://x/solve", 201, json={"id": 1}), "beklenen biçimde değil"),
        (httpx.ConnectError("refused"), "bağlanılamadı"),
    ],
)
def test_solve_failures_show_error_without_result(solve, message):
    page = run(FakeApi(solve), solve=True)
    assert message in texts(page.error)
    assert not page.success and not page.metric


def real_attempt(provider_status: str = "success", error_code: str | None = None) -> dict:
    data = attempt(
        "correct", provider_status, verification={"status": "correct", "reason": "exact_match"}
    )
    data["provider"].update(
        provider_id="ollama", model_id="llama3.1:8b", is_mock=False, scenario=None, elapsed_ms=4200
    )
    if provider_status != "success":
        data["provider"]["error_code"] = error_code
        data["verification"] = None
    return data


def run_ollama(api: FakeApi) -> AppTest:
    with patch("httpx.request", side_effect=api):
        page = dev_app()
        page.selectbox(key="provider").set_value("ollama").run()
        page.selectbox(key="model_ollama").set_value("llama3.1:8b").run()
        page.button(key="solve").click().run()
    assert not page.exception
    return page


def test_real_model_request_has_model_and_timeout_without_scenario():
    api = FakeApi(reply("POST", "http://x/solve", 201, json=real_attempt()))
    page = run_ollama(api)
    method, _, kwargs = api.calls[-1]
    assert method == "POST"
    assert kwargs["json"] == {
        "question_id": "DEV-ARI-005",
        "dataset_id": "bmu-development",
        "provider": "ollama",
        "model_id": "llama3.1:8b",
        "settings": {"timeout_seconds": 120.0},
    }
    assert kwargs["timeout"] > 120
    assert "verdict ok" in verdict(page)
    assert "Sahte" not in texts(page.warning)
    assert ">4.2 sn<" in texts(page.markdown)


def test_missing_ollama_model_shows_pull_hint():
    api = FakeApi(
        reply("POST", "http://x/solve", 201, json=real_attempt("provider_error", "model_not_found"))
    )
    page = run_ollama(api)
    assert "ollama pull" in verdict(page)


def test_long_final_answer_is_shown_in_full():
    body = attempt(
        "unverifiable", verification={"status": "unverifiable", "reason": "invalid_syntax"}
    )
    body["provider"]["solution"]["final_answer"] = "x = -2 için P(x) = 16"
    page = run(FakeApi(reply("POST", "http://x/solve", 201, json=body)), solve=True)
    assert ">x = -2 için P(x) = 16<" in texts(page.markdown)
    assert ">19/12<" in texts(page.markdown)


def test_dataset_choice_loads_its_questions_and_hides_mock():
    api = FakeApi()
    with patch("httpx.request", side_effect=api):
        page = dev_app()
        page.selectbox(key="dataset").set_value("bmu-evaluation").run()
    question_calls = [c for c in api.calls if c[1].endswith("/questions")]
    assert question_calls[-1][2]["params"] == {"dataset_id": "bmu-evaluation"}
    assert page.selectbox(key="provider").options == ["Yerel model (Ollama)"]


def test_enable_reflection_toggle_sends_flag_in_solve_request():
    api = FakeApi(
        reply(
            "POST",
            "http://x/solve",
            201,
            json=attempt(
                "correct",
                verification={
                    "status": "correct",
                    "reason": "exact_match",
                    "normalized_candidate": "19/12",
                },
            ),
        )
    )
    with patch("httpx.request", side_effect=api):
        page = dev_app()
        page.toggle(key="enable_reflection").set_value(True).run()
        page.button(key="solve").click().run()
    assert not page.exception
    assert api.calls[-1][2]["json"]["enable_reflection"] is True
