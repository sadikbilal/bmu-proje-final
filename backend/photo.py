"""Fotoğraftaki soruyu okur ve çözer.

Çözümde model doğrudan resme bakar: şekil yazıya dökülüp metinden çözüldüğünde bilgi kayboluyordu.
Aynı soru bağımsız olarak çözülür, cevaplar oylanır; karar cevap anahtarı kullanmaz.
Görüntü yalnız yerel Ollama'ya gider; diske veya veritabanına yazılmaz.
"""

import base64
import io
import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any, Literal

import httpx
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

from backend import live
from backend.cascade import decide
from backend.options import LETTERS, choose_option
from backend.providers.ollama import ollama_url
from backend.verification import verify_answer
from backend.verification.models import VerificationRequest

MAX_SIDE = 1600
NUM_CTX = 20480  # okuma ve çözüm aynı bağlamı kullanır; yoksa model yeniden yüklenir
MAX_PIXELS = 50_000_000
READ_PROMPT = (
    "Bir sınav sorusunun fotoğrafı veriliyor. Soruyu ÇÖZME; resmi göremeyen birinin soruyu "
    "çözebilmesi için yazıya dök. Yalnız şu JSON nesnesini yaz: "
    '{"soru": "...", "sekil": "...", "siklar": ["A) ...", ...]}.\n'
    "- soru: Soru metninin tamamı, kelimesi kelimesine. Kesirleri (a)/(b), üsleri a^b, kökleri "
    "sqrt(...) biçiminde yaz. Şıkları buraya yazma.\n"
    "- sekil: Şekil, tablo ya da grafikteki bütün bilgi. Geometride: köşe adları ve birbirine "
    "göre konumları (sol alt, sağ üst...), hangi noktanın hangi doğru parçası üzerinde olduğu, "
    "hangi parçaların çizili olduğu, yazılı uzunluk ve açılar, dik açı ve eşitlik işaretleri. "
    "Tabloda: satır satır bütün hücreler. Grafikte: eksenler, noktalar, doğruların geçtiği "
    "yerler, düz/kesikli çizgi, taralı bölge. Cisimlerde: birim küplerin satır satır yerleri ve "
    "yükseklikleri. Emin olmadığın ayrıntı uydurma. Şekil yoksa boş bırak.\n"
    "- siklar: Şıklar, harfleriyle; yoksa boş liste."
)


class PhotoError(ValueError):
    """Görüntü çözülemedi veya okunamadı."""


class Reading(BaseModel):
    soru: str
    sekil: str = ""
    siklar: list[str] = Field(default_factory=list)

    def as_text(self) -> str:
        parts = [self.soru.strip()]
        if self.sekil.strip():
            parts.append(f"Şekil: {self.sekil.strip()}")
        if self.siklar:
            parts.append("\n".join(s.strip() for s in self.siklar))
        return "\n\n".join(p for p in parts if p)


def normalize_image(data: str) -> str:
    """Fotoğrafı yönüne göre döndürür, küçültür ve meta verisiz JPEG'e çevirir."""
    raw = data.split(",", 1)[1] if data.startswith("data:") and "," in data else data
    try:
        image = Image.open(io.BytesIO(base64.b64decode(raw, validate=True)))
        if image.width * image.height > MAX_PIXELS:
            raise PhotoError("Fotoğraf çok büyük.")
        image = ImageOps.exif_transpose(image)
        if image.mode in ("RGBA", "LA", "P"):
            image = image.convert("RGBA")
            background = Image.new("RGBA", image.size, "white")
            image = Image.alpha_composite(background, image)
        image = image.convert("RGB")
    except PhotoError:
        raise
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        raise PhotoError("Bu dosya bir fotoğraf olarak açılamadı.") from exc
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    output = io.BytesIO()
    image.save(output, "JPEG", quality=92)
    return base64.b64encode(output.getvalue()).decode("ascii")


def reader_model() -> str:
    return os.environ.get("BMU_PHOTO_MODEL", "qwen3.6-gorsel:35b")


