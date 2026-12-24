import json

import pytest
from fastapi.testclient import TestClient

from backend.main import app

QUESTION = {
    "id": "C-T2026-001",
    "source": "yks",
    "exam": "TYT",
    "year": 2026,
    "trial": None,
    "number": 1,
    "has_figure": True,
    "answer": "B",
    "text": "x kaçtır?",
}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("BMU_PHOTO_POOL", str(tmp_path))
    with TestClient(app) as test_client:
        yield test_client


def test_pool_is_empty_without_local_files(client):
    assert client.get("/photo/pool").json() == []
    assert client.get("/photo/pool/C-T2026-001.png").status_code == 404


def test_pool_lists_questions_and_serves_their_images(client, tmp_path):
    (tmp_path / "img").mkdir()
    (tmp_path / "img" / "C-T2026-001.png").write_bytes(b"png")
    (tmp_path / "img" / "gizli.png").write_bytes(b"png")
    (tmp_path / "havuz.json").write_text(json.dumps([QUESTION]), encoding="utf-8")
    assert client.get("/photo/pool").json() == [QUESTION]
    image = client.get("/photo/pool/C-T2026-001.png")
    assert (image.status_code, image.headers["content-type"]) == (200, "image/png")
    # Havuzda olmayan dosya, klasörde bulunsa da verilmez.
    assert client.get("/photo/pool/gizli.png").status_code == 404
