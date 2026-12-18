"""Kayıtlı bir deneyin model yanıtlarını güncel doğrulayıcıyla yeni bir deney olarak doğrular.

Modeller yeniden çağrılmaz; kaynak deney ve denemeleri değiştirilmez.
Örnek: uv run --locked --env-file .env python -m scripts.reverify_experiment <deney-id>
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from backend.attempts import add_attempt
from backend.database import make_engine
from backend.db_models import AttemptRow, ExperimentRow, QuestionRow
from backend.experiments import summarize_experiment
from backend.providers.models import ProviderResponse
from backend.questions import Question
from backend.verification import verify_question
from backend.verification.models import VERIFIER_VERSION
from scripts.run_experiment import format_summary


def reverify_experiment(engine: Engine, source_id: UUID) -> UUID:
    with Session(engine) as session:
        source = session.get(ExperimentRow, source_id)
        if source is None:
            raise SystemExit(f"Deney bulunamadı: {source_id}")
        if source.kind != "batch":
            raise SystemExit("Yalnız toplu deneyler yeniden doğrulanır.")
        rows = session.execute(
            select(AttemptRow, QuestionRow)
            .join(
                QuestionRow,
                (QuestionRow.dataset_id == AttemptRow.dataset_id)
                & (QuestionRow.dataset_version == AttemptRow.dataset_version)
                & (QuestionRow.question_id == AttemptRow.question_id),
            )
            .where(AttemptRow.experiment_id == source_id)
            .order_by(AttemptRow.created_at)
        ).all()
        configuration = {
            **source.configuration,
            "planned_attempts": len(rows),
            "reverified_from": str(source_id),
            "verifier_version": VERIFIER_VERSION,
        }
        sources = [
            {
                "created_at": attempt.created_at,
                "dataset_id": attempt.dataset_id,
                "dataset_version": attempt.dataset_version,
                "question_id": attempt.question_id,
                "provider": ProviderResponse.model_validate(attempt.provider_response),
                "question": Question.model_validate(question.payload),
            }
            for attempt, question in rows
        ]
        session.commit()  # Doğrulama süresince okuma transaction'ı açık kalmaz.

        experiment_id = uuid4()
        attempts = []
        for item in sources:
            provider, question = item.pop("provider"), item.pop("question")
            verification = (
                verify_question(question, provider.solution.final_answer)
                if provider.status == "success"
                else None
            )
            attempts.append((item, provider, verification))

        # Yeni deney tek transaction'da yazılır; yarım yeniden doğrulama kalmaz.
        with session.begin():
            session.add(
                ExperimentRow(
                    id=experiment_id,
                    created_at=datetime.now(UTC),
                    kind="batch",
                    configuration=configuration,
                )
            )
            session.flush()
            for item, provider, verification in attempts:
                add_attempt(
                    session,
                    attempt_id=uuid4(),
                    experiment_id=experiment_id,
                    provider=provider,
                    verification=verification,
                    **item,
                )
    return experiment_id


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("experiment_id", type=UUID)
    parser.add_argument("--output", type=Path, help="Özetin JSON olarak yazılacağı dosya")
    args = parser.parse_args(argv)
    engine = make_engine()
    try:
        experiment_id = reverify_experiment(engine, args.experiment_id)
        with Session(engine) as session:
            summary = summarize_experiment(session, experiment_id)
        print(f"Kaynak deney {args.experiment_id} · doğrulayıcı sürümü {VERIFIER_VERSION}")
        print(format_summary(summary))
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2)
            )
            print(f"Özet yazıldı: {args.output}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
