"""Konu bazlı otomatik model kıyaslama ve akademik rapor üretme aracı.

Örnek kullanım:
  uv run --locked --env-file .env python -m scripts.run_benchmark --topics calculus --limit 2
  uv run --locked --env-file .env python -m scripts.run_benchmark --dataset meb-yks --limit 5
"""

import argparse
import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from backend.attempts import solve_question
from backend.consensus import calculate_step_weight
from backend.providers.models import GenerationSettings
from backend.providers.ollama import ollama_models
from backend.questions import load_dataset
from backend.verification.grouping import GroupRequest, group_answers
from backend.verification.steps import verify_solution_steps

# Geriye dönük uyumluluk için alias
get_step_weight = calculate_step_weight


def run_benchmark(
    dataset_id: str,
    topics: list[str] | None,
    models: list[str],
    limit_per_topic: int,
    max_tokens: int,
    output_dir: Path,
) -> None:
    dataset = load_dataset(dataset_id)
    questions = dataset.questions

    if topics and "all" not in topics:
        selected_topics = set(topics)
        questions = [q for q in questions if q.topic in selected_topics]

    # Konu başına soru sınırla
    by_topic = defaultdict(list)
    for q in questions:
        if len(by_topic[q.topic]) < limit_per_topic:
            by_topic[q.topic].append(q)

    chosen_questions = [q for topic_list in by_topic.values() for q in topic_list]
    if not chosen_questions:
        print("Kriterlere uygun soru bulunamadı.")
        return

    print("=" * 80)
    print(f"BMU BENCHMARK BAŞLATILIYOR — {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Veri Kümesi : {dataset_id} ({len(chosen_questions)} soru)")
    print(f"Modeller    : {', '.join(models)}")
    print(f"Konular     : {', '.join(by_topic.keys())}")
    print(f"Token Sınırı: {max_tokens}")
    print("=" * 80)

    settings = GenerationSettings(max_output_tokens=max_tokens, timeout_seconds=120)

    # İstatistik takipçileri
    results_by_model: dict[str, dict[str, int | float]] = {
        m: {
            "total": 0,
            "correct": 0,
            "step_valid": 0,
            "step_error": 0,
            "total_elapsed": 0.0,
            "total_verified_steps": 0,
            "total_steps": 0,
        }
        for m in models
    }

    raw_records: list[dict] = []
    question_consensus_results: list[dict] = []

    for idx, q in enumerate(chosen_questions, start=1):
        print(f"\n[{idx}/{len(chosen_questions)}] {q.id} ({q.topic} - {q.difficulty})")
        print(f"  Soru: {q.text[:80]}...")
        print(f"  Anahtar: {q.answer.value}")

        model_answers = []
        model_weights = []

        for model_id in models:
            provider_resp, verif_res = solve_question(
                question=q,
                provider_id="ollama",
                model_id=model_id,
                settings=settings,
            )

            is_correct = verif_res is not None and verif_res.status == "correct"
            candidate = provider_resp.solution.final_answer if provider_resp.solution else None

            # Adım denetimi
            has_error = False
            verified_count = 0
            step_count = 0
            if provider_resp.solution and provider_resp.solution.steps:
                step_analysis = verify_solution_steps(provider_resp.solution.steps)
                has_error = step_analysis.has_calculation_error
                verified_count = step_analysis.verified_steps
                step_count = step_analysis.total_steps

            weight = get_step_weight(has_error, verified_count)
            model_answers.append(candidate)
            model_weights.append(weight)

            # İstatistik güncelle
            stats = results_by_model[model_id]
            stats["total"] += 1
            if is_correct:
                stats["correct"] += 1
            if has_error:
                stats["step_error"] += 1
            else:
                stats["step_valid"] += 1
            stats["total_elapsed"] += provider_resp.elapsed_ms
            stats["total_verified_steps"] += verified_count
            stats["total_steps"] += step_count

            status_str = "✓ Doğru" if is_correct else "✕ Yanlış"
            step_str = (
                f"⚠️ Hata ({verified_count}/{step_count})"
                if has_error
                else f"✓ {verified_count}/{step_count} eşitlik"
            )
            elapsed_sec = provider_resp.elapsed_ms / 1000

            print(
                f"  -> {model_id:<22} | {status_str:<9} | "
                f"Cevap: {str(candidate):<10} | Adım: {step_str:<15} | {elapsed_sec:.1f}s"
            )

            raw_records.append(
                {
                    "question_id": q.id,
                    "topic": q.topic,
                    "difficulty": q.difficulty,
                    "expected": q.answer.value,
                    "model_id": model_id,
                    "status": verif_res.status if verif_res else "unverifiable",
                    "candidate": candidate,
                    "is_correct": is_correct,
                    "has_step_error": has_error,
                    "verified_steps": verified_count,
                    "total_steps": step_count,
                    "weight": weight,
                    "elapsed_ms": provider_resp.elapsed_ms,
                }
            )

        # Konsensüs hesapla
        if len(models) > 1:
            (grouped,) = group_answers(
                [GroupRequest(answers=model_answers, expected=q.answer.value)]
            )
            raw_counts = defaultdict(int)
            weighted_counts = defaultdict(float)
            for lbl, w in zip(grouped.labels, model_weights, strict=True):
                if lbl is not None:
                    raw_counts[lbl] += 1
                    weighted_counts[lbl] += w

            raw_winner_lbl = max(raw_counts.items(), key=lambda x: x[1])[0] if raw_counts else None
            weighted_winner_lbl = (
                max(weighted_counts.items(), key=lambda x: x[1])[0] if weighted_counts else None
            )

            raw_correct = (
                grouped.clusters[raw_winner_lbl].verification.status == "correct"
                if raw_winner_lbl is not None and grouped.clusters[raw_winner_lbl].verification
                else False
            )
            weighted_correct = (
                grouped.clusters[weighted_winner_lbl].verification.status == "correct"
                if weighted_winner_lbl is not None
                and grouped.clusters[weighted_winner_lbl].verification
                else False
            )

            question_consensus_results.append(
                {
                    "question_id": q.id,
                    "raw_correct": raw_correct,
                    "weighted_correct": weighted_correct,
                }
            )

    # Özet Rapor Tablosu
    print("\n" + "=" * 80)
    print("BENCHMARK SONUÇLARI:")
    print("=" * 80)
    print(
        f"{'Model':<24} | {'Doğruluk':<10} | {'Adım Güvenilirliği':<18} | "
        f"{'Ort. Süre':<10} | {'Doğrulanan Eşitlik'}"
    )
    print("-" * 80)

    md_table_rows = []
    latex_table_rows = []

    for m in models:
        st = results_by_model[m]
        tot = st["total"] or 1
        acc = (st["correct"] / tot) * 100
        step_acc = (st["step_valid"] / tot) * 100
        avg_time = (st["total_elapsed"] / tot) / 1000
        step_rate = (
            f"{st['total_verified_steps']}/{st['total_steps']}" if st["total_steps"] else "0/0"
        )

        print(f"{m:<24} | %{acc:<9.1f} | %{step_acc:<17.1f} | {avg_time:<9.1f}s | {step_rate}")

        md_table_rows.append(
            f"| `{m}` | %{acc:.1f} | %{step_acc:.1f} | {avg_time:.1f} sn | {step_rate} |"
        )
        latex_table_rows.append(
            f"\\texttt{{{m}}} & \\%{acc:.1f} & \\%{step_acc:.1f} & {avg_time:.1f} s & "
            f"{step_rate} \\\\"
        )

    print("-" * 80)
    if question_consensus_results:
        raw_cons_acc = (
            sum(r["raw_correct"] for r in question_consensus_results)
            / len(question_consensus_results)
        ) * 100
        w_cons_acc = (
            sum(r["weighted_correct"] for r in question_consensus_results)
            / len(question_consensus_results)
        ) * 100
        print(f"Standart Çoğunluk Konsensüsü Doğruluğu   : %{raw_cons_acc:.1f}")
        print(f"Adım Ağırlıklı Güvenilir Konsensüs Doğruluğu: %{w_cons_acc:.1f}")

    # Dosyalara kaydet
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # CSV Raporu
    csv_file = output_dir / f"benchmark_{timestamp}.csv"
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(raw_records[0].keys()))
        writer.writeheader()
        writer.writerows(raw_records)

    # Markdown Raporu
    md_file = output_dir / f"benchmark_{timestamp}.md"
    md_content = f"""# BMU LLM Matematik Çözüm Kıyaslama Raporu

- **Tarih:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
- **Veri Kümesi:** `{dataset_id}` ({len(chosen_questions)} soru)
- **Modeller:** {", ".join(f"`{m}`" for m in models)}

## Model Başarım Özeti

| Model | Doğruluk | Adım Güvenilirliği | Ortalama Süre | Doğrulanan Eşitlik |
| :--- | :---: | :---: | :---: | :---: |
{chr(10).join(md_table_rows)}

"""
    if question_consensus_results:
        md_content += f"""## Konsensüs Başarımı

- **Standart Çoğunluk Oylaması:** %{raw_cons_acc:.1f}
- **Adım Ağırlıklı Güvenilir Oylama:** %{w_cons_acc:.1f}

> **Not:** Adım ağırlıklı konsensüs, ara adımlarında hesap hatası bulunan modellerin
> oy ağırlığını düşürerek şans eseri doğru sonuca ulaşma faktörünü engeller.
"""

    md_file.write_text(md_content, encoding="utf-8")

    # LaTeX Tablosu (Tez için)
    tex_file = output_dir / f"benchmark_{timestamp}.tex"
    tex_content = f"""% BMU Matematik Dogrulama Model Kiyaslama Tablosu
% Otomatik uretilme tarihi: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
\\begin{{table}}[htbp]
\\centering
\\caption{{Dil Modellerinin Matematiksel Dogruluk ve Adim Gecerlilik Sonuclari ({dataset_id})}}
\\label{{tab:model_benchmark_{timestamp}}}
\\begin{{tabular}}{{lcccc}}
\\hline
\\textbf{{Model}} & \\textbf{{Dogruluk}} & \\textbf{{Adim}} &
\\textbf{{Sure}} & \\textbf{{Esitlik}} \\\\
\\hline
{chr(10).join(latex_table_rows)}
\\hline
\\end{{tabular}}
\\end{{table}}
"""
    tex_file.write_text(tex_content, encoding="utf-8")

    print("\nRaporlar kaydedildi:")
    print(f"  📄 Markdown: {md_file}")
    print(f"  📐 LaTeX   : {tex_file}")
    print(f"  📊 CSV     : {csv_file}")


