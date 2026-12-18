"""Veri kümesi teşhis ve analiz aracı testleri (geçici PostgreSQL şeması)."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

import scripts.diagnose_dataset as diagnose
from backend.main import create_app
from scripts.seed_questions import seed_questions

pytestmark = pytest.mark.integration


def test_collect_diagnostics_and_report_generation(pg_engine, tmp_path: Path, monkeypatch):
    seed_questions(pg_engine)
    with TestClient(create_app(pg_engine)) as client:
        response = client.post("/solve", json={"question_id": "DEV-ARI-001"})
        assert response.status_code == 201, response.text

    with Session(pg_engine) as session:
        report = diagnose.collect_diagnostics(session=session, limit=3, check_steps=False)

    assert report.total_questions > 0
    assert len(report.topic_distribution) > 0
    assert report.model_attempt_counts

    md_output = diagnose.format_markdown_report(report)
    assert "# Veri Kümesi Zorluk, Hata ve Akıl Yürütme Teşhis Raporu" in md_output
    assert "## 1. Veri Kümesi Dağılımı ve Meta-Veri Sağlığı" in md_output
    assert "## 2. Model Başarım ve Akıl Yürütme Güvenilirliği" in md_output

    monkeypatch.setattr(diagnose, "make_engine", lambda: pg_engine)
    out_file = tmp_path / "test_report.md"
    diagnose.main(["--limit", "2", "--no-steps", "--output", str(out_file)])
    assert "Veri Kümesi Zorluk" in out_file.read_text(encoding="utf-8")
