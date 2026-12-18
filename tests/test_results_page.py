from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from backend.analysis import analyze
from backend.experiments import AttemptOutcome, summarize_model

PAGE = Path(__file__).resolve().parents[1] / "frontend" / "results.py"
REAL_ID = "62f359f3-54d8-4da7-94c0-5f1142914cbb"
MOCK_ID = "c7c1f5a8-2f0e-4b8e-9d55-1f3c4a9f1a10"
OUTCOMES = {
    "qwen2.5:7b": ["correct", "correct", "unverifiable", "incorrect"],
    "llama3.1:8b": ["correct", "invalid_response", "unverifiable", "unverifiable"],
}
QUESTION_IDS = ["DEV-ARI-001", "DEV-ARI-009", "DEV-LIN-003", "DEV-POL-002"]


def experiment(experiment_id: str, models: list[str], is_mock: bool, completed: int) -> dict:
    return {
        "id": experiment_id,
        "created_at": "2026-10-19T12:00:00Z",
        "kind": "batch",
        "dataset_id": "bmu-development",
        "provider": "mock" if is_mock else "ollama",
        "models": models,
        "is_mock": is_mock,
        "question_count": 4,
        "repeats": 1,
        "planned_attempts": 4 * len(models),
        "completed_attempts": completed,
        "verifier_version": "2",
        "reverified_from": None,
    }


def outcomes() -> list[AttemptOutcome]:
    return [
        AttemptOutcome(
            attempt_id=f"00000000-0000-0000-0000-{m:06d}{q:06d}",
            question_id=qid,
            model_id=model,
            topic=qid.split("-")[1]
            .replace("ARI", "arithmetic")
            .replace("LIN", "linear_equation")
            .replace("POL", "polynomial"),
            difficulty="easy",
            outcome=outcome,
            elapsed_ms=1000.0 * (q + 1),
            final_answer=None if outcome == "invalid_response" else "7",
        )
        for m, (model, results) in enumerate(OUTCOMES.items())
        for q, (qid, outcome) in enumerate(zip(QUESTION_IDS, results, strict=True))
    ]


def summary(completed: int | None = None) -> dict:
    rows = outcomes()
    models = [
        summarize_model(model, [r for r in rows if r.model_id == model]).model_dump(mode="json")
        for model in OUTCOMES
    ]
    return {
        "experiment_id": REAL_ID,
        "kind": "batch",
        "configuration": {
            "provider": "ollama",
            "prompt_version": "math-solution-v1",
            "settings": {"temperature": 0.0, "seed": 0},
            "dataset_version": "1.0.0",
            "dataset_sha256": "a" * 64,
            "model_digests": {"qwen2.5:7b": "845dbda0ea48ffff", "llama3.1:8b": None},
        },
        "planned_attempts": 8,
        "completed_attempts": completed if completed is not None else 8,
        "models": models,
    }


def consensus(models: list[str]) -> dict:
    """İki soru: biri oybirliğiyle doğru, diğeri eşitlik."""
    votes = 2 if len(models) > 1 else 1

    def result(qid: str, outcome: str, clusters: list[tuple[str, int]]) -> dict:
        return {
            "question_id": qid,
            "topic": "arithmetic",
            "difficulty": "easy",
            "expected": "7",
            "total_votes": votes,
            "clusters": [
                {"answer": a, "votes": v, "models": models, "status": None} for a, v in clusters
            ],
            "answer": "7" if outcome == "correct" else None,
            "support": 1.0 if outcome == "correct" else 0.5,
            "agreement": "unanimous" if outcome == "correct" else None,
            "outcome": outcome,
            "key_disputed": False,
        }

    return {
        "experiment_ids": [REAL_ID],
        "dataset_id": "bmu-development",
        "is_mock": False,
        "models": models,
        "questions": 2,
        "outcomes": {"correct": 1, "incorrect": 0, "unverifiable": 0, "tie": 1, "no_answer": 0},
        "accuracy": 0.5,
        "model_accuracy": {m: 0.5 for m in models},
        "any_correct": 1.0,
        "by_agreement": {
            "unanimous": {"attempts": 1, "correct": 1, "accuracy": 1.0},
            "tie": {"attempts": 1, "correct": 0, "accuracy": 0.0},
        },
        "key_disputed": [],
        "results": [
            result("DEV-ARI-001", "correct", [("7", votes)]),
            result("DEV-ARI-009", "tie", [("7", 1), ("8", 1)]),
        ],
    }


class FakeApi:
    def __init__(self, experiments: list[dict], completed: int | None = None):
        self.experiments = experiments
        self.completed = completed
        self.calls: list[str] = []

    def __call__(self, method: str, url: str, **kwargs):
        self.calls.append(url)
        request = httpx.Request(method, url)
        if url.endswith("/experiments"):
            return httpx.Response(200, json=self.experiments, request=request)
        if url.endswith("/summary"):
            return httpx.Response(200, json=summary(self.completed), request=request)
        if "/consensus?" in url:
            picked = parse_qs(urlparse(url).query).get("model", list(OUTCOMES))
            return httpx.Response(200, json=consensus(picked), request=request)
        if url.endswith("/analysis"):
            body = analyze(outcomes(), list(OUTCOMES), QUESTION_IDS, 1, samples=200)
            return httpx.Response(200, json=body.model_dump(mode="json"), request=request)
        if url.endswith("/attempts"):
            body = [o.model_dump(mode="json") for o in outcomes()]
            return httpx.Response(200, json=body, request=request)
        return httpx.Response(500, request=request)


