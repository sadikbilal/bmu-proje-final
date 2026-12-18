"""v2 final koşusundan önce ortamın dondurulmuş protokolle uyumunu denetler (docs/FINAL_RUN.md).

Model digest'leri ön denemeyle aynı olmalı, `meb-yks` aynı içerikle yüklenmiş olmalı ve (--load ile)
her model GPU'ya tamamen sığıp 4096 bağlamla açılmalıdır. Ortam bilgisi --output dosyasına yazılır.

  uv run --locked --env-file .env python -m scripts.preflight_final --load \
      --output experiments/results/v2-final-environment.json
"""

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from backend.database import make_engine
from backend.db_models import QuestionRow
from backend.providers.ollama import model_digests, ollama_models, ollama_url
from backend.questions import MEB_DATASET

ROOT = Path(__file__).resolve().parents[1]
PILOT_RESULT = ROOT / "experiments/results/v2-pilot.json"
FINAL_MODELS = ("qwen2.5:7b", "llama3.1:8b", "qwen3:8b", "gemma3:4b", "mistral:7b")
PROTOCOL_OLLAMA_VERSION = "0.40.16"
CONTEXT_LENGTH = 4096
DATASET = ("meb-yks", "1.0.0")
# Dosyanın bu depodaki baytları; Windows'ta satır sonu dönüşümü olursa değişir (.gitattributes).
DATASET_SHA256 = "d0bf4e3752d23a1e881e4189581a187bb6017c2fd61f78d0fa5044c8495c0c5e"
RUN_COMMAND = (
    "uv run --locked --env-file .env python -m scripts.run_experiment "
    "--dataset meb-yks --temperature 0.7 --repeats 3 "
    f"--models {' '.join(FINAL_MODELS)} "
    "--output experiments/results/v2-final.json --csv experiments/results/v2-final.csv"
)


class Check(BaseModel):
    name: str
    ok: bool
    detail: str
    blocking: bool = True


class LoadedModel(BaseModel):
    size: int
    size_vram: int
    context_length: int | None


def pilot_digests(path: Path = PILOT_RESULT) -> dict[str, str]:
    digests = json.loads(path.read_text(encoding="utf-8"))["configuration"]["model_digests"]
    return {m: digests[m] for m in FINAL_MODELS}


def evaluate(
    *,
    expected_digests: dict[str, str],
    installed_digests: dict[str, str | None],
    configured_models: tuple[str, ...],
    ollama_version: str | None,
    dataset_rows: int | None,
    dataset_digests: set[str],
    file_digest: str,
    loaded: dict[str, LoadedModel] | None,
) -> list[Check]:
    checks = [
        Check(
            name="Ollama",
            ok=ollama_version is not None,
            detail=f"sürüm {ollama_version}" if ollama_version else f"{ollama_url()} yanıt yok",
        )
    ]
    if ollama_version is not None:
        checks.append(
            Check(
                name="Ollama sürümü",
                ok=ollama_version == PROTOCOL_OLLAMA_VERSION,
                detail=f"{ollama_version}, ön deneme {PROTOCOL_OLLAMA_VERSION}",
                blocking=False,
            )
        )
    for model in FINAL_MODELS:
        installed = installed_digests.get(model)
        detail = (
            "kurulu değil"
            if installed is None
            else f"{installed[:12]}… (ön deneme {expected_digests[model][:12]}…)"
        )
        checks.append(
            Check(name=f"digest {model}", ok=installed == expected_digests[model], detail=detail)
        )
    missing = [m for m in FINAL_MODELS if m not in configured_models]
    checks.append(
        Check(
            name="BMU_OLLAMA_MODELS",
            ok=not missing,
            detail=f"eksik: {', '.join(missing)}" if missing else "5 model tanımlı",
        )
    )
    checks.append(
        Check(
            name=f"{DATASET[0]} dosyası",
            ok=file_digest == DATASET_SHA256,
            detail="SHA-256 depodakiyle aynı"
            if file_digest == DATASET_SHA256
            else f"SHA-256 {file_digest[:12]}…, beklenen {DATASET_SHA256[:12]}… (satır sonu?)",
        )
    )
    if dataset_rows is None:
        checks.append(Check(name="Veritabanı", ok=False, detail="bağlantı kurulamadı"))
    else:
        checks.append(
            Check(
                name=f"{DATASET[0]} {DATASET[1]}",
                ok=dataset_rows == 996 and dataset_digests == {file_digest},
                detail=f"{dataset_rows} soru, SHA-256 "
                + (
                    "dosyayla aynı"
                    if dataset_digests == {file_digest}
                    else "farklı; `python -m scripts.seed_questions` çalıştırın"
                ),
            )
        )
    for model, info in (loaded or {}).items():
        on_gpu = info.size_vram == info.size
        context_ok = info.context_length in (None, CONTEXT_LENGTH)
        checks.append(
            Check(
                name=f"yükleme {model}",
                ok=on_gpu and context_ok,
                detail=f"{info.size_vram / 2**30:.2f}/{info.size / 2**30:.2f} GiB GPU'da, "
                f"bağlam {info.context_length or 'bildirilmedi'}"
                + ("" if context_ok else f" (beklenen {CONTEXT_LENGTH}; OLLAMA_CONTEXT_LENGTH)"),
            )
        )
    return checks


