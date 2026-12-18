"""Qwen'in son cevap artıklarının (`}14`, `sync28`) yanıt şemasından gelip gelmediğini sınar (#28).

Faz 1 final deneylerindeki Qwen denemelerini aynı prompt ve seed ile iki şemayla yeniden çalıştırır:
`final_answer` yalnız string (math-solution-v2) ve string ya da sayı. Örnek:
  uv run --locked --env-file .env python -m scripts.compare_answer_schema \
    --output experiments/results/schema-ab-qwen.json
"""

import argparse
import copy
import json
import random
import re
from collections import Counter
from pathlib import Path
from uuid import UUID

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import make_engine
from backend.db_models import AttemptRow, QuestionRow
from backend.providers.ollama import RESPONSE_FORMATS, ollama_url
from backend.providers.prompts import SYSTEM_PROMPTS
from backend.verification import verify_answer
from backend.verification.models import VerificationRequest

EXPERIMENTS = [
    UUID("1b32b6e6-a9c4-42c6-9836-e1983e9c0f35"),
    UUID("604e7738-72ae-4311-b538-b8cdaa72f4ac"),
]
MODEL = "qwen2.5:7b"
PROMPT = "math-solution-v2"
CLEAN_ANSWER = re.compile(r"^-?\d+(/\d+)?(\.\d+)?$")


def schemas() -> dict[str, dict]:
    strict = RESPONSE_FORMATS[PROMPT]
    loose = copy.deepcopy(strict)
    loose["properties"]["final_answer"] = {"type": ["string", "number"]}
    return {"string": strict, "string|number": loose}


def has_artifact(answer: str | None) -> bool:
    return answer is not None and not CLEAN_ANSWER.match(answer.strip())


def solve(messages: list[dict], seed: int, schema: dict, expected: str) -> dict:
    body = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "format": schema,
        "options": {"temperature": 0.7, "seed": seed, "num_predict": 1024},
    }
    reply = httpx.post(f"{ollama_url()}/api/chat", json=body, timeout=120).json()
    try:
        answer = str(json.loads(reply["message"]["content"])["final_answer"])
    except (KeyError, TypeError, ValueError):
        return {"outcome": "invalid_response", "answer": None}
    verdict = verify_answer(VerificationRequest(candidate=answer, expected=expected))
    return {"outcome": verdict.status, "answer": answer}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--controls", type=int, default=60)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    engine = make_engine()
    results = []
    try:
        with Session(engine) as session:
            attempts = [
                a
                for a in session.scalars(
                    select(AttemptRow).where(AttemptRow.experiment_id.in_(EXPERIMENTS))
                )
                if a.provider_response["model_id"] == MODEL and a.provider_response.get("solution")
            ]
            attempts.sort(key=lambda a: str(a.id))
            artifacts = [
                a for a in attempts if has_artifact(a.provider_response["solution"]["final_answer"])
            ]
            clean = [a for a in attempts if a not in artifacts]
            groups = {
                "artıklı": artifacts,
                "kontrol": random.Random(2026).sample(clean, args.controls),
            }
            for group, items in groups.items():
                for attempt in items:
                    question = session.get(
                        QuestionRow,
                        (attempt.dataset_id, attempt.dataset_version, attempt.question_id),
                    ).payload
                    messages = [
                        {"role": "system", "content": SYSTEM_PROMPTS[PROMPT]},
                        {
                            "role": "user",
                            "content": json.dumps(
                                {
                                    "question": question["text"],
                                    "domain": question["domain"],
                                    "assumptions": question["assumptions"],
                                },
                                ensure_ascii=False,
                            ),
                        },
                    ]
                    seed = attempt.provider_response["settings"]["seed"]
                    for name, schema in schemas().items():
                        run = solve(messages, seed, schema, question["answer"]["value"])
                        results.append(
                            {
                                "group": group,
                                "attempt_id": str(attempt.id),
                                "question_id": attempt.question_id,
                                "seed": seed,
                                "recorded_answer": attempt.provider_response["solution"][
                                    "final_answer"
                                ],
                                "schema": name,
                                **run,
                                "artifact": has_artifact(run["answer"]),
                            }
                        )
    finally:
        engine.dispose()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    outcomes = Counter((r["group"], r["schema"], r["outcome"]) for r in results)
    artifacts_seen = Counter((r["group"], r["schema"]) for r in results if r["artifact"])
    for group in ("artıklı", "kontrol"):
        for name in schemas():
            counts = {o: n for (g, s, o), n in outcomes.items() if (g, s) == (group, name)}
            print(f"{group} {name}: {counts}, artık {artifacts_seen[group, name]}")


if __name__ == "__main__":
    main()
