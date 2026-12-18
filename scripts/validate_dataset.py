"""Kullanım: uv run python -m scripts.validate_dataset [veri.json]."""

import argparse
import hashlib
import sys
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from backend.dataset_checks import answer_mismatch
from backend.questions import DATASET_FILES, DEFAULT_DATASET, load_dataset


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--all", action="store_true", help="Repodaki bütün veri kümelerini denetle")
    parser.add_argument(
        "--show-solutions", action="store_true", help="Soruları ve yazılı çözümleri göster"
    )
    args = parser.parse_args()
    if args.all:
        return max(check(path, args.show_solutions) for path in DATASET_FILES.values())
    return check(args.path, args.show_solutions)


def check(path: Path, show_solutions: bool) -> int:
    try:
        dataset = load_dataset(path)
    except (OSError, ValidationError) as exc:
        print(f"Veri kümesi okunamadı veya şema geçersiz: {exc}", file=sys.stderr)
        return 1
    failures = []
    for question in dataset.questions:
        try:
            if mismatch := answer_mismatch(question):
                failures.append(mismatch)
        except ValueError as exc:
            failures.append(f"{question.id}: {exc}")
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print(f"{dataset.dataset_id} v{dataset.version}: {len(dataset.questions)} cevap doğrulandı.")
    print(f"Konular: {dict(sorted(Counter(q.topic for q in dataset.questions).items()))}")
    print(f"SHA-256: {hashlib.sha256(path.read_bytes()).hexdigest()}")
    reviewed = sum(q.review.human_reviewed_by is not None for q in dataset.questions)
    print(f"İnsan incelemesi kaydı: {reviewed}/{len(dataset.questions)}")
    print("Hesaplama alanları denetlendi; doğal dil metni ve çözüm adımları otomatik kanıtlanmadı.")
    if show_solutions:
        for question in dataset.questions:
            print(f"\n{question.id}: {question.text}")
            for step in question.worked_solution:
                print(f"  - {step}")
            print(f"  Cevap: {question.answer.value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
