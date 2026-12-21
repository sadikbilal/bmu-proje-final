"""Modellerin (ve tekrarların) son cevaplarıyla soru başına oylama.

Her deneme bir oydur; başarısız denemeler (bozuk yanıt, zaman aşımı...) çekimser sayılır ama
toplam oy sayısında kalır. Cevaplar anahtar kullanılmadan matematiksel eşitliğe göre kümelenir,
en çok oy alan küme tek başına öndeyse oylamanın cevabıdır; eşitlikte cevap yoktur. Anahtar
yalnız kazanan cevabı doğrulamak için kullanılır.
"""

import hashlib
import json
import threading
from collections import Counter, defaultdict
from pathlib import Path
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.db_models import AttemptRow, ExperimentRow, QuestionRow
from backend.experiments import GroupAccuracy
from backend.verification.grouping import GroupRequest, GroupResult, group_answers
from backend.verification.models import VERIFIER_VERSION
from backend.verification.steps import verify_solution_steps

Agreement = Literal["unanimous", "majority", "plurality"]
Outcome = Literal["correct", "incorrect", "unverifiable", "tie", "no_answer"]
OUTCOMES: tuple[Outcome, ...] = ("correct", "incorrect", "unverifiable", "tie", "no_answer")


def calculate_step_weight(
    has_calculation_error: bool,
    verified_steps: int,
    *,
    error_penalty: float = 0.2,
    verified_reward: float = 1.0,
    neutral_weight: float = 0.8,
) -> float:
    """Süreç denetimli oylama için adım doğrulama ağırlığı çarpanı.

    - İşlem hatası tespit edilen modelin oyu düşürülür (varsayılan: 0.2).
    - Hatasız ve en az 1 adımı sembolik doğrulanan modelin oyu tam sayılır (1.0).
    - Hata bulunmayan ancak doğrulanabilir eşitlik içermeyen çözümlere nötr ağırlık verilir.
    """
    if has_calculation_error:
        return error_penalty
    if verified_steps > 0:
        return verified_reward
    return neutral_weight


class Vote(BaseModel):
    attempt_id: UUID
    model_id: str
    final_answer: str | None
    # Denemenin kendi kaydındaki sonuç (correct, invalid_response, timeout...).
    outcome: str
    weight: float = 1.0
    has_step_error: bool = False
    verified_steps: int = 0


class VoteCluster(BaseModel):
    answer: str
    votes: int
    weight: float = 0.0
    models: list[str]
    status: str | None


class QuestionConsensus(BaseModel):
    question_id: str
    topic: str
    difficulty: str
    expected: str
    total_votes: int
    total_weight: float = 0.0
    clusters: list[VoteCluster]
    answer: str | None
    support: float
    agreement: Agreement | None
    outcome: Outcome
    weighted_answer: str | None = None
    weighted_support: float = 0.0
    weighted_agreement: Agreement | None = None
    weighted_outcome: Outcome = "no_answer"
    # Bütün oylar (en az iki modelden) aynı cevapta birleşti ama anahtar başka diyor:
    # anahtar veya soru metni insan tarafından kontrol edilmeli.
    key_disputed: bool
    grouping_error: str | None = None


class ConsensusSummary(BaseModel):
    experiment_ids: list[UUID]
    dataset_id: str
    is_mock: bool
    models: list[str]
    questions: int
    outcomes: dict[str, int]
    # Birincil ölçüm: ham çoğunluk oylamasının doğruluğu.
    accuracy: float
    # Süreç denetimli ölçüm: adım doğrulama ağırlıklı çoğunluk oylaması.
    weighted_outcomes: dict[str, int] = Field(default_factory=dict)
    weighted_accuracy: float = 0.0
    accuracy_gain: float = 0.0
    # Karşılaştırma: tek tek modellerin oy başına doğruluğu.
    model_accuracy: dict[str, float]
    # Üst sınır: en az bir oyun doğru olduğu soruların oranı.
    any_correct: float
    by_agreement: dict[str, GroupAccuracy]
    key_disputed: list[str]
    results: list[QuestionConsensus]


