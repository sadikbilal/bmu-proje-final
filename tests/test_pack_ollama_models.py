import json
from pathlib import Path

import pytest

from scripts.pack_ollama_models import manifest_path, model_files


def install(root: Path, model: str, digests: list[str]) -> None:
    manifest = root / manifest_path(model)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    config, *layers = [{"digest": f"sha256:{d}"} for d in digests]
    manifest.write_text(json.dumps({"config": config, "layers": layers}))
    for d in digests:
        blob = root / "blobs" / f"sha256-{d}"
        blob.parent.mkdir(parents=True, exist_ok=True)
        blob.write_bytes(d.encode())


def test_manifest_path_for_library_and_namespaced_models():
    assert manifest_path("qwen2.5:7b") == Path("manifests/registry.ollama.ai/library/qwen2.5/7b")
    assert manifest_path("bazobehram/turkish-gemma-9b-t1") == Path(
        "manifests/registry.ollama.ai/bazobehram/turkish-gemma-9b-t1/latest"
    )


def test_model_files_lists_manifests_and_shared_blobs_once(tmp_path):
    install(tmp_path, "a:1", ["c1", "w1", "shared"])
    install(tmp_path, "b:2", ["c2", "shared"])
    files = model_files(tmp_path, ["a:1", "b:2"])
    assert [f.as_posix() for f in files] == [
        "manifests/registry.ollama.ai/library/a/1",
        "blobs/sha256-c1",
        "blobs/sha256-w1",
        "blobs/sha256-shared",
        "manifests/registry.ollama.ai/library/b/2",
        "blobs/sha256-c2",
    ]


def test_missing_model_or_blob_is_reported(tmp_path):
    with pytest.raises(SystemExit, match="kurulu değil"):
        model_files(tmp_path, ["yok:1"])
    install(tmp_path, "a:1", ["c1", "w1"])
    (tmp_path / "blobs/sha256-w1").unlink()
    with pytest.raises(SystemExit, match="eksik blob"):
        model_files(tmp_path, ["a:1"])
