"""Dosyada kayıtlı deneyleri web arayüzündeki "Kayıtlı deneyler" sayfası için hazırlar.

    uv run --locked python -m scripts.build_web_archive

Yalnız depodaki kayıtları okur ve `web/arsiv/` altına yazar; hiçbir model çalıştırmaz ve
sonuç dosyalarını değiştirmez. v2 final deneyi veritabanından geldiği için burada yoktur.
"""

import csv
import json
import math
import statistics
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from backend.cascade import decide, final_answer
from backend.questions import load_dataset
from backend.verification import verify_question
from scripts.evaluate_v3 import DATASET, STAGE1, STAGE2, load, test_ids

RESULTS = Path("experiments/results")
OUT = Path("web/arsiv")
SMART = "Akıllı Çözücü"
OUTCOMES = (
    "correct",
    "incorrect",
    "unverifiable",
    "invalid_response",
    "timeout",
    "provider_error",
)
BATCHES = [
    ("v2-on-deneme", "v2-pilot", "2026-11-19", "data/yks-development/v1.0.0.json", "v2 ön deneme"),
    ("gsm8k", "final-gsm8k", "2026-10-25", "data/gsm8k/v1.0.0.json", "İlk aşama, GSM8K"),
    ("faz1", "final-evaluation", "2026-10-25", "data/evaluation/v1.0.0.json", "İlk aşama"),
]


def wilson(correct: int, n: int, z: float = 1.959964) -> dict:
    p, d = correct / n, 1 + z * z / n
    mid, half = (
        (p + z * z / (2 * n)) / d,
        z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d,
    )
    return {"estimate": p, "low": mid - half, "high": mid + half}


def group(rows: list[dict], field: str) -> dict:
    result = {}
    for key in sorted({r[field] for r in rows}):
        part = [r for r in rows if r[field] == key]
        correct = sum(r["outcome"] == "correct" for r in part)
        result[key] = {
            "attempts": len(part),
            "correct": correct,
            "accuracy": correct / len(part),
        }
    return result


def summarize(model: str, rows: list[dict]) -> dict:
    counts = Counter(r["outcome"] for r in rows)
    valid = sum(counts[o] for o in OUTCOMES[:3])
    times = sorted(r["elapsed_ms"] for r in rows)
    return {
        "model_id": model,
        "attempts": len(rows),
        "outcomes": {o: counts[o] for o in OUTCOMES},
        "accuracy": counts["correct"] / len(rows),
        "accuracy_valid_only": counts["correct"] / valid if valid else None,
        "by_topic": group(rows, "topic"),
        "by_difficulty": group(rows, "difficulty"),
        "median_ms": statistics.median(times),
        "p95_ms": statistics.quantiles(times, n=20, method="inclusive")[-1],
    }


def single(rows: list[dict], interval: dict) -> dict:
    """Soru başına tek cevap veren çözücünün deneyi."""
    return {
        "ozet": {
            "planned_attempts": len(rows),
            "completed_attempts": len(rows),
            "configuration": {"repeats": 1, "settings": {}},
            "models": [summarize(SMART, rows)],
        },
        "analiz": {"models": [{"model_id": SMART, "accuracy": interval}], "differences": []},
        "denemeler": rows,
    }


def batch(name: str, dataset: str) -> dict:
    def read(suffix: str) -> dict:
        return json.loads((RESULTS / f"{name}{suffix}.json").read_text(encoding="utf-8"))

    expected = {q.id: q.answer.value for q in load_dataset(Path(dataset)).questions}
    summary = read("")
    summary["configuration"].pop("question_ids", None)
    with (RESULTS / f"{name}.csv").open(encoding="utf-8") as f:
        rows = [
            {
                **row,
                "elapsed_ms": float(row["elapsed_ms"]),
                "final_answer": row["final_answer"] or None,
                "beklenen": expected[row["question_id"]],
            }
            for row in csv.DictReader(f)
        ]
    return {"ozet": summary, "analiz": read("-analysis"), "denemeler": rows}


