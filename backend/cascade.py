"""v3 kademeli çözücü (docs/PROTOCOL_V3.md): anahtarsız karar ve canlı çözüm.

Aşama 1'de hızlı model aynı soruyu birkaç kez bağımsız çözer. Cevaplar doğrulayıcının eşitlik
kuralına göre oybirliğiyle aynıysa cevap kabul edilir; değilse soru daha güçlü (ve daha
yavaş) modele aktarılır. Karar hiçbir zaman cevap anahtarı kullanmaz; anahtar varsa yalnız
sonradan puanlama için kullanılır. Böylece aynı kod anahtarı olmayan canlı sorularda çalışır.
"""

import os
import re
import threading
from collections import Counter, OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed
from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha256
from time import monotonic, perf_counter
from typing import Literal

import httpx

from backend import live
from backend.options import LETTER_NOTE, LETTERS, choose_option, text_options
from backend.providers.models import ProviderRequest, QuestionInput
from backend.providers.ollama import RESPONSE_FORMATS, ollama_url, token_usage
from backend.providers.parsing import parse_solution
from backend.providers.prompts import build_messages
from backend.verification.grouping import GroupRequest, group_answers
from backend.verification.steps import verify_solution_steps

Confidence = Literal["yüksek", "orta", "düşük"]


def _parse_think(value: str | None, default: bool | str) -> bool | str:
    if value is None:
        return default
    lowered = value.strip().lower()
    if lowered in ("true", "1", "yes"):
        return True
    if lowered in ("false", "0", "no"):
        return False
    return value.strip() or default


def _parse_int(value: str | None, default: int, minimum: int = 1) -> int:
    if value is None:
        return default
    try:
        return max(minimum, int(value.strip()))
    except ValueError:
        return default


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("true", "1", "yes")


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
    stage1_verifiers: tuple[StageConfig, ...] = ()
    early_stop: bool = True

    def stage1_calls(self) -> list[tuple[StageConfig, int]]:
        calls = [(self.stage1, seed) for seed in range(self.stage1.samples)]
        for verifier in self.stage1_verifiers:
            for seed in range(verifier.samples):
                calls.append((verifier, seed))
        return calls

    @classmethod
    def from_env(cls) -> "CascadeConfig":
        verifier_model = os.environ.get("BMU_V3_STAGE1_VERIFIER_MODEL", "").strip()
        verifiers: tuple[StageConfig, ...] = ()
        if verifier_model:
            verifiers = (
                StageConfig(
                    model=verifier_model,
                    think=_parse_think(os.environ.get("BMU_V3_STAGE1_VERIFIER_THINK"), "medium"),
                    num_predict=_parse_int(os.environ.get("BMU_V3_STAGE1_NUM_PREDICT"), 8192),
                    num_ctx=_parse_int(os.environ.get("BMU_V3_STAGE1_NUM_CTX"), 12288),
                    samples=1,
                ),
            )
        return cls(
            prompt=os.environ.get("BMU_V3_PROMPT", "math-solution-v4"),
            stage1=StageConfig(
                model=os.environ.get("BMU_V3_STAGE1_MODEL", "gpt-oss:latest"),
                think=_parse_think(os.environ.get("BMU_V3_STAGE1_THINK"), "medium"),
                num_predict=_parse_int(os.environ.get("BMU_V3_STAGE1_NUM_PREDICT"), 8192),
                num_ctx=_parse_int(os.environ.get("BMU_V3_STAGE1_NUM_CTX"), 12288),
                samples=_parse_int(os.environ.get("BMU_V3_STAGE1_SAMPLES"), 3),
            ),
            stage2=StageConfig(
                model=os.environ.get("BMU_V3_STAGE2_MODEL", "qwen3.6:35b-a3b"),
                think=_parse_think(os.environ.get("BMU_V3_STAGE2_THINK"), True),
                num_predict=_parse_int(os.environ.get("BMU_V3_STAGE2_NUM_PREDICT"), 12288),
                num_ctx=_parse_int(os.environ.get("BMU_V3_STAGE2_NUM_CTX"), 16384),
                samples=1,
            ),
            stage1_verifiers=verifiers,
            early_stop=_parse_bool(os.environ.get("BMU_V3_EARLY_STOP"), True),
        )


def _normalize_cache_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


