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


SubjectId = Literal[
    "math", "physics", "chemistry", "biology", "turkish", "history", "geography", "general"
]


class CascadeSolveRequest(BaseModel):
    """v3 kademeli çözücü: kayıtlı soru (question_id) ya da serbest metin (text)."""

    model_config = ConfigDict(extra="forbid")
    text: str | None = Field(default=None, min_length=3, max_length=4000)
    question_id: str | None = Field(default=None, pattern=QUESTION_ID)
    dataset_id: DatasetId = "meb-yks"
    dataset_version: str = Field(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$", max_length=30)
    expected: str | None = Field(default=None, max_length=256)
    use_cache: bool = Field(default=True)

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
    # Şıklı soruda final_answer şıkkın harfidir; değeri burada verilir.
    choice_value: str | None = None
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
    steps_translated: bool = False
    cache_hit: bool = False


class SubjectSolveRequest(BaseModel):
    """Matematik dışı dersler için yerel modelle çözüm isteği."""

    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=8000)
    subject: SubjectId = "general"
    model_id: str | None = Field(default=None, max_length=100)
    think: bool | str | None = Field(default=None)
    temperature: float = Field(default=0.3, ge=0.0, le=2.0, allow_inf_nan=False)
    max_output_tokens: int = Field(default=4096, ge=64, le=16384, strict=True)


class SubjectSolveResponse(BaseModel):
    subject: SubjectId
    model: str
    status: str
    restatement: str | None = None
    steps: list[str] = []
    final_answer: str | None = None
    elapsed_s: float
    output_tokens: int | None = None


class VisionSolveRequest(BaseModel):
    """Tek modelle fotoğraflı soru çözümü (gemma4:12b)."""

    model_config = ConfigDict(extra="forbid")
    image_base64: str = Field(min_length=16, max_length=12_000_000)
    text: str = Field(
        default="Bu görseldeki soruyu dikkatle oku ve Türkçe olarak adım adım çöz.",
        min_length=3,
        max_length=4000,
    )
    subject: SubjectId = "math"
    model_id: str | None = Field(default=None, max_length=100)
    think: bool = Field(default=False)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0, allow_inf_nan=False)
    max_output_tokens: int = Field(default=2048, ge=64, le=8192, strict=True)


PHOTO_CHARS = 12_000_000


class PhotoPoolQuestion(BaseModel):
    id: str
    source: Literal["yks", "mebi"]
    exam: Literal["TYT", "AYT"]
    year: int | None
    trial: int | None
    number: int
    has_figure: bool
    answer: str
    text: str


class PhotoReadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    image: str = Field(min_length=16, max_length=PHOTO_CHARS)


class PhotoReadResponse(BaseModel):
    """Fotoğraftan okunan soru; kullanıcı çözdürmeden önce düzeltebilir."""

    text: str
    # Şekil yoksa soru metinden, daha hızlı ve daha başarılı olan /solve_v3 ile çözülür.
    has_figure: bool
    model: str
    elapsed_s: float


class PhotoSolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    image: str = Field(min_length=16, max_length=PHOTO_CHARS)
    # Yalnız kullanıcı okunan metni düzelttiyse gönderilir; fotoğraftaki yazıya tercih edilir.
    text: str | None = Field(default=None, max_length=4000)
    # Fotoğraftan okunan, düzeltilmemiş metin; yalnız şıkları tanımak için kullanılır.
    read_text: str | None = Field(default=None, max_length=8000)
    expected: str | None = Field(default=None, max_length=256)


class PhotoAttemptInfo(BaseModel):
    model: str
    seed: int
    elapsed_s: float
    status: str
    choice: str | None = None
    result: str | None = None
    out_of_time: bool = False


class PhotoSolveResponse(BaseModel):
    answer: str | None
    choice: str | None = None
    result: str | None = None
    level: Literal["anlaştı", "çoğunluk", "ayrıştı"]
    votes: int
    elapsed_s: float
    steps: list[str] = []
    steps_translated: bool = False
    attempts: list[PhotoAttemptInfo]
    # Anahtar verilmediyse veya karşılaştırılamadıysa None.
    correct: bool | None = None
