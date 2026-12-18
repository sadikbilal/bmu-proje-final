"""Sembolik doğrulayıcı geri bildirimi ile modelin kendi kendini düzeltmesi
(Self-Correction Loop).
"""

from time import perf_counter

import httpx
from pydantic import BaseModel

from backend.providers.models import GenerationSettings, ProviderRequest, QuestionInput, Solution
from backend.providers.ollama import RESPONSE_FORMATS, THINKING_MODELS, ollama_url
from backend.providers.parsing import parse_solution
from backend.providers.prompts import CURRENT_PROMPT, build_messages
from backend.questions import Question
from backend.verification import verify_answer, verify_question
from backend.verification.models import VerificationRequest, VerificationResult
from backend.verification.steps import StepsAnalysis, verify_solution_steps


class ReflectionResult(BaseModel):
    triggered: bool
    critique: str | None = None
    original_answer: str | None = None
    original_has_step_error: bool = False
    corrected_answer: str | None = None
    corrected_has_step_error: bool = False
    fixed_step_error: bool = False
    fixed_final_answer: bool = False
    revised_solution: Solution | None = None
    revised_step_verification: StepsAnalysis | None = None
    revised_verification: VerificationResult | None = None
    revised_thinking: str | None = None
    elapsed_ms: float = 0.0


def format_step_critique(step_analysis: StepsAnalysis) -> str | None:
    """Hesap veya bağıntı hatalarını açık bir Türkçe geri bildirime çevirir."""
    if not step_analysis.has_calculation_error:
        return None

    error_lines = []
    for idx, step_v in enumerate(step_analysis.steps, start=1):
        if step_v.status in ("calculation_error", "inequality_error"):
            for check in step_v.checks:
                if not check.is_valid:
                    if check.op == "=":
                        error_lines.append(
                            f"- {idx}. adım: `{check.lhs}` işleminin sonucu "
                            f"`{check.lhs_val}` olması gerekirken eşitlik `{check.rhs_val}` "
                            f"ile tutarsız yazılmış."
                        )
                    else:
                        error_lines.append(
                            f"- {idx}. adım: `{check.lhs}` ({check.lhs_val}) ile "
                            f"`{check.rhs}` ({check.rhs_val}) arasındaki `{check.op}` "
                            f"bağıntısı matematiksel olarak geçersiz."
                        )

    if not error_lines:
        return None

    critique_body = "\n".join(error_lines)
    return (
        "Sembolik matematik doğrulayıcı, çözümünün ara adımlarında şu hesaplama "
        f"hatalarını tespit etti:\n{critique_body}\n\n"
        "Lütfen bu hesaplama hatalarını düzelterek sorunun çözümünü baştan dikkatle yap.\n"
        "Tüm çözüm adımlarını ve nihai tek cevabı aynı JSON formatında eksiksiz olarak yeniden yaz."
    )


def run_reflection_loop(
    question: Question | QuestionInput,
    original_solution: Solution,
    step_analysis: StepsAnalysis,
    provider_id: str,
    model_id: str,
    settings: GenerationSettings,
    original_raw_response: str,
    original_verification: VerificationResult | None = None,
    base_url: str | None = None,
    expected_answer: str | None = None,
) -> ReflectionResult:
    """Ara adımında hesap hatası tespit edilen modele geri bildirim göndererek çözümü revize
    ettirir.
    """
    critique = format_step_critique(step_analysis)
    if not critique:
        return ReflectionResult(
            triggered=False,
            original_answer=original_solution.final_answer,
            original_has_step_error=False,
        )

    from backend.providers import question_input

    if isinstance(question, Question):
        q_input = question_input(question)
        exp_val = expected_answer if expected_answer is not None else question.answer.value
    else:
        q_input = question
        exp_val = expected_answer

    def _verify_cand(cand: str) -> VerificationResult | None:
        if isinstance(question, Question):
            return verify_question(question, cand)
        if exp_val:
            return verify_answer(VerificationRequest(candidate=cand, expected=exp_val))
        return None

    # Sahte sağlayıcı (testler) için simülasyon
    if provider_id == "mock":
        revised_sol = Solution(
            restatement=original_solution.restatement,
            steps=[f"Düzeltildi: {s}" for s in original_solution.steps],
            final_answer=exp_val or "7",
        )
        rev_verif = _verify_cand(revised_sol.final_answer)
        rev_step = verify_solution_steps(revised_sol.steps)
        return ReflectionResult(
            triggered=True,
            critique=critique,
            original_answer=original_solution.final_answer,
            original_has_step_error=True,
            corrected_answer=revised_sol.final_answer,
            corrected_has_step_error=rev_step.has_calculation_error,
            fixed_step_error=not rev_step.has_calculation_error,
            fixed_final_answer=bool(rev_verif and rev_verif.status == "correct"),
            revised_solution=revised_sol,
            revised_step_verification=rev_step,
            revised_verification=rev_verif,
            elapsed_ms=50.0,
        )

    start = perf_counter()
    url = (base_url or ollama_url()).rstrip("/")

    # Sohbet geçmişi: Sistem promptu + Soru + Modelin ilk cevabı + Sembolik eleştiri
    req = ProviderRequest(
        question=q_input,
        model_id=model_id,
        prompt_version=CURRENT_PROMPT,
        settings=settings,
    )
    messages = build_messages(req)
    messages.append({"role": "assistant", "content": original_raw_response})
    messages.append({"role": "user", "content": critique})

    body = {
        "model": model_id,
        "messages": messages,
        "stream": False,
        "format": RESPONSE_FORMATS[CURRENT_PROMPT],
        "options": {
            "temperature": settings.temperature,
            "seed": settings.seed,
            "num_predict": settings.max_output_tokens,
            "repeat_penalty": settings.repeat_penalty,
        },
    }
    if model_id.startswith(THINKING_MODELS):
        body["think"] = False

    try:
        reply = httpx.post(f"{url}/api/chat", json=body, timeout=settings.timeout_seconds)
        reply.raise_for_status()
        data = reply.json()
        raw = data["message"]["content"]
        thinking = data.get("message", {}).get("thinking") or None
        revised_sol = parse_solution(raw)
    except Exception:
        # İkinci çağrıda hata olursa başarısız sayılır
        return ReflectionResult(
            triggered=True,
            critique=critique,
            original_answer=original_solution.final_answer,
            original_has_step_error=True,
            elapsed_ms=(perf_counter() - start) * 1000,
        )

    elapsed_ms = (perf_counter() - start) * 1000
    rev_step = verify_solution_steps(revised_sol.steps)
    rev_verif = _verify_cand(revised_sol.final_answer)

    orig_was_correct = (
        original_verification is not None and original_verification.status == "correct"
    )
    now_is_correct = bool(rev_verif and rev_verif.status == "correct")

    return ReflectionResult(
        triggered=True,
        critique=critique,
        original_answer=original_solution.final_answer,
        original_has_step_error=True,
        corrected_answer=revised_sol.final_answer,
        corrected_has_step_error=rev_step.has_calculation_error,
        fixed_step_error=not rev_step.has_calculation_error,
        fixed_final_answer=not orig_was_correct and now_is_correct,
        revised_solution=revised_sol,
        revised_step_verification=rev_step,
        revised_verification=rev_verif,
        revised_thinking=thinking,
        elapsed_ms=elapsed_ms,
    )
