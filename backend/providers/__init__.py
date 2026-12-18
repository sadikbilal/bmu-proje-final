"""Yeni gerçek sağlayıcılar aynı generate sözleşmesini uygulayacak."""

from typing import Protocol

from backend.providers.models import ProviderRequest, ProviderResponse, QuestionInput
from backend.questions import Question


class Provider(Protocol):
    def generate(self, request: ProviderRequest) -> ProviderResponse: ...


def question_input(question: Question) -> QuestionInput:
    # Bilinçli izinli alan listesi: answer/worked_solution/problem/source/review aktarılmaz.
    return QuestionInput(
        id=question.id,
        text=question.text,
        domain=question.domain,
        assumptions=tuple(question.assumptions),
    )
