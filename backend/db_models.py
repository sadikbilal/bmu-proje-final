"""Sürüm ve ham çıktıları koruyan kalıcı kayıtlar."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class QuestionRow(Base):
    __tablename__ = "questions"
    dataset_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    dataset_version: Mapped[str] = mapped_column(String(30), primary_key=True)
    question_id: Mapped[str] = mapped_column(String(100), primary_key=True)
    dataset_sha256: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSONB)


class ExperimentRow(Base):
    __tablename__ = "experiments"
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[str] = mapped_column(String(30))
    configuration: Mapped[dict] = mapped_column(JSONB)


class AttemptRow(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["dataset_id", "dataset_version", "question_id"],
            ["questions.dataset_id", "questions.dataset_version", "questions.question_id"],
            name="fk_attempt_question",
        ),
    )
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    experiment_id: Mapped[UUID] = mapped_column(ForeignKey("experiments.id"), index=True)
    dataset_id: Mapped[str] = mapped_column(String(100))
    dataset_version: Mapped[str] = mapped_column(String(30))
    question_id: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    provider_response: Mapped[dict] = mapped_column(JSONB)


class VerificationRow(Base):
    __tablename__ = "verifications"
    attempt_id: Mapped[UUID] = mapped_column(ForeignKey("attempts.id"), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONB)
