"""Çözüm ve deney ekranlarının ortak API istemcisi ve sonuç gösterimi."""

import os
import re
from typing import Any

import httpx
import streamlit as st

from backend.api_models import AttemptResponse
from frontend import theme

TOPICS = {
    "arithmetic": "Aritmetik",
    "linear_equation": "Doğrusal denklem",
    "polynomial": "Polinom",
    "word_problem": "Sözel problem",
    "number_problems": "Sayı problemleri",
    "percent_profit": "Yüzde, kâr-zarar",
    "divisibility": "Bölünebilme, EBOB-EKOK",
    "exponents_roots": "Üslü ve köklü sayılar",
    "absolute_inequality": "Mutlak değer, eşitsizlik",
    "counting_probability": "Sayma ve olasılık",
    "functions": "Fonksiyonlar",
    "polynomials_quadratics": "Polinom, 2. derece denklem",
    "logarithms": "Üstel fonksiyon, logaritma",
    "sequences": "Diziler",
    "trigonometry": "Trigonometri",
    "calculus": "Limit, türev, integral",
    "geometry": "Geometri",
}
DATASETS = {
    "meb-yks": "MEB YKS denemeleri (996 soru)",
    "bmu-development": "Geliştirme kümesi (30 soru)",
    "bmu-evaluation": "Değerlendirme kümesi (90 soru)",
    "gsm8k-sample": "GSM8K örneklemi (100 İngilizce soru)",
    "bmu-yks-development": "YKS tarzı geliştirme kümesi",
}
DIFFICULTIES = {"easy": "Kolay", "medium": "Orta", "hard": "Zor"}
REASONS = {
    "exact_match": "Kesin sayısal eşitlik",
    "within_tolerance": "İzin verilen tolerans içinde",
    "symbolic_match": "Aynı tanım kümesinde sembolik eşitlik",
    "value_mismatch": "Sayısal değer cevap anahtarıyla uyuşmuyor",
    "expression_mismatch": "İfade cevap anahtarına eşdeğer değil",
    "domain_mismatch": "Tanım kümeleri farklı",
    "empty_answer": "Son cevap boş",
    "invalid_syntax": "Son cevabın biçimi bozuk",
    "unsupported_syntax": "Son cevapta desteklenmeyen öğe var",
    "unsupported_number": "Desteklenmeyen sayı biçimi",
    "unsupported_exponent": "Desteklenmeyen üs",
    "unexpected_variable": "Beklenmeyen değişken",
    "unsupported_expression": "Desteklenen matematik sınıfı dışında",
    "unsupported_symbolic_root": "Sembolik kök desteklenmiyor",
    "undefined_answer": "Tanımsız sonuç",
    "input_too_long": "Son cevap çok uzun",
    "complexity_limit": "İşlem karmaşıklık sınırı aşıldı",
    "invalid_reference": "Cevap anahtarı işlenemedi",
    "undecidable": "Doğrulayıcı kesin karar veremedi",
    "timeout": "Doğrulama süre sınırını aştı",
    "worker_error": "Doğrulama süreci hata verdi",
    "calculation_error": "Hesaplama hatası",
}
PROVIDER_ERRORS = {
    "invalid_response": "Model yanıtı beklenen biçimde değil",
    "timeout": "Model zamanında yanıt vermedi",
    "provider_error": "Model sağlayıcısı hata döndürdü",
}
ERROR_HINTS = {
    "ollama_unreachable": "Ollama'ya bağlanılamadı. `sudo systemctl start ollama` ile başlat.",
    "model_not_found": "Model Ollama'da yüklü değil. `ollama pull <model>` ile indir.",
    "output_truncated": "Yanıt çıktı token sınırında kesildi.",
}


class ApiError(Exception):
    pass


def api_url() -> str:
    return os.environ.get("BMU_API_URL", "http://127.0.0.1:8000").rstrip("/")


