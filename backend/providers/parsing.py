"""Ham sağlayıcı yanıtını doğrular; bozuk metinden cevap tahmin etmez."""

import json

from pydantic import ValidationError

from backend.providers.models import Solution


def parse_solution(raw: str) -> Solution:
    if len(raw) > 65536:
        raise ValueError("response_too_large")

    def unique_keys(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError("duplicate_json_key")
            obj[key] = value
        return obj

    try:
        payload = json.loads(raw, object_pairs_hook=unique_keys)
        return Solution.model_validate(payload)
    except (ValueError, ValidationError, RecursionError) as exc:
        raise ValueError("invalid_response_format") from exc
