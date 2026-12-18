from uuid import uuid4

from backend.consensus import (
    Vote,
    calculate_step_weight,
    decide,
    summarize,
)
from backend.verification.grouping import Cluster, GroupResult
from backend.verification.models import VerificationResult


def make_vr(status: str, reason: str = "") -> VerificationResult:
    return VerificationResult(
        status=status,
        reason=reason,
        domain="real",
        numeric_mode="exact",
        absolute_tolerance="0.000001",
        relative_tolerance="0.000001",
    )


def test_calculate_step_weight():
    # Hata varsa doğrudan ceza ağırlığı
    assert calculate_step_weight(has_calculation_error=True, verified_steps=3) == 0.2
    assert calculate_step_weight(has_calculation_error=True, verified_steps=0) == 0.2

    # Hata yok ve sembolik adım doğrulanmışsa tam ağırlık
    assert calculate_step_weight(has_calculation_error=False, verified_steps=1) == 1.0
    assert calculate_step_weight(has_calculation_error=False, verified_steps=5) == 1.0

    # Hata yok ama doğrulanabilir adım yoksa nötr ağırlık
    assert calculate_step_weight(has_calculation_error=False, verified_steps=0) == 0.8

    # Özel ağırlık parametreleri
    assert (
        calculate_step_weight(
            has_calculation_error=True,
            verified_steps=0,
            error_penalty=0.1,
        )
        == 0.1
    )


def test_process_supervised_weighted_consensus_reverses_flawed_majority():
    """Çoğunluk işlem hatası yaptığında, süreç denetimi doğru azınlığı seçmeli."""
    question = {
        "id": "Q-001",
        "topic": "arithmetic",
        "difficulty": "medium",
        "answer": {"value": "15"},
    }

    # Model A: yanlış cevap "10", adımda işlem hatası var (ağırlık 0.2)
    vote_a = Vote(
        attempt_id=uuid4(),
        model_id="model-a",
        final_answer="10",
        outcome="success",
        weight=0.2,
        has_step_error=True,
        verified_steps=0,
    )
    # Model B: yanlış cevap "10", adımda işlem hatası var (ağırlık 0.2)
    vote_b = Vote(
        attempt_id=uuid4(),
        model_id="model-b",
        final_answer="10",
        outcome="success",
        weight=0.2,
        has_step_error=True,
        verified_steps=0,
    )
    # Model C: doğru cevap "15", adımları hatasız doğrulandı (ağırlık 1.0)
    vote_c = Vote(
        attempt_id=uuid4(),
        model_id="model-c",
        final_answer="15",
        outcome="success",
        weight=1.0,
        has_step_error=False,
        verified_steps=2,
    )

    votes = [vote_a, vote_b, vote_c]

    cluster_wrong = Cluster(
        normalized="10",
        representative="10",
        verification=make_vr("incorrect", "Yanlış"),
    )
    cluster_correct = Cluster(
        normalized="15",
        representative="15",
        verification=make_vr("correct", "Doğru"),
    )

    grouped = GroupResult(
        labels=[0, 0, 1],  # vote_a -> 0, vote_b -> 0, vote_c -> 1
        clusters=[cluster_wrong, cluster_correct],
    )

    res = decide(question, votes, grouped)

    # Ham oylama: 2 oya 1 oy ile "10" kazanır ve sonuç "incorrect" olur
    assert res.answer == "10"
    assert res.outcome == "incorrect"
    assert res.total_votes == 3

    # Süreç denetimli ağırlıklı oylama: "15" (1.0) > "10" (0.2 + 0.2 = 0.4), sonuç "correct" olur!
    assert res.weighted_answer == "15"
    assert res.weighted_outcome == "correct"
    assert res.weighted_support > 0.7  # 1.0 / 1.4 ~ 0.714
    assert res.weighted_agreement == "majority"


def test_consensus_summarize_accuracy_gain():
    """Özet raporun süreç denetimli kazanç ve metrikleri doğru hesapladığını test et."""
    question = {
        "id": "Q-001",
        "topic": "arithmetic",
        "difficulty": "medium",
        "answer": {"value": "15"},
    }
    vote_a = Vote(
        attempt_id=uuid4(),
        model_id="model-a",
        final_answer="10",
        outcome="success",
        weight=0.2,
        has_step_error=True,
    )
    vote_c = Vote(
        attempt_id=uuid4(),
        model_id="model-c",
        final_answer="15",
        outcome="success",
        weight=1.0,
        has_step_error=False,
        verified_steps=1,
    )
    grouped = GroupResult(
        labels=[0, 1],
        clusters=[
            Cluster(
                normalized="10",
                representative="10",
                verification=make_vr("incorrect"),
            ),
            Cluster(
                normalized="15",
                representative="15",
                verification=make_vr("correct"),
            ),
        ],
    )

    res = decide(question, [vote_a, vote_c], grouped)
    # Ham oylamada 1'e 1 eşitlik (tie)
    assert res.outcome == "tie"
    # Ağırlıklı oylamada 1.0 > 0.2 olduğu için doğru ("correct")
    assert res.weighted_outcome == "correct"

    summary = summarize(
        experiments=[],
        dataset_id="bmu-development",
        results=[res],
        model_correct={"model-a": [False], "model-c": [True]},
    )

    assert summary.accuracy == 0.0  # ham oylama tie olduğu için correct 0
    assert summary.weighted_accuracy == 1.0  # ağırlıklı oylama doğru
    assert summary.accuracy_gain == 1.0
    assert summary.outcomes["tie"] == 1
    assert summary.weighted_outcomes["correct"] == 1
