"""Parametrik pertürbasyon ile ezber ve veri kirlenmesi (contamination) analiz betiği.

Örnek kullanım:
  uv run --locked --env-file .env python -m scripts.run_perturbation --dataset bmu-development
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

from backend.attempts import solve_question
from backend.perturbation import (
    QuestionComparison,
    can_perturb,
    compute_contamination_report,
    perturb_question,
)
from backend.providers.models import GenerationSettings
from backend.questions import DATASET_FILES, load_dataset


def run_contamination_benchmark(
    dataset_id: str,
    model_id: str,
    provider_id: str = "ollama",
    delta: int = 2,
    limit: int | None = None,
    output_dir: Path | None = None,
) -> None:
    dataset_path = DATASET_FILES.get(dataset_id)
    if not dataset_path:
        raise ValueError(f"Geçersiz veri kümesi: {dataset_id}")

    dataset = load_dataset(dataset_path)
    suitable_questions = [q for q in dataset.questions if can_perturb(q)]
    if limit:
        suitable_questions = suitable_questions[:limit]

    if not suitable_questions:
        print("Pertürbasyon için uygun soru bulunamadı.")
        return

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("=" * 80)
    print(f"PARAMETRİK PERTÜRBASYON ANALİZİ (GSM-Symbolic) — {now_str}")
    print(f"Veri Kümesi : {dataset_id} ({len(suitable_questions)} soru)")
    print(f"Model       : {model_id} (Sağlayıcı: {provider_id})")
    print(f"Delta       : {delta}")
    print("=" * 80)

    settings = GenerationSettings(max_output_tokens=512, timeout_seconds=120)
    comparisons: list[QuestionComparison] = []

    for idx, orig_q in enumerate(suitable_questions, start=1):
        pert_q = perturb_question(orig_q, delta=delta)
        print(f"\n[{idx}/{len(suitable_questions)}] {orig_q.id} ({orig_q.topic})")
        print(f"  Orijinal Soru : {orig_q.text[:65]}... (Beklenen: {orig_q.answer.value})")
        print(f"  Pertürbe Soru : {pert_q.text[:65]}... (Beklenen: {pert_q.answer.value})")

        # 1. Orijinal soruyu çöz
        resp_orig, verif_orig = solve_question(
            question=orig_q,
            provider_id=provider_id,
            model_id=model_id,
            settings=settings,
        )
        orig_cand = resp_orig.solution.final_answer if resp_orig.solution else None
        orig_ok = verif_orig is not None and verif_orig.status == "correct"

        # 2. Pertürbe edilmiş soruyu çöz
        resp_pert, verif_pert = solve_question(
            question=pert_q,
            provider_id=provider_id,
            model_id=model_id,
            settings=settings,
        )
        pert_cand = resp_pert.solution.final_answer if resp_pert.solution else None
        pert_ok = verif_pert is not None and verif_pert.status == "correct"

        # Ezber tespiti: Orijinali doğru yapıp pertürbe edilmişte hata yaparsa
        memorized = orig_ok and not pert_ok

        orig_badge = "✓ Doğru" if orig_ok else "✕ Yanlış"
        pert_badge = "✓ Doğru" if pert_ok else "✕ Yanlış"
        mem_badge = "⚠️ EZBER / DÜŞÜŞ" if memorized else "—"

        print(
            f"  -> Orijinal: {orig_badge} ({orig_cand}) | "
            f"Pertürbe: {pert_badge} ({pert_cand}) | {mem_badge}"
        )

        comparisons.append(
            QuestionComparison(
                question_id=orig_q.id,
                topic=orig_q.topic,
                original_expected=orig_q.answer.value,
                perturbed_expected=pert_q.answer.value,
                original_answer=orig_cand,
                perturbed_answer=pert_cand,
                original_correct=orig_ok,
                perturbed_correct=pert_ok,
                memorization_detected=memorized,
            )
        )

    report = compute_contamination_report(
        model_id=model_id,
        dataset_id=dataset_id,
        comparisons=comparisons,
    )

    tot = report.total_evaluated
    print("\n" + "=" * 80)
    print("EZBER VE KİRLENME (CONTAMINATION) RAPORU:")
    print("=" * 80)
    print(f"Değerlendirilen Soru Sayısı  : {tot}")
    print(
        f"Orijinal Soru Doğruluğu      : %{report.original_accuracy * 100:.1f} "
        f"({report.original_correct}/{tot})"
    )
    print(
        f"Pertürbe Soru Doğruluğu      : %{report.perturbed_accuracy * 100:.1f} "
        f"({report.perturbed_correct}/{tot})"
    )
    print(f"Başarım Düşüşü (Drop)        : %{report.accuracy_drop * 100:.1f}")
    print(
        f"Ezber / Kirlenme Katsayısı   : {report.contamination_index:.2f} "
        "(0.0 = Saf Akıl Yürütme, 1.0 = Tam Ezber)"
    )
    print("=" * 80)

    if output_dir:
        output_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = output_dir / f"contamination_{dataset_id}_{ts}.json"
        dumped = json.dumps(report.model_dump(), indent=2, ensure_ascii=False)
        report_path.write_text(dumped, encoding="utf-8")
        print(f"Rapor kaydedildi: {report_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Parametrik pertürbasyon analizi")
    parser.add_argument("--dataset", default="bmu-development", help="Veri kümesi kimliği")
    parser.add_argument("--model", default="mock-v1", help="Model kimliği")
    parser.add_argument("--provider", default="mock", choices=["mock", "ollama"], help="Sağlayıcı")
    parser.add_argument("--delta", type=int, default=2, help="Sayısal kaydırma katsayısı")
    parser.add_argument("--limit", type=int, default=None, help="Maksimum soru sayısı")
    parser.add_argument(
        "--output", type=Path, default=Path("reports/perturbation"), help="Çıktı dizini"
    )

    args = parser.parse_args()
    run_contamination_benchmark(
        dataset_id=args.dataset,
        model_id=args.model,
        provider_id=args.provider,
        delta=args.delta,
        limit=args.limit,
        output_dir=args.output,
    )


if __name__ == "__main__":
    main()
