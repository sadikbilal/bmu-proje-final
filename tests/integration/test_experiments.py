import csv
import json
from json import dumps
from unittest.mock import patch
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.consensus import run_consensus
from backend.db_models import AttemptRow, ExperimentRow, VerificationRow
from backend.experiments import summarize_experiment
from backend.main import create_app
from backend.providers.models import GenerationSettings
from backend.questions import EVALUATION_DATASET
from scripts.export_review import REVIEW_SAMPLE, review_items, write_review
from scripts.reverify_experiment import reverify_experiment
from scripts.run_experiment import (
    attempt_id_for,
    format_summary,
    main,
    resume_experiment,
    run_experiment,
)
from scripts.seed_questions import seed_questions

pytestmark = pytest.mark.integration


def test_batch_run_persists_every_attempt_and_summarizes(pg_engine):
    seed_questions(pg_engine)
    log: list[str] = []
    experiment_id = run_experiment(
        pg_engine,
        provider_id="mock",
        models=["mock-v1"],
        settings=GenerationSettings(),
        repeats=2,
        question_ids=["DEV-ARI-005", "DEV-POL-001"],
        scenario="incorrect",
        log=log.append,
    )
    assert len(log) == 5
    with Session(pg_engine) as session:
        experiment = session.get(ExperimentRow, experiment_id)
        assert experiment.kind == "batch"
        assert experiment.configuration["planned_attempts"] == 4
        assert experiment.configuration["is_mock"] is True
        attempts = session.scalars(
            select(AttemptRow).where(AttemptRow.experiment_id == experiment_id)
        ).all()
        assert len(attempts) == 4
        assert sorted(a.provider_response["settings"]["seed"] for a in attempts) == [0, 0, 1, 1]
        assert session.scalar(select(func.count()).select_from(VerificationRow)) == 4

    with TestClient(create_app(pg_engine)) as client:
        response = client.get(f"/experiments/{experiment_id}/summary")
        assert response.status_code == 200
        summary = response.json()
    model = summary["models"][0]
    assert summary["completed_attempts"] == 4
    assert model["outcomes"]["incorrect"] == 4
    assert model["accuracy"] == 0
    assert set(model["by_topic"]) == {"arithmetic", "polynomial"}


def _interrupt_after(count: int):
    calls: list[str] = []

    def log(line: str) -> None:
        calls.append(line)
        if line.startswith(f"[{count}/"):
            raise KeyboardInterrupt

    return log


def test_interrupted_experiment_resumes_without_duplicates(pg_engine):
    seed_questions(pg_engine)
    with pytest.raises(KeyboardInterrupt):
        run_experiment(
            pg_engine,
            provider_id="mock",
            models=["mock-v1"],
            settings=GenerationSettings(),
            repeats=2,
            question_ids=["DEV-ARI-005", "DEV-POL-001"],
            scenario="correct",
            log=_interrupt_after(3),
        )
    with Session(pg_engine) as session:
        batch = select(ExperimentRow.id).where(ExperimentRow.kind == "batch")
        experiment_id = session.scalar(batch)
        before = set(
            session.scalars(select(AttemptRow.id).where(AttemptRow.experiment_id == experiment_id))
        )
    assert len(before) == 3

    log: list[str] = []
    assert resume_experiment(pg_engine, experiment_id, log=log.append) == 1
    assert log[0].startswith(f"Deney {experiment_id}: 3/4")
    assert log[1].startswith("[4/4] mock-v1 DEV-POL-001")
    assert resume_experiment(pg_engine, experiment_id, log=lambda _: None) == 0

    with Session(pg_engine) as session:
        attempts = session.scalars(
            select(AttemptRow).where(AttemptRow.experiment_id == experiment_id)
        ).all()
        config = session.get(ExperimentRow, experiment_id).configuration
    assert {a.id for a in attempts} >= before
    assert {a.id for a in attempts} == {
        attempt_id_for(experiment_id, "mock-v1", qid, repeat)
        for qid in ("DEV-ARI-005", "DEV-POL-001")
        for repeat in (0, 1)
    }
    assert len(config["resumed_at"]) == 2


def test_resume_refuses_changed_conditions(pg_engine):
    seed_questions(pg_engine)
    experiment_id = run_experiment(
        pg_engine,
        provider_id="mock",
        models=["mock-v1"],
        settings=GenerationSettings(),
        question_ids=["DEV-LIN-001"],
        log=lambda _: None,
    )
    with Session(pg_engine) as session, session.begin():
        experiment = session.get(ExperimentRow, experiment_id)
        experiment.configuration = {**experiment.configuration, "prompt_version": "eski"}
    with pytest.raises(SystemExit, match="prompt_version"):
        resume_experiment(pg_engine, experiment_id, log=lambda _: None)

    with Session(pg_engine) as session, session.begin():
        experiment = session.get(ExperimentRow, experiment_id)
        config = dict(experiment.configuration)
        del config["attempt_id_scheme"]
        experiment.configuration = config
    with pytest.raises(SystemExit, match="kararlı deneme kimlikleri"):
        resume_experiment(pg_engine, experiment_id, log=lambda _: None)