def main() -> None:
    parser = argparse.ArgumentParser(description="BMU Model Matematik Kıyaslama Aracı")
    parser.add_argument(
        "--dataset",
        default="meb-yks",
        choices=["meb-yks", "bmu-yks-development", "bmu-evaluation", "bmu-development"],
        help="Test edilecek veri kümesi",
    )
    parser.add_argument(
        "--topics",
        nargs="+",
        default=None,
        help="Test edilecek matematik konuları (ör. calculus counting_probability)",
    )
    parser.add_argument(
        "--models",
        nargs="+",
        default=None,
        help="Test edilecek Ollama modelleri (varsayılan: yüklü modeller)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=3,
        help="Konu başına test edilecek soru sayısı (varsayılan: 3)",
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=3072,
        help="Maksimum token sınırı (varsayılan: 3072)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports"),
        help="Rapor çıktılarının yazılacağı dizin",
    )

    args = parser.parse_args()

    # Model listesini belirle
    models = args.models
    if not models:
        available = ollama_models()
        if available:
            models = available[:4]
        else:
            models = ["qwen2.5:7b", "llama3.1:8b"]

    run_benchmark(
        dataset_id=args.dataset,
        topics=args.topics,
        models=models,
        limit_per_topic=args.limit,
        max_tokens=args.max_tokens,
        output_dir=args.output_dir,
    )


if __name__ == "__main__":
    main()
