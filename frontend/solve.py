"""Kayıtlı bir soruyu seçilen modele (veya modellere, oylamayla) çözdüren ve doğrulayan ekran."""

from typing import Any

import streamlit as st
from pydantic import TypeAdapter, ValidationError

from backend.api_models import (
    AttemptResponse,
    PerturbSolveResponse,
    ProviderInfo,
    PublicQuestion,
)
from backend.consensus import calculate_step_weight
from backend.verification.grouping import GroupRequest, group_answers
from frontend import theme
from frontend.common import (
    DATASETS,
    DIFFICULTIES,
    TOPICS,
    ApiError,
    api_call,
    api_url,
    elapsed_text,
    show_result,
    verdict_of,
)

SCENARIOS = {
    "correct": "Doğru cevap",
    "incorrect": "Yanlış cevap",
    "unverifiable": "Doğrulanamayan cevap",
    "malformed": "Bozuk yanıt biçimi",
    "timeout": "Sağlayıcı zaman aşımı",
}
MODES = {"single": "Tek model", "consensus": "Konsensüs (oylama)"}
QUESTIONS = TypeAdapter(list[PublicQuestion])
PROVIDERS = TypeAdapter(list[ProviderInfo])
# Yerel model ilk çağrıda belleğe yüklenir; uzun süre normaldir.
REAL_MODEL_TIMEOUT = 120.0


def load_catalog(dataset_id: str) -> tuple[list[PublicQuestion], list[ProviderInfo]]:
    try:
        questions = QUESTIONS.validate_python(
            api_call("GET", "/questions", timeout=5.0, params={"dataset_id": dataset_id})
        )
        providers = PROVIDERS.validate_python(api_call("GET", "/providers", timeout=5.0))
    except ValidationError as exc:
        raise ApiError("Soru veya model listesi beklenen biçimde değil.") from exc
    return questions, providers


def solve(
    question: PublicQuestion,
    provider: ProviderInfo,
    model_id: str,
    scenario: str,
    enable_reflection: bool = False,
) -> AttemptResponse:
    body: dict[str, Any] = {
        "question_id": question.id,
        "dataset_id": question.dataset_id,
        "provider": provider.id,
        "model_id": model_id,
    }
    if enable_reflection:
        body["enable_reflection"] = True
    timeout = 20.0
    if provider.is_mock:
        body["scenario"] = scenario
    else:
        body["settings"] = {"timeout_seconds": REAL_MODEL_TIMEOUT}
        timeout = REAL_MODEL_TIMEOUT + 30
    try:
        return AttemptResponse.model_validate(
            api_call("POST", "/solve", timeout=timeout, json=body)
        )
    except ValidationError as exc:
        raise ApiError("Çözüm yanıtı beklenen biçimde değil.") from exc


def run_perturb_solve(
    question: PublicQuestion, provider: ProviderInfo, model_id: str, delta: int = 2
) -> PerturbSolveResponse:
    body: dict[str, Any] = {
        "dataset_id": question.dataset_id,
        "dataset_version": question.dataset_version,
        "provider": provider.id,
        "model_id": model_id,
        "delta": delta,
    }
    timeout = 20.0 if provider.is_mock else REAL_MODEL_TIMEOUT * 2 + 30
    try:
        return PerturbSolveResponse.model_validate(
            api_call(
                "POST",
                f"/questions/{question.id}/perturb-solve",
                timeout=timeout,
                json=body,
            )
        )
    except ValidationError as exc:
        raise ApiError("Pertürbasyon yanıtı beklenen biçimde değil.") from exc