def test_cli_writes_summary_json_and_attempts_csv(pg_engine, tmp_path, capsys):
    seed_questions(pg_engine)
    summary_path, csv_path = tmp_path / "ozet.json", tmp_path / "denemeler.csv"
    with patch("scripts.run_experiment.make_engine", return_value=pg_engine):
        main(
            [
                "--provider", "mock",
                "--scenario", "incorrect",
                "--questions", "DEV-ARI-005", "DEV-LIN-001",
                "--repeats", "2",
                "--output", str(summary_path),
                "--csv", str(csv_path),
            ]
        )  # fmt: skip
    assert json.loads(summary_path.read_text())["completed_attempts"] == 4
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
    assert len(rows) == 4
    assert {r["outcome"] for r in rows} == {"incorrect"}
    assert {r["question_id"] for r in rows} == {"DEV-ARI-005", "DEV-LIN-001"}
    assert "Denemeler yazıldı" in capsys.readouterr().out


def test_summary_text_warns_for_mock(pg_engine):
    seed_questions(pg_engine)
    experiment_id = run_experiment(
        pg_engine,
        provider_id="mock",
        models=["mock-v1"],
        settings=GenerationSettings(),
        question_ids=["DEV-LIN-001"],
        scenario="correct",
        log=lambda _: None,
    )
    with Session(pg_engine) as session:
        text = format_summary(summarize_experiment(session, experiment_id))
    assert "sahte sağlayıcı" in text
    assert "100%" in text


def test_unknown_experiment_summary_is_404(pg_engine):
    with TestClient(create_app(pg_engine)) as client:
        response = client.get("/experiments/5756006d-7d73-4f2f-ba56-6a8d682f9d6e/summary")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "experiment_not_found"


def test_ollama_solve_is_persisted_as_real_model(pg_engine, monkeypatch):
    monkeypatch.delenv("BMU_OLLAMA_MODELS", raising=False)
    seed_questions(pg_engine)
    content = json.dumps({"steps": ["Payda 12."], "final_answer": "19/12"})
    reply = httpx.Response(
        200,
        json={"message": {"content": content}, "done_reason": "stop"},
        request=httpx.Request("POST", "http://127.0.0.1:11434/api/chat"),
    )
    body = {"question_id": "DEV-ARI-005", "provider": "ollama", "model_id": "qwen2.5:7b"}
    with patch("httpx.post", return_value=reply), TestClient(create_app(pg_engine)) as client:
        response = client.post("/solve", json=body)
        assert response.status_code == 201
        stored = client.get(f"/attempts/{response.json()['id']}").json()
    assert stored["provider"]["is_mock"] is False
    assert stored["provider"]["scenario"] is None
    assert stored["verification"]["status"] == "correct"
    with Session(pg_engine) as session:
        experiment = session.get(ExperimentRow, response.json()["experiment_id"])
        assert experiment.configuration["is_mock"] is False
        assert experiment.configuration["scenario"] is None


def test_ollama_experiment_records_model_digest(pg_engine, monkeypatch):
    monkeypatch.delenv("BMU_OLLAMA_MODELS", raising=False)
    seed_questions(pg_engine)
    content = json.dumps({"steps": ["Payda 12."], "final_answer": "19/12"})
    chat = httpx.Response(
        200,
        json={"message": {"content": content}, "done_reason": "stop"},
        request=httpx.Request("POST", "http://127.0.0.1:11434/api/chat"),
    )
    tags = httpx.Response(
        200,
        json={"models": [{"name": "qwen2.5:7b", "digest": "abc123"}]},
        request=httpx.Request("GET", "http://127.0.0.1:11434/api/tags"),
    )
    log: list[str] = []
    with patch("httpx.post", return_value=chat), patch("httpx.get", return_value=tags):
        experiment_id = run_experiment(
            pg_engine,
            provider_id="ollama",
            models=["qwen2.5:7b", "llama3.1:8b"],
            settings=GenerationSettings(),
            question_ids=["DEV-ARI-005"],
            log=log.append,
        )
    with Session(pg_engine) as session:
        configuration = session.get(ExperimentRow, experiment_id).configuration
    assert configuration["model_digests"] == {"qwen2.5:7b": "abc123", "llama3.1:8b": None}
    assert any("llama3.1:8b" in line and "ollama pull" in line for line in log)


