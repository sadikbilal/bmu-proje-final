"""v3 kademeli çözücü (docs/PROTOCOL_V3.md): anahtarsız karar ve canlı çözüm.

Aşama 1'de hızlı model aynı soruyu birkaç kez bağımsız çözer. Cevaplar doğrulayıcının eşitlik
kuralına göre oybirliğiyle aynıysa cevap kabul edilir; değilse soru daha güçlü (ve daha
yavaş) modele aktarılır. Karar hiçbir zaman cevap anahtarı kullanmaz; anahtar varsa yalnız
sonradan puanlama için kullanılır. Böylece aynı kod anahtarı olmayan canlı sorularda çalışır.
"""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from time import perf_counter
from typing import Literal

import httpx

from backend.providers.models import ProviderRequest, QuestionInput
from backend.providers.ollama import RESPONSE_FORMATS, ollama_url, token_usage
from backend.providers.parsing import parse_solution
from backend.providers.prompts import build_messages
from backend.verification.grouping import GroupRequest, group_answers

Confidence = Literal["yüksek", "orta", "düşük"]


@dataclass(frozen=True)
class StageConfig:
    model: str
    think: bool | str
    num_predict: int
    num_ctx: int
    samples: int
    temperature: float = 0.7
    timeout: float = 900


@dataclass(frozen=True)
class CascadeConfig:
    prompt: str = "math-solution-v4"
    stage1: StageConfig = field(
        default_factory=lambda: StageConfig("gpt-oss:latest", "medium", 8192, 12288, 3)
    )
    stage2: StageConfig = field(
        default_factory=lambda: StageConfig("qwen3.6:35b-a3b", True, 12288, 16384, 1)
    )


@dataclass(frozen=True)
class Decision:
    """Aşama 1 cevaplarından anahtarsız karar."""

    unanimous: bool
    answer: str | None  # oybirliği varsa kabul edilen cevap, yoksa çoğunluk adayı
    votes: int
    labels: list[int | None]


def decide(answers: list[str | None]) -> Decision:
    grouped = group_answers([GroupRequest(answers=answers)])[0]
    counts = Counter(label for label in grouped.labels if label is not None)
    if not counts:
        return Decision(False, None, 0, grouped.labels)
    best, votes = max(counts.items(), key=lambda item: (item[1], -item[0]))
    representative = grouped.clusters[best].representative
    return Decision(votes == len(answers), representative, votes, grouped.labels)


def confidence(decision: Decision, stage1: list[str | None], final: str | None) -> Confidence:
    """Oybirliği = yüksek; aşama 2 cevabı aşama 1 cevaplarından biriyle aynıysa orta."""
    if decision.unanimous:
        return "yüksek"
    if final is None:
        return "düşük"
    joined = decide([final, *[a for a in stage1 if a is not None]])
    labels = joined.labels
    return "orta" if labels[0] is not None and labels[0] in labels[1:] else "düşük"


def final_answer(
    decision: Decision, stage1: list[str | None], stage2: str | None
) -> tuple[str | None, Confidence]:
    """Aktarılan soruda aşama 2 cevabı; o da yoksa aşama 1 çoğunluk adayı (güven düşük)."""
    if stage2 is None:
        return decision.answer, "düşük"
    return stage2, confidence(decision, stage1, stage2)


@dataclass
class Attempt:
    model: str
    seed: int
    elapsed_s: float
    status: str
    final_answer: str | None = None
    restatement: str | None = None
    steps: list[str] = field(default_factory=list)
    output_tokens: int | None = None


@dataclass
class CascadeResult:
    final_answer: str | None
    confidence: Confidence
    escalated: bool
    stage1: list[Attempt]
    stage2: Attempt | None
    elapsed_s: float

    @property
    def solution(self) -> Attempt | None:
        """Gösterilecek çözüm: son cevabı veren denemelerden biri."""
        if self.stage2 is not None and self.stage2.final_answer is not None:
            return self.stage2
        return next((a for a in self.stage1 if a.final_answer is not None), None)


def call(
    client: httpx.Client, prompt: str, stage: StageConfig, question: QuestionInput, seed: int
) -> Attempt:
    request = ProviderRequest(question=question, model_id=stage.model, prompt_version=prompt)
    body = {
        "model": stage.model,
        "messages": build_messages(request),
        "stream": False,
        "keep_alive": "30m",
        "format": RESPONSE_FORMATS[prompt],
        "think": stage.think,
        "options": {
            "temperature": stage.temperature,
            "seed": seed,
            "num_predict": stage.num_predict,
            "num_ctx": stage.num_ctx,
        },
    }
    started = perf_counter()
    try:
        reply = client.post(f"{ollama_url()}/api/chat", json=body, timeout=stage.timeout)
        reply.raise_for_status()
        data = reply.json()
    except httpx.TimeoutException:
        return Attempt(stage.model, seed, perf_counter() - started, "timeout")
    except (httpx.HTTPError, ValueError):
        return Attempt(stage.model, seed, perf_counter() - started, "provider_error")
    elapsed = perf_counter() - started
    usage = token_usage(data)
    tokens = usage.output_tokens if usage else None
    if data.get("done_reason") == "length":
        return Attempt(stage.model, seed, elapsed, "truncated", output_tokens=tokens)
    try:
        solution = parse_solution(data.get("message", {}).get("content", ""))
    except ValueError:
        return Attempt(stage.model, seed, elapsed, "malformed_json", output_tokens=tokens)
    return Attempt(
        stage.model,
        seed,
        elapsed,
        "success",
        final_answer=solution.final_answer,
        restatement=solution.restatement,
        steps=list(solution.steps),
        output_tokens=tokens,
    )


def solve(question: QuestionInput, config: CascadeConfig | None = None) -> CascadeResult:
    config = config or CascadeConfig()
    started = perf_counter()
    with httpx.Client() as client:
        stage = config.stage1
        with ThreadPoolExecutor(stage.samples) as pool:
            stage1 = list(
                pool.map(
                    lambda seed: call(client, config.prompt, stage, question, seed),
                    range(stage.samples),
                )
            )
        answers = [a.final_answer for a in stage1]
        decision = decide(answers)
        if decision.unanimous:
            return CascadeResult(
                decision.answer, "yüksek", False, stage1, None, perf_counter() - started
            )
        stage2 = call(client, config.prompt, config.stage2, question, 0)
    final, level = final_answer(decision, answers, stage2.final_answer)
    return CascadeResult(
        final,
        level,
        True,
        stage1,
        stage2,
        perf_counter() - started,
    )
