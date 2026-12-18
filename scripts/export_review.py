"""İnsan incelemesi için açıklamaları model adı ve doğrulama sonucu gizlenerek dışa aktarır.

Örneklem ve rubrik: docs/PROTOCOL.md. Örnek:
  uv run --locked --env-file .env python -m scripts.export_review <deney-id> --out-dir review
"""

import argparse
import csv
import json
import random
from pathlib import Path
from string import ascii_uppercase
from uuid import UUID

from sqlalchemy.orm import Session

from backend.database import make_engine
from backend.db_models import AttemptRow, ExperimentRow, QuestionRow
from scripts.run_experiment import ATTEMPT_ID_SCHEME, attempt_id_for

# Protokolde deneyden önce seçildi: konu başına 2 kolay, 2 orta, 1 zor (seed 2026).
REVIEW_SAMPLE = (
    "EVAL-ARI-002 EVAL-ARI-006 EVAL-ARI-021 EVAL-ARI-024 EVAL-ARI-030 "
    "EVAL-LIN-002 EVAL-LIN-004 EVAL-LIN-022 EVAL-LIN-024 EVAL-LIN-029 "
    "EVAL-POL-007 EVAL-POL-010 EVAL-POL-020 EVAL-POL-021 EVAL-POL-029"
).split()
SCORE_COLUMNS = ["adim_dogrulugu", "tutarlilik", "eksiksizlik", "aciklik", "etiketler", "not"]


def review_items(session: Session, experiment_id: UUID, seed: int = 2026) -> list[dict]:
    experiment = session.get(ExperimentRow, experiment_id)
    if experiment is None or experiment.configuration.get("attempt_id_scheme") != ATTEMPT_ID_SCHEME:
        raise SystemExit(f"Kararlı kimlikli toplu deney bulunamadı: {experiment_id}")
    config = experiment.configuration
    if config["dataset_id"] != "bmu-evaluation":
        raise SystemExit("İnceleme örneklemi değerlendirme kümesindendir (bmu-evaluation).")
    rng = random.Random(seed)
    items = []
    for question_id in REVIEW_SAMPLE:
        question = session.get(
            QuestionRow, (config["dataset_id"], config["dataset_version"], question_id)
        ).payload
        models = list(config["models"])
        # Etiket sırası soru başına rastgele; değerlendirici modeli bilmez.
        rng.shuffle(models)
        for label, model_id in zip(ascii_uppercase, models, strict=False):
            attempt_id = attempt_id_for(experiment_id, model_id, question_id, 0)
            attempt = session.get(AttemptRow, attempt_id)
            response = attempt.provider_response if attempt else {}
            solution = response.get("solution") or {}
            items.append(
                {
                    "question_id": question_id,
                    "label": label,
                    "model_id": model_id,
                    "question": question["text"],
                    "expected": question["answer"]["value"],
                    "worked_solution": question["worked_solution"],
                    "restatement": solution.get("restatement"),
                    "steps": solution.get("steps", []),
                    "final_answer": solution.get("final_answer"),
                    "status": response.get("status", "missing"),
                }
            )
    return items


def render_markdown(items: list[dict]) -> str:
    lines = [
        "# Açıklama incelemesi",
        "",
        "Rubrik: docs/PROTOCOL.md. Puanları `puanlar.csv` dosyasına yazın.",
        "Model adları ve doğrulayıcı sonucu gizlidir.",
    ]
    current = None
    for item in items:
        if item["question_id"] != current:
            current = item["question_id"]
            lines += [
                "",
                f"## {current}",
                "",
                item["question"],
                "",
                f"Beklenen cevap: `{item['expected']}`. Örnek çözüm: "
                + " ".join(item["worked_solution"]),
            ]
        lines += ["", f"### Yanıt {item['label']}", ""]
        if item["status"] != "success":
            lines.append(f"_Geçerli yanıt yok ({item['status']})._")
            continue
        if item["restatement"]:
            lines += [f"> {item['restatement']}", ""]
        lines += [f"{i}. {step}" for i, step in enumerate(item["steps"], 1)]
        lines += ["", f"Son cevap: `{item['final_answer']}`"]
    return "\n".join(lines) + "\n"


def write_review(items: list[dict], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "inceleme.md").write_text(render_markdown(items), encoding="utf-8")
    with (out_dir / "puanlar.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["question_id", "label", *SCORE_COLUMNS])
        writer.writeheader()
        writer.writerows({"question_id": i["question_id"], "label": i["label"]} for i in items)
    key = {f"{i['question_id']}/{i['label']}": i["model_id"] for i in items}
    (out_dir / "anahtar.json").write_text(json.dumps(key, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("experiment_id", type=UUID)
    parser.add_argument("--out-dir", type=Path, default=Path("review"))
    args = parser.parse_args(argv)
    engine = make_engine()
    try:
        with Session(engine) as session:
            items = review_items(session, args.experiment_id)
    finally:
        engine.dispose()
    write_review(items, args.out_dir)
    print(
        f"{len(items)} açıklama yazıldı: {args.out_dir}/inceleme.md, puanlar.csv. "
        "anahtar.json puanlama bitene kadar açılmamalı."
    )


if __name__ == "__main__":
    main()
