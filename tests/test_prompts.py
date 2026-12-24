import hashlib
import json
from unittest.mock import patch

import httpx

from backend.attempts import solve_question
from backend.providers import question_input
from backend.providers.models import GenerationSettings, ProviderRequest
from backend.providers.ollama import OllamaProvider
from backend.providers.parsing import parse_solution
from backend.providers.prompts import CURRENT_PROMPT, SYSTEM_PROMPTS, build_messages
from backend.questions import GSM8K_DATASET, load_dataset

# Yayımlanmış prompt metinleri değişmez; değişiklik yeni sürüm olarak eklenir.
PUBLISHED = {
    "math-solution-v1": "9426271e6dc0c472b04482f5031dc6c1870b3e9b8ba5646dcba134b34cca24b6",
    "math-solution-v2": "5cab629084bf20a448ef6129f2192aeffc6a462e2b6f8c209a49ee1a2171c916",
    "math-solution-v3": "0d729b68cdd34748f462fe450e70736194c3fb962ae323e0320fe366979036f8",
    "math-solution-v4": "a380c5f81a4810a8e3db4537f6a46a6f2519d0fa62e15892edde71992f9a86cc",
    "math-solution-v5": "e097bc4409858ebba1bf8658d815d06744db0303905c822accc46834a6e71d34",
}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_published_prompt_texts_are_frozen():
    assert {version: sha(text) for version, text in SYSTEM_PROMPTS.items()} == PUBLISHED


def test_v2_asks_for_restatement_in_question_language_and_plain_answer():
    prompt = SYSTEM_PROMPTS["math-solution-v2"]
    for phrase in ["restatement", "sorunun yazıldığı dilde", "binlik", "x= gibi atama"]:
        assert phrase in prompt
    # Prompt içindeki örnek, v2 ayrıştırıcısından geçen geçerli bir yanıttır.
    example = json.loads(prompt.split("Örnek: ", 1)[1])
    assert parse_solution(json.dumps(example)).restatement


def test_v3_asks_for_computed_value_and_sqrt():
    prompt = SYSTEM_PROMPTS["math-solution-v3"]
    assert CURRENT_PROMPT == "math-solution-v3"
    for phrase in ["restatement", "Tamamen hesaplanmış tek bir değer", "sqrt", "19/12"]:
        assert phrase in prompt
    example = json.loads(prompt.split("Örnek: ", 1)[1])
    assert parse_solution(json.dumps(example)).restatement


def test_v2_solution_parses_and_v1_solution_still_parses():
    v3 = parse_solution(
        '{"restatement": "Toplam isteniyor.", "steps": ["1 + 1 = 2"], "final_answer": 2}'
    )
    v2 = parse_solution(
        '{"restatement": "Toplam isteniyor.", "steps": ["1 + 1 = 2"], "final_answer": "2"}'
    )
    v1 = parse_solution('{"steps": ["1 + 1 = 2"], "final_answer": "2"}')
    assert (v3.restatement, v3.final_answer) == ("Toplam isteniyor.", "2")
    assert (v2.restatement, v1.restatement) == ("Toplam isteniyor.", None)


def test_ollama_uses_v2_schema_with_restatement_first():
    question = load_dataset(GSM8K_DATASET).questions[0]
    request = ProviderRequest(
        question=question_input(question), model_id="qwen2.5:7b", prompt_version=CURRENT_PROMPT
    )
    content = json.dumps({"restatement": "r", "steps": ["s"], "final_answer": 64})
    reply = httpx.Response(
        200,
        json={"message": {"content": content}, "done_reason": "stop"},
        request=httpx.Request("POST", "http://o/api/chat"),
    )
    with patch("httpx.post", return_value=reply) as post:
        response = OllamaProvider("http://o").generate(request)
    body = post.call_args.kwargs["json"]
    assert list(body["format"]["properties"]) == ["restatement", "steps", "final_answer"]
    assert body["format"]["required"] == ["restatement", "steps", "final_answer"]
    assert body["format"]["properties"]["final_answer"]["type"] == ["string", "number"]
    assert body["messages"][0]["content"] == SYSTEM_PROMPTS["math-solution-v3"]
    assert question.answer.value not in json.dumps(body["messages"])
    assert response.prompt_version == "math-solution-v3"
    assert response.solution.restatement == "r"
    assert response.solution.final_answer == "64"


def test_solve_question_uses_v2_for_real_models_and_v1_for_mock():
    question = load_dataset().questions[4]
    provider, verification = solve_question(question, "mock", "mock-v1", GenerationSettings())
    assert provider.prompt_version == "math-solution-v1"
    assert verification.status == "correct"
    reply = httpx.Response(
        200,
        json={
            "message": {
                "content": json.dumps({"restatement": "r", "steps": ["s"], "final_answer": "19/12"})
            },
            "done_reason": "stop",
        },
        request=httpx.Request("POST", "http://o/api/chat"),
    )
    with patch("httpx.post", return_value=reply):
        provider, verification = solve_question(
            question, "ollama", "qwen2.5:7b", GenerationSettings()
        )
    assert provider.prompt_version == "math-solution-v3"
    assert verification.status == "correct"


def test_build_messages_selects_prompt_by_version():
    question = question_input(load_dataset().questions[0])
    for version, prompt in SYSTEM_PROMPTS.items():
        request = ProviderRequest(question=question, prompt_version=version)
        assert build_messages(request)[0]["content"] == prompt
