"""Süren çözümün canlı izlenmesi; bekleme ekranı modelin o an yazdığını buradan okur.

İstemci isteğe `X-Canli-Id` başlığı eklerse Ollama yanıtı parça parça okunur ve bellekte tutulur.
Başlık yoksa (deney betikleri dahil) çağrı yolu değişmez. İçerik diske veya veritabanına yazılmaz.
"""

import json
import re
import threading
from collections import OrderedDict
from contextvars import ContextVar
from time import perf_counter
from typing import Any, Literal

import httpx
from pydantic import BaseModel

HEADER = b"x-canli-id"
ID_PATTERN = re.compile(r"[A-Za-z0-9-]{8,64}")
MAX_SESSIONS = 32
TAIL_CHARS = 1500
TRANSLATION = "ceviri"  # çözüm kanalı değil; arayüze adımların çevrildiğini bildirir

State = Literal["waiting", "thinking", "writing", "done", "cancelled"]


class Cancelled(Exception):
    """Sonucu artık gerekmeyen çağrı durduruldu."""


class TrackInfo(BaseModel):
    model: str
    state: State
    tokens: int
    chars: int
    text: str
    answer: str | None


class LiveInfo(BaseModel):
    tracks: list[TrackInfo]


def readable(raw: str) -> str:
    """Yarım JSON çözümünü okunur metne indirger; yalnız gösterim içindir."""
    text = re.sub(r'"(restatement|steps|final_answer)"\s*:\s*', "\n", raw)
    text = re.sub(r'"\s*,\s*"', "\n", text).replace("\\n", "\n").replace('\\"', '"')
    text = re.sub(r'^[\s{\["]+|[\s}\]",]+$', "", text, flags=re.MULTILINE)
    return text.replace("\\\\", "\\").strip()


class Track:
    def __init__(self, model: str):
        self.model = model
        self.state: State = "waiting"
        self.tokens = 0
        self.thinking = ""
        self.content = ""
        self.answer: str | None = None

    def add(self, thinking: str, content: str) -> None:
        if self.state == "cancelled":
            raise Cancelled
        self.tokens += 1
        self.thinking += thinking
        self.content += content
        self.state = "writing" if self.content else "thinking"

    def finish(self, answer: str | None) -> None:
        if self.state != "cancelled":
            self.answer, self.state = answer, "done"

    def cancel(self) -> None:
        if self.state != "done":
            self.state = "cancelled"

    def info(self) -> TrackInfo:
        text = "\n\n".join(t for t in (self.thinking.strip(), readable(self.content)) if t)
        return TrackInfo(
            model=self.model,
            state=self.state,
            tokens=self.tokens,
            chars=len(text),
            text=text[-TAIL_CHARS:],
            answer=self.answer,
        )


class LiveSession:
    def __init__(self) -> None:
        self.tracks: list[Track] = []

    def track(self, model: str) -> Track:
        track = Track(model)
        self.tracks.append(track)
        return track


_sessions: OrderedDict[str, LiveSession] = OrderedDict()
_lock = threading.Lock()
current: ContextVar[LiveSession | None] = ContextVar("canli_oturum", default=None)


def start(session_id: str) -> LiveSession:
    with _lock:
        session = _sessions[session_id] = LiveSession()
        _sessions.move_to_end(session_id)
        while len(_sessions) > MAX_SESSIONS:
            _sessions.popitem(last=False)
    return session


def snapshot(session_id: str) -> LiveInfo:
    """Bilinmeyen kimlik için boş liste: istek sunucuya izleyiciden sonra ulaşmış olabilir."""
    with _lock:
        session = _sessions.get(session_id)
    return LiveInfo(tracks=[t.info() for t in list(session.tracks)] if session else [])


class LiveMiddleware:
    """Başlıktaki kimliği isteğin bağlamına koyar; sağlayıcılar `current` üzerinden okur."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        token = None
        if scope["type"] == "http":
            value = dict(scope["headers"]).get(HEADER, b"").decode("latin-1")
            if ID_PATTERN.fullmatch(value):
                token = current.set(start(value))
        try:
            await self.app(scope, receive, send)
        finally:
            if token is not None:
                current.reset(token)


def stream_chat(
    client: httpx.Client,
    url: str,
    body: dict[str, Any],
    timeout: float,
    track: Track,
    budget: int | None = None,
) -> httpx.Response:
    """`/api/chat` çağrısını akışla yapar, akışsız çağrıyla aynı biçimde tek yanıt döndürür.

    `budget` verilirse model cevabı yazmaya geçmeden bu kadar parça düşününce bağlantı kapatılır
    ve o ana kadarki düşünme `done_reason: "budget"` ile döner.
    """
    deadline = perf_counter() + timeout
    thinking: list[str] = []
    content: list[str] = []
    last: dict[str, Any] = {}
    with client.stream("POST", url, json={**body, "stream": True}, timeout=timeout) as reply:
        if reply.is_error:
            reply.read()
            return reply
        for line in reply.iter_lines():
            if perf_counter() > deadline:
                raise httpx.ReadTimeout("Süre sınırı aşıldı.", request=reply.request)
            if not line.strip():
                continue
            last = json.loads(line)
            if "error" in last:
                return httpx.Response(500, json=last, request=reply.request)
            message = last.get("message") or {}
            thought, text = message.get("thinking") or "", message.get("content") or ""
            thinking.append(thought)
            content.append(text)
            if thought or text:
                track.add(thought, text)
            elif track.state == "cancelled":
                raise Cancelled
            if budget and len(thinking) >= budget and not any(content) and not last.get("done"):
                last = {**last, "done": True, "done_reason": "budget", "eval_count": len(thinking)}
                break
        if not last.get("done"):
            raise httpx.RemoteProtocolError("Yanıt yarıda kesildi.", request=reply.request)
        merged = {"role": "assistant", "content": "".join(content)}
        if any(thinking):
            merged["thinking"] = "".join(thinking)
        return httpx.Response(200, json={**last, "message": merged}, request=reply.request)
