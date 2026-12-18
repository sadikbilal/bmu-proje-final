"""Keşifsel çözücü denemesi: model, düşünme modu, token bütçesi ve paralellik karşılaştırması.

Dondurulmuş v2 protokolünün kod yoluna dokunmaz; veritabanı kullanmaz. Her deneme JSONL
satırı olarak yazılır, yarıda kalan koşu aynı çıktı dosyasıyla sürdürülür. Sorular
`data/meb-yks/splits-v1.json` bölümlerinden seçilir (ayar yalnız dev/tune bölümlerinde).

    uv run --locked python -m scripts.explore_solver --model qwen3:8b --think on \
        --split tune20 --workers 4 --out experiments/explore/qwen3-think.jsonl
"""

import argparse
import json
import statistics
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from time import perf_counter

import httpx

from backend.providers import question_input
from backend.providers.models import GenerationSettings, ProviderRequest
from backend.providers.ollama import RESPONSE_FORMATS, ollama_url, token_usage
from backend.providers.parsing import parse_solution
from backend.providers.prompts import CURRENT_PROMPT, build_messages
from backend.questions import Question, load_dataset
from backend.verification import verify_question

DATASET = Path("data/meb-yks/v1.0.0.json")
SPLITS = Path("data/meb-yks/splits-v1.json")
THINK_VALUES = {"off": False, "on": True, "low": "low", "medium": "medium", "high": "high"}


def select_questions(split: str, limit: int | None, only: set[str] | None = None) -> list[Question]:
    ids = json.loads(SPLITS.read_text(encoding="utf-8"))["splits"][split]
    if only is not None:
        ids = [i for i in ids if i in only]
    by_id = {q.id: q for q in load_dataset(DATASET).questions}
    chosen = [by_id[i] for i in ids]
    return chosen[:limit] if limit else chosen


def request_body(args: argparse.Namespace, question: Question, seed: int) -> dict:
    request = ProviderRequest(
        question=question_input(question),
        model_id=args.model,
        prompt_version=args.prompt,
        settings=GenerationSettings(
            temperature=args.temperature, seed=seed, max_output_tokens=args.num_predict
        ),
    )
    body = {
        "model": args.model,
        "messages": build_messages(request),
        "stream": False,
        "keep_alive": "30m",
        "options": {
            "temperature": args.temperature,
            "seed": seed,
            "num_predict": args.num_predict,
            "num_ctx": args.num_ctx,
        },
    }
    if not args.no_format:
        body["format"] = RESPONSE_FORMATS[args.prompt]
    if args.think is not None:
        body["think"] = THINK_VALUES[args.think]
    return body


def run_one(client: httpx.Client, args: argparse.Namespace, question: Question, seed: int) -> dict:
    record = {"question_id": question.id, "seed": seed, "model": args.model, "think": args.think}
    started = perf_counter()
    try:
        body = request_body(args, question, seed)
        reply = client.post(f"{ollama_url()}/api/chat", json=body, timeout=args.timeout)
        reply.raise_for_status()
        data = reply.json()
    except httpx.TimeoutException:
        return record | {"outcome": "timeout", "elapsed_s": perf_counter() - started}
    except (httpx.HTTPError, ValueError) as exc:
        return record | {
            "outcome": "provider_error",
            "error": str(exc)[:200],
            "elapsed_s": perf_counter() - started,
        }
    elapsed = perf_counter() - started
    message = data.get("message", {})
    raw, thinking = message.get("content", ""), message.get("thinking") or ""
    usage = token_usage(data)
    record |= {
        "elapsed_s": elapsed,
        "output_tokens": usage.output_tokens if usage else None,
        "input_tokens": usage.input_tokens if usage else None,
        "done_reason": data.get("done_reason"),
        "thinking_chars": len(thinking),
        "raw": raw,
    }
    if data.get("done_reason") == "length":
        return record | {"outcome": "invalid_response", "error": "truncated"}
    try:
        solution = parse_solution(raw)
    except ValueError:
        return record | {"outcome": "invalid_response", "error": "malformed_json"}
    verification = verify_question(question, solution.final_answer)
    return record | {
        "outcome": verification.status,
        "final_answer": solution.final_answer,
        "reason": verification.reason,
    }


def summarize(rows: list[dict], wall_s: float | None = None) -> str:
    n = len(rows)
    if not n:
        return "Kayıt yok."
    count = {o: sum(r["outcome"] == o for r in rows) for o in {r["outcome"] for r in rows}}
    times = [r["elapsed_s"] for r in rows]
    tokens = [r["output_tokens"] for r in rows if r.get("output_tokens")]
    lines = [
        f"{n} deneme · doğru {count.get('correct', 0)} ({count.get('correct', 0) / n:.1%})",
        "sonuçlar: " + ", ".join(f"{k} {v}" for k, v in sorted(count.items())),
        f"süre/deneme: medyan {statistics.median(times):.1f} sn, en uzun {max(times):.1f} sn",
    ]
    if tokens:
        lines.append(f"çıktı token: medyan {statistics.median(tokens):.0f}, en çok {max(tokens)}")
    if wall_s:
        lines.append(f"duvar saati: {wall_s:.0f} sn · {n / wall_s * 3600:.0f} deneme/saat")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True)
    parser.add_argument("--think", choices=sorted(THINK_VALUES), default=None)
    parser.add_argument("--split", default="tune20")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--seeds", type=int, default=1, help="soru başına örnek sayısı")
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--num-predict", type=int, default=4096)
    parser.add_argument("--num-ctx", type=int, default=8192)
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--prompt", default=CURRENT_PROMPT, choices=sorted(RESPONSE_FORMATS))
    parser.add_argument("--no-format", action="store_true", help="JSON şeması kısıtı olmadan")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--summary-only", action="store_true")
    parser.add_argument("--ids-file", type=Path, help="yalnız bu dosyadaki soru kimlikleri")
    args = parser.parse_args()

    done: list[dict] = []
    if args.out.exists():
        done = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines()]
    if args.summary_only:
        print(summarize(done))
        return
    only = None
    if args.ids_file:
        only = set(args.ids_file.read_text(encoding="utf-8").split())
    finished = {(r["question_id"], r["seed"]) for r in done}
    jobs = [
        (q, seed)
        for q in select_questions(args.split, args.limit, only)
        for seed in range(args.seeds)
        if (q.id, seed) not in finished
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    lock, new_rows = threading.Lock(), []
    started = perf_counter()
    with (
        httpx.Client() as client,
        ThreadPoolExecutor(args.workers) as pool,
        args.out.open("a", encoding="utf-8") as out,
    ):
        futures = [pool.submit(run_one, client, args, q, seed) for q, seed in jobs]
        for i, future in enumerate(as_completed(futures), 1):
            row = future.result()
            with lock:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                new_rows.append(row)
            print(
                f"[{i}/{len(jobs)}] {row['question_id']} s{row['seed']} {row['outcome']} "
                f"{row.get('final_answer', '')!s:.30} · {row['elapsed_s']:.1f} sn "
                f"· {row.get('output_tokens')} tok",
                flush=True,
            )
    print(summarize(new_rows, perf_counter() - started) if new_rows else "Yeni deneme yok.")
    if done:
        print("\nToplam:\n" + summarize(done + new_rows))


if __name__ == "__main__":
    main()
