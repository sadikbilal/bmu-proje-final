"""Toplu deneyin doğruluğunu sorular üzerinden eşleştirilmiş bootstrap ile analiz eder.

Modeller yeniden çağrılmaz. Örnek:
  uv run --locked --env-file .env python -m scripts.analyze_experiment <deney-id>
"""

import argparse
import json
from pathlib import Path
from uuid import UUID

from sqlalchemy.orm import Session

from backend.analysis import BOOTSTRAP_SAMPLES, ExperimentAnalysis, analyze_experiment
from backend.database import make_engine


def format_analysis(experiment_id: UUID, result: ExperimentAnalysis) -> str:
    lines = [
        f"Deney {experiment_id} · {result.questions} soru × {result.repeats} tekrar · "
        f"bootstrap {result.samples} örnek (seed {result.seed}), birim: soru",
        "",
        f"{'model':<16}{'doğruluk':>10}{'%95 GA':>18}{'tutarlı':>9}{'hep doğru':>11}{'hiç':>6}",
    ]
    for m in result.models:
        a = m.accuracy
        lines.append(
            f"{m.model_id:<16}{a.estimate:>10.1%}{f'[{a.low:.1%}, {a.high:.1%}]':>18}"
            f"{m.consistent_questions:>9}{m.all_correct_questions:>11}{m.none_correct_questions:>6}"
        )
    for d in result.differences:
        diff = d.difference
        lines += [
            "",
            f"{d.model_a} − {d.model_b}: {diff.estimate:+.1%} "
            f"(%95 GA [{diff.low:+.1%}, {diff.high:+.1%}])",
            f"  {d.model_a} daha iyi: {d.a_better_questions} soru · "
            f"{d.model_b} daha iyi: {d.b_better_questions} soru",
        ]
    lines += [
        "",
        "Doğruluk = doğru / planlanan deneme. Tutarlı: tüm tekrarlar aynı sonucu verdi.",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("experiment_id", type=UUID)
    parser.add_argument("--samples", type=int, default=BOOTSTRAP_SAMPLES)
    parser.add_argument("--output", type=Path, help="Analizin JSON olarak yazılacağı dosya")
    args = parser.parse_args(argv)
    engine = make_engine()
    try:
        with Session(engine) as session:
            result = analyze_experiment(session, args.experiment_id, args.samples)
    finally:
        engine.dispose()
    if result is None:
        raise SystemExit(f"Toplu deney bulunamadı: {args.experiment_id}")
    if result.is_mock:
        print("UYARI: sahte sağlayıcı; sonuçlar model başarımı değildir.")
    print(format_analysis(args.experiment_id, result))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2)
        )
        print(f"Analiz yazıldı: {args.output}")


if __name__ == "__main__":
    main()