def test_experiment_list_and_attempts_drill_down(pg_engine):
    seed_questions(pg_engine)
    experiment_id = run_experiment(
        pg_engine,
        provider_id="mock",
        models=["mock-v1"],
        settings=GenerationSettings(),
        question_ids=["DEV-ARI-005", "DEV-POL-001"],
        scenario="correct",
        log=lambda _: None,
    )
    with TestClient(create_app(pg_engine)) as client:
        listed = client.get("/experiments").json()
        attempts = client.get(f"/experiments/{experiment_id}/attempts").json()
        assert client.get("/experiments?kind=interactive").json() == []
        missing = client.get("/experiments/00000000-0000-0000-0000-000000000000/attempts")
    info = next(e for e in listed if e["id"] == str(experiment_id))
    assert info["models"] == ["mock-v1"] and info["is_mock"] is True
    assert info["question_count"] == 2
    assert info["planned_attempts"] == info["completed_attempts"] == 2
    assert {a["question_id"] for a in attempts} == {"DEV-ARI-005", "DEV-POL-001"}
    assert all(a["attempt_id"] and a["outcome"] == "correct" for a in attempts)
    assert all(a["final_answer"] for a in attempts)
    assert missing.status_code == 404


def test_reverify_creates_new_experiment_and_keeps_source(pg_engine):
    seed_questions(pg_engine)
    content = json.dumps({"steps": ["Payda 12."], "final_answer": "x = 19/12"})
    chat = httpx.Response(
        200,
        json={"message": {"content": content}, "done_reason": "stop"},
        request=httpx.Request("POST", "http://127.0.0.1:11434/api/chat"),
    )
    with (
        patch("httpx.post", return_value=chat),
        patch("httpx.get", side_effect=httpx.ConnectError("x")),
    ):
        source_id = run_experiment(
            pg_engine,
            provider_id="ollama",
            models=["qwen2.5:7b"],
            settings=GenerationSettings(),
            question_ids=["DEV-ARI-005"],
            log=lambda _: None,
        )
    with Session(pg_engine) as session:
        attempt = session.scalars(
            select(AttemptRow).where(AttemptRow.experiment_id == source_id)
        ).one()
        original = attempt.provider_response
        # Sürüm 1 doğrulayıcısının atamayı reddettiği kaydı taklit eder.
        session.get(VerificationRow, attempt.id).payload = {
            **session.get(VerificationRow, attempt.id).payload,
            "status": "unverifiable",
            "reason": "invalid_syntax",
        }
        session.commit()

    new_id = reverify_experiment(pg_engine, source_id)

    with Session(pg_engine) as session:
        source = summarize_experiment(session, source_id)
        new = summarize_experiment(session, new_id)
        copied = session.scalars(select(AttemptRow).where(AttemptRow.experiment_id == new_id)).one()
        verification = session.get(VerificationRow, copied.id).payload
    assert source.models[0].outcomes["unverifiable"] == 1
    assert new.models[0].outcomes["correct"] == 1
    assert new.configuration["reverified_from"] == str(source_id)
    assert new.configuration["verifier_version"] == "3"
    assert verification["accepted_assignment"] is True
    assert copied.provider_response == original


def ollama_by_model(answers: dict[str, str]):
    """Modele göre sabit cevap veren sahte Ollama; anahtar istek gövdesinde olmamalı."""

    def reply(url, json, timeout):
        content = {"restatement": "r", "steps": ["s"], "final_answer": answers[json["model"]]}
        return httpx.Response(
            200,
            json={"message": {"content": dumps(content)}, "done_reason": "stop"},
            request=httpx.Request("POST", url),
        )

    return reply


def test_consensus_across_models_and_experiments(pg_engine, monkeypatch):
    monkeypatch.setenv("BMU_OLLAMA_MODELS", "qwen2.5:7b,llama3.1:8b,gemma2:9b")
    seed_questions(pg_engine)
    run = lambda models: run_experiment(  # noqa: E731
        pg_engine,
        provider_id="ollama",
        models=models,
        settings=GenerationSettings(),
        question_ids=["DEV-ARI-005"],
        log=lambda _: None,
    )
    tags = httpx.Response(200, json={"models": []}, request=httpx.Request("GET", "http://t"))
    answers = {"qwen2.5:7b": "19/12", "llama3.1:8b": "1.5", "gemma2:9b": "x = 19/12"}
    with (
        patch("httpx.post", side_effect=ollama_by_model(answers)),
        patch("httpx.get", return_value=tags),
    ):
        first = run(["qwen2.5:7b", "llama3.1:8b"])
        second = run(["gemma2:9b"])

    with TestClient(create_app(pg_engine)) as client:
        two = client.get("/consensus", params={"experiment": [str(first)]})
        three = client.get("/consensus", params={"experiment": [str(first), str(second)]})
        missing = client.get("/consensus", params={"experiment": [str(uuid4())]})
        only_llama = client.get(
            "/consensus",
            params={"experiment": [str(first), str(second)], "model": ["llama3.1:8b"]},
        )
        unknown_model = client.get(
            "/consensus", params={"experiment": [str(first)], "model": ["yok"]}
        )
    assert two.status_code == three.status_code == 200
    (tie,) = two.json()["results"]
    assert (tie["outcome"], tie["answer"]) == ("tie", None)
    summary = three.json()
    (result,) = summary["results"]
    assert (result["answer"], result["outcome"], result["agreement"]) == (
        "19/12",
        "correct",
        "majority",
    )
    assert result["clusters"][0]["models"] == ["qwen2.5:7b", "gemma2:9b"]
    assert summary["accuracy"] == 1
    assert summary["model_accuracy"] == {"gemma2:9b": 1, "llama3.1:8b": 0, "qwen2.5:7b": 1}
    assert summary["is_mock"] is False
    assert missing.status_code == 404
    llama = only_llama.json()
    assert llama["models"] == ["llama3.1:8b"]
    (single,) = llama["results"]
    assert (single["answer"], single["outcome"], single["total_votes"]) == ("3/2", "incorrect", 1)
    assert unknown_model.status_code == 422