class CascadeCache:
    """Thread-safe LRU + TTL önbellek; aynı soru tekrar sorulduğunda LLM çağrısını atlar."""

    def __init__(self, max_size: int = 512, ttl_s: float = 3600.0):
        self._max_size = max_size
        self._ttl_s = ttl_s
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, tuple[float, CascadeResult]] = OrderedDict()
        self.hits = 0
        self.misses = 0

    def key_for(self, question: QuestionInput, config: CascadeConfig) -> str:
        verifiers = ",".join(f"{v.model}:{v.samples}" for v in config.stage1_verifiers)
        payload = (
            f"{config.prompt}|{config.stage1.model}|{config.stage1.samples}|"
            f"{verifiers}|{config.stage2.model}|{question.domain}|"
            f"{_normalize_cache_text(question.text)}"
        )
        return sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> "CascadeResult | None":
        if self._ttl_s <= 0 or self._max_size <= 0:
            return None
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self.misses += 1
                return None
            expires_at, value = entry
            if monotonic() >= expires_at:
                del self._entries[key]
                self.misses += 1
                return None
            self._entries.move_to_end(key)
            self.hits += 1
            copied = deepcopy(value)
            copied.cache_hit = True
            return copied

    def put(self, key: str, value: "CascadeResult") -> None:
        if self._ttl_s <= 0 or self._max_size <= 0 or value.final_answer is None:
            return
        with self._lock:
            self._entries[key] = (monotonic() + self._ttl_s, deepcopy(value))
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_size:
                self._entries.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
            self.hits = 0
            self.misses = 0

    def stats(self) -> dict[str, int | float]:
        with self._lock:
            return {
                "size": len(self._entries),
                "max_size": self._max_size,
                "ttl_s": self._ttl_s,
                "hits": self.hits,
                "misses": self.misses,
            }


_CACHE = CascadeCache(
    max_size=_parse_int(os.environ.get("BMU_V3_CACHE_MAX_SIZE"), 512, minimum=0),
    ttl_s=float(_parse_int(os.environ.get("BMU_V3_CACHE_TTL_S"), 3600, minimum=0)),
)


def cache_stats() -> dict[str, int | float]:
    return _CACHE.stats()


def clear_cache() -> None:
    _CACHE.clear()


@dataclass(frozen=True)
class Decision:
    """Aşama 1 cevaplarından anahtarsız karar."""

    unanimous: bool
    answer: str | None  # oybirliği varsa kabul edilen cevap, yoksa çoğunluk adayı
    votes: int
    labels: list[int | None]


def decide(answers: list[str | None]) -> Decision:
    given = [a for a in answers if a is not None]
    if given and all(a in LETTERS for a in given):
        # Şık harfleri matematiksel ifade değildir; doğrulayıcıya sorulmadan sayılır.
        best, votes = Counter(given).most_common(1)[0]
        order = list(dict.fromkeys(given))
        labels = [None if a is None else order.index(a) for a in answers]
        return Decision(votes == len(answers), best, votes, labels)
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


ENGLISH_WORDS = re.compile(
    r"\b(the|of|is|are|be|let|with|so|and|we|for|from|given|thus|since|then|by|using)\b", re.I
)


def in_english(steps: list[str]) -> bool:
    """Adımlar İngilizce mi; yalnız gösterilecek çözümü seçerken kullanılır, karara girmez."""
    return len(ENGLISH_WORDS.findall(" ".join(steps))) >= 3


@dataclass
class CascadeResult:
    final_answer: str | None
    confidence: Confidence
    escalated: bool
    stage1: list[Attempt]
    stage2: Attempt | None
    elapsed_s: float
    cache_hit: bool = False

    @property
    def solution(self) -> Attempt | None:
        """Gösterilecek çözüm: son cevabı veren, Türkçe ve ara adımları hatasız deneme."""
        if self.stage2 is not None and self.stage2.final_answer is not None:
            return self.stage2
        candidates = [a for a in self.stage1 if a.final_answer is not None]
        if not candidates:
            return None
        if self.final_answer is not None:
            labels = decide([self.final_answer, *[a.final_answer for a in candidates]]).labels
            matching = [
                a
                for a, label in zip(candidates, labels[1:], strict=True)
                if a.final_answer == self.final_answer or (label is not None and label == labels[0])
            ]
            if matching:
                candidates = matching
        if len(candidates) == 1:
            return candidates[0]
        return min(
            candidates,
            key=lambda a: (
                in_english(a.steps),
                verify_solution_steps(a.steps).error_steps if a.steps else 0,
                a.seed,
            ),
        )


def call(
    client: httpx.Client,
    prompt: str,
    stage: StageConfig,
    question: QuestionInput,
    seed: int,
    track: live.Track | None = None,
) -> Attempt:
    options = text_options(question.text)
    if options:
        question = question.model_copy(update={"text": f"{question.text}\n\n{LETTER_NOTE}"})
    attempt = _call(client, prompt, stage, question, seed, track)
    if options:
        # Harf de değer de gelebilir; ikisi de aynı şıkta toplanır.
        attempt.final_answer = choose_option(attempt.final_answer, options) or attempt.final_answer
    if track is not None:
        track.finish(attempt.final_answer)
    return attempt


