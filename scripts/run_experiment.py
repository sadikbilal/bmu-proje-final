"""Seçilen modelleri aynı sorular ve ayarlarla çalıştırır; her denemeyi PostgreSQL'e kaydeder.

Örnek: uv run --locked --env-file .env python -m scripts.run_experiment --repeats 1
Kesilen deneyi sürdürme: python -m scripts.run_experiment --resume <deney-id>
"""

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4, uuid5

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from backend.attempts import add_attempt, prompt_version_for, solve_question
from backend.database import make_engine
from backend.db_models import AttemptRow, ExperimentRow, QuestionRow
from backend.experiments import (
    OUTCOMES,
    AttemptOutcome,
    ExperimentSummary,
    load_outcomes,
    summarize_experiment,
)
from backend.providers.mock import SCENARIOS
from backend.providers.models import GenerationSettings
from backend.providers.ollama import model_digests, ollama_models, ollama_url
from backend.questions import DATASET_FILES, Question
from backend.verification.models import VERIFIER_VERSION

LABELS = {
    "correct": "doğru",
    "incorrect": "yanlış",
    "unverifiable": "doğrulanamadı",
    "invalid_response": "bozuk",
    "timeout": "zaman aşımı",
    "provider_error": "sağlayıcı hatası",
}
ATTEMPT_ID_SCHEME = "uuid5(experiment_id, model|question|repeat)"


def attempt_id_for(experiment_id: UUID, model_id: str, question_id: str, repeat: int) -> UUID:
    """Aynı deneme her çalıştırmada aynı kimliği alır; sürdürmede mükerrer kayıt oluşmaz."""
    return uuid5(experiment_id, f"{model_id}|{question_id}|{repeat}")


def load_questions(
    session: Session, dataset_id: str, version: str, ids: list[str] | None
) -> list[QuestionRow]:
    rows = session.scalars(
        select(QuestionRow)
        .where(QuestionRow.dataset_id == dataset_id, QuestionRow.dataset_version == version)
        .order_by(QuestionRow.question_id)
    ).all()
    if ids:
        missing = set(ids) - {r.question_id for r in rows}
        if missing:
            raise SystemExit(f"Bulunamayan sorular: {', '.join(sorted(missing))}")
        rows = [r for r in rows if r.question_id in ids]
    if not rows:
        raise SystemExit("Soru yok. Önce `python -m scripts.seed_questions` çalıştırın.")
    return rows


def run_experiment(
    engine: Engine,
    *,
    provider_id: str,
    models: list[str],
    settings: GenerationSettings,
    repeats: int = 1,
    dataset_id: str = "bmu-development",
    dataset_version: str = "1.0.0",
    question_ids: list[str] | None = None,
    scenario: str | None = None,
    log=print,
) -> UUID:
    with Session(engine, expire_on_commit=False) as session:
        rows = load_questions(session, dataset_id, dataset_version, question_ids)
        session.commit()
        experiment_id = uuid4()
        digests = model_digests(models) if provider_id == "ollama" else None
        for model_id, digest in (digests or {}).items():
            if digest is None:
                log(f"UYARI: {model_id} Ollama'da bulunamadı (`ollama pull {model_id}`).")
        with session.begin():
            session.add(
                ExperimentRow(
                    id=experiment_id,
                    created_at=datetime.now(UTC),
                    kind="batch",
                    configuration={
                        "dataset_id": dataset_id,
                        "dataset_version": dataset_version,
                        "dataset_sha256": rows[0].dataset_sha256,
                        "question_ids": [r.question_id for r in rows],
                        "provider": provider_id,
                        "models": models,
                        "ollama_url": ollama_url() if provider_id == "ollama" else None,
                        "model_digests": digests,
                        "verifier_version": VERIFIER_VERSION,
                        "prompt_version": prompt_version_for(provider_id),
                        "scenario": scenario,
                        "settings": settings.model_dump(mode="json"),
                        "repeats": repeats,
                        "seed_policy": "settings.seed + tekrar sırası",
                        "retry_policy": "yeniden deneme yok",
                        "attempt_id_scheme": ATTEMPT_ID_SCHEME,
                        "planned_attempts": len(models) * len(rows) * repeats,
                        "is_mock": provider_id == "mock",
                    },
                )
            )
    log(f"Deney {experiment_id}: {len(models) * len(rows) * repeats} deneme planlandı.")
    _run_attempts(engine, experiment_id, log)
    return experiment_id


