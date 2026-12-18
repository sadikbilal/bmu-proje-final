from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.providers.mock import Scenario
from backend.providers.models import GenerationSettings, ProviderResponse
from backend.providers.ollama import ollama_models
from backend.questions import QUESTION_ID
from backend.verification.models import VerificationResult
from backend.verification.reflection import ReflectionResult
from backend.verification.steps import StepsAnalysis

DatasetId = Literal[
    "bmu-development", "bmu-evaluation", "gsm8k-sample", "bmu-yks-development", "meb-yks"
]


class SolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str = Field(pattern=QUESTION_ID)
    dataset_id: DatasetId = "bmu-development"
    dataset_version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$", max_length=30)
    provider: Literal["mock", "ollama"] = "mock"
    model_id: str = Field(default="mock-v1", max_length=100)
    scenario: Scenario = "correct"
    settings: GenerationSettings = Field(default_factory=GenerationSettings)
    enable_reflection: bool = Field(default=False)

    @model_validator(mode="after")
    def supported_model(self) -> Self:
        allowed = ("mock-v1",) if self.provider == "mock" else ollama_models()
        if self.model_id not in allowed:
            raise ValueError(f"{self.provider} için desteklenen modeller: {', '.join(allowed)}")
        return self


class SolveCustomRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=4000)
    expected: str | None = Field(default=None, max_length=256)
    provider: Literal["mock", "ollama"] = "ollama"
    model_id: str = Field(default="qwen2.5:7b", max_length=100)
    settings: GenerationSettings = Field(default_factory=GenerationSettings)
    enable_reflection: bool = Field(default=False)

    @model_validator(mode="after")
    def supported_model(self) -> Self:
        allowed = ("mock-v1",) if self.provider == "mock" else ollama_models()
        if self.model_id not in allowed:
            raise ValueError(f"{self.provider} için desteklenen modeller: {', '.join(allowed)}")
        return self


class ProviderInfo(BaseModel):
    id: Literal["mock", "ollama"]
    label: str
    models: list[str]
    is_mock: bool


class PublicQuestion(BaseModel):
    id: str
    text: str
    topic: str
    difficulty: str
    domain: str
    assumptions: list[str]
    dataset_id: str
    dataset_version: str
    dataset_sha256: str


class AttemptResponse(BaseModel):
    id: UUID
    experiment_id: UUID
    created_at: datetime
    question: PublicQuestion
    provider: ProviderResponse
    verification: VerificationResult | None
    step_verification: StepsAnalysis | None = None
    reflection: ReflectionResult | None = None


class PerturbSolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset_id: DatasetId = "bmu-development"
    dataset_version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$", max_length=30)
    provider: Literal["mock", "ollama"] = "mock"
    model_id: str = Field(default="mock-v1", max_length=100)
    delta: int = Field(default=2, ge=-50, le=50)
    settings: GenerationSettings = Field(default_factory=GenerationSettings)

    @model_validator(mode="after")
    def supported_model(self) -> Self:
        allowed = ("mock-v1",) if self.provider == "mock" else ollama_models()
        if self.model_id not in allowed:
            raise ValueError(f"{self.provider} için desteklenen modeller: {', '.join(allowed)}")
        return self


class PerturbSolveResponse(BaseModel):
    question_id: str
    topic: str
    can_perturb: bool
    delta: int
    original_text: str
    original_expected: str
    original_answer: str | None = None
    original_correct: bool
    original_steps: list[str] = Field(default_factory=list)
    perturbed_text: str
    perturbed_expected: str
    perturbed_answer: str | None = None
    perturbed_correct: bool
    perturbed_steps: list[str] = Field(default_factory=list)
    memorization_detected: bool
    verdict: Literal["robust_reasoning", "memorization_detected", "failed_both", "perturbed_only"]
    verdict_message: str


class CascadeSolveRequest(BaseModel):
    """v3 kademeli çözücü: kayıtlı soru (question_id) ya da serbest metin (text)."""

    model_config = ConfigDict(extra="forbid")
    text: str | None = Field(default=None, min_length=3, max_length=4000)
    question_id: str | None = Field(default=None, pattern=QUESTION_ID)
    dataset_id: DatasetId = "meb-yks"
    dataset_version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$", max_length=30)
    expected: str | None = Field(default=None, max_length=256)

    @model_validator(mode="after")
    def one_source(self) -> Self:
        if (self.text is None) == (self.question_id is None):
            raise ValueError("text veya question_id alanlarından tam olarak biri verilmeli")
        return self


class CascadeAttempt(BaseModel):
    model: str
    seed: int
    elapsed_s: float
    status: str
    final_answer: str | None = None
    output_tokens: int | None = None


class CascadeResponse(BaseModel):
    final_answer: str | None
    confidence: Literal["yüksek", "orta", "düşük"]
    escalated: bool
    elapsed_s: float
    restatement: str | None = None
    steps: list[str] = []
    solved_by: str | None = None
    stage1: list[CascadeAttempt]
    stage2: CascadeAttempt | None = None
    # Anahtar varsa (kayıtlı soru veya kullanıcı girdisi) son cevabın doğrulaması.
    verification: VerificationResult | None = None
    step_verification: StepsAnalysis | None = None
