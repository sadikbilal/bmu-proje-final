"""Tek çözüm denemesini çalıştırır ve kaydeder; API ve toplu deneyler aynı yolu kullanır."""

from datetime import datetime
from time import perf_counter
from uuid import UUID

from sqlalchemy.orm import Session

from backend.db_models import AttemptRow, VerificationRow
from backend.providers import Provider, question_input
from backend.providers.mock import MockProvider
from backend.providers.models import GenerationSettings, ProviderRequest, ProviderResponse
from backend.providers.ollama import OllamaProvider
from backend.providers.prompts import CURRENT_PROMPT, MOCK_PROMPT
from backend.questions import Question
from backend.verification import verify_question
from backend.verification.models import VerificationResult


def make_provider(provider_id: str, scenario: str | None) -> Provider:
    if provider_id == "mock":
        return MockProvider(scenario or "correct")
    if provider_id == "ollama":
        return OllamaProvider()
    raise ValueError(f"Bilinmeyen sağlayıcı: {provider_id}")


def prompt_version_for(provider_id: str) -> str:
    """Sahte yanıtlar v1 promptuna göre kaydedildi; gerçek modeller güncel sürümü kullanır."""
    return MOCK_PROMPT if provider_id == "mock" else CURRENT_PROMPT


def solve_question(
    question: Question,
    provider_id: str,
    model_id: str,
    settings: GenerationSettings,
    scenario: str | None = None,
) -> tuple[ProviderResponse, VerificationResult | None]:
    request = ProviderRequest(
        question=question_input(question),
        model_id=model_id,
        prompt_version=prompt_version_for(provider_id),
        settings=settings,
    )
    started = perf_counter()
    try:
        provider = make_provider(provider_id, scenario).generate(request)
    except Exception:
        provider = ProviderResponse(
            status="provider_error",
            provider_id=provider_id,
            model_id=model_id,
            prompt_version=request.prompt_version,
            settings=settings,
            is_mock=provider_id == "mock",
            scenario=scenario,
            elapsed_ms=(perf_counter() - started) * 1000,
            error_code="unexpected_provider_error",
        )
    # Anahtar yalnız sağlayıcı çağrısından SONRA doğrulayıcıya gider.
    verification = (
        verify_question(question, provider.solution.final_answer)
        if provider.status == "success"
        else None
    )
    return provider, verification


def add_attempt(
    session: Session,
    *,
    attempt_id: UUID,
    experiment_id: UUID,
    created_at: datetime,
    dataset_id: str,
    dataset_version: str,
    question_id: str,
    provider: ProviderResponse,
    verification: VerificationResult | None,
) -> None:
    session.add(
        AttemptRow(
            id=attempt_id,
            experiment_id=experiment_id,
            created_at=created_at,
            dataset_id=dataset_id,
            dataset_version=dataset_version,
            question_id=question_id,
            provider_response=provider.model_dump(mode="json"),
        )
    )
    session.flush()
    if verification is not None:
        session.add(
            VerificationRow(attempt_id=attempt_id, payload=verification.model_dump(mode="json"))
        )
