"""Toplu deneyi (deney, denemeler, doğrulamalar) makineler arasında taşır.

Final koşusu başka makinede yapılır; analiz betikleri veritabanından okuduğu için kayıtlar
gzip'li JSON Lines dosyasıyla bu makinenin veritabanına aktarılır. İçe aktarma tekrar
çalıştırılabilir: var olan denemeler atlanır, yarıda alınan dışa aktarımlar birleştirilebilir.

  uv run --locked --env-file .env python -m scripts.transfer_experiment export <deney-id> \
      --output experiments/raw/v2-final.jsonl.gz
  uv run --locked --env-file .env python -m scripts.transfer_experiment import \
      experiments/raw/v2-final.jsonl.gz
"""

import argparse
import gzip
import json
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from backend.database import make_engine
from backend.db_models import AttemptRow, ExperimentRow, QuestionRow, VerificationRow

FORMAT_VERSION = 1

# 18 Aralık 2026 üst veri düzeltmesi yalnız `review.checked_by` ve `source.author` alanlarını
# değiştirdi (data/README.md). Koşu anındaki özet, güncel dosyanın özetiyle eşleştirilir.
METADATA_ONLY_SHA = {
    "292a13b3a02849570cdbdfb21bbe8cfc5a004aff0e83bb823c7aa66006251736": (
        "d0bf4e3752d23a1e881e4189581a187bb6017c2fd61f78d0fa5044c8495c0c5e"
    ),
    "6587574a59e4f364534909d57b7393d25fa24f6decbfcb63c64551e2f2a15e3e": (
        "1a888fe03a4cb2051c110cd72297ee52b92a1bb554184e93c154aa806f5e74ab"
    ),
    "269ccec936253276a7a39ceb394da1f8b1905aa9636f62aea25e63541686998c": (
        "33c3acae656553924ac5ea875227046a6b41756d3c67ddccb56b0eccb8df5868"
    ),
    "00130cb1e2bda8d9d0770df3147aecbd616f67963b87dac4cae3a5231f0303b9": (
        "bf6fbc13be64976ae4ebed8893a044eadbb0b470ba8787ec85bfeae7c0b1dd52"
    ),
}


class TransferResult(BaseModel):
    experiment_id: UUID
    attempts: int
    added: int
    skipped: int


def export_experiment(engine: Engine, experiment_id: UUID, path: Path) -> int:
    """Deneyi ve kayıtlı tüm denemelerini dosyaya yazar; yazılan deneme sayısını döner."""
    with Session(engine) as session:
        experiment = session.get(ExperimentRow, experiment_id)
        if experiment is None:
            raise SystemExit(f"Deney bulunamadı: {experiment_id}")
        rows = session.execute(
            select(AttemptRow, VerificationRow)
            .outerjoin(VerificationRow, VerificationRow.attempt_id == AttemptRow.id)
            .where(AttemptRow.experiment_id == experiment_id)
            .order_by(AttemptRow.created_at, AttemptRow.id)
        ).all()
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as f:
            header = {
                "type": "experiment",
                "format_version": FORMAT_VERSION,
                "id": str(experiment.id),
                "created_at": experiment.created_at.isoformat(),
                "kind": experiment.kind,
                "configuration": experiment.configuration,
            }
            f.write(json.dumps(header, ensure_ascii=False) + "\n")
            for attempt, verification in rows:
                record = {
                    "type": "attempt",
                    "id": str(attempt.id),
                    "dataset_id": attempt.dataset_id,
                    "dataset_version": attempt.dataset_version,
                    "question_id": attempt.question_id,
                    "created_at": attempt.created_at.isoformat(),
                    "provider_response": attempt.provider_response,
                    "verification": verification.payload if verification else None,
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return len(rows)


def read_export(path: Path) -> tuple[dict, list[dict]]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    if not records or records[0].get("type") != "experiment":
        raise SystemExit(f"Geçersiz dışa aktarım dosyası: {path}")
    header = records[0]
    if header.get("format_version") != FORMAT_VERSION:
        raise SystemExit(f"Desteklenmeyen biçim sürümü: {header.get('format_version')}")
    return header, records[1:]


def import_experiment(engine: Engine, path: Path) -> TransferResult:
    """Dosyadaki deneyi ekler; deney zaten varsa yapılandırması aynı olmalıdır."""
    header, attempts = read_export(path)
    experiment_id = UUID(header["id"])
    config = header["configuration"]
    with Session(engine) as session, session.begin():
        # Denemeler soru tablosuna bağlı; aynı küme sürümü ve içerik olmadan aktarılmaz.
        stored = set(
            session.scalars(
                select(QuestionRow.dataset_sha256).where(
                    QuestionRow.dataset_id == config["dataset_id"],
                    QuestionRow.dataset_version == config["dataset_version"],
                )
            )
        )
        run_sha = config["dataset_sha256"]
        if stored != {run_sha} and stored != {METADATA_ONLY_SHA.get(run_sha)}:
            raise SystemExit(
                f"{config['dataset_id']} {config['dataset_version']} bu veritabanında yok ya da "
                "farklı; önce `python -m scripts.seed_questions` çalıştırın."
            )
        existing = session.get(ExperimentRow, experiment_id)
        if existing is None:
            session.add(
                ExperimentRow(
                    id=experiment_id,
                    created_at=header["created_at"],
                    kind=header["kind"],
                    configuration=config,
                )
            )
        elif _comparable(existing.configuration) != _comparable(config):
            raise SystemExit(f"Deney {experiment_id} burada farklı yapılandırmayla kayıtlı.")
        else:
            # Sürdürme zamanları dosyadaki daha yeni kayıttan alınır.
            existing.configuration = {**existing.configuration, **config}
        known = set(
            session.scalars(select(AttemptRow.id).where(AttemptRow.experiment_id == experiment_id))
        )
        new = [r for r in attempts if UUID(r["id"]) not in known]
        for record in new:
            session.add(
                AttemptRow(
                    id=UUID(record["id"]),
                    experiment_id=experiment_id,
                    dataset_id=record["dataset_id"],
                    dataset_version=record["dataset_version"],
                    question_id=record["question_id"],
                    created_at=record["created_at"],
                    provider_response=record["provider_response"],
                )
            )
        session.flush()  # Doğrulamalar denemelere bağlı; önce denemeler yazılır.
        session.add_all(
            VerificationRow(attempt_id=UUID(r["id"]), payload=r["verification"])
            for r in new
            if r["verification"] is not None
        )
    return TransferResult(
        experiment_id=experiment_id,
        attempts=len(attempts),
        added=len(new),
        skipped=len(attempts) - len(new),
    )


def _comparable(config: dict) -> dict:
    return {k: v for k, v in config.items() if k != "resumed_at"}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export", help="Veritabanından dosyaya")
    export.add_argument("experiment_id", type=UUID)
    export.add_argument("--output", type=Path, required=True, help=".jsonl.gz dosyası")
    load = commands.add_parser("import", help="Dosyadan veritabanına")
    load.add_argument("path", type=Path)
    args = parser.parse_args(argv)
    engine = make_engine()
    try:
        if args.command == "export":
            count = export_experiment(engine, args.experiment_id, args.output)
            print(f"Deney {args.experiment_id}: {count} deneme yazıldı → {args.output}")
        else:
            result = import_experiment(engine, args.path)
            print(
                f"Deney {result.experiment_id}: {result.attempts} deneme okundu, "
                f"{result.added} eklendi, {result.skipped} zaten kayıtlıydı."
            )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