def read_photo(image: str) -> Reading:
    """Hazırlanmış görüntüyü yazıya döker; sonuç kullanıcı tarafından düzeltilebilir."""
    schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "soru": {"type": "string"},
            "sekil": {"type": "string"},
            "siklar": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        },
        "required": ["soru", "sekil", "siklar"],
    }
    body = {
        "model": reader_model(),
        "messages": [
            {"role": "system", "content": READ_PROMPT},
            {"role": "user", "content": "Soruyu yazıya dök.", "images": [image]},
        ],
        "stream": False,
        "keep_alive": "10m",
        "format": schema,
        "think": False,
        "options": {"temperature": 0, "seed": 0, "num_predict": 3072, "num_ctx": NUM_CTX},
    }
    session = live.current.get()
    track = session.track(reader_model()) if session else None
    try:
        with httpx.Client() as client:
            url = f"{ollama_url()}/api/chat"
            if track is None:
                reply = client.post(url, json=body, timeout=180)
            else:
                reply = live.stream_chat(client, url, body, 180, track)
        reply.raise_for_status()
        reading = Reading.model_validate(json.loads(reply.json()["message"]["content"]))
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise PhotoError("Görsel model fotoğrafı okuyamadı.") from exc
    finally:
        if track is not None:
            track.finish(None)
    if not reading.soru.strip():
        raise PhotoError("Fotoğrafta soru bulunamadı.")
    return reading


SOLVE_PROMPT = (
    "You are solving a Turkish university entrance exam (YKS) mathematics question from a photo. "
    "The question text and the figure are both in the photo.\n"
    "First list what is written and what the figure shows (labels, lengths, angles, equal marks, "
    "right angles, which point lies on which segment, table cells, axis values). Then solve step "
    "by step in English, check the result against the figure and the options, and stop as soon as "
    "the result is confirmed. Do not repeat the same check twice. If a detail of the figure is "
    "ambiguous, choose the reading that makes the question consistent with exactly one option.\n"
    'Reply only with this JSON object: {"steps": ["..."], "result": "...", "choice": "A"}.\n'
    "- steps: at most 8 short steps, written in Turkish.\n"
    "- result: the final value only, without units, e.g. 12, 3/4, 2*sqrt(3).\n"
    "- choice: the letter of the correct option (A, B, C, D or E); empty if the question has no "
    "options."
)
NOTES_PROMPT = (
    "Your working notes on this question are below. You have used your thinking time; do not start "
    "over. Take the answer your notes support best. If the notes contain a consistent result that "
    "matches an option, choose it.\n\nNOTES:\n"
)
NOTES_HEAD, NOTES_TAIL = 5000, 11000
Level = Literal["anlaştı", "çoğunluk", "ayrıştı"]


def _solution_schema(step_length: int | None = None, steps: int = 10) -> dict[str, Any]:
    step: dict[str, Any] = {"type": "string"}
    if step_length:
        step["maxLength"] = step_length
    return {
        "type": "object",
        "properties": {
            "steps": {"type": "array", "items": step, "maxItems": steps},
            "result": {"type": "string", "maxLength": 80},
            "choice": {"type": "string", "enum": [*LETTERS, ""]},
        },
        "required": ["steps", "result", "choice"],
    }


@dataclass(frozen=True)
class PhotoConfig:
    model: str
    budget: int = 9000  # cevaba geçmeden önce en fazla düşünme parçası
    temperature: float = 0.7
    num_predict: int = 12288
    num_ctx: int = NUM_CTX
    timeout: float = 600

    @classmethod
    def from_env(cls) -> "PhotoConfig":
        return cls(reader_model(), budget=int(os.environ.get("BMU_PHOTO_BUDGET") or cls.budget))


@dataclass
class PhotoAttempt:
    model: str
    seed: int
    elapsed_s: float
    status: str
    choice: str | None = None
    result: str | None = None
    steps: list[str] = field(default_factory=list)
    output_tokens: int | None = None
    out_of_time: bool = False  # düşünme bütçesi doldu, cevap notlardan alındı

    @property
    def answer(self) -> str | None:
        return self.choice or self.result


@dataclass
class PhotoResult:
    answer: str | None
    votes: int
    attempts: list[PhotoAttempt]
    elapsed_s: float
    level: Level

    @property
    def solution(self) -> PhotoAttempt | None:
        """Kabul edilen cevabı veren çözümlerden, süresi dolmadan biteni öncelikli."""
        matching = [a for a in self.attempts if a.answer is not None and a.answer == self.answer]
        return min(matching, key=lambda a: (a.out_of_time, a.seed)) if matching else None


