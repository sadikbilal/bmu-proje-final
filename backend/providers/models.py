"""Sağlayıcılar arasında ortak, cevap anahtarı içermeyen sözleşme."""

import re
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


def normalize_candidate_answer(s: str) -> str:
    """Model yanıtından gelen final_answer metnini LaTeX ve öneklerden arındırır."""
    s = s.strip().replace("−", "-")
    if s.startswith("`") and s.endswith("`") and len(s) > 1:
        s = s.strip("`").strip()
    if s.startswith("$$") and s.endswith("$$") and len(s) >= 4:
        s = s[2:-2].strip()
    elif s.startswith("$") and s.endswith("$") and len(s) >= 2:
        s = s[1:-1].strip()
    elif s.startswith(r"\(") and s.endswith(r"\)") and len(s) >= 4:
        s = s[2:-2].strip()
    elif s.startswith(r"\[") and s.endswith(r"\]") and len(s) >= 4:
        s = s[2:-2].strip()

    s = re.sub(r"\\(?:left|right|displaystyle)\b", "", s)

    # \frac{a}{b} ve \dfrac{a}{b} -> (a)/(b)
    while r"\frac" in s or r"\dfrac" in s:
        new_s = re.sub(r"\\d?frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", s)
        if new_s == s:
            break
        s = new_s

    # \boxed{...} paketini aç
    while True:
        m = re.search(r"\\boxed\{([^{}]+)\}", s)
        if m:
            s = s[: m.start()] + m.group(1).strip() + s[m.end() :]
        else:
            break

    # \text{...}, \mathrm{...} vb. paketlerini aç
    s = re.sub(r"\\(?:text|mathrm|mathbf|mathit|bm)\{([^{}]+)\}", r"\1", s)

    # (a)/(b) sayısal kesirlerini sadeleştir: (1)/(2) -> 1/2
    s = re.sub(r"^\((-?\d+)\)/\((-?\d+)\)$", r"\1/\2", s)
    s = re.sub(r"(?<![a-zA-Z0-9_])\((-?\d+)\)/\((-?\d+)\)(?![a-zA-Z0-9_])", r"\1/\2", s)
    s = s.replace(r"\cdot", "*").replace(r"\times", "*")

    # x = ... dışındaki f'(1) = ..., P = ..., Cevap: ... öneklerini temizle
    if not re.fullmatch(r"x\s*=(?!=)\s*.*", s):
        assign_match = re.fullmatch(
            r"(?:(?:[a-zA-Z_]\w*(?:'*\(.*?\))?|ans|cevap|sonuç|answer)\s*(?:=|:)\s*)(.*)",
            s,
            re.IGNORECASE | re.DOTALL,
        )
        if assign_match:
            cand = assign_match.group(1).strip()
            if cand:
                s = cand

    # Ondalık olmayan son noktaları temizle (ör. "1/512." -> "1/512")
    if s.endswith(".") and not re.search(r"\d\.\d+$", s):
        s = s[:-1].strip()

    # Tek sarmalayan parantezi kaldır: (1/512) -> 1/512
    if s.startswith("(") and s.endswith(")") and s.count("(") == 1 and s.count(")") == 1:
        s = s[1:-1].strip()

    return s.strip()


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class QuestionInput(Record):
    id: Text
    text: Text
    domain: Literal["real"]
    assumptions: tuple[Text, ...]


class GenerationSettings(Record):
    temperature: float = Field(default=0, ge=0, le=2, allow_inf_nan=False)
    max_output_tokens: int = Field(default=3072, ge=1, le=32768, strict=True)
    seed: int = Field(default=0, ge=0, strict=True)
    timeout_seconds: float = Field(default=90, gt=0, le=300, allow_inf_nan=False)
    repeat_penalty: float = Field(default=1.1, ge=0.5, le=2.0, allow_inf_nan=False)


class ProviderRequest(Record):
    question: QuestionInput
    model_id: Text = "mock-v1"
    # Varsayılan, sahte sağlayıcı fixture'larının bağlı olduğu v1'dir; gerçek modeller
    # backend.providers.prompts.CURRENT_PROMPT ile çağrılır.
    prompt_version: Literal[
        "math-solution-v1",
        "math-solution-v2",
        "math-solution-v3",
        "math-solution-v4",
        "math-solution-v5",
    ] = "math-solution-v1"
    settings: GenerationSettings = Field(default_factory=GenerationSettings)


class Solution(Record):
    # v2: modelin soruyu nasıl anladığı; v1 yanıtlarında yoktur.
    restatement: Text | None = None
    steps: Annotated[list[Text], Field(min_length=1, max_length=30)]
    final_answer: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)
    ]

    @field_validator("final_answer", mode="before")
    @classmethod
    def coerce_final_answer(cls, value: object) -> object:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return str(value)
        if isinstance(value, str):
            return normalize_candidate_answer(value)
        return value


class TokenUsage(Record):
    input_tokens: int = Field(ge=0, strict=True)
    output_tokens: int = Field(ge=0, strict=True)


class ProviderResponse(Record):
    status: Literal["success", "invalid_response", "timeout", "provider_error"]
    provider_id: Text
    model_id: Text
    prompt_version: Text
    settings: GenerationSettings
    is_mock: bool
    scenario: str | None = None
    elapsed_ms: float = Field(ge=0, allow_inf_nan=False)
    usage: TokenUsage | None = None
    raw_response: str | None = None
    solution: Solution | None = None
    error_code: str | None = None
    thinking: str | None = None

    @model_validator(mode="after")
    def consistent_status(self) -> Self:
        if self.status == "success":
            if self.solution is None or self.raw_response is None or self.error_code is not None:
                raise ValueError("Başarılı yanıt çözüm ve ham yanıt içermeli; hata içermemeli")
        elif self.solution is not None or self.error_code is None:
            raise ValueError("Başarısız yanıt çözüm içermemeli ve hata kodu taşımalı")
        return self
