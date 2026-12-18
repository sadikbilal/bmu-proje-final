"""Model cevaplarını matematiksel eşitliğe göre kümeler (oylama için).

Kümeler cevap anahtarı kullanılmadan, doğrulayıcının eşitlik kuralıyla oluşturulur:
`0.5`, `1/2` ve `x = 1/2` aynı kümeye girer. Anahtar yalnız kümeler oluştuktan sonra her
kümenin temsilcisini doğrulamak için kullanılır. SymPy hesapları süre sınırlı alt süreçte
çalışır; önce bütün sorular tek süreçte denenir, süre aşılırsa her soru ayrı süreçte
yeniden denenir ki tek sorunlu cevap diğer soruları düşürmesin.
"""

import subprocess
import sys
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from backend.verification.models import VerificationRequest, VerificationResult

ROOT = Path(__file__).resolve().parents[2]


class GroupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # None: model geçerli bir son cevap vermedi (bozuk yanıt, zaman aşımı...).
    answers: Annotated[list[str | None], Field(max_length=64)]
    # Anahtar kümelemede kullanılmaz; yalnız küme temsilcilerini doğrular.
    expected: str | None = None


class Cluster(BaseModel):
    normalized: str
    representative: str
    verification: VerificationResult | None = None


class GroupResult(BaseModel):
    # Her cevabın küme sırası; None: cevap yok veya doğrulayıcı dilinde ayrıştırılamadı.
    labels: list[int | None]
    clusters: list[Cluster]
    # Gruplama süre sınırını aştıysa veya süreç hata verdiyse bütün etiketler None olur.
    error: str | None = None


REQUESTS = TypeAdapter(list[GroupRequest])
RESULTS = TypeAdapter(list[GroupResult])


def group(request: GroupRequest) -> GroupResult:
    """Alt süreçte çalışır; SymPy'yi doğrudan kullanır."""
    from backend.verification.engine import evaluate

    def same(candidate: str, reference: str) -> VerificationResult:
        return evaluate(VerificationRequest(candidate=candidate, expected=reference))

    labels: list[int | None] = []
    clusters: list[Cluster] = []
    for answer in request.answers:
        if answer is None or len(answer) > 256:
            labels.append(None)
            continue
        own = same(answer, answer)
        if own.status != "correct":
            labels.append(None)
            continue
        label = next(
            (
                i
                for i, cluster in enumerate(clusters)
                if same(answer, cluster.representative).status == "correct"
            ),
            None,
        )
        if label is None:
            label = len(clusters)
            clusters.append(Cluster(normalized=own.normalized_candidate, representative=answer))
        labels.append(label)
    if request.expected is not None:
        for cluster in clusters:
            cluster.verification = evaluate(
                VerificationRequest(candidate=cluster.representative, expected=request.expected)
            )
    return GroupResult(labels=labels, clusters=clusters)


def failed(request: GroupRequest, error: str) -> GroupResult:
    return GroupResult(labels=[None] * len(request.answers), clusters=[], error=error)


def run_worker(requests: list[GroupRequest], timeout: float) -> list[GroupResult] | str:
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "backend.verification.group_worker"],
            input=REQUESTS.dump_json(requests).decode(),
            text=True,
            capture_output=True,
            cwd=ROOT,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "timeout"
    except OSError:
        return "worker_error"
    if completed.returncode != 0:
        return "worker_error"
    try:
        results = RESULTS.validate_json(completed.stdout)
    except ValidationError:
        return "worker_error"
    return results if len(results) == len(requests) else "worker_error"


def timeout_for(requests: list[GroupRequest]) -> float:
    # SymPy yüklemesi ~1 sn; cevap başına birkaç karşılaştırma yapılır.
    return 5 + sum(len(r.answers) for r in requests)


def group_answers(requests: list[GroupRequest]) -> list[GroupResult]:
    if not requests:
        return []
    results = run_worker(requests, timeout_for(requests))
    if not isinstance(results, str):
        return results
    if len(requests) == 1:
        return [failed(requests[0], results)]
    # Toplu çalıştırma başarısız: hangi sorunun sorunlu olduğunu ayırmak için tek tek dene.
    return [group_answers([request])[0] for request in requests]