def api_call(method: str, path: str, timeout: float, **kwargs: Any) -> Any:
    try:
        response = httpx.request(method, f"{api_url()}{path}", timeout=timeout, **kwargs)
    except httpx.TimeoutException as exc:
        raise ApiError("API zamanında yanıt vermedi. Biraz sonra tekrar dene.") from exc
    except (httpx.HTTPError, httpx.InvalidURL) as exc:
        raise ApiError(
            "API'ye bağlanılamadı. FastAPI'nin açık olduğunu ve BMU_API_URL adresini kontrol et."
        ) from exc
    if response.status_code == 503:
        raise ApiError(
            "API veritabanına erişemedi. PostgreSQL, migration ve soru yüklemesini kontrol et."
        )
    if response.status_code == 404:
        raise ApiError("Soru veya veri kümesi sürümü API'de bulunamadı.")
    if response.status_code == 422:
        raise ApiError("API isteği geçersiz buldu.")
    if response.is_error:
        raise ApiError(f"API beklenmeyen bir hata döndürdü (HTTP {response.status_code}).")
    try:
        return response.json()
    except ValueError as exc:
        raise ApiError("API yanıtı JSON değil.") from exc


# Model metnindeki Markdown/LaTeX işaretleri biçimlendirme olarak yorumlanmasın.
def plain(text: str) -> str:
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|$<>~])", r"\\\1", text)


def verdict_of(attempt: AttemptResponse) -> tuple[str, str, str]:
    """(tür, başlık, açıklama): ok / bad / warn."""
    provider, verification = attempt.provider, attempt.verification
    if provider.status != "success":
        hint = ERROR_HINTS.get(provider.error_code or "", "")
        return (
            "warn",
            "Sağlayıcı hatası",
            f"{PROVIDER_ERRORS[provider.status]} ({provider.error_code}). {hint} "
            "Doğrulama çalıştırılmadı; bu sonuç matematik hatası sayılmaz.",
        )
    if verification is None:
        return "warn", "Doğrulama yok", "Doğrulama sonucu kaydedilmemiş."
    reason = REASONS.get(verification.reason, verification.reason)
    if verification.accepted_assignment:
        reason += " (x = … atamasının sağ tarafı karşılaştırıldı)"
    if verification.status == "correct":
        return "ok", "Doğru", reason
    if verification.status == "incorrect":
        return "bad", "Yanlış", reason
    return "warn", "Doğrulanamadı", f"{reason}. Bu sonuç doğru ya da yanlış olarak sayılmaz."


def elapsed_text(ms: float) -> str:
    return f"{ms / 1000:.1f} sn" if ms >= 1000 else f"{ms:.1f} ms"


def show_result(attempt: AttemptResponse) -> None:
    provider, verification = attempt.provider, attempt.verification
    if provider.is_mock:
        st.warning("**Sahte model sonucu.** Gerçek model başarımı olarak yorumlanmamalıdır.")
    kind, title, sub = verdict_of(attempt)
    theme.verdict(kind, title, sub)
    final = provider.solution.final_answer if provider.solution else "—"
    expected = (
        verification.normalized_expected
        if verification and verification.normalized_expected
        else "—"
    )
    theme.stats(
        [
            ("Modelin cevabı", final),
            ("Cevap anahtarı", expected),
            ("Süre", elapsed_text(provider.elapsed_ms)),
        ]
    )
    if provider.solution:
        theme.section("∑", "Modelin çözümü")
        theme.steps(
            provider.solution.restatement,
            provider.solution.steps,
            step_verification=attempt.step_verification,
            reflection=attempt.reflection,
        )
        if attempt.reflection and attempt.reflection.revised_solution:
            with st.expander("🔄 Düzeltilmiş (Revize) Çözüm Adımları"):
                theme.steps(
                    attempt.reflection.revised_solution.restatement,
                    attempt.reflection.revised_solution.steps,
                    step_verification=attempt.reflection.revised_step_verification,
                )
        st.caption("Doğru son cevap, açıklamadaki bütün adımların doğru olduğunu kanıtlamaz.")
    elif provider.raw_response:
        with st.expander("Ham model yanıtı"):
            st.code(provider.raw_response, language=None)

    with st.expander("Kayıt ayrıntıları"):
        st.caption(f"{attempt.question.id} · {provider.model_id} · deneme {attempt.id}")
        st.json(
            {
                "deneme": str(attempt.id),
                "deney": str(attempt.experiment_id),
                "zaman (UTC)": attempt.created_at.isoformat(),
                "sağlayıcı": provider.provider_id,
                "model": provider.model_id,
                "sahte": provider.is_mock,
                "senaryo": provider.scenario,
                "prompt": provider.prompt_version,
                "token": provider.usage.model_dump() if provider.usage else None,
                "veri kümesi": f"{attempt.question.dataset_id} {attempt.question.dataset_version}",
                "doğrulama": verification.model_dump() if verification else None,
            }
        )
