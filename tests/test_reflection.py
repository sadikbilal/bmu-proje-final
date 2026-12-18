"""Self-Correction (Yansıma ve Kendi Kendini Düzeltme) döngüsü testleri."""

from fastapi.testclient import TestClient

from backend.main import create_app
from backend.providers.models import GenerationSettings, Solution
from backend.questions import load_dataset
from backend.verification.reflection import format_step_critique, run_reflection_loop
from backend.verification.steps import verify_solution_steps


def test_format_step_critique_generates_turkish_feedback():
    steps = [
        "1. adım: 2 * 3 = 6.",
        "2. adım: 6 - 8 = 0.",  # 6 - 8 = -2 != 0 HATA!
    ]
    analysis = verify_solution_steps(steps)
    assert analysis.has_calculation_error is True
    critique = format_step_critique(analysis)
    assert critique is not None
    assert "2. adım" in critique
    assert "6 - 8" in critique
    assert "0" in critique
    assert "hesaplama hatalarını düzelterek" in critique


def test_format_step_critique_returns_none_when_no_errors():
    steps = [
        "1. adım: 2 * 3 = 6.",
        "2. adım: 6 - 8 = -2.",
    ]
    analysis = verify_solution_steps(steps)
    assert analysis.has_calculation_error is False
    critique = format_step_critique(analysis)
    assert critique is None


def test_reflection_loop_mock_provider():
    q = load_dataset().questions[0]
    sol = Solution(
        restatement="Soru özeti",
        steps=["1. adım: 10 + 5 = 20."],  # Hatalı eşitlik
        final_answer="20",
    )
    analysis = verify_solution_steps(sol.steps)
    res = run_reflection_loop(
        question=q,
        original_solution=sol,
        step_analysis=analysis,
        provider_id="mock",
        model_id="mock-v1",
        settings=GenerationSettings(),
        original_raw_response="{}",
    )
    assert res.triggered is True
    assert res.original_has_step_error is True
    assert res.corrected_answer == q.answer.value
    assert res.revised_solution is not None


def test_solve_custom_endpoint():
    app = create_app()
    with TestClient(app) as client:
        payload = {
            "text": "f(x) = 3*x + 1 olduğuna göre f(2) kaçtır?",
            "expected": "7",
            "provider": "mock",
            "model_id": "mock-v1",
        }
        res = client.post("/solve_custom", json=payload)
        assert res.status_code == 201
        d = res.json()
        assert d["question"]["id"] == "OZEL-001"
        assert d["provider"]["solution"] is not None
