"""data/local/meb/ aktarım dosyalarından `meb-yks` veri kümesini üretir (#29).

Örnek: uv run --locked python -m scripts.build_meb_dataset
"""

import argparse
import json
from fractions import Fraction
from pathlib import Path

from backend.questions import DATA_DIR, MEB_DATASET, QuestionDataset, algebraic_value

LOCAL = DATA_DIR / "local/meb"
MEBI_PAGE = "https://ogmmateryal.eba.gov.tr/mebi-yks-denemeleri"
# Eski deneme dosyası → (kimlik yılı, sınav adı); soru kimliği "TYT-03" ya da "M1-31".
ARCHIVES = {
    "meb-2024.json": ("24", "YKS'ye Doğru 2024, 1. Deneme"),
    "meb-2021.json": ("21", "2021 Genel Deneme"),
    "meb-2022.json": ("22", "2022 Genel Deneme"),
    "meb-2021-mini.json": ("21", "2021 Mini Deneme"),
}
# İkinci aktarımdaki ek konu adları şemadaki YKS konularına eşlenir.
TOPIC_ALIASES = {
    "analytical_geometry": "geometry",
    "solid_geometry": "geometry",
    "basic_algebra": "number_problems",
    "sets": "divisibility",
    "logic": "number_problems",
}
MINI_KIND = {"M1": "TYT", "M2": "AYT", "M3": "TYT", "M4": "AYT"}


def answer(value: str) -> dict[str, str]:
    try:
        number = Fraction(value)
    except ValueError:
        algebraic_value(value)
        return {"type": "algebraic", "value": value}
    return {"type": "integer" if number.denominator == 1 else "rational", "value": str(number)}


def question(
    qid: str, kind: str, exam: str, item: str, url: str, transcriber: str, *, raw: dict
) -> dict:
    steps = list(raw["solution"])
    if len(steps) < 2:
        steps.append(f"Cevap: {raw['answer']}.")
    return {
        "id": qid,
        "text": raw["text"],
        "topic": TOPIC_ALIASES.get(raw["topic"], raw["topic"]),
        "difficulty": "medium" if kind == "TYT" else "hard",
        "answer": answer(raw["answer"]),
        "domain": "real",
        "assumptions": ["Soru şıksız sorulmuştur; cevap tek bir kesin değerdir."],
        "problem": {"kind": "answer_key", "option": raw["key"]},
        "worked_solution": steps,
        "source": {
            "type": "exam",
            "publisher": "MEB Ortaöğretim Genel Müdürlüğü",
            "exam": exam,
            "item": item,
            "url": url,
            "adaptation": raw.get("adaptation"),
            "rights": "public_education_material",
        },
        "review": {
            "checked_by": "otomatik denetim",  # aktarım ve çapraz denetim
            "checked_on": "2026-10-26",
            "method": "source_answer_key",
            "human_reviewed_by": None,
            "human_reviewed_on": None,
        },
    }


def collect() -> tuple[list[dict], list[str]]:
    items, skipped = [], []

    def add(qid: str, raw: dict, *args: str) -> None:
        try:
            items.append(question(qid, *args, raw=raw))
        except ValueError:
            skipped.append(f"{qid}: {raw['answer']}")

    for name, (year, exam) in ARCHIVES.items():
        data = json.loads((LOCAL / name).read_text(encoding="utf-8"))
        url = next(iter(data["source"]["files"].values()))
        transcriber = data["source"]["transcribed_by"]
        for raw in data["questions"]:
            part, number = raw["id"].split("-")
            kind = MINI_KIND.get(part, part)
            code = part if part in MINI_KIND else kind[0]
            add(
                f"MEB-{year}{code}-{number}",
                raw,
                kind,
                f"{exam} ({kind})",
                f"{part} soru {int(number)}, sayfa {raw['page']}",
                url,
                transcriber,
            )
    for path in sorted(LOCAL.glob("mebi-2026-[AT]YT[0-9][0-9].json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        deneme = path.stem.removeprefix("mebi-2026-")
        kind, number = deneme[:3], deneme[3:]
        for raw in data["questions"]:
            item = raw["id"].split("-")[1]
            add(
                f"MEB-26{kind[0]}{number}-{item}",
                raw,
                kind,
                f"MEBİ YKS Denemeleri 2026, {kind} {int(number)}. deneme",
                f"soru {int(item)}, sayfa {raw['page']}",
                MEBI_PAGE,
                data["source"]["transcribed_by"],
            )
    return items, skipped


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=MEB_DATASET)
    args = parser.parse_args(argv)
    items, skipped = collect()
    dataset = {
        "schema_version": "1.2.0",
        "dataset_id": "meb-yks",
        "version": "1.0.0",
        "split": "evaluation",
        "questions": items,
    }
    QuestionDataset.model_validate(dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(dataset, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"{len(items)} soru yazıldı: {args.output}")
    for line in skipped:
        print(f"Atlandı (cevap biçimi): {line}")


if __name__ == "__main__":
    main()