def v3() -> dict:
    questions = {q.id: q for q in load_dataset(DATASET).questions}
    stage1, stage2 = load(STAGE1), load(STAGE2)

    def row(qid: str) -> dict:
        first = stage1[qid]
        answers = [r.get("final_answer") for r in first]
        decision = decide(answers)
        seconds = max(r["elapsed_s"] for r in first)
        answer, level, source = decision.answer, "yüksek", None
        lines = [f"Üç çözümün cevabı: {', '.join(a or 'cevap yok' for a in answers)}."]
        if not decision.unanimous:
            strong = stage2[qid][0]
            answer, level = final_answer(decision, answers, strong.get("final_answer"))
            seconds += strong["elapsed_s"]
            lines.append(
                "Uyuşmadıkları için güçlü model çözdü: "
                f"{strong.get('final_answer') or 'cevap yok'}."
            )
            source = strong if strong.get("final_answer") else None
        if source is None:
            source = next((r for r in first if r.get("final_answer") == answer), None)
        lines.append(f"Güven düzeyi: {level}.")
        try:
            steps = json.loads(source["raw"])["steps"] if source else []
        except (ValueError, KeyError, TypeError):
            steps = []
        q = questions[qid]
        outcome = verify_question(q, answer).status if answer is not None else "invalid_response"
        return {
            "attempt_id": f"v3-{qid}",
            "question_id": qid,
            "model_id": SMART,
            "topic": q.topic,
            "difficulty": q.difficulty,
            "outcome": outcome,
            "elapsed_ms": seconds * 1000,
            "final_answer": answer,
            "beklenen": q.answer.value,
            "not": " ".join(lines),
            "adimlar": [str(s) for s in steps],
        }

    # Her doğrulama ayrı süreçte çalışır; sırayla yapılınca dakikalar sürer.
    with ThreadPoolExecutor(8) as pool:
        rows = list(pool.map(row, test_ids()))
    recorded = json.loads((RESULTS / "v3-test.json").read_text(encoding="utf-8"))
    return single(rows, recorded["accuracy"]["v3 kademe"])


def photo(year: int) -> dict:
    rows = []
    for line in (RESULTS / f"photo-{year}.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        answers = ", ".join(a or "cevap yok" for a in r["attempts"])
        rows.append(
            {
                "attempt_id": f"foto-{r['id']}",
                "question_id": r["id"],
                "model_id": SMART,
                "topic": "Şekilsiz soru" if r["route"] == "metin" else "Şekilli soru",
                "difficulty": "TYT" if r["id"].startswith("C-T") else "AYT",
                "outcome": "invalid_response"
                if r["answer"] is None
                else "correct"
                if r["correct"]
                else "incorrect",
                "elapsed_ms": r["elapsed_s"] * 1000,
                "final_answer": r["answer"],
                "beklenen": r["key"],
                "not": f"Bağımsız çözümlerin cevabı: {answers}. Karar: {r['level']}.",
            }
        )
    return single(rows, wilson(sum(r["outcome"] == "correct" for r in rows), len(rows)))


def build() -> dict[str, tuple[dict, dict]]:
    """Kimlik → (liste satırı, ayrıntı). Sıra, sayfadaki sıradır."""

    def entry(key: str, date: str, name: str, data: dict) -> tuple[dict, dict]:
        questions = len({r["question_id"] for r in data["denemeler"]})
        return {
            "id": key,
            "created_at": f"{date}T12:00:00+03:00",
            "ad": name,
            "arsiv": True,
            "is_mock": False,
            "models": [m["model_id"] for m in data["ozet"]["models"]],
            "question_count": questions,
            "repeats": data["ozet"]["configuration"]["repeats"],
        }, data

    items = [
        entry("v3", "2026-12-18", "Akıllı Çözücü, final testi", v3()),
        entry("foto-2026", "2026-12-24", "2026 YKS, fotoğraftan", photo(2026)),
        entry("foto-2025", "2026-12-24", "2025 YKS, fotoğraftan", photo(2025)),
    ]
    items += [entry(k, date, name, batch(f, data)) for k, f, date, data, name in BATCHES]
    return {info["id"]: (info, data) for info, data in items}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    items = build()

    def write(name: str, value) -> None:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"
        (OUT / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")

    write("liste", [info for info, _ in items.values()])
    for key, (info, data) in items.items():
        write(key, data)
        shares = ", ".join(
            f"{m['model_id']} %{100 * m['accuracy']:.1f}" for m in data["ozet"]["models"]
        )
        print(f"{info['ad']}: {info['question_count']} soru; {shares}")


if __name__ == "__main__":
    main()