def show_consensus(attempts: list[AttemptResponse]) -> None:
    """Cevaplar anahtar kullanılmadan eşdeğerliğe göre kümelenir; en çok oy alan küme kazanır."""
    answers = [a.provider.solution.final_answer if a.provider.solution else None for a in attempts]
    expected = next((a.verification.normalized_expected for a in attempts if a.verification), None)
    grouped = group_answers([GroupRequest(answers=answers, expected=expected)])[0]
    counts: dict[int, int] = {}
    weighted_counts: dict[int, float] = {}
    weights = [calculate_step_weight(a.step_verification) for a in attempts]
    for label, weight in zip(grouped.labels, weights, strict=True):
        if label is not None:
            counts[label] = counts.get(label, 0) + 1
            weighted_counts[label] = weighted_counts.get(label, 0.0) + weight
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    w_ranked = sorted(weighted_counts.items(), key=lambda kv: (-kv[1], -counts.get(kv[0], 0)))
    winner = None
    if ranked and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]):
        winner = grouped.clusters[ranked[0][0]]
    w_winner = None
    if w_ranked and (len(w_ranked) == 1 or w_ranked[0][1] > w_ranked[1][1] + 1e-6):
        w_winner = grouped.clusters[w_ranked[0][0]]

    if winner is None:
        theme.verdict("warn", "Oylama sonuçsuz", "Modeller farklı cevaplarda eşit kaldı.")
    else:
        support = f"{ranked[0][1]}/{len(attempts)} oy"
        status = winner.verification.status if winner.verification else None
        kind, title = {"correct": ("ok", "Doğru"), "incorrect": ("bad", "Yanlış")}.get(
            status or "", ("warn", "Doğrulanamadı")
        )
        unanimous = ranked[0][1] == len(attempts)
        theme.verdict(
            kind,
            f"Oylama sonucu: {title}",
            f"Kazanan cevap {winner.representative} · {support} · "
            + ("oybirliği" if unanimous else "çoğunluk"),
        )
    if w_winner is not None and (
        winner is None or w_winner.representative != winner.representative
    ):
        st.info(
            f"**Süreç denetimli (adım ağırlıklı) oylama:** "
            f"Adım doğrulaması ağırlıklarıyla kazanan cevap `{w_winner.representative}` "
            f"(toplam ağırlık: {w_ranked[0][1]:.2f})."
        )
    rows = []
    for attempt, answer, weight in zip(attempts, answers, weights, strict=True):
        kind, title, _ = verdict_of(attempt)
        rows.append((f"{attempt.provider.model_id} (w={weight:.2f})", answer or "—", kind, title))
    theme.section("✓", "Model oyları")
    theme.votes(rows)
    w_rep = w_winner.representative if w_winner else "Eşitlik"
    theme.stats(
        [
            ("Cevap anahtarı", expected or "—"),
            ("Ağırlıklı kazanan", w_rep),
            ("Farklı cevap", str(len(grouped.clusters))),
            ("Toplam süre", elapsed_text(sum(a.provider.elapsed_ms for a in attempts))),
        ]
    )
    for attempt in attempts:
        with st.expander(f"{attempt.provider.model_id} çözümü"):
            show_result(attempt)


theme.hero(
    "Matematik Çözüm Laboratuvarı",
    "Bir YKS sorusu seç, yerel dil modellerine çözdür; son cevabı SymPy doğrulasın. "
    "Konsensüs modunda modeller oylanır.",
    [
        "MEB YKS denemeleri · 996 soru",
        "Yerel dil modelleri (Ollama)",
        "SymPy doğrulama",
        "Konsensüs oylaması",
    ],
)

dataset_id = st.selectbox("Veri kümesi", list(DATASETS), format_func=DATASETS.get, key="dataset")
catalog_key = f"catalog_{dataset_id}"
if catalog_key not in st.session_state:
    try:
        with st.spinner("Sorular yükleniyor…"):
            st.session_state[catalog_key] = load_catalog(dataset_id)
    except ApiError as exc:
        st.session_state[catalog_key] = None
        st.session_state.load_error = str(exc)

catalog = st.session_state[catalog_key]
if catalog is None:
    st.error(st.session_state.load_error)
    if st.button("Tekrar dene", key="retry"):
        del st.session_state[catalog_key]
        st.rerun()
    st.stop()
questions, all_providers = catalog
if not questions:
    st.info("API'de soru yok. `python -m scripts.seed_questions` ile soruları yükle.")
    st.stop()