@pytest.fixture(autouse=True)
def fresh_cache():
    st.cache_data.clear()


def run(api: FakeApi, show_mock: bool = False) -> AppTest:
    with patch("httpx.request", side_effect=api):
        page = AppTest.from_file(str(PAGE)).run()
        if show_mock:
            page.toggle(key="show_mock").set_value(True).run()
    assert not page.exception
    return page


def texts(elements) -> str:
    return " ".join(str(e.value) for e in elements)


REAL = experiment(REAL_ID, list(OUTCOMES), is_mock=False, completed=8)
MOCK = experiment(MOCK_ID, ["mock-v1"], is_mock=True, completed=4)


def test_mock_experiments_are_hidden_by_default():
    page = run(FakeApi([MOCK, REAL]))
    assert len(page.selectbox(key="experiment").options) == 1
    assert "SAHTE" not in page.selectbox(key="experiment").options[0]
    assert "Sahte model deneyi" not in texts(page.warning)


def test_metrics_show_accuracy_with_denominator():
    page = run(FakeApi([REAL]))
    metrics = {(m.label, m.value, m.delta) for m in page.metric}
    assert ("Doğruluk", "%50", "2/4 deneme") in metrics
    assert ("Geçerli cevaplarda", "%67", "2/3 cevap") in metrics
    assert ("Doğruluk", "%25", "1/4 deneme") in metrics
    assert ("Geçerli cevaplarda", "%100", "1/1 cevap") in metrics
    assert "doğru / tüm denemeler" in texts(page.caption)
    assert "845dbda0ea48" in texts(page.caption)


def test_all_attempts_are_listed_for_drill_down():
    page = run(FakeApi([REAL]))
    table = page.dataframe[-1].value
    assert len(table) == 8
    assert set(table["sonuç"]) == {"Doğru", "Yanlış", "Doğrulanamadı", "Bozuk yanıt"}
    assert "8 deneme gösteriliyor" in texts(page.caption)


def test_outcome_filter_limits_attempts():
    with patch("httpx.request", side_effect=FakeApi([REAL])):
        page = AppTest.from_file(str(PAGE)).run()
        page.multiselect(key="f_outcome").set_value(["Doğrulanamadı"]).run()
    assert len(page.dataframe[-1].value) == 3


def test_mock_experiment_is_labeled_when_shown():
    page = run(FakeApi([MOCK]), show_mock=True)
    assert "Sahte model deneyi" in texts(page.warning)


def test_incomplete_experiment_warns():
    page = run(FakeApi([REAL], completed=5))
    assert "tamamlanmamış: 5/8" in texts(page.warning)


def test_no_real_experiments_explains_how_to_run():
    page = run(FakeApi([MOCK]))
    assert "scripts.run_experiment" in texts(page.info)


def test_api_failure_is_reported():
    with patch("httpx.request", side_effect=httpx.ConnectError("refused")):
        page = AppTest.from_file(str(PAGE)).run()
    assert "API'ye bağlanılamadı" in texts(page.error)


def test_reverified_experiment_is_explained():
    reverified = {**REAL, "reverified_from": MOCK_ID}
    page = run(FakeApi([reverified]))
    assert "yeniden doğrulama (v2)" in page.selectbox(key="experiment").options[0]
    assert "modeller yeniden çağrılmadı" in texts(page.info)


def test_uncertainty_section_shows_intervals_and_paired_difference():
    page = run(FakeApi([REAL]))
    table = page.dataframe[0].value
    assert list(table["Model"]) == list(OUTCOMES)
    assert list(table["Doğruluk"]) == ["%50", "%25"]
    assert "**qwen2.5:7b − llama3.1:8b:** +25.0%" in texts(page.markdown)
    assert "eşleştirilmiş bootstrap" in texts(page.caption)


def test_missing_analysis_does_not_break_page():
    class NoAnalysis(FakeApi):
        def __call__(self, method: str, url: str, **kwargs):
            if url.endswith("/analysis"):
                return httpx.Response(500, request=httpx.Request(method, url))
            return super().__call__(method, url, **kwargs)

    page = run(NoAnalysis([REAL]))
    assert "Belirsizlik analizi alınamadı" in texts(page.info)
    assert len(page.dataframe[-1].value) == 8


def test_consensus_section_compares_each_model_with_all_models():
    api = FakeApi([REAL])
    page = run(api)
    table = page.dataframe[1].value
    assert list(table["Oylayan"]) == [
        "qwen2.5:7b (kendi tekrarları)",
        "llama3.1:8b (kendi tekrarları)",
        "Tüm modeller",
    ]
    assert list(table["Oy / soru"]) == [1, 1, 2]
    assert table["Oylama doğruluğu"].iloc[-1] == "%50 (1/2)"
    assert table["Oybirliği"].iloc[-1] == "1/1 doğru"
    missed = page.dataframe[2].value
    assert list(missed["Soru"]) == ["DEV-ARI-009"]
    assert list(missed["Sonuç"]) == ["eşitlik"]
    assert sum("/consensus?" in c for c in api.calls) == 3