def decide(question: dict, votes: list[Vote], grouped: GroupResult) -> QuestionConsensus:
    counts = Counter(label for label in grouped.labels if label is not None)
    weights: dict[int, float] = defaultdict(float)
    models: dict[int, list[str]] = defaultdict(list)
    for vote, label in zip(votes, grouped.labels, strict=True):
        if label is not None:
            weights[label] += vote.weight
            if vote.model_id not in models[label]:
                models[label].append(vote.model_id)

    clusters = [
        VoteCluster(
            answer=cluster.normalized,
            votes=counts[i],
            weight=round(weights[i], 4),
            models=models[i],
            status=cluster.verification.status if cluster.verification else None,
        )
        for i, cluster in enumerate(grouped.clusters)
    ]
    clusters.sort(key=lambda c: (-c.votes, -c.weight))
    total_votes = len(votes)
    total_weight = round(sum(v.weight for v in votes), 4)

    base = dict(
        question_id=question["id"],
        topic=question["topic"],
        difficulty=question["difficulty"],
        expected=question["answer"]["value"],
        total_votes=total_votes,
        total_weight=total_weight,
        clusters=clusters,
        grouping_error=grouped.error,
    )
    if not clusters:
        return QuestionConsensus(
            **base,
            answer=None,
            support=0,
            agreement=None,
            outcome="no_answer",
            weighted_answer=None,
            weighted_support=0,
            weighted_agreement=None,
            weighted_outcome="no_answer",
            key_disputed=False,
        )

    # 1. Ham oylama (raw votes)
    top = clusters[0]
    support = top.votes / total_votes
    agreement: Agreement = (
        "unanimous" if top.votes == total_votes else "majority" if support > 0.5 else "plurality"
    )
    if len(clusters) > 1 and clusters[1].votes == top.votes:
        raw_answer = None
        raw_agreement = None
        raw_outcome: Outcome = "tie"
    else:
        raw_answer = top.answer
        raw_agreement = agreement
        raw_outcome = top.status if top.status in ("correct", "incorrect") else "unverifiable"

    # 2. Süreç denetimli ağırlıklı oylama (weighted votes)
    weighted_sorted = sorted(clusters, key=lambda c: (-c.weight, -c.votes))
    w_top = weighted_sorted[0]
    w_cluster_total = sum(c.weight for c in clusters)
    w_support = round(w_top.weight / w_cluster_total, 4) if w_cluster_total > 0 else 0.0
    w_agreement: Agreement = (
        "unanimous" if len(clusters) == 1 else "majority" if w_support > 0.5 else "plurality"
    )
    if len(weighted_sorted) > 1 and abs(weighted_sorted[1].weight - w_top.weight) < 1e-5:
        weighted_answer = None
        weighted_agreement = None
        weighted_outcome: Outcome = "tie"
    else:
        weighted_answer = w_top.answer
        weighted_agreement = w_agreement
        weighted_outcome = (
            w_top.status if w_top.status in ("correct", "incorrect") else "unverifiable"
        )

    return QuestionConsensus(
        **base,
        answer=raw_answer,
        support=support,
        agreement=raw_agreement,
        outcome=raw_outcome,
        weighted_answer=weighted_answer,
        weighted_support=w_support,
        weighted_agreement=weighted_agreement,
        weighted_outcome=weighted_outcome,
        key_disputed=(
            agreement == "unanimous" and len(top.models) >= 2 and raw_outcome == "incorrect"
        ),
    )


def load_votes(
    session: Session, experiment_ids: list[UUID], models: list[str] | None = None
) -> tuple[list[ExperimentRow], str, dict[str, dict], dict[str, list[Vote]]]:
    experiments = [session.get(ExperimentRow, i) for i in experiment_ids]
    missing = [str(i) for i, e in zip(experiment_ids, experiments, strict=True) if e is None]
    if missing:
        raise LookupError(f"Deney bulunamadı: {', '.join(missing)}")
    rows = session.execute(
        select(AttemptRow, QuestionRow)
        .join(
            QuestionRow,
            (QuestionRow.dataset_id == AttemptRow.dataset_id)
            & (QuestionRow.dataset_version == AttemptRow.dataset_version)
            & (QuestionRow.question_id == AttemptRow.question_id),
        )
        .where(AttemptRow.experiment_id.in_(experiment_ids))
        .order_by(AttemptRow.question_id, AttemptRow.created_at)
    ).all()
    datasets = {(a.dataset_id, a.dataset_version) for a, _ in rows}
    if len(datasets) != 1:
        raise ValueError(
            "Deneyler aynı veri kümesi sürümünü kullanmalı"
            if datasets
            else "Deneylerde kayıtlı deneme yok"
        )
    questions: dict[str, dict] = {}
    votes: dict[str, list[Vote]] = defaultdict(list)
    for attempt, question in rows:
        provider = attempt.provider_response
        if models and provider["model_id"] not in models:
            continue
        questions[attempt.question_id] = question.payload

        solution = provider.get("solution") or {}
        steps = solution.get("steps") or []
        has_step_error = False
        verified_steps = 0
        if provider["status"] == "success" and steps:
            analysis = verify_solution_steps(steps)
            has_step_error = analysis.has_calculation_error
            verified_steps = analysis.verified_steps
            weight = calculate_step_weight(has_step_error, verified_steps)
        elif provider["status"] == "success":
            weight = calculate_step_weight(False, 0)
        else:
            weight = 0.0

        votes[attempt.question_id].append(
            Vote(
                attempt_id=attempt.id,
                model_id=provider["model_id"],
                final_answer=solution.get("final_answer")
                if provider["status"] == "success"
                else None,
                outcome=provider["status"],
                weight=weight,
                has_step_error=has_step_error,
                verified_steps=verified_steps,
            )
        )
    if models and not votes:
        raise ValueError(f"Seçilen modellerin oyu yok: {', '.join(models)}")
    ((dataset_id, _),) = datasets
    return experiments, dataset_id, questions, votes