def resume_experiment(engine: Engine, experiment_id: UUID, log=print) -> int:
    """Kayıtlı yapılandırmayla eksik denemeleri çalıştırır; çalıştırılan deneme sayısını döner."""
    with Session(engine) as session:
        experiment = session.get(ExperimentRow, experiment_id)
        if experiment is None or experiment.kind != "batch":
            raise SystemExit(f"Toplu deney bulunamadı: {experiment_id}")
        config = experiment.configuration
        if config.get("attempt_id_scheme") != ATTEMPT_ID_SCHEME:
            raise SystemExit("Deney kararlı deneme kimlikleri olmadan oluşturulmuş; sürdürülemez.")
        rows = load_questions(
            session, config["dataset_id"], config["dataset_version"], config["question_ids"]
        )
    # Sürdürülen denemeler ilk çalıştırmayla aynı koşullarda olmalı; yoksa deney karışır.
    current = {
        "dataset_sha256": rows[0].dataset_sha256,
        "verifier_version": VERIFIER_VERSION,
        "prompt_version": prompt_version_for(config["provider"]),
    }
    if config["provider"] == "ollama":
        current["model_digests"] = model_digests(config["models"])
    changed = [key for key, value in current.items() if config[key] != value]
    if changed:
        raise SystemExit(f"Deney sonrası değişenler: {', '.join(changed)}; yeni deney başlatın.")
    with Session(engine) as session, session.begin():
        experiment = session.get(ExperimentRow, experiment_id)
        experiment.configuration = {
            **experiment.configuration,
            "resumed_at": [*config.get("resumed_at", []), datetime.now(UTC).isoformat()],
        }
    return _run_attempts(engine, experiment_id, log)


def _run_attempts(engine: Engine, experiment_id: UUID, log) -> int:
    with Session(engine, expire_on_commit=False) as session:
        config = session.get(ExperimentRow, experiment_id).configuration
        rows = load_questions(
            session, config["dataset_id"], config["dataset_version"], config["question_ids"]
        )
        existing = set(
            session.scalars(select(AttemptRow.id).where(AttemptRow.experiment_id == experiment_id))
        )
        session.commit()  # Okuma transaction'ı model çağrıları boyunca açık kalmaz.
        questions = [(r, Question.model_validate(r.payload)) for r in rows]
        provider_id, scenario = config["provider"], config["scenario"]
        settings = GenerationSettings.model_validate(config["settings"])
        planned, done, ran = config["planned_attempts"], len(existing), 0
        if existing:
            log(f"Deney {experiment_id}: {done}/{planned} deneme zaten kayıtlı, atlanıyor.")
        for model_id in config["models"]:
            for row, question in questions:
                for repeat in range(config["repeats"]):
                    attempt_id = attempt_id_for(experiment_id, model_id, row.question_id, repeat)
                    if attempt_id in existing:
                        continue
                    run_settings = settings.model_copy(update={"seed": settings.seed + repeat})
                    provider, verification = solve_question(
                        question, provider_id, model_id, run_settings, scenario
                    )
                    # Her deneme ayrı commit edilir; yarıda kesilen deneyin tamamlananları kalır.
                    with session.begin():
                        add_attempt(
                            session,
                            attempt_id=attempt_id,
                            experiment_id=experiment_id,
                            created_at=datetime.now(UTC),
                            dataset_id=config["dataset_id"],
                            dataset_version=config["dataset_version"],
                            question_id=row.question_id,
                            provider=provider,
                            verification=verification,
                        )
                    done, ran = done + 1, ran + 1
                    status = (
                        verification.status
                        if provider.status == "success" and verification
                        else provider.status
                    )
                    answer = provider.solution.final_answer if provider.solution else "—"
                    log(
                        f"[{done}/{planned}] {model_id} {row.question_id} "
                        f"{LABELS.get(status, status)} · cevap {answer} · "
                        f"{provider.elapsed_ms / 1000:.1f} sn"
                    )
    return ran


