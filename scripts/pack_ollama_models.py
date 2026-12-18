"""Seçilen Ollama modellerini manifest ve blob dosyalarıyla tek tar arşivine koyar.

Final koşusu başka makinede yapılır; `ollama pull` etiketin güncel sürümünü indirebileceği için
ön denemedeki digest'ler bu arşivle birebir taşınır. Hedefte `~/.ollama/models` içine açılır:

  uv run --locked python -m scripts.pack_ollama_models --output /media/usb/bmu-modeller.tar
  tar -xf bmu-modeller.tar -C ~/.ollama/models
"""

import argparse
import json
import os
import tarfile
from pathlib import Path

from scripts.preflight_final import FINAL_MODELS

REGISTRY = "registry.ollama.ai"


def models_dir() -> Path:
    configured = os.environ.get("OLLAMA_MODELS")
    return Path(configured) if configured else Path.home() / ".ollama/models"


def manifest_path(model: str) -> Path:
    """`qwen2.5:7b` → manifests/registry.ollama.ai/library/qwen2.5/7b"""
    name, _, tag = model.partition(":")
    namespace, _, repository = name.rpartition("/")
    return Path("manifests", REGISTRY, namespace or "library", repository, tag or "latest")


def model_files(root: Path, models: list[str]) -> list[Path]:
    """Arşive girecek göreli yollar; eksik dosya varsa hangi modelin bozuk olduğu söylenir."""
    files: list[Path] = []
    for model in models:
        manifest = manifest_path(model)
        if not (root / manifest).is_file():
            raise SystemExit(f"{model} kurulu değil: {root / manifest}")
        data = json.loads((root / manifest).read_text())
        layers = [data["config"], *data["layers"]]
        blobs = [Path("blobs", layer["digest"].replace(":", "-")) for layer in layers]
        absent = [b for b in blobs if not (root / b).is_file()]
        if absent:
            raise SystemExit(f"{model} için eksik blob: {', '.join(map(str, absent))}")
        files += [manifest, *blobs]
    return list(dict.fromkeys(files))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, required=True, help=".tar dosyası")
    parser.add_argument("--models", nargs="+", default=list(FINAL_MODELS))
    args = parser.parse_args(argv)
    root = models_dir()
    files = model_files(root, args.models)
    total = sum((root / f).stat().st_size for f in files)
    print(f"{len(args.models)} model, {len(files)} dosya, {total / 2**30:.1f} GiB → {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # GGUF ağırlıkları sıkışmaz; sıkıştırmasız tar hem hızlı hem her platformda açılır.
    with tarfile.open(args.output, "w") as archive:
        for relative in files:
            archive.add(root / relative, arcname=relative.as_posix())
    print("Hedefte: tar -xf <arşiv> -C ~/.ollama/models (Windows: %USERPROFILE%\\.ollama\\models)")


if __name__ == "__main__":
    main()