def _attempt(
    client: httpx.Client,
    config: PhotoConfig,
    image: str,
    text: str | None,
    seed: int,
    track: live.Track,
) -> PhotoAttempt:
    started = perf_counter()
    ask = "Solve the question in the photo."
    if text:
        ask += f"\nThe user typed the question text as follows; trust it over the photo:\n{text}"
    body: dict[str, Any] = {
        "model": config.model,
        "messages": [
            {"role": "system", "content": SOLVE_PROMPT},
            {"role": "user", "content": ask, "images": [image]},
        ],
        "keep_alive": "30m",
        "format": _solution_schema(),
        "think": True,
        "options": {
            "temperature": config.temperature,
            "seed": seed,
            "num_predict": config.num_predict,
            "num_ctx": config.num_ctx,
        },
    }
    url = f"{ollama_url()}/api/chat"
    out_of_time = False

    def failed(status: str, tokens: int | None = None) -> PhotoAttempt:
        return PhotoAttempt(
            config.model, seed, perf_counter() - started, status, output_tokens=tokens
        )

    try:
        reply = live.stream_chat(client, url, body, config.timeout, track, config.budget)
        reply.raise_for_status()
        data = reply.json()
        tokens = data.get("eval_count") or 0
        if data.get("done_reason") == "budget":
            out_of_time = True
            notes = data["message"].get("thinking", "")
            if len(notes) > NOTES_HEAD + NOTES_TAIL:
                notes = f"{notes[:NOTES_HEAD]}\n[...]\n{notes[-NOTES_TAIL:]}"
            body["messages"][1]["content"] = f"{ask}\n\n{NOTES_PROMPT}{notes}"
            body |= {"think": False, "format": _solution_schema(220, 5)}
            body["options"] |= {"temperature": 0.2, "num_predict": 1500}
            reply = live.stream_chat(client, url, body, config.timeout, track)
            reply.raise_for_status()
            data = reply.json()
            tokens += data.get("eval_count") or 0
        if data.get("done_reason") == "length":
            return failed("truncated", tokens)
        solution = json.loads(data["message"]["content"])
        choice, result = solution["choice"].strip(), str(solution["result"]).strip()
        steps = [str(s) for s in solution["steps"]]
    except httpx.TimeoutException:
        return failed("timeout")
    except live.Cancelled:
        return failed("cancelled")
    except httpx.HTTPError:
        return failed("provider_error")
    except (ValueError, KeyError, TypeError, AttributeError):
        return failed("malformed_json")
    return PhotoAttempt(
        config.model,
        seed,
        perf_counter() - started,
        "success",
        choice if choice in LETTERS else None,
        result or None,
        steps,
        tokens,
        out_of_time,
    )


def tally(answers: list[str | None]) -> tuple[str | None, int]:
    """En çok oyu alan cevap; şıklar harfle, açık uçlu cevaplar matematiksel eşitlikle oylanır."""
    given = [a for a in answers if a is not None]
    if all(a in LETTERS for a in given):
        best = Counter(given).most_common(1)
        return best[0] if best else (None, 0)
    decision = decide(answers)
    return decision.answer, decision.votes


def solve_photo(
    image: str,
    text: str | None = None,
    config: PhotoConfig | None = None,
    options: dict[str, str] | None = None,
) -> PhotoResult:
    """Birbirinden bağımsız iki çözüm anlaşırsa biter; anlaşamazlarsa üçüncü çözümle oylanır.

    `options` okunan şıklardır; model harf yerine yalnız değer yazarsa değer şıkka çevrilir.
    """
    config = config or PhotoConfig.from_env()
    started = perf_counter()
    session = live.current.get() or live.LiveSession()
    attempts: list[PhotoAttempt] = []

    def run(seed: int, track: live.Track) -> PhotoAttempt:
        attempt = _attempt(client, config, image, text, seed, track)
        if options and attempt.choice is None:
            attempt.choice = choose_option(attempt.result, options)
        track.finish(attempt.answer)
        return attempt

    with httpx.Client() as client, ThreadPoolExecutor(2) as pool:
        for seeds in ((0, 1), (2,)):
            tracks = [session.track(config.model) for _ in seeds]
            attempts += pool.map(run, seeds, tracks)
            answer, votes = tally([a.answer for a in attempts])
            if votes >= 2:
                break
    level: Level = "ayrıştı"
    if votes >= 2:
        level = "anlaştı" if votes == len(attempts) else "çoğunluk"
    else:
        # Hepsi farklı: süresi dolmadan kendi kararını veren çözüm öne alınır.
        given = [a for a in attempts if a.answer is not None]
        answer = min(given, key=lambda a: a.out_of_time).answer if given else None
    return PhotoResult(answer, votes, attempts, perf_counter() - started, level)


def matches_key(attempt: PhotoAttempt, expected: str) -> bool | None:
    """Anahtar harfse şıkla, değilse sonuçla karşılaştırılır; karşılaştırılamazsa None."""
    letter = expected.strip().rstrip(").").upper()
    if letter in LETTERS:
        return attempt.choice == letter if attempt.choice else None
    if attempt.result is None:
        return None
    status = verify_answer(VerificationRequest(candidate=attempt.result, expected=expected)).status
    return {"correct": True, "incorrect": False}.get(status)
