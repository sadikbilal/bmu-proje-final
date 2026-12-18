from scripts.preflight_final import (
    CONTEXT_LENGTH,
    DATASET_SHA256,
    FINAL_MODELS,
    PROTOCOL_OLLAMA_VERSION,
    LoadedModel,
    evaluate,
    pilot_digests,
)

EXPECTED = pilot_digests()
GIB = 2**30


def run(**overrides):
    arguments = {
        "expected_digests": EXPECTED,
        "installed_digests": dict(EXPECTED),
        "configured_models": FINAL_MODELS,
        "ollama_version": PROTOCOL_OLLAMA_VERSION,
        "dataset_rows": 996,
        "dataset_digests": {DATASET_SHA256},
        "file_digest": DATASET_SHA256,
        "loaded": {
            m: LoadedModel(size=5 * GIB, size_vram=5 * GIB, context_length=CONTEXT_LENGTH)
            for m in FINAL_MODELS
        },
    } | overrides
    return {c.name: c for c in evaluate(**arguments)}


def blocking_failures(checks):
    return sorted(name for name, c in checks.items() if c.blocking and not c.ok)


def test_pilot_record_has_digest_for_every_final_model():
    assert set(EXPECTED) == set(FINAL_MODELS)
    assert all(len(d) == 64 for d in EXPECTED.values())


def test_matching_environment_passes():
    checks = run()
    assert blocking_failures(checks) == []
    assert all(c.ok for c in checks.values())


def test_changed_or_missing_digest_blocks():
    installed = dict(EXPECTED) | {"qwen3:8b": "0" * 64, "mistral:7b": None}
    checks = run(installed_digests=installed)
    assert blocking_failures(checks) == ["digest mistral:7b", "digest qwen3:8b"]
    assert checks["digest mistral:7b"].detail == "kurulu değil"


def test_other_ollama_version_only_warns():
    checks = run(ollama_version="0.50.0")
    assert not checks["Ollama sürümü"].ok
    assert not checks["Ollama sürümü"].blocking
    assert blocking_failures(checks) == []


def test_unreachable_ollama_blocks():
    checks = run(ollama_version=None, installed_digests={}, loaded=None)
    assert "Ollama" in blocking_failures(checks)
    assert "Ollama sürümü" not in checks


def test_dataset_must_match_file_and_size():
    assert blocking_failures(run(dataset_digests={"eski"})) == ["meb-yks 1.0.0"]
    assert blocking_failures(run(dataset_rows=0, dataset_digests=set())) == ["meb-yks 1.0.0"]
    assert blocking_failures(run(dataset_rows=None)) == ["Veritabanı"]


def test_converted_line_endings_change_dataset_digest():
    checks = run(file_digest="f" * 64, dataset_digests={"f" * 64})
    assert blocking_failures(checks) == ["meb-yks dosyası"]
    assert "satır sonu" in checks["meb-yks dosyası"].detail


def test_models_missing_from_configuration_block():
    checks = run(configured_models=("qwen2.5:7b",))
    assert blocking_failures(checks) == ["BMU_OLLAMA_MODELS"]


def test_partial_gpu_offload_and_other_context_block():
    loaded = {
        "qwen2.5:7b": LoadedModel(size=5 * GIB, size_vram=4 * GIB, context_length=4096),
        "gemma3:4b": LoadedModel(size=3 * GIB, size_vram=3 * GIB, context_length=32768),
        "qwen3:8b": LoadedModel(size=5 * GIB, size_vram=5 * GIB, context_length=None),
    }
    checks = run(loaded=loaded)
    assert blocking_failures(checks) == ["yükleme gemma3:4b", "yükleme qwen2.5:7b"]
    assert "OLLAMA_CONTEXT_LENGTH" in checks["yükleme gemma3:4b"].detail
    assert checks["yükleme qwen3:8b"].ok
