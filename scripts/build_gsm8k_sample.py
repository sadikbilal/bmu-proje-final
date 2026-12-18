"""GSM8K test kümesinden sabit seed'li 100 soruluk örneklem oluşturur.

Kaynak: https://github.com/openai/grade-school-math (MIT lisansı). İndirilen dosyanın SHA-256
özeti sabitlenmiştir; farklı dosya reddedilir.
Kullanım: uv run --locked python -m scripts.build_gsm8k_sample <test.jsonl>
"""

import argparse
import hashlib
import json
import random
import re
import sys
from fractions import Fraction
from pathlib import Path

from backend.dataset_checks import compute_answer
from backend.questions import GSM8K_DATASET, QuestionDataset

URL = (
    "https://raw.githubusercontent.com/openai/grade-school-math/master/"
    "grade_school_math/data/test.jsonl"
)
SOURCE_SHA256 = "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14"
SEED = 2026
SIZE = 100
CHECKED_ON = "2026-10-19"
ASSUMPTIONS = [
    "Soru İngilizcedir; son cevap birimsiz tek bir sayıdır.",
    "Cevap anahtarı GSM8K kaynağındaki son cevap satırıdır.",
]
# Hesap makinesi işaretleri: "<<48/2=24>>".
ANNOTATION = re.compile(r"<<[^>]*>>")


def difficulty(steps: int) -> str:
    """GSM8K zorluk etiketi vermez; çözüm adım sayısı yaklaşık zorluk olarak kullanılır."""
    if steps <= 2:
        return "easy"
    if steps <= 4:
        return "medium"
    return "hard"


def build(source: Path) -> dict:
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        raise SystemExit("GSM8K dosyası beklenen sürüm değil (SHA-256 uyuşmuyor).")
    rows = [json.loads(line) for line in data.decode("utf-8").splitlines()]
    candidates = []
    for index, row in enumerate(rows):
        *lines, final = row["answer"].split("\n")
        value = final.removeprefix("####").strip().replace(",", "")
        steps = [ANNOTATION.sub("", line).strip() for line in lines if line.strip()]
        try:
            answer = Fraction(value)
        except ValueError:
            continue
        if answer.denominator == 1 and abs(answer) <= 999999 and len(steps) >= 2:
            candidates.append((index, row["question"], steps, final, answer))
    picked = sorted(random.Random(SEED).sample(candidates, SIZE))
    questions = [
        {
            "id": f"GSM-{index:04d}",
            "text": text,
            "topic": "word_problem",
            "difficulty": difficulty(len(steps)),
            "answer": {"type": "integer", "value": str(answer)},
            "domain": "real",
            "assumptions": ASSUMPTIONS,
            "problem": {"kind": "word_problem", "source_final_answer": final.strip()},
            "worked_solution": steps,
            "source": {
                "type": "external",
                "dataset": "GSM8K (test)",
                "item": f"test.jsonl satır {index + 1}",
                "url": URL,
                "license": "MIT",
                "rights": "third_party_licensed",
            },
            "review": {
                "checked_by": "GSM8K yazarları (kaynak anahtar)",
                "checked_on": CHECKED_ON,
                "method": "source_answer_key",
                "human_reviewed_by": None,
                "human_reviewed_on": None,
            },
        }
        for index, text, steps, final, answer in picked
    ]
    dataset = {
        "schema_version": "1.0.0",
        "dataset_id": "gsm8k-sample",
        "version": "1.0.0",
        "split": "evaluation",
        "questions": questions,
    }
    for question in QuestionDataset.model_validate(dataset).questions:
        if compute_answer(question) != Fraction(question.answer.value):
            raise ValueError(f"Anahtar uyuşmuyor: {question.id}")
    return dataset


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, help="İndirilmiş GSM8K test.jsonl")
    args = parser.parse_args()
    content = json.dumps(build(args.source), ensure_ascii=False, indent=2) + "\n"
    GSM8K_DATASET.parent.mkdir(parents=True, exist_ok=True)
    GSM8K_DATASET.write_text(content, encoding="utf-8")
    print(f"{GSM8K_DATASET} yazıldı.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
