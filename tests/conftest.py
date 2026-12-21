import pytest

import backend.consensus as consensus


@pytest.fixture(autouse=True)
def isolated_consensus_cache(monkeypatch, tmp_path):
    """Oylama önbelleği testlerde depodaki `artifacts/` yerine geçici klasöre yazılır."""
    monkeypatch.setattr(consensus, "CACHE_DIR", tmp_path / "consensus-cache")
    monkeypatch.setattr(consensus, "_memory_cache", {})
