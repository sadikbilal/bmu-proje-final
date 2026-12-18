"""v3 test koşusu: aktarılacak soruları çıkarır ve kademeli sistemi puanlar (PROTOCOL_V3).

    # Aşama 1 bittikten sonra aşama 2'ye gidecek sorular
    uv run --locked python -m scripts.evaluate_v3 escalate
    # Aşama 2 bittikten sonra sonuçlar
    uv run --locked python -m scripts.evaluate_v3 report

Karar `backend.cascade` ile, cevap anahtarı kullanılmadan verilir; anahtar yalnız seçilen
cevabı puanlar. Güven aralıkları soru düzeyinde bootstrap (10 000 örnek, tohum 2026).
"""

import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

from backend.cascade import decide, final_answer
from backend.questions import load_dataset
from backend.verification import verify_question

DATASET = Path("data/meb-yks/v1.0.0.json")
SPLITS = Path("data/meb-yks/splits-v1.json")
STAGE1 = Path("experiments/v3/test-stage1-gptoss.jsonl")
STAGE2 = Path("experiments/v3/test-stage2-qwen36.jsonl")
ESCALATED = Path("experiments/v3/test-escalated.txt")
V2_CSV = Path("experiments/results/v2-final.csv")
OUT = Path("experiments/results/v3-test.json")
SAMPLES, SEED = 10_000, 2026


def load(path: Path) -> dict[str, list[dict]]:
    rows: dict[str, list[dict]] = defaultdict(list)
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            rows[row["question_id"]].append(row)
    for items in rows.values():
        items.sort(key=lambda r: r["seed"])
    return rows


def test_ids() -> list[str]:
    return json.loads(SPLITS.read_text(encoding="utf-8"))["splits"]["test"]


def bootstrap(scores: dict[str, float], ids: list[str]) -> tuple[float, float, float]:
    rng = random.Random(SEED)
    n = len(ids)
    means = sorted(sum(scores[ids[rng.randrange(n)]] for _ in range(n)) / n for _ in range(SAMPLES))
    return sum(scores[q] for q in ids) / n, means[int(0.025 * SAMPLES)], means[int(0.975 * SAMPLES)]


def paired(a: dict[str, float], b: dict[str, float], ids: list[str]) -> tuple[float, float, float]:
    return bootstrap({q: a[q] - b[q] for q in ids}, ids)


def escalate() -> None:
    stage1 = load(STAGE1)
    ids = test_ids()
    missing = [q for q in ids if len(stage1.get(q, [])) < 3]
    if missing:
        raise SystemExit(f"Aşama 1 eksik: {len(missing)} soru")
    escalated = [q for q in ids if not decide([r.get("final_answer") for r in stage1[q]]).unanimous]
    ESCALATED.write_text("\n".join(escalated) + "\n", encoding="utf-8")
    print(f"{len(escalated)}/{len(ids)} soru aşama 2'ye aktarılacak → {ESCALATED}")


def report() -> None:
    questions = {q.id: q for q in load_dataset(DATASET).questions}
    ids = test_ids()
    stage1, stage2 = load(STAGE1), load(STAGE2)

    def correct(qid: str, answer: str | None) -> float:
        return float(
            answer is not None and verify_question(questions[qid], answer).status == "correct"
        )

    single, vote, cascade, level, escalated = {}, {}, {}, {}, []
    seconds: dict[str, float] = {}
    for q in ids:
        answers = [r.get("final_answer") for r in stage1[q]]
        decision = decide(answers)
        single[q] = float(stage1[q][0]["outcome"] == "correct")
        vote[q] = correct(q, decision.answer)
        seconds[q] = sum(r["elapsed_s"] for r in stage1[q])
        if decision.unanimous:
            cascade[q], level[q] = vote[q], "yüksek"
            continue
        escalated.append(q)
        if q not in stage2:
            raise SystemExit(f"Aşama 2 kaydı yok: {q}")
        answer, level[q] = final_answer(decision, answers, stage2[q][0].get("final_answer"))
        cascade[q] = correct(q, answer)
        seconds[q] += stage2[q][0]["elapsed_s"]

    v2: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    test = set(ids)
    with V2_CSV.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["question_id"] in test:
                v2[row["model_id"]][row["question_id"]] += (row["outcome"] == "correct") / 3

    systems = {"v3 kademe": cascade, "v3 aşama 1 oylama (3)": vote, "v3 aşama 1 tek": single}
    systems |= {f"v2 {m}": dict(scores) for m, scores in sorted(v2.items())}
    result = {
        "questions": len(ids),
        "escalated": len(escalated),
        "accuracy": {
            name: dict(zip(("estimate", "low", "high"), bootstrap(s, ids), strict=True))
            for name, s in systems.items()
        },
        "by_confidence": {
            c: {
                "questions": sum(level[q] == c for q in ids),
                "correct": sum(cascade[q] for q in ids if level[q] == c),
            }
            for c in ("yüksek", "orta", "düşük")
        },
        "difference_vs_v2_qwen3": dict(
            zip(("estimate", "low", "high"), paired(cascade, v2["qwen3:8b"], ids), strict=True)
        ),
        # Ölçülen süre her isteğin kendi süresidir; koşu 4 eşzamanlı istekle yapıldı.
        "request_seconds_per_question": sum(seconds.values()) / len(ids),
        "by_difficulty": {
            d: sum(cascade[q] for q in ids if questions[q].difficulty == d)
            / sum(questions[q].difficulty == d for q in ids)
            for d in ("medium", "hard")
        },
        "by_topic": {
            t: {
                "questions": sum(questions[q].topic == t for q in ids),
                "v3": sum(cascade[q] for q in ids if questions[q].topic == t)
                / sum(questions[q].topic == t for q in ids),
                "v2_qwen3": sum(v2["qwen3:8b"][q] for q in ids if questions[q].topic == t)
                / sum(questions[q].topic == t for q in ids),
            }
            for t in sorted({questions[q].topic for q in ids})
        },
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, acc in result["accuracy"].items():
        print(
            f"{name:<28} %{100 * acc['estimate']:.1f} "
            f"[{100 * acc['low']:.1f}, {100 * acc['high']:.1f}]"
        )
    print(f"aktarılan: {len(escalated)}/{len(ids)}")
    for c, v in result["by_confidence"].items():
        print(f"güven {c}: {v['correct']:.0f}/{v['questions']}")
    print(f"Yazıldı: {OUT}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["escalate", "report"])
    args = parser.parse_args()
    escalate() if args.command == "escalate" else report()


if __name__ == "__main__":
    main()
