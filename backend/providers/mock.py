"""Ağsız, sabit fixture tabanlı sahte sağlayıcı. Gerçek model başarımı ölçmez."""

import hashlib
import json
from pathlib import Path
from time import perf_counter
from typing import Literal

from backend.providers.models import ProviderRequest, ProviderResponse
from backend.providers.parsing import parse_solution
from backend.providers.prompts import build_messages

Scenario = Literal["correct", "incorrect", "unverifiable", "malformed", "timeout"]
SCENARIOS = ("correct", "incorrect", "unverifiable", "malformed", "timeout")
FIXTURES = Path(__file__).parent / "fixtures/mock-v1.json"


def prompt_hash(request: ProviderRequest) -> str:
    content = json.dumps(build_messages(request), ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class MockProvider:
    def __init__(self, scenario: Scenario = "correct"):
        if scenario not in SCENARIOS:
            raise ValueError("Bilinmeyen sahte sağlayıcı senaryosu")
        self.scenario = scenario

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        start = perf_counter()

        def response(status: str, **kwargs) -> ProviderResponse:
            return ProviderResponse(
                status=status,
                provider_id="mock",
                model_id=request.model_id,
                prompt_version=request.prompt_version,
                settings=request.settings,
                is_mock=True,
                scenario=self.scenario,
                elapsed_ms=(perf_counter() - start) * 1000,
                **kwargs,
            )

        if request.model_id != "mock-v1":
            return response("provider_error", error_code="unsupported_model")
        try:
            fixtures = json.loads(FIXTURES.read_text(encoding="utf-8"))
            if fixtures["fixture_version"] != "mock-v1":
                return response("provider_error", error_code="fixture_error")
            fixture = fixtures["questions"].get(request.question.id)
            if fixture is None:
                return response("provider_error", error_code="unknown_question")
            if fixture["prompt_sha256"] != prompt_hash(request):
                return response("provider_error", error_code="fixture_prompt_mismatch")
            if self.scenario == "timeout":
                # Bekleme/ağ yok: sağlayıcı zaman aşımı sonucunu hemen simüle eder.
                return response("timeout", error_code="provider_timeout")
            raw = fixture[self.scenario]
            if not isinstance(raw, str):
                return response("provider_error", error_code="fixture_error")
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return response("provider_error", error_code="fixture_error")
        try:
            solution = parse_solution(raw)
        except ValueError:
            return response(
                "invalid_response", raw_response=raw, error_code="invalid_response_format"
            )
        return response("success", raw_response=raw, solution=solution)
