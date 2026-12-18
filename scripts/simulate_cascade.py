"""Kayıtlı keşif denemelerinden anahtarsız seçim politikalarını hesaplar.

Politikalar cevap anahtarını yalnız seçilen cevabı puanlamak için kullanır; seçim kararı
(oylama, uzlaşma, üst modele aktarma) yalnız model cevaplarına dayanır:

- `tek`: birincil modelin ilk örneği
- `oylama-k`: birincil modelin ilk k örneğinde en çok oy alan küme
- `kademe-k`: k örnek oybirliğiyle aynıysa kabul, değilse yedek modelin cevabı

    uv run --locked python -m scripts.simulate_cascade \
        --primary experiments/explore/tune100-gptoss-medium-v4.jsonl \
        --fallback experiments/explore/tune100-qwen36-think-v4.jsonl
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from backend.questions import load_dataset
from backend.verification.grouping import GroupRequest, group_answers

DATASET = Path("data/meb-yks/v1.0.0.json")


def load(path: Path) -> dict[str, list[dict]]:
    rows: dict[str, list[dict]] = defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        rows[row["question_id"]].append(row)
    for items in rows.values():
        items.sort(key=lambda r: r["seed"])
    return rows


def vote(rows: list[dict], expected: str) -> tuple[bool, int]:
    """(en çok oy alan küme doğru mu, o kümenin oy sayısı); eşitlikte ilk görülen küme."""
    answers = [r.get("final_answer") for r in rows]
    result = group_answers([GroupRequest(answers=answers, expected=expected)])[0]
    counts: dict[int, int] = defaultdict(int)
    for label in result.labels:
        if label is not None:
            counts[label] += 1
    if not counts:
        return False, 0
    best = max(counts, key=lambda k: (counts[k], -k))
    verification = result.clusters[best].verification
    return bool(verification and verification.status == "correct"), counts[best]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--primary", type=Path, required=True)
    parser.add_argument("--fallback", type=Path)
    parser.add_argument("--workers", type=int, default=4, help="koşudaki paralel istek sayısı")
    args = parser.parse_args()

    keys = {q.id: q.answer.value for q in load_dataset(DATASET).questions}
    primary = load(args.primary)
    fallback = load(args.fallback) if args.fallback else {}
    k_max = min(len(v) for v in primary.values())
    qids = sorted(primary)
    n = len(qids)
    print(f"{n} soru · birincil {args.primary.name} ({k_max} örnek)")

    def seconds(rows: list[dict]) -> float:
        return sum(r["elapsed_s"] for r in rows) / args.workers

    single = sum(primary[q][0]["outcome"] == "correct" for q in qids)
    print(
        f"tek: %{100 * single / n:.1f} · "
        f"~{sum(seconds(primary[q][:1]) for q in qids) / n:.0f} sn/soru"
    )
    for k in range(2, k_max + 1):
        results = {q: vote(primary[q][:k], keys[q]) for q in qids}
        correct = sum(ok for ok, _ in results.values())
        unanimous = [q for q in qids if results[q][1] == k]
        unanimous_ok = sum(results[q][0] for q in unanimous)
        cost = sum(seconds(primary[q][:k]) for q in qids) / n
        print(
            f"oylama-{k}: %{100 * correct / n:.1f} · ~{cost:.0f} sn/soru · oybirliği "
            f"{len(unanimous)} soru, içinde doğru "
            f"%{100 * unanimous_ok / max(len(unanimous), 1):.1f}"
        )
        if not fallback:
            continue
        covered = [q for q in qids if q in fallback]
        escalated = [q for q in covered if results[q][1] < k]
        ok = sum(results[q][0] for q in covered if results[q][1] == k) + sum(
            fallback[q][0]["outcome"] == "correct" for q in escalated
        )
        cost = (
            sum(seconds(primary[q][:k]) for q in covered)
            + sum(seconds(fallback[q][:1]) for q in escalated)
        ) / len(covered)
        fb_alone = sum(fallback[q][0]["outcome"] == "correct" for q in covered)
        print(
            f"kademe-{k}: %{100 * ok / len(covered):.1f} · ~{cost:.0f} sn/soru · "
            f"aktarılan {len(escalated)}/{len(covered)} · yalnız yedek %"
            f"{100 * fb_alone / len(covered):.1f}"
        )


if __name__ == "__main__":
    main()
