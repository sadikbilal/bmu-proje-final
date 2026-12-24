"""Fotoğraflı soru çözücünün ölçümü (docs/PROTOCOL_PHOTO.md).

Klasörde `sorular.json` (id → {"cevap": "A"}), `bolumler.json` (bölüm → id listesi) ve
`img/<id>.png` bulunmalıdır. Soru görselleri telif nedeniyle depoya girmez.

    uv run python -m scripts.evaluate_photo --folder data/local/ogm/soru --part final2026 \
        --output experiments/results/photo-2026.jsonl

Yarıda kesilen koşu aynı komutla kaldığı yerden devam eder.
"""

import argparse
import base64
import json
from pathlib import Path
from time import perf_counter

from backend import cascade, photo
from backend.options import text_options
from backend.providers.models import QuestionInput


def solve(image: str) -> dict:
    """Sitenin izlediği yol: oku, şekil yoksa metinden, varsa (veya cevap çıkmazsa) fotoğraftan."""
    started = perf_counter()
    try:
        reading = photo.read_photo(image)
    except photo.PhotoError:
        reading = None
    row: dict = {"read_s": round(perf_counter() - started, 1)}
    if reading is not None and not reading.sekil.strip():
        question = QuestionInput(
            id="CUSTOM-001",
            text=reading.as_text(),
            domain="real",
            assumptions=("Reel sayılar",),
        )
        result = cascade.solve(question)
        row |= {
            "route": "metin",
            "answer": result.final_answer,
            "level": "güçlü model" if result.escalated else "oybirliği",
            "attempts": [a.final_answer for a in result.stage1],
        }
    if row.get("answer") is None:
        options = text_options(reading.as_text()) if reading else None
        solved = photo.solve_photo(image, options=options)
        row |= {
            "route": "fotoğraf",
            "answer": solved.answer,
            "level": solved.level,
            "attempts": [a.answer for a in solved.attempts],
            "out_of_time": [a.out_of_time for a in solved.attempts],
            "status": [a.status for a in solved.attempts],
        }
    return row | {"elapsed_s": round(perf_counter() - started, 1)}


def summarize(rows: list[dict]) -> str:
    def score(group: list[dict]) -> str:
        return f"{sum(r['correct'] for r in group)}/{len(group)}"

    lines = [f"Toplam: {score(rows)}"]
    for key in ("route", "level"):
        for value in sorted({r[key] for r in rows}):
            lines.append(f"  {key} = {value}: {score([r for r in rows if r[key] == value])}")
    times = sorted(r["elapsed_s"] for r in rows)
    lines.append(f"Ortanca süre: {times[len(times) // 2]:.0f} sn, en uzun {times[-1]:.0f} sn")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--part", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    keys = json.loads((args.folder / "sorular.json").read_text(encoding="utf-8"))
    ids = json.loads((args.folder / "bolumler.json").read_text(encoding="utf-8"))[args.part]
    rows = []
    if args.output.exists():
        rows = [json.loads(line) for line in args.output.read_text(encoding="utf-8").splitlines()]
    done = {r["id"] for r in rows}
    for question_id in ids:
        if question_id in done:
            continue
        raw = (args.folder / "img" / f"{question_id}.png").read_bytes()
        row = {"id": question_id, "key": keys[question_id]["cevap"]}
        row |= solve(photo.normalize_image(base64.b64encode(raw).decode("ascii")))
        row["correct"] = row["answer"] == row["key"]
        rows.append(row)
        with args.output.open("a", encoding="utf-8") as output:
            output.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(
            question_id,
            row["key"],
            row["answer"],
            "+" if row["correct"] else "-",
            row["route"],
            row["level"],
            row["elapsed_s"],
            flush=True,
        )
    print(summarize(rows))


if __name__ == "__main__":
    main()