def fetch_ollama_version(base_url: str) -> str | None:
    try:
        reply = httpx.get(f"{base_url}/api/version", timeout=5)
        reply.raise_for_status()
        return reply.json()["version"]
    except (httpx.HTTPError, ValueError, KeyError):
        return None


def load_model(base_url: str, model: str) -> LoadedModel | None:
    """Modeli boş istekle belleğe alır ve /api/ps kaydını döner."""
    try:
        httpx.post(
            f"{base_url}/api/generate", json={"model": model, "keep_alive": "2m"}, timeout=300
        ).raise_for_status()
        reply = httpx.get(f"{base_url}/api/ps", timeout=5)
        reply.raise_for_status()
        for entry in reply.json()["models"]:
            if entry["name"] == model:
                return LoadedModel(
                    size=entry["size"],
                    size_vram=entry["size_vram"],
                    context_length=entry.get("context_length"),
                )
    except (httpx.HTTPError, ValueError, KeyError):
        return None
    return None


def dataset_status() -> tuple[int | None, set[str]]:
    engine = make_engine()
    try:
        with Session(engine) as session:
            digests = set(
                session.scalars(
                    select(QuestionRow.dataset_sha256)
                    .where(
                        QuestionRow.dataset_id == DATASET[0],
                        QuestionRow.dataset_version == DATASET[1],
                    )
                    .distinct()
                )
            )
            rows = session.scalar(
                select(func.count())
                .select_from(QuestionRow)
                .where(
                    QuestionRow.dataset_id == DATASET[0],
                    QuestionRow.dataset_version == DATASET[1],
                )
            )
        return rows, digests
    except OperationalError:
        return None, set()
    finally:
        engine.dispose()


def gpu_info() -> list[str]:
    if shutil.which("nvidia-smi") is None:
        return []
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
        capture_output=True,
        text=True,
        check=False,
    )
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="v2 final koşusu ön denetimi")
    parser.add_argument("--load", action="store_true", help="Modelleri yükleyip GPU'yu ölç")
    parser.add_argument("--output", type=Path, help="Ortam kaydının yazılacağı JSON dosyası")
    args = parser.parse_args(argv)
    base_url = ollama_url()
    version = fetch_ollama_version(base_url)
    installed = model_digests(list(FINAL_MODELS), base_url)
    rows, digests = dataset_status()
    loaded = None
    if args.load and version is not None:
        loaded = {m: info for m in FINAL_MODELS if (info := load_model(base_url, m))}
    checks = evaluate(
        expected_digests=pilot_digests(),
        installed_digests=installed,
        configured_models=ollama_models(),
        ollama_version=version,
        dataset_rows=rows,
        dataset_digests=digests,
        file_digest=hashlib.sha256(MEB_DATASET.read_bytes()).hexdigest(),
        loaded=loaded,
    )
    if args.load and version is not None:
        checks += [
            Check(name=f"yükleme {m}", ok=False, detail="yüklenemedi")
            for m in FINAL_MODELS
            if m not in (loaded or {})
        ]
    gpus = gpu_info()
    for check in checks:
        mark = "TAMAM" if check.ok else ("HATA " if check.blocking else "UYARI")
        print(f"[{mark}] {check.name}: {check.detail}")
    print(f"GPU: {'; '.join(gpus) or 'nvidia-smi bulunamadı'}")
    failed = [c for c in checks if c.blocking and not c.ok]
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "checked_at": datetime.now(UTC).isoformat(),
            "platform": platform.platform(),
            "gpus": gpus,
            "ollama_url": base_url,
            "ollama_version": version,
            "model_digests": installed,
            "loaded_models": {m: i.model_dump() for m, i in (loaded or {}).items()},
            "checks": [c.model_dump() for c in checks],
            "ready": not failed,
        }
        args.output.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"Ortam kaydı yazıldı: {args.output}")
    if failed:
        print(f"\n{len(failed)} denetim başarısız; koşu başlatılmamalı.", file=sys.stderr)
        raise SystemExit(1)
    print(f"\nHazır. Koşu komutu:\n  {RUN_COMMAND}")


if __name__ == "__main__":
    main()