pick, result = st.columns([5, 6], gap="large")
with pick:
    with st.container(border=True):
        theme.section("1", "Soru seç")
        topic_col, question_col = st.columns(2)
        topic = topic_col.selectbox(
            "Konu",
            ["all", *TOPICS],
            format_func=lambda t: "Tümü" if t == "all" else TOPICS[t],
            key="topic",
        )
        by_id = {q.id: q for q in questions if topic in ("all", q.topic)}
        if not by_id:
            st.info("Bu konuda soru yok.")
            st.stop()
        question_id = question_col.selectbox(
            "Soru",
            list(by_id),
            format_func=lambda i: f"{i} · {DIFFICULTIES[by_id[i].difficulty]}",
            key="question",
        )
        question = by_id[question_id]
        theme.question_box(
            question.id,
            question.text,
            [TOPICS[question.topic], DIFFICULTIES[question.difficulty]],
            " ".join(question.assumptions),
        )

    with st.container(border=True):
        theme.section("2", "Model")
        # Sahte sağlayıcının hazır yanıtları yalnız geliştirme kümesi içindir.
        providers = {
            p.id: p for p in all_providers if not p.is_mock or dataset_id == "bmu-development"
        }
        provider = providers[
            st.selectbox(
                "Sağlayıcı",
                list(providers),
                format_func=lambda i: providers[i].label,
                key="provider",
            )
        ]
        mode = "single"
        if not provider.is_mock and len(provider.models) > 1:
            mode = (
                st.segmented_control(
                    "Çözüm biçimi", list(MODES), format_func=MODES.get, default="single", key="mode"
                )
                or "single"
            )
        scenario = "correct"
        if mode == "consensus":
            models = st.multiselect(
                "Oylamaya katılan modeller", provider.models, provider.models, key="models"
            )
        else:
            models = [st.selectbox("Model", provider.models, key=f"model_{provider.id}")]
        if provider.is_mock:
            scenario = st.selectbox(
                "Sahte senaryo", list(SCENARIOS), format_func=SCENARIOS.get, key="scenario"
            )
            st.warning(
                "**Sahte model:** yanıtlar önceden hazırlanmış sabit örneklerdir; "
                "sonuçlar gerçek model başarımı değildir."
            )
        else:
            st.caption("Modeller bu bilgisayarda Ollama ile çalışır; ilk çağrı 10–60 sn sürebilir.")
        enable_reflection = st.toggle(
            "Hatalı adımlarda kendi kendini düzelt (Self-Correction)",
            value=False,
            key="enable_reflection",
        )
        label = "Oylat ve doğrula" if mode == "consensus" else "Çöz ve doğrula"
        if st.button(
            label, type="primary", key="solve", use_container_width=True, disabled=not models
        ):
            try:
                attempts = []
                for model_id in models:
                    with st.spinner(f"{model_id} çözüyor, ardından SymPy doğruluyor…"):
                        attempts.append(
                            solve(
                                question,
                                provider,
                                model_id,
                                scenario,
                                enable_reflection=enable_reflection,
                            )
                        )
                st.session_state.attempts = (mode, attempts)
                st.session_state.solve_error = None
            except ApiError as exc:
                st.session_state.solve_error = str(exc)

with result:
    with st.container(border=True):
        theme.section("3", "Sonuç")
        if st.session_state.get("solve_error"):
            st.error(st.session_state.solve_error)
        elif "attempts" in st.session_state:
            shown_mode, attempts = st.session_state.attempts
            if shown_mode == "consensus" and len(attempts) > 1:
                show_consensus(attempts)
            else:
                show_result(attempts[0])
                if question.topic in ("arithmetic", "linear_equation", "polynomial") and models:
                    with st.expander("🧪 Canlı Pertürbasyon (Ezber Testi)"):
                        st.caption(
                            "Sorunun katsayıları ve cevap anahtarı SymPy ile değiştirilerek "
                            "modelin ezberden mi yoksa muhakemeyle mi çözdüğü sınanır."
                        )
                        if st.button(
                            "Pertürbasyon testi çalıştır",
                            key="perturb_btn",
                            use_container_width=True,
                        ):
                            try:
                                with st.spinner("Pertürbasyon testi yürütülüyor…"):
                                    p_res = run_perturb_solve(question, provider, models[0])
                                st.session_state.perturb_result = p_res
                            except ApiError as exc:
                                st.error(str(exc))
                        p_res = st.session_state.get("perturb_result")
                        if p_res and p_res.question_id == question.id:
                            if p_res.memorization_detected:
                                st.warning(p_res.verdict_message)
                            elif p_res.verdict == "robust_reasoning":
                                st.success(p_res.verdict_message)
                            else:
                                st.info(p_res.verdict_message)
                            st.markdown(
                                f"- **Özgün soru:** {p_res.original_text} → "
                                f"Model: `{p_res.original_answer}` "
                                f"(Beklenen: `{p_res.original_expected}`)\n"
                                f"- **Pertürbe soru (Δ={p_res.delta}):** {p_res.perturbed_text} → "
                                f"Model: `{p_res.perturbed_answer}` "
                                f"(Beklenen: `{p_res.perturbed_expected}`)"
                            )
        else:
            theme.empty("∑", "Soldan bir soru ve model seçip butona bas.")

st.caption(f"API: {api_url()} · veri kümesi {questions[0].dataset_version}")
