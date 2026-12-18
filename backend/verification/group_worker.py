"""JSON stdin/stdout kullanan, ebeveyn tarafından süre sınırlanan gruplama süreci."""

import sys

from backend.verification.grouping import REQUESTS, RESULTS, failed, group


def main() -> None:
    results = []
    for request in REQUESTS.validate_json(sys.stdin.read()):
        try:
            results.append(group(request))
        except Exception:
            # Beklenmeyen motor hatası yalnız o sorunun oylamasını geçersiz kılar.
            results.append(failed(request, "calculation_error"))
    print(RESULTS.dump_json(results).decode())


if __name__ == "__main__":
    main()