def format_summary(summary: ExperimentSummary) -> str:
    lines = [
        f"Deney {summary.experiment_id} · {summary.completed_attempts}"
        f"/{summary.planned_attempts} deneme",
    ]
    if summary.configuration.get("is_mock"):
        lines.append("UYARI: sahte sağlayıcı; sonuçlar model başarımı değildir.")
    widths = {o: len(LABELS[o]) + 2 for o in OUTCOMES}
    header = f"{'model':<16}" + "".join(f"{LABELS[o]:>{widths[o]}}" for o in OUTCOMES)
    lines += ["", header + f"{'doğruluk':>10}{'medyan sn':>11}{'p95 sn':>8}"]
    for m in summary.models:
        lines.append(
            f"{m.model_id:<16}"
            + "".join(f"{m.outcomes[o]:>{widths[o]}}" for o in OUTCOMES)
            + f"{m.accuracy:>10.0%}{m.median_ms / 1000:>11.1f}{m.p95_ms / 1000:>8.1f}"
        )
    for title, field in (("Konuya göre doğruluk", "by_topic"), ("Zorluğa göre", "by_difficulty")):
        lines += ["", title]
        for m in summary.models:
            groups = getattr(m, field)
            lines.append(
                f"  {m.model_id:<16}"
                + "  ".join(f"{k}: {g.correct}/{g.attempts}" for k, g in groups.items())
            )
    lines += [
        "",
        "Doğruluk = doğru / tüm denemeler. Bozuk, zaman aşımı ve doğrulanamayanlar paydadadır.",
    ]
    return "\n".join(lines)


def write_attempts_csv(path: Path, outcomes: list[AttemptOutcome]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(AttemptOutcome.model_fields))
        writer.writeheader()
        writer.writerows(o.model_dump(mode="json") for o in outcomes)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--provider", choices=["ollama", "mock"], default="ollama")
    parser.add_argument("--models", nargs="+", help="Varsayılan: BMU_OLLAMA_MODELS")
    parser.add_argument("--scenario", choices=SCENARIOS, default="correct", help="Yalnız mock")
    parser.add_argument("--questions", nargs="+", metavar="ID", help="Varsayılan: hepsi")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--dataset", choices=list(DATASET_FILES), default="bmu-development")
    parser.add_argument("--dataset-version", default="1.0.0")
    parser.add_argument("--temperature", type=float, default=0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-output-tokens", type=int, default=1024)
    parser.add_argument("--timeout", type=float, default=120, help="Deneme başına saniye")
    parser.add_argument("--output", type=Path, help="Özetin JSON olarak yazılacağı dosya")
    parser.add_argument("--csv", type=Path, help="Denemelerin CSV olarak yazılacağı dosya")
    parser.add_argument(
        "--resume", type=UUID, metavar="DENEY_ID", help="Kesilen deneyi kayıtlı ayarlarla sürdürür"
    )
    args = parser.parse_args(argv)
    if args.repeats < 1:
        parser.error("--repeats en az 1 olmalı")
    if args.provider == "mock":
        models, scenario = ["mock-v1"], args.scenario
    else:
        models, scenario = args.models or list(ollama_models()), None
        unknown = set(models) - set(ollama_models())
        if unknown:
            parser.error(f"BMU_OLLAMA_MODELS içinde olmayan modeller: {', '.join(sorted(unknown))}")
    settings = GenerationSettings(
        temperature=args.temperature,
        seed=args.seed,
        max_output_tokens=args.max_output_tokens,
        timeout_seconds=args.timeout,
    )
    engine = make_engine()
    try:
        try:
            if args.resume:
                experiment_id = args.resume
                resume_experiment(engine, experiment_id)
            else:
                experiment_id = run_experiment(
                    engine,
                    provider_id=args.provider,
                    models=models,
                    settings=settings,
                    repeats=args.repeats,
                    dataset_id=args.dataset,
                    dataset_version=args.dataset_version,
                    question_ids=args.questions,
                    scenario=scenario,
                )
        except KeyboardInterrupt:
            print("\nDurduruldu; tamamlananlar kayıtlı, --resume ile sürdürün.", file=sys.stderr)
            raise SystemExit(130) from None
        with Session(engine) as session:
            summary = summarize_experiment(session, experiment_id)
            outcomes = load_outcomes(session, experiment_id)
        print()
        print(format_summary(summary))
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(f"Özet yazıldı: {args.output}")
        if args.csv:
            write_attempts_csv(args.csv, outcomes)
            print(f"Denemeler yazıldı: {args.csv}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
