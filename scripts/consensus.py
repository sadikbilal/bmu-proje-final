"""Bir veya daha fazla deneyin cevaplarını soru başına oylar ve anahtarla doğrular.

Modeller yeniden çağrılmaz. Örnek:
  uv run --locked --env-file .env python -m scripts.consensus <deney-id> [<deney-id> ...]
"""

import argparse
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from backend.consensus import OUTCOMES, ConsensusSummary, run_consensus
from backend.database import make_engine

LABELS = {
    "correct": "doğru",
    "incorrect": "yanlış",
    "unverifiable": "doğrulanamadı",
    "tie": "eşitlik",
    "no_answer": "cevap yok",
    "unanimous": "oybirliği",
    "majority": "çoğunluk",
    "plurality": "en çok oy",
}


def format_consensus(summary: ConsensusSummary) -> str:
    lines = [
        f"Oylama · {summary.dataset_id} · {summary.questions} soru · "
        f"modeller: {', '.join(summary.models)}",
    ]
    if summary.is_mock:
        lines.append("UYARI: sahte sağlayıcı içeriyor; sonuçlar model başarımı değildir.")
    lines += [
        "",
        "Sonuç: " + "  ".join(f"{LABELS[o]} {summary.outcomes[o]}" for o in OUTCOMES),
        f"Oylama doğruluğu: {summary.outcomes['correct']}/{summary.questions} "
        f"({summary.accuracy:.0%})",
        f"Süreç denetimli oylama doğruluğu: "
        f"{summary.weighted_outcomes.get('correct', 0)}/{summary.questions} "
        f"({summary.weighted_accuracy:.0%}) [kazanç: {summary.accuracy_gain:+.1%}]",
        "Tek model (oy başına): "
        + "  ".join(f"{m} {a:.0%}" for m, a in summary.model_accuracy.items()),
        f"En az bir oyu doğru olan sorular: {summary.any_correct:.0%}",
        "",
        "Uzlaşma düzeyine göre doğruluk:",
    ]
    for level, g in summary.by_agreement.items():
        lines.append(f"  {LABELS.get(level, level):<14} {g.correct}/{g.attempts}")
    split = [r for r in summary.results if r.agreement != "unanimous"]
    if split:
        lines += ["", "Oybirliği olmayan sorular:"]
        for r in split:
            votes = ", ".join(f"{c.answer}×{c.votes}" for c in r.clusters) or "geçerli oy yok"
            lines.append(
                f"  {r.question_id:<13} {LABELS[r.outcome]:<14} oylar: {votes} "
                f"/ {r.total_votes} · anahtar {r.expected}"
            )
    if summary.key_disputed:
        lines += [
            "",
            "Anahtar şüpheli (bütün modeller aynı cevapta, anahtar farklı; elle kontrol edin): "
            + ", ".join(summary.key_disputed),
        ]
    lines += [
        "",
        "Oylama doğruluğu = doğru / tüm sorular; eşitlik ve cevapsız sorular paydadadır.",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("experiments", nargs="+", type=UUID, metavar="DENEY_ID")
    parser.add_argument("--models", nargs="+", help="Yalnız bu modellerin oyları")
    parser.add_argument("--output", type=Path, help="Sonucun JSON olarak yazılacağı dosya")
    args = parser.parse_args(argv)
    engine = make_engine()
    try:
        with Session(engine) as session:
            try:
                summary = run_consensus(session, args.experiments, args.models)
            except (LookupError, ValueError) as exc:
                parser.exit(1, f"{exc}\n")
    finally:
        engine.dispose()
    print(format_consensus(summary))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2)
        )
        print(f"Sonuç yazıldı: {args.output}")


if __name__ == "__main__":
    main()
