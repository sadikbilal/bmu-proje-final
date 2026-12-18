"""JSON stdin/stdout kullanan, ebeveyn tarafından süre sınırlanan hesaplama süreci."""

import sys

from backend.verification.models import VerificationRequest, result


def main() -> None:
    request = VerificationRequest.model_validate_json(sys.stdin.read())
    try:
        from backend.verification.engine import evaluate

        response = evaluate(request)
    except Exception:
        # Beklenmeyen motor hatası matematik hatası gibi sınıflandırılmaz.
        response = result(request, "unverifiable", "calculation_error")
    print(response.model_dump_json())


if __name__ == "__main__":
    main()
