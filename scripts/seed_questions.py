"""Doğrulanmış veri kümesini aynı sürümü değiştirmeden PostgreSQL'e yükler."""

import hashlib

from sqlalchemy import Engine, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.database import make_engine
from backend.dataset_checks import answer_mismatch
from backend.db_models import QuestionRow
from backend.questions import DATASET_FILES, DEFAULT_DATASET, load_dataset


def seed_questions(engine: Engine, path=DEFAULT_DATASET) -> int:
    dataset = load_dataset(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    for question in dataset.questions:
        if answer_mismatch(question):
            raise ValueError(f"Yanlış cevap anahtarı: {question.id}")
    with Session(engine) as session, session.begin():
        for question in dataset.questions:
            session.execute(
                insert(QuestionRow)
                .values(
                    dataset_id=dataset.dataset_id,
                    dataset_version=dataset.version,
                    question_id=question.id,
                    dataset_sha256=digest,
                    payload=question.model_dump(mode="json"),
                )
                .on_conflict_do_nothing()
            )
        rows = session.scalars(
            select(QuestionRow).where(
                QuestionRow.dataset_id == dataset.dataset_id,
                QuestionRow.dataset_version == dataset.version,
            )
        ).all()
        expected = {q.id: q.model_dump(mode="json") for q in dataset.questions}
        if len(rows) != len(dataset.questions) or any(
            row.dataset_sha256 != digest or row.payload != expected.get(row.question_id)
            for row in rows
        ):
            raise ValueError("Aynı veri kümesi sürümü farklı içerikle değiştirilemez")
    return len(dataset.questions)


def main():
    engine = make_engine()
    try:
        for dataset_id, path in DATASET_FILES.items():
            print(f"{dataset_id}: {seed_questions(engine, path)} soru PostgreSQL'de hazır.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
