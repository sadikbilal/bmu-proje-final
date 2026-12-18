"""Soru, deney, çözüm denemesi ve doğrulama tabloları."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "questions",
        sa.Column("dataset_id", sa.String(100), primary_key=True),
        sa.Column("dataset_version", sa.String(30), primary_key=True),
        sa.Column("question_id", sa.String(100), primary_key=True),
        sa.Column("dataset_sha256", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
    )
    op.create_table(
        "experiments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("configuration", postgresql.JSONB(), nullable=False),
    )
    op.create_table(
        "attempts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("experiment_id", sa.Uuid(), sa.ForeignKey("experiments.id"), nullable=False),
        sa.Column("dataset_id", sa.String(100), nullable=False),
        sa.Column("dataset_version", sa.String(30), nullable=False),
        sa.Column("question_id", sa.String(100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("provider_response", postgresql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["dataset_id", "dataset_version", "question_id"],
            ["questions.dataset_id", "questions.dataset_version", "questions.question_id"],
            name="fk_attempt_question",
        ),
    )
    op.create_index("ix_attempts_experiment_id", "attempts", ["experiment_id"])
    op.create_table(
        "verifications",
        sa.Column("attempt_id", sa.Uuid(), sa.ForeignKey("attempts.id"), primary_key=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
    )


def downgrade():
    op.drop_table("verifications")
    op.drop_table("attempts")
    op.drop_table("experiments")
    op.drop_table("questions")