def summarize(
    experiments: list[ExperimentRow],
    dataset_id: str,
    results: list[QuestionConsensus],
    model_correct: dict[str, list[bool]],
) -> ConsensusSummary:
    n = len(results)
    counts = Counter(r.outcome for r in results)
    w_counts = Counter(r.weighted_outcome for r in results)
    raw_acc = counts["correct"] / n if n else 0.0
    weighted_acc = w_counts["correct"] / n if n else 0.0
    levels: dict[str, list[QuestionConsensus]] = defaultdict(list)
    for r in results:
        levels[r.agreement or r.outcome].append(r)
    return ConsensusSummary(
        experiment_ids=[e.id for e in experiments],
        dataset_id=dataset_id,
        is_mock=any(e.configuration.get("is_mock", True) for e in experiments),
        models=sorted(model_correct),
        questions=n,
        outcomes={o: counts[o] for o in OUTCOMES},
        accuracy=raw_acc,
        weighted_outcomes={o: w_counts[o] for o in OUTCOMES},
        weighted_accuracy=weighted_acc,
        accuracy_gain=round(weighted_acc - raw_acc, 4),
        model_accuracy={m: sum(c) / len(c) for m, c in sorted(model_correct.items())},
        any_correct=sum(any(c.status == "correct" for c in r.clusters) for r in results) / n
        if n
        else 0,
        by_agreement={
            level: GroupAccuracy(
                attempts=len(items),
                correct=sum(r.outcome == "correct" for r in items),
                accuracy=sum(r.outcome == "correct" for r in items) / len(items),
            )
            for level, items in sorted(levels.items())
        },
        key_disputed=[r.question_id for r in results if r.key_disputed],
        results=results,
    )


def run_consensus(
    session: Session, experiment_ids: list[UUID], models: list[str] | None = None
) -> ConsensusSummary:
    """`models` verilirse yalnız bu modellerin oyları sayılır (ör. tek modelin tekrarları)."""
    experiments, dataset_id, questions, votes = load_votes(session, experiment_ids, models)
    ids = sorted(votes)
    grouped = group_answers(
        [
            GroupRequest(
                answers=[v.final_answer for v in votes[qid]],
                expected=questions[qid]["answer"]["value"],
            )
            for qid in ids
        ]
    )
    results = [decide(questions[qid], votes[qid], g) for qid, g in zip(ids, grouped, strict=True)]
    # Tek model doğruluğu da aynı kümeleme ile ölçülür ki oylamayla adil karşılaştırılsın.
    model_correct: dict[str, list[bool]] = defaultdict(list)
    for qid, g in zip(ids, grouped, strict=True):
        for vote, label in zip(votes[qid], g.labels, strict=True):
            status = g.clusters[label].verification if label is not None else None
            model_correct[vote.model_id].append(bool(status and status.status == "correct"))
    return summarize(experiments, dataset_id, results, model_correct)


CACHE_DIR = Path(__file__).resolve().parents[1] / "artifacts" / "consensus-cache"
_memory_cache: dict[str, ConsensusSummary] = {}
# Adım doğrulaması SymPy'yi süreç içinde çalıştırır; SymPy önbelleği iş parçacıkları arasında
# güvenli olmadığından eşzamanlı istekler aynı anda hesaplamaz (panel altı isteği birlikte atar).
_compute_lock = threading.Lock()


def _cache_key(session: Session, experiment_ids: list[UUID], models: list[str] | None) -> str:
    """Deneylerin deneme sayısı ve son deneme zamanı değişirse anahtar da değişir."""
    count, last = session.execute(
        select(func.count(AttemptRow.id), func.max(AttemptRow.created_at)).where(
            AttemptRow.experiment_id.in_(experiment_ids)
        )
    ).one()
    raw = json.dumps(
        [
            VERIFIER_VERSION,
            sorted(str(e) for e in experiment_ids),
            sorted(models or []),
            count,
            last.isoformat() if last else None,
        ]
    )
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def cached_consensus(
    session: Session, experiment_ids: list[UUID], models: list[str] | None = None
) -> ConsensusSummary:
    """`run_consensus` sonucunu bellekte ve `artifacts/consensus-cache/` altında saklar.

    Sonuç kayıtlı denemelerden deterministik olarak hesaplanır; büyük deneylerde (14 940
    deneme) hesap dakikalar sürdüğü için panel her açılışta yeniden hesaplamaz.
    """
    key = _cache_key(session, experiment_ids, models)
    if key in _memory_cache:
        return _memory_cache[key]
    with _compute_lock:
        return _load_or_compute(session, key, experiment_ids, models)


def _load_or_compute(
    session: Session, key: str, experiment_ids: list[UUID], models: list[str] | None
) -> ConsensusSummary:
    if key in _memory_cache:
        return _memory_cache[key]
    path = CACHE_DIR / f"{key}.json"
    if path.exists():
        try:
            summary = ConsensusSummary.model_validate_json(path.read_text(encoding="utf-8"))
        except ValueError:
            summary = None
        if summary is not None:
            _memory_cache[key] = summary
            return summary
    summary = run_consensus(session, experiment_ids, models)
    _memory_cache[key] = summary
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(summary.model_dump_json(), encoding="utf-8")
    except OSError:
        pass
    return summary
