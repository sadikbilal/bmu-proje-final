"""API/sağlayıcı katmanlarının kullanacağı süre sınırlı doğrulama servisi."""

import math
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import ValidationError

from backend.verification.models import VerificationRequest, VerificationResult, result

if TYPE_CHECKING:
    # backend.questions, cevap ifadelerini doğrulamak için bu paketin ayrıştırıcısını kullanır.
    from backend.questions import Question


def verify_answer(
    request: VerificationRequest, *, timeout_seconds: float = 3
) -> VerificationResult:
    if not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 30:
        raise ValueError("Süre sınırı 0 ile 30 saniye arasında olmalı")
    if len(request.expected) > 256:
        return result(request, "unverifiable", "invalid_reference")
    if len(request.candidate) > 256:
        return result(request, "unverifiable", "input_too_long")
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "backend.verification.worker"],
            input=request.model_dump_json(),
            text=True,
            capture_output=True,
            cwd=Path(__file__).resolve().parents[2],
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        # subprocess.run süre aşımında çocuğu öldürür ve bekleyerek toplar.
        return result(request, "unverifiable", "timeout")
    except OSError:
        return result(request, "unverifiable", "worker_error")
    if completed.returncode != 0:
        return result(request, "unverifiable", "worker_error")
    try:
        return VerificationResult.model_validate_json(completed.stdout)
    except ValidationError:
        return result(request, "unverifiable", "worker_error")


def verify_question(question: "Question", candidate: str) -> VerificationResult:
    """Mevcut veri kümesindeki tam sayı/kesir cevaplarını kesin karşılaştırır."""
    return verify_answer(VerificationRequest(candidate=candidate, expected=question.answer.value))
