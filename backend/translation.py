"""Gösterilecek çözüm adımlarını Türkçeye çevirir.

Hızlı model Türkçe soruyu da çoğu zaman İngilizce adımlarla çözer. Ölçülen çözüm promptu
değiştirilmez; çeviri karar verildikten sonra yapılır ve son cevaba dokunmaz.
"""

import json
import re
from functools import lru_cache

import httpx

from backend.cascade import CascadeConfig, in_english
from backend.providers.ollama import ollama_url

PROMPT = (
    "Sana bir matematik çözümünün adımları JSON dizisi olarak verilecek. Her adımı doğal ve "
    "kısa Türkçeye çevir. Sayıları, değişken adlarını, formülleri ve işlemleri aynen koru; "
    "adım ekleme, çıkarma veya düzeltme. Yalnız şu JSON nesnesini yaz: "
    '{"steps": ["..."]}.'
)


def numbers(text: str) -> list[str]:
    return sorted(re.findall(r"\d+", text))


@lru_cache(maxsize=256)
def _translate(model: str, think: bool | str, num_ctx: int, steps: tuple[str, ...]) -> list[str]:
    count = len(steps)
    array = {"type": "array", "items": {"type": "string"}, "minItems": count, "maxItems": count}
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": json.dumps(steps, ensure_ascii=False)},
        ],
        "stream": False,
        "keep_alive": "30m",
        "format": {"type": "object", "properties": {"steps": array}, "required": ["steps"]},
        "think": think,
        "options": {"temperature": 0, "seed": 0, "num_predict": 3072, "num_ctx": num_ctx},
    }
    reply = httpx.post(f"{ollama_url()}/api/chat", json=body, timeout=60)
    reply.raise_for_status()
    translated = json.loads(reply.json()["message"]["content"])["steps"]
    if len(translated) != count:
        raise ValueError("Adım sayısı değişti.")
    return translated


def turkish_steps(steps: list[str], model: str | None) -> tuple[list[str], bool]:
    """Adımlar İngilizceyse çevirisini döndürür; sayısı değişen adım özgün hâliyle kalır.

    Çeviri için o an bellekte olan (çözümü üreten) model kullanılır; hata olursa özgün metin kalır.
    """
    if not steps or not in_english(steps):
        return steps, False
    config = CascadeConfig.from_env()
    strong = model == config.stage2.model
    stage = config.stage2 if strong else config.stage1
    try:
        translated = _translate(
            stage.model, False if strong else "low", stage.num_ctx, tuple(steps)
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return steps, False
    pairs = zip(steps, translated, strict=True)
    return [new if numbers(new) == numbers(old) else old for old, new in pairs], True