def _call(
    client: httpx.Client,
    prompt: str,
    stage: StageConfig,
    question: QuestionInput,
    seed: int,
    track: live.Track | None,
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
        url = f"{ollama_url()}/api/chat"
        if track is None:
            reply = client.post(url, json=body, timeout=stage.timeout)
        else:
            reply = live.stream_chat(client, url, body, stage.timeout, track)
        reply.raise_for_status()
        data = reply.json()
    except httpx.TimeoutException:
        return Attempt(stage.model, seed, perf_counter() - started, "timeout")
    except live.Cancelled:
        return Attempt(stage.model, seed, perf_counter() - started, "cancelled")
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


def warm_up(config: CascadeConfig | None = None) -> bool:
    """Hızlı modeli soru çözmeden belleğe yükler; ilk çözüm model yüklenmesini beklemez.

    Bağlam uzunluğu çözümdekiyle aynı verilir; farklı olsaydı Ollama modeli yeniden yüklerdi.
    """
    stage = (config or CascadeConfig.from_env()).stage1
    body = {
        "model": stage.model,
        "messages": [],
        "keep_alive": "30m",
        "options": {"num_ctx": stage.num_ctx},
    }
    try:
        return httpx.post(f"{ollama_url()}/api/chat", json=body, timeout=120).is_success
    except httpx.HTTPError:
        return False


def _unanimity_still_possible(completed_answers: list[str | None]) -> bool:
    if any(answer is None for answer in completed_answers):
        return False
    if len(completed_answers) < 2:
        return True
    decision = decide(completed_answers)
    return decision.unanimous


def solve(
    question: QuestionInput,
    config: CascadeConfig | None = None,
    *,
    use_cache: bool = False,
) -> CascadeResult:
    config = config or CascadeConfig.from_env()
    cache_key = _CACHE.key_for(question, config) if use_cache else None
    if cache_key is not None:
        cached = _CACHE.get(cache_key)
        if cached is not None:
            return cached
    started = perf_counter()
    with httpx.Client() as client:
        plan = config.stage1_calls()
        stage1: list[Attempt] = []
        session = live.current.get()
        tracks = [session.track(stage.model) if session else None for stage, _ in plan]
        if config.early_stop and len(plan) > 1:
            pool = ThreadPoolExecutor(len(plan))
            futures = {
                pool.submit(call, client, config.prompt, stage, question, seed, tracks[idx]): idx
                for idx, (stage, seed) in enumerate(plan)
            }
            ordered: list[tuple[int, Attempt]] = []
            broken = False
            try:
                for future in as_completed(futures):
                    idx = futures[future]
                    attempt = future.result()
                    ordered.append((idx, attempt))
                    if len(ordered) < len(plan) and not _unanimity_still_possible(
                        [a.final_answer for _, a in ordered]
                    ):
                        broken = True
                        for pending in futures:
                            pending.cancel()
                        # İzlenen çağrıda bağlantı kapanır; ekran kartı güçlü modele kalır.
                        for track in tracks:
                            if track is not None:
                                track.cancel()
                        break
            finally:
                # Oybirliği bozulduğunda yavaş kalan HTTP isteğini beklemeden devam et.
                pool.shutdown(wait=not broken, cancel_futures=broken)
            ordered.sort(key=lambda item: item[0])
            stage1 = [a for _, a in ordered]
        else:
            with ThreadPoolExecutor(len(plan)) as pool:
                stage1 = list(
                    pool.map(
                        lambda item, track: call(
                            client, config.prompt, item[0], question, item[1], track
                        ),
                        plan,
                        tracks,
                    )
                )
        answers = [a.final_answer for a in stage1]
        decision = decide(answers)
        if len(stage1) == len(plan) and decision.unanimous:
            result = CascadeResult(
                decision.answer, "yüksek", False, stage1, None, perf_counter() - started
            )
            if cache_key is not None:
                _CACHE.put(cache_key, result)
            return result
        track = session.track(config.stage2.model) if session else None
        stage2 = call(client, config.prompt, config.stage2, question, 0, track)
    final, level = final_answer(decision, answers, stage2.final_answer)
    result = CascadeResult(
        final,
        level,
        True,
        stage1,
        stage2,
        perf_counter() - started,
    )
    if cache_key is not None:
        _CACHE.put(cache_key, result)
    return result
