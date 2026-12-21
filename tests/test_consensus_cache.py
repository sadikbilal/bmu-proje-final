from uuid import uuid4

import backend.consensus as consensus
from backend.consensus import ConsensusSummary


def _summary(experiment_id):
    return ConsensusSummary.model_validate(
        {
            "experiment_ids": [str(experiment_id)],
            "dataset_id": "d",
            "is_mock": True,
            "models": ["m"],
            "questions": 0,
            "outcomes": {},
            "accuracy": 0.0,
            "model_accuracy": {},
            "any_correct": 0.0,
            "by_agreement": {},
            "key_disputed": [],
            "results": [],
        }
    )


def test_cached_consensus_reuses_memory_and_disk(monkeypatch, tmp_path):
    experiment_id = uuid4()
    calls = []

    def fake_run(session, ids, models=None):
        calls.append((tuple(ids), models))
        return _summary(experiment_id)

    monkeypatch.setattr(consensus, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(consensus, "_memory_cache", {})
    monkeypatch.setattr(consensus, "_cache_key", lambda session, ids, models: "k1")
    monkeypatch.setattr(consensus, "run_consensus", fake_run)

    first = consensus.cached_consensus(None, [experiment_id])
    second = consensus.cached_consensus(None, [experiment_id])
    assert first == second
    assert len(calls) == 1
    assert (tmp_path / "k1.json").exists()

    # Sunucu yeniden başlatıldığında (bellek boş) diskteki sonuç kullanılır.
    monkeypatch.setattr(consensus, "_memory_cache", {})
    third = consensus.cached_consensus(None, [experiment_id])
    assert third == first
    assert len(calls) == 1


def test_cached_consensus_recomputes_when_key_changes(monkeypatch, tmp_path):
    experiment_id = uuid4()
    keys = iter(["a", "b"])
    calls = []
    monkeypatch.setattr(consensus, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(consensus, "_memory_cache", {})
    monkeypatch.setattr(consensus, "_cache_key", lambda session, ids, models: next(keys))
    monkeypatch.setattr(
        consensus,
        "run_consensus",
        lambda session, ids, models=None: calls.append(1) or _summary(experiment_id),
    )
    consensus.cached_consensus(None, [experiment_id])
    consensus.cached_consensus(None, [experiment_id])
    assert len(calls) == 2
