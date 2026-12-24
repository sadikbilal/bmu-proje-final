import json
from pathlib import Path

ARCHIVE = Path("web/arsiv")


def read(name: str):
    return json.loads((ARCHIVE / f"{name}.json").read_text(encoding="utf-8"))


def correct(name: str) -> dict[str, tuple[int, int]]:
    return {
        m["model_id"]: (m["outcomes"]["correct"], m["attempts"])
        for m in read(name)["ozet"]["models"]
    }


def test_archive_matches_the_reported_results():
    assert correct("v3") == {"Akıllı Çözücü": (287, 294)}
    assert correct("foto-2026") == {"Akıllı Çözücü": (70, 79)}
    assert correct("foto-2025") == {"Akıllı Çözücü": (72, 80)}
    assert correct("faz1") == {"qwen2.5:7b": (235, 270), "llama3.1:8b": (189, 270)}


def test_every_listed_experiment_is_consistent_with_its_attempts():
    for info in read("liste"):
        data = read(info["id"])
        for model in data["ozet"]["models"]:
            rows = [r for r in data["denemeler"] if r["model_id"] == model["model_id"]]
            assert len(rows) == model["attempts"]
            assert sum(r["outcome"] == "correct" for r in rows) == model["outcomes"]["correct"]
        assert len({r["attempt_id"] for r in data["denemeler"]}) == len(data["denemeler"])
