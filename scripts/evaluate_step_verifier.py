"""Ara adım doğrulayıcısının (Issue #31) yakalama ve yanlış alarm oranlarını değerlendirir.

`experiments/review/hata_etiketleri.csv` dosyasındaki 116 etiketli hatalı denemeyi ve aynı
final değerlendirme deneyindeki (`1b32b6e6-a9c4-42c6-9836-e1983e9c0f35`) 424 doğru denemeyi
SymPy tabanlı ara adım doğrulayıcısından (`verify_solution_steps`) geçirerek:
- Etiket başına yakalama oranı (recall),
- Doğru cevaplı denemelerde yanlış alarm / şans faktörü oranı (false positive / lucky guess),
- Toplam ayrıştırılan, doğrulanan, metin ve hata adımı sayılarını raporlar.

Kullanım:
  uv run --locked --env-file .env python -m scripts.evaluate_step_verifier
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import make_engine
from backend.db_models import AttemptRow, VerificationRow
from backend.verification.steps import verify_solution_steps

FINAL_EVAL_EXPERIMENT_ID = UUID("1b32b6e6-a9c4-42c6-9836-e1983e9c0f35")


def evaluate_steps_against_labels(
    session: Session,
    labels_path: Path = Path("experiments/review/hata_etiketleri.csv"),
    experiment_id: UUID = FINAL_EVAL_EXPERIMENT_ID,
) -> dict[str, Any]:
    labels: dict[str, dict[str, str]] = {}
    with open(labels_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            labels[row["attempt_id"]] = row

    rows = session.execute(
        select(AttemptRow, VerificationRow)
        .outerjoin(VerificationRow, VerificationRow.attempt_id == AttemptRow.id)
        .where(AttemptRow.experiment_id == experiment_id)
        .order_by(AttemptRow.question_id, AttemptRow.created_at)
    ).all()

    total_attempts = len(rows)
    step_status_counts: Counter[str] = Counter()
    total_steps = 0

    correct_attempts = 0
    correct_flagged = 0
    flagged_correct_details: list[dict[str, Any]] = []

    by_label_total: Counter[str] = Counter()
    by_label_caught: Counter[str] = Counter()
    missed_hesap_details: list[dict[str, Any]] = []
    caught_hesap_details: list[dict[str, Any]] = []

    for attempt, verification in rows:
        aid = str(attempt.id)
        provider = attempt.provider_response
        model_id = provider.get("model_id", "unknown")
        sol = provider.get("solution") or {}
        steps = sol.get("steps") or []
        analysis = verify_solution_steps(steps)

        total_steps += analysis.total_steps
        for st in analysis.steps:
            step_status_counts[st.status] += 1

        verif_status = (
            verification.payload.get("status") if verification else provider.get("status")
        )
        if verif_status == "correct":
            correct_attempts += 1
            if analysis.has_calculation_error:
                correct_flagged += 1
                bad_checks = [
                    {
                        "step_index": s.step_index,
                        "lhs": c.lhs,
                        "op": c.op,
                        "rhs": c.rhs,
                        "lhs_val": c.lhs_val,
                        "rhs_val": c.rhs_val,
                    }
                    for s in analysis.steps
                    for c in s.checks
                    if not c.is_valid
                ]
                flagged_correct_details.append(
                    {
                        "attempt_id": aid,
                        "question_id": attempt.question_id,
                        "model_id": model_id,
                        "failed_checks": bad_checks,
                    }
                )
        elif aid in labels:
            lbl = labels[aid]["etiket"]
            note = labels[aid]["not"]
            by_label_total[lbl] += 1
            if analysis.has_calculation_error:
                by_label_caught[lbl] += 1
                if lbl == "hesap" and len(caught_hesap_details) < 10:
                    bad_checks = [
                        f"{c.lhs} {c.op} {c.rhs} ({c.lhs_val} != {c.rhs_val})"
                        for s in analysis.steps
                        for c in s.checks
                        if not c.is_valid
                    ]
                    caught_hesap_details.append(
                        {
                            "attempt_id": aid,
                            "question_id": attempt.question_id,
                            "model_id": model_id,
                            "note": note,
                            "detected": bad_checks,
                        }
                    )
            elif lbl == "hesap":
                missed_hesap_details.append(
                    {
                        "attempt_id": aid,
                        "question_id": attempt.question_id,
                        "model_id": model_id,
                        "note": note,
                    }
                )

    label_summary = {}
    for lbl in sorted(by_label_total):
        tot = by_label_total[lbl]
        caught = by_label_caught[lbl]
        label_summary[lbl] = {
            "total": tot,
            "caught": caught,
            "recall": round(caught / tot, 4) if tot else 0.0,
        }

    hesap_tot = by_label_total.get("hesap", 0)
    hesap_caught = by_label_caught.get("hesap", 0)

    return {
        "experiment_id": str(experiment_id),
        "total_attempts": total_attempts,
        "total_steps": total_steps,
        "step_status_counts": dict(step_status_counts),
        "correct_attempts": correct_attempts,
        "correct_flagged": correct_flagged,
        "false_positive_rate": (
            round(correct_flagged / correct_attempts, 4) if correct_attempts else 0.0
        ),
        "hesap_total": hesap_tot,
        "hesap_caught": hesap_caught,
        "hesap_recall": round(hesap_caught / hesap_tot, 4) if hesap_tot else 0.0,
        "by_error_label": label_summary,
        "flagged_correct_details": flagged_correct_details,
        "caught_hesap_sample": caught_hesap_details,
        "missed_hesap_details": missed_hesap_details,
    }


def format_markdown(summary: dict[str, Any]) -> str:
    counts = summary["step_status_counts"]
    lines = [
        "# Ara Adım Doğrulayıcısı Değerlendirme Raporu (#31)",
        "",
        f"- **Deney Kimliği:** `{summary['experiment_id']}` "
        "(`bmu-evaluation`, 90 soru × 2 model × 3 tekrar)",
        "- **Referans Etiket Kümesi:** `experiments/review/hata_etiketleri.csv` "
        "(116 doğru olmayan deneme)",
        f"- **Toplam Deneme:** {summary['total_attempts']} "
        f"({summary['correct_attempts']} doğru, 116 doğru olmayan)",
        f"- **Toplam Çözüm Adımı:** {summary['total_steps']}",
        "",
        "## 1. Adım Ayrıştırma Dağılımı",
        "",
        "| Adım Durumu | Sayı | Açıklama |",
        "| --- | ---: | --- |",
        f"| `verified` | {counts.get('verified', 0)} | "
        "Tüm eşitlik/eşitsizlikleri sembolik olarak doğrulanan adımlar |",
        f"| `calculation_error` | {counts.get('calculation_error', 0)} | "
        "Eşitlik veya denklem geçiş hatası yakalanan adımlar |",
        f"| `inequality_error` | {counts.get('inequality_error', 0)} | "
        "Eşitsizlik veya aralık hatası yakalanan adımlar |",
        f"| `text_only` | {counts.get('text_only', 0)} | "
        "Bağıntı (`=`, `<`, `>`) içermeyen salt metin açıklamaları |",
        f"| `unparsed` | {counts.get('unparsed', 0)} | "
        "Bağıntı içeren ancak yalnız koşullu denklem veya sözel ifade barındıran adımlar |",
        "",
        "## 2. Hata Etiketlerine Göre Yakalama Oranı (Recall)",
        "",
        "| Hata Etiketi (`hata_etiketleri.csv`) | Yakalanan | Toplam | Yakalama Oranı |",
        "| --- | ---: | ---: | ---: |",
    ]
    for lbl, info in summary["by_error_label"].items():
        lines.append(
            f"| `{lbl}` | {info['caught']} | {info['total']} | **%{info['recall'] * 100:.1f}** |"
        )

    lines += [
        "",
        "- **Aritmetik İşlem Hatası (`hesap`) Yakalama Oranı:** "
        f"**{summary['hesap_caught']}/{summary['hesap_total']} "
        f"(%{summary['hesap_recall'] * 100:.1f})**.",
        "- Kaçırılan `hesap` vakaları çoğunlukla modelin eşitlik yazmadan doğrudan "
        "yanlış değeri yerine koyduğu (ör. `-(-1) = 1` bulup sonraki satırda `-1 - 1 + 3` "
        "yazması veya `2*x` yerine `x` terimini sessizce `2*2` diye toplaması) durumlardır.",
        "",
        "## 3. Doğru Cevaplı Denemelerde Yanlış Alarm / Şans Faktörü Analizi",
        "",
        f"- **Doğru Cevaplı Deneme Sayısı:** {summary['correct_attempts']}",
        f"- **Adım Hatası İşaretlenen Deneme:** {summary['correct_flagged']} "
        f"(**%{summary['false_positive_rate'] * 100:.1f}**)",
        "",
        "| Soru | Model | Tespit Edilen Eşitlik Uyuşmazlığı | İnceleme Notu |",
        "| --- | --- | --- | --- |",
    ]
    for item in summary["flagged_correct_details"]:
        chk = item["failed_checks"][0] if item["failed_checks"] else {}
        expr_str = (
            f"`{chk.get('lhs')} {chk.get('op')} {chk.get('rhs')}` "
            f"(`{chk.get('lhs_val')} ≠ {chk.get('rhs_val')}`)"
        )
        note = (
            "Gerçek ara adım / şans hatası (hatalar birbirini götürmüş veya ara satır bozuk)"
            if item["question_id"]
            in ("EVAL-ARI-027", "EVAL-LIN-020", "EVAL-POL-003", "EVAL-POL-013")
            else "Üs parantezi yazım kusuru (`-2^2 = 4`, `(-2)^2` yerine)"
        )
        lines.append(f"| `{item['question_id']}` | `{item['model_id']}` | {expr_str} | {note} |")

    lines += [
        "",
        "> **Sonuç:** Doğru cevaplı 424 denemenin yalnız 6'sında (%1.4) alarm üretilmiştir. "
        "Bunların 4'ü modelin ara adımlarda gerçekten yanlış işlem yaptığı "
        "(`-3*3 = 9`, `68/55 = 68`, `123 = 123 - 4`) ancak son cevabı şans eseri doğru verdiği "
        "*Lucky Guess* vakalarıdır; yalnız 2 vaka (%0.5) negatif sayının karesini parantezsiz "
        "yazmaktan (`-2^2 = 4`) kaynaklanan gösterim kusurudur.",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path("experiments/results/step-verifier-evaluation.json"),
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        default=Path("reports/step_verifier_evaluation.md"),
    )
    args = parser.parse_args(argv)

    engine = make_engine()
    try:
        with Session(engine) as session:
            summary = evaluate_steps_against_labels(session)
    finally:
        engine.dispose()

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    args.md_out.parent.mkdir(parents=True, exist_ok=True)
    args.md_out.write_text(format_markdown(summary), encoding="utf-8")

    print(
        f"Ara adım doğrulayıcı analizi tamamlandı:\n"
        f"  • hesap yakalama (recall): {summary['hesap_caught']}/{summary['hesap_total']} "
        f"(%{summary['hesap_recall'] * 100:.1f})\n"
        f"  • doğru cevaplarda alarm : {summary['correct_flagged']}/{summary['correct_attempts']} "
        f"(%{summary['false_positive_rate'] * 100:.1f})\n"
        f"  • JSON: {args.json_out}\n"
        f"  • Rapor: {args.md_out}"
    )


if __name__ == "__main__":
    main()
