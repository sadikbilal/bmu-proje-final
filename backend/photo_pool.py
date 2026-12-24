"""Yalnız bu bilgisayarda duran fotoğraflı soru havuzu (`scripts/build_photo_pool.py`).

Soruların hakları ÖSYM ve MEB'e ait olduğundan görseller depoda değildir; klasör yoksa havuz
boştur ve arayüz bu bölümü göstermez.
"""

import json
import os
from pathlib import Path

DEFAULT_FOLDER = Path(__file__).resolve().parents[1] / "data" / "local" / "ogm" / "soru"


def folder() -> Path:
    return Path(os.environ.get("BMU_PHOTO_POOL") or DEFAULT_FOLDER)


def load() -> list[dict]:
    try:
        return json.loads((folder() / "havuz.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []


def image_path(question_id: str) -> Path | None:
    """Yalnız havuzda kayıtlı bir kimlik dosya yoluna çevrilir."""
    if not any(q["id"] == question_id for q in load()):
        return None
    path = folder() / "img" / f"{question_id}.png"
    return path if path.is_file() else None
