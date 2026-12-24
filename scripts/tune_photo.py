"""Şekilli sorularda düşünme bütçesinin etkisini ölçer.

    uv run --locked python -m scripts.tune_photo --folder data/local/ogm/soru --part ayar2 \
        --output data/local/ogm/soru/butce-ayar2.jsonl --seeds 0 1 --limit 40

Her çözüm uzun bütçeyle bir kez üretilir; aynı düşünme daha kısa bütçelerde kesilseydi notlardan
çıkacak cevap da sorulur. Böylece bütçeler aynı çözümler üzerinde karşılaştırılır.
"""

import argparse
import base64
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

import httpx

from backend import live, photo

CUTS = (5000, 9000)


def from_notes(client: httpx.Client, config: photo.PhotoConfig, image: str, notes: str) -> str:
    if len(notes) > photo.NOTES_HEAD + photo.NOTES_TAIL:
        notes = f"{notes[: photo.NOTES_HEAD]}\n[...]\n{notes[-photo.NOTES_TAIL :]}"
    body = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": photo.SOLVE_PROMPT},
            {
                "role": "user",
                "content": f"Solve the question in the photo.\n\n{photo.NOTES_PROMPT}{notes}",
                "images": [image],
            },
        ],
        "stream": False,
        "keep_alive": "30m",
        "think": False,
        "format": photo._solution_schema(220, 5),
        "options": {"temperature": 0.2, "num_predict": 1500, "num_ctx": config.num_ctx},
    }
    reply = client.post(f"{photo.ollama_url()}/api/chat", json=body, timeout=config.timeout)
    reply.raise_for_status()
    try:
        solution = json.loads(reply.json()["message"]["content"])
        return solution["choice"] or solution["result"]
    except (ValueError, KeyError):
        return ""


def run(client: httpx.Client, config: photo.PhotoConfig, image: str, seed: int) -> dict:
    started = perf_counter()
    track = live.LiveSession().track(config.model)
    pieces: list[str] = []
    add = track.add

    def record(thought: str, text: str) -> None:
        if thought:
            pieces.append(thought)
        add(thought, text)

    track.add = record
    attempt = photo._attempt(client, config, image, None, seed, track)
    row = {
        "seed": seed,
        "answer": attempt.answer,
        "status": attempt.status,
        "out_of_time": attempt.out_of_time,
        "thinking": len(pieces),
        "elapsed_s": round(perf_counter() - started, 1),
    }
    for cut in CUTS:
        early = len(pieces) <= cut
        row[f"cut{cut}"] = (
            attempt.answer
            if early
            else from_notes(client, config, image, "".join(pieces[:cut])) or None
        )
    return row


def vote(runs: list[dict], cut: int) -> str | None:
    """`photo.solve_photo` kuralı: ilk ikisi aynıysa biter, değilse üçüncüyle oylanır."""
    answers = [r[f"cut{cut}"] for r in runs]
    for size in (2, 3):
        answer, votes = photo.tally(answers[:size])
        if votes >= 2:
            return answer
    given = [r for r in runs if r[f"cut{cut}"]]
    return min(given, key=lambda r: r["thinking"] >= cut)[f"cut{cut}"] if given else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--part", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 1])
    parser.add_argument("--budget", type=int, default=14000)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--ids", nargs="+", help="yalnız bu sorular (--part içinden)")
    parser.add_argument("--vote", action="store_true", help="ilk ikisi ayrışırsa üçüncüyü üret")
    args = parser.parse_args()
    keys = json.loads((args.folder / "sorular.json").read_text(encoding="utf-8"))
    ids = json.loads((args.folder / "bolumler.json").read_text(encoding="utf-8"))[args.part]
    if args.ids:
        ids = [i for i in ids if i in args.ids]
    done = set()
    if args.output.exists():
        done = {json.loads(x)["id"] for x in args.output.read_text(encoding="utf-8").splitlines()}
    config = photo.PhotoConfig(
        photo.reader_model(),
        budget=args.budget,
        num_predict=args.budget + 3000,
        num_ctx=20480,
        timeout=1200,
    )
    with httpx.Client() as client, ThreadPoolExecutor(2) as pool:
        for question_id in ids[: args.limit]:
            if question_id in done:
                continue
            raw = (args.folder / "img" / f"{question_id}.png").read_bytes()
            image = photo.normalize_image(base64.b64encode(raw).decode("ascii"))
            jobs = [pool.submit(run, client, config, image, seed) for seed in args.seeds]
            runs = [j.result() for j in jobs]
            cuts = [f"cut{c}" for c in CUTS]
            if args.vote and any(not runs[0][c] or runs[0][c] != runs[1][c] for c in cuts):
                runs.append(run(client, config, image, 2))
            row = {"id": question_id, "key": keys[question_id]["cevap"], "runs": runs}
            if args.vote:
                row["votes"] = {str(c): vote(runs, c) for c in CUTS}
            with args.output.open("a", encoding="utf-8") as output:
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(
                question_id,
                row["key"],
                row.get("votes", ""),
                [
                    (r["cut5000"], r["cut9000"], r["answer"], r["thinking"], r["elapsed_s"])
                    for r in row["runs"]
                ],
                flush=True,
            )


if __name__ == "__main__":
    main()