def test_consensus_rejects_mixed_datasets(pg_engine):
    seed_questions(pg_engine)
    seed_questions(pg_engine, EVALUATION_DATASET)
    ids = [
        run_experiment(
            pg_engine,
            provider_id="mock",
            models=["mock-v1"],
            settings=GenerationSettings(),
            dataset_id=dataset,
            question_ids=[question],
            scenario="correct",
            log=lambda _: None,
        )
        for dataset, question in [
            ("bmu-development", "DEV-ARI-001"),
            ("bmu-evaluation", "EVAL-ARI-001"),
        ]
    ]
    with Session(pg_engine) as session, pytest.raises(ValueError, match="aynı veri"):
        run_consensus(session, ids)


def test_review_export_hides_models_and_verification(pg_engine, tmp_path, monkeypatch):
    monkeypatch.delenv("BMU_OLLAMA_MODELS", raising=False)
    seed_questions(pg_engine, EVALUATION_DATASET)
    content = json.dumps(
        {"restatement": "Özet.", "steps": ["Birinci adım.", "İkinci adım."], "final_answer": "0"}
    )
    chat = httpx.Response(
        200,
        json={"message": {"content": content}, "done_reason": "stop"},
        request=httpx.Request("POST", "http://127.0.0.1:11434/api/chat"),
    )
    tags = httpx.Response(
        200,
        json={"models": []},
        request=httpx.Request("GET", "http://127.0.0.1:11434/api/tags"),
    )
    with patch("httpx.post", return_value=chat), patch("httpx.get", return_value=tags):
        experiment_id = run_experiment(
            pg_engine,
            provider_id="ollama",
            models=["qwen2.5:7b", "llama3.1:8b"],
            settings=GenerationSettings(),
            dataset_id="bmu-evaluation",
            question_ids=REVIEW_SAMPLE,
            log=lambda _: None,
        )
    with Session(pg_engine) as session:
        items = review_items(session, experiment_id)
    assert len(items) == 30
    assert {(i["question_id"], i["label"]) for i in items} == {
        (q, label) for q in REVIEW_SAMPLE for label in "AB"
    }
    write_review(items, tmp_path)
    text = (tmp_path / "inceleme.md").read_text()
    assert "2. İkinci adım." in text
    for hidden in ("qwen", "llama", "incorrect", "yanlış"):
        assert hidden not in text
    assert len(list(csv.DictReader((tmp_path / "puanlar.csv").open()))) == 30
    key = json.loads((tmp_path / "anahtar.json").read_text())
    assert set(key.values()) == {"qwen2.5:7b", "llama3.1:8b"}


def test_analysis_endpoint_counts_questions_not_repeats(pg_engine):
    seed_questions(pg_engine)
    experiment_id = run_experiment(
        pg_engine,
        provider_id="mock",
        models=["mock-v1"],
        settings=GenerationSettings(),
        repeats=3,
        question_ids=["DEV-ARI-005", "DEV-LIN-001"],
        scenario="correct",
        log=lambda _: None,
    )
    with TestClient(create_app(pg_engine)) as client:
        body = client.get(f"/experiments/{experiment_id}/analysis").json()
        missing = client.get(f"/experiments/{uuid4()}/analysis")
    assert body["is_mock"] is True
    assert (body["questions"], body["repeats"]) == (2, 3)
    model = body["models"][0]
    assert model["accuracy"] == {"estimate": 1.0, "low": 1.0, "high": 1.0}
    assert model["consistent_questions"] == model["all_correct_questions"] == 2
    assert body["differences"] == []
    assert missing.status_code == 404
