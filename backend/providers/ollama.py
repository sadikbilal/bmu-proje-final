"""Yerel Ollama sunucusundaki gerçek modeller; istekler yalnız yapılandırılan adrese gider."""

import os
from time import perf_counter
from typing import Any

import httpx

from backend import live
from backend.providers.models import ProviderRequest, ProviderResponse, TokenUsage
from backend.providers.parsing import parse_solution
from backend.providers.prompts import build_messages

DEFAULT_MODELS = ("qwen2.5:7b", "llama3.1:8b")
THINKING_MODELS = ("qwen3", "deepseek-r1")
# Ollama yapılandırılmış çıktı: model yanıtı prompt sürümünün JSON şemasına göre kısıtlanır.
# v2'de alan sırası üretim sırasıdır: önce soruyu yeniden ifade, sonra adımlar, en son cevap.
RESPONSE_FORMATS = {
    "math-solution-v1": {
        "type": "object",
        "properties": {
            "steps": {"type": "array", "items": {"type": "string"}},
            "final_answer": {"type": "string"},
        },
        "required": ["steps", "final_answer"],
    },
    "math-solution-v2": {
        "type": "object",
        "properties": {
            "restatement": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "string"}},
            "final_answer": {"type": "string"},
        },
        "required": ["restatement", "steps", "final_answer"],
    },
    "math-solution-v3": {
        "type": "object",
        "properties": {
            "restatement": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "string"}, "maxItems": 20},
            "final_answer": {"type": ["string", "number"]},
        },
        "required": ["restatement", "steps", "final_answer"],
    },
    "math-solution-v4": {
        "type": "object",
        "properties": {
            "restatement": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "string"}, "maxItems": 10},
            "final_answer": {"type": ["string", "number"]},
        },
        "required": ["restatement", "steps", "final_answer"],
    },
    "math-solution-v5": {
        "type": "object",
        "properties": {
            "restatement": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "string"}, "maxItems": 10},
            "final_answer": {"type": ["string", "number"]},
        },
        "required": ["restatement", "steps", "final_answer"],
    },
}


def ollama_url() -> str:
    return os.environ.get("BMU_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def ollama_models() -> tuple[str, ...]:
    configured = os.environ.get("BMU_OLLAMA_MODELS", "")
    models = tuple(m.strip() for m in configured.split(",") if m.strip())
    return models or DEFAULT_MODELS


def model_digests(models: list[str], base_url: str | None = None) -> dict[str, str | None]:
    """Kurulu modellerin digest'i; model sürümü deney kaydına bununla bağlanır.

    Ollama'ya ulaşılamazsa veya model kurulu değilse değer None olur; deney yine çalışır ve
    çağrılar sağlayıcı hatası olarak kaydedilir.
    """
    try:
        reply = httpx.get(f"{(base_url or ollama_url()).rstrip('/')}/api/tags", timeout=5)
        reply.raise_for_status()
        installed = {m["name"]: m.get("digest") for m in reply.json()["models"]}
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError):
        installed = {}
    return {m: installed.get(m) for m in models}


def token_usage(data: dict[str, Any]) -> TokenUsage | None:
    prompt, output = data.get("prompt_eval_count"), data.get("eval_count")
    if type(prompt) is int and type(output) is int and prompt >= 0 and output >= 0:
        return TokenUsage(input_tokens=prompt, output_tokens=output)
    return None


class OllamaProvider:
    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or ollama_url()).rstrip("/")

    def generate(self, request: ProviderRequest) -> ProviderResponse:
        start = perf_counter()

        def response(status: str, **kwargs) -> ProviderResponse:
            return ProviderResponse(
                status=status,
                provider_id="ollama",
                model_id=request.model_id,
                prompt_version=request.prompt_version,
                settings=request.settings,
                is_mock=False,
                elapsed_ms=(perf_counter() - start) * 1000,
                **kwargs,
            )

        settings = request.settings
        body = {
            "model": request.model_id,
            "messages": build_messages(request),
            "stream": False,
            "format": RESPONSE_FORMATS[request.prompt_version],
            "options": {
                "temperature": settings.temperature,
                "seed": settings.seed,
                "num_predict": settings.max_output_tokens,
                "repeat_penalty": settings.repeat_penalty,
            },
        }
        # Düşünen modeller (qwen3, deepseek-r1) düşünme metnini JSON şemasının dışında üretir;
        # aynı token sınırında karşılaştırma için kapatılır.
        if request.model_id.startswith(THINKING_MODELS):
            body["think"] = False
        url, session = f"{self.base_url}/api/chat", live.current.get()
        track = session.track(request.model_id) if session else None
        try:
            if track is None:
                reply = httpx.post(url, json=body, timeout=settings.timeout_seconds)
            else:
                with httpx.Client() as client:
                    reply = live.stream_chat(client, url, body, settings.timeout_seconds, track)
        except httpx.TimeoutException:
            return response("timeout", error_code="provider_timeout")
        except (httpx.HTTPError, httpx.InvalidURL):
            return response("provider_error", error_code="ollama_unreachable")
        finally:
            if track is not None:
                track.finish(None)
        if reply.status_code == 404:
            return response("provider_error", error_code="model_not_found")
        if reply.is_error:
            return response("provider_error", error_code=f"http_{reply.status_code}")
        try:
            data = reply.json()
            raw = data["message"]["content"]
            if not isinstance(raw, str):
                raise TypeError
        except (ValueError, KeyError, TypeError):
            return response("provider_error", error_code="invalid_ollama_payload")
        usage = token_usage(data)
        thinking = data.get("message", {}).get("thinking") or None
        if data.get("done_reason") == "length":
            return response(
                "invalid_response",
                raw_response=raw,
                usage=usage,
                thinking=thinking,
                error_code="output_truncated",
            )
        try:
            solution = parse_solution(raw)
        except ValueError:
            return response(
                "invalid_response",
                raw_response=raw,
                usage=usage,
                thinking=thinking,
                error_code="invalid_response_format",
            )
        if track is not None:
            track.finish(solution.final_answer)
        return response(
            "success", raw_response=raw, solution=solution, usage=usage, thinking=thinking
        )
