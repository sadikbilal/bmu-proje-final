"""`meb-yks` kümesini kitapçık bazında geliştirme ve test bölümlerine ayırır.

Kural: 2026 serisinin 11–15. TYT ve AYT denemeleri test, geri kalan her şey geliştirmedir.
Aynı kitapçığın soruları hiçbir zaman iki bölüme birden düşmez; ayar ve eğitim yalnız
geliştirme bölümünde yapılır, v3 sonuçları test bölümünden raporlanır.

Geliştirme bölümünden konu dağılımını koruyan küçük ayar alt kümeleri (`tune20`, `tune100`)
sabit tohumla seçilir.

    uv run --locked python -m scripts.split_meb
"""

import argparse
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

DATASET = Path("data/meb-yks/v1.0.0.json")
OUT = Path("data/meb-yks/splits-v1.json")
TEST_BOOKLET = re.compile(r"^MEB-26[TA]1[1-5]-")
SEED = 2026


def booklet(question_id: str) -> str:
    return question_id.rsplit("-", 1)[0]


def stratified_sample(questions: list[dict], size: int, seed: int) -> list[str]:
    """Konu ve zorluk oranlarını koruyarak `size` soru seçer (en büyük kalan yöntemi)."""
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for q in questions:
        groups[(q["topic"], q["difficulty"])].append(q["id"])
    rng = random.Random(seed)
    for ids in groups.values():
        ids.sort()
        rng.shuffle(ids)
    total = len(questions)
    quotas = {k: size * len(v) / total for k, v in groups.items()}
    counts = {k: int(v) for k, v in quotas.items()}
    for k in sorted(quotas, key=lambda k: quotas[k] - counts[k], reverse=True):
        if sum(counts.values()) >= size:
            break
        counts[k] += 1
    return sorted(i for k, ids in groups.items() for i in ids[: counts[k]])


def build(dataset_path: Path) -> dict:
    raw = dataset_path.read_bytes()
    questions = json.loads(raw)["questions"]
    test = [q for q in questions if TEST_BOOKLET.match(q["id"])]
    dev = [q for q in questions if not TEST_BOOKLET.match(q["id"])]
    tune100 = stratified_sample(dev, 100, SEED)
    tune100_set = set(tune100)
    tune20 = stratified_sample([q for q in dev if q["id"] in tune100_set], 20, SEED)
    return {
        "dataset": str(dataset_path).replace("\\", "/"),
        "dataset_sha256": hashlib.sha256(raw).hexdigest(),
        "rule": "test = MEB-26T11..15 ve MEB-26A11..15 kitapçıkları; geri kalanı dev",
        "seed": SEED,
        "splits": {
            "dev": sorted(q["id"] for q in dev),
            "test": sorted(q["id"] for q in test),
            "tune100": tune100,
            "tune20": tune20,
        },
        "test_booklets": sorted({booklet(q["id"]) for q in test}),
    }


def describe(result: dict, questions: list[dict]) -> str:
    by_id = {q["id"]: q for q in questions}
    lines = []
    for name, ids in result["splits"].items():
        topics = Counter(by_id[i]["topic"] for i in ids)
        diff = Counter(by_id[i]["difficulty"] for i in ids)
        lines.append(f"{name}: {len(ids)} soru · {dict(diff)}")
        lines.append("  " + ", ".join(f"{t} {c}" for t, c in topics.most_common()))
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    result = build(args.dataset)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    questions = json.loads(args.dataset.read_text(encoding="utf-8"))["questions"]
    print(describe(result, questions))
    print(f"Yazıldı: {args.out}")


if __name__ == "__main__":
    main()
