"""Toplu deneylerin model karşılaştırma ekranı; sayılar kayıtlı denemelerden hesaplanır."""

import json
from urllib.parse import urlencode

import altair as alt
import pandas as pd
import streamlit as st
from pydantic import TypeAdapter, ValidationError

from backend.analysis import ExperimentAnalysis
from backend.api_models import AttemptResponse
from backend.consensus import ConsensusSummary
from backend.experiments import AttemptOutcome, ExperimentInfo, ExperimentSummary
from frontend import theme
from frontend.common import DATASETS, DIFFICULTIES, TOPICS, ApiError, api_call, show_result

# Durum renkleri sabittir ve modellere ait kategorik renklerle karışmaz.
OUTCOMES = {
    "correct": ("Doğru", "#0ca30c"),
    "incorrect": ("Yanlış", "#d03b3b"),
    "unverifiable": ("Doğrulanamadı", "#fab219"),
    "invalid_response": ("Bozuk yanıt", "#ec835a"),
    "timeout": ("Zaman aşımı", "#8a8984"),
    "provider_error": ("Sağlayıcı hatası", "#52514e"),
}
CONSENSUS_OUTCOMES = {
    "incorrect": "yanlış",
    "unverifiable": "doğrulanamadı",
    "tie": "eşitlik",
    "no_answer": "geçerli oy yok",
}
# Sabit sırada atanır; filtre modelin rengini değiştirmez.
MODEL_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6"]
EXPERIMENTS = TypeAdapter(list[ExperimentInfo])
ATTEMPTS = TypeAdapter(list[AttemptOutcome])
DENOMINATOR_NOTE = (
    "**Doğruluk = doğru / tüm denemeler.** Doğrulanamayan, bozuk yanıt, zaman aşımı ve "
    "sağlayıcı hataları paydada kalır; doğru da yanlış da sayılmaz. "
    "**Geçerli cevaplarda doğruluk = doğru / (doğru + yanlış).**"
)


@st.cache_data(ttl=15, show_spinner=False)
def fetch(path: str) -> object:
    return api_call("GET", path, timeout=10.0)


def consensus_row(name: str, votes: int, c: ConsensusSummary) -> dict:
    unanimous = c.by_agreement.get("unanimous")
    return {
        "Oylayan": name,
        "Oy / soru": votes,
        "Oylama doğruluğu": f"{percent(c.accuracy)} ({c.outcomes['correct']}/{c.questions})",
        "Süreç denetimli doğruluk": (
            f"{percent(c.weighted_accuracy)} "
            f"({c.weighted_outcomes.get('correct', 0)}/{c.questions})"
        ),
        "Oybirliği": f"{unanimous.correct}/{unanimous.attempts} doğru" if unanimous else "—",
        "Eşitlik": c.outcomes["tie"],
        "En az bir oyu doğru": percent(c.any_correct),
    }


def experiment_label(e: ExperimentInfo) -> str:
    mock = " · SAHTE" if e.is_mock else ""
    if e.reverified_from:
        mock += f" · yeniden doğrulama (v{e.verifier_version})"
    total = e.planned_attempts or e.completed_attempts
    dataset = DATASETS.get(e.dataset_id or "", e.dataset_id or "?").split(" (")[0]
    return (
        f"{e.created_at.astimezone():%d.%m.%Y %H:%M} · {dataset} · {', '.join(e.models)} · "
        f"{e.question_count} soru × {e.repeats} · {e.completed_attempts}/{total} deneme{mock}"
    )


def palette() -> tuple[str, str]:
    """Ayraç çizgisi yüzey rengiyle, etiketler metin rengiyle çizilir."""
    if st.context.theme.type == "dark":
        return "#0e1117", "#c3c2b7"
    return "#ffffff", "#52514e"


def percent(value: float | None) -> str:
    return "—" if value is None else f"%{value * 100:.0f}"


def model_scale(models: list[str]) -> alt.Scale:
    return alt.Scale(domain=models, range=MODEL_COLORS[: len(models)])


def outcome_chart(summary: ExperimentSummary) -> alt.Chart:
    rows = [
        {
            "model": m.model_id,
            "sonuç": OUTCOMES[name][0],
            "order": i,
            "deneme": count,
            "oran": count / m.attempts,
        }
        for m in summary.models
        for i, (name, count) in enumerate(m.outcomes.items())
        if count
    ]
    labels = [label for label, _ in OUTCOMES.values()]
    colors = [color for _, color in OUTCOMES.values()]
    surface, _ = palette()
    return (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(stroke=surface, strokeWidth=2, cornerRadius=4)
        .encode(
            x=alt.X("deneme:Q", title="Deneme sayısı", stack="zero"),
            y=alt.Y("model:N", title=None, sort=[m.model_id for m in summary.models]),
            color=alt.Color(
                "sonuç:N",
                scale=alt.Scale(domain=labels, range=colors),
                legend=alt.Legend(orient="bottom", title=None),
            ),
            order=alt.Order("order:Q"),
            tooltip=[
                "model",
                "sonuç",
                "deneme",
                alt.Tooltip("oran:Q", format=".0%", title="pay"),
            ],
        )
        .properties(height=60 * len(summary.models) + 150)
    )


def group_chart(summary: ExperimentSummary, key: str, names: dict[str, str]) -> alt.LayerChart:
    rows = [
        {
            "model": m.model_id,
            "grup": names.get(group, group),
            "sıra": list(names).index(group) if group in names else len(names),
            "doğruluk": g.accuracy,
            "etiket": f"{g.correct}/{g.attempts}",
        }
        for m in summary.models
        for group, g in getattr(m, key).items()
    ]
    models = [m.model_id for m in summary.models]
    order = sorted({(r["sıra"], r["grup"]) for r in rows})
    base = alt.Chart(pd.DataFrame(rows)).encode(
        x=alt.X("grup:N", title=None, sort=[g for _, g in order], axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("model:N", sort=models),
        y=alt.Y(
            "doğruluk:Q",
            title="Doğruluk",
            scale=alt.Scale(domain=[0, 1]),
            axis=alt.Axis(format="%", tickCount=5),
        ),
        tooltip=[
            "model",
            alt.Tooltip("grup:N", title="grup"),
            alt.Tooltip("etiket:N", title="doğru / deneme"),
            alt.Tooltip("doğruluk:Q", format=".0%"),
        ],
    )
    bars = base.mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        color=alt.Color(
            "model:N",
            scale=model_scale(models),
            legend=alt.Legend(orient="bottom", title=None),
        )
    )
    labels = base.mark_text(dy=-8, fontSize=11, color=palette()[1]).encode(text="etiket:N")
    return (bars + labels).properties(height=280)


def latency_chart(attempts: pd.DataFrame, models: list[str]) -> alt.Chart:
    return (
        alt.Chart(attempts)
        .mark_boxplot(
            extent="min-max",
            size=22,
            rule={"color": palette()[1]},
            ticks={"color": palette()[1]},
            median={"color": palette()[0]},
        )
        .encode(
            x=alt.X("saniye:Q", title="Model süresi (sn)"),
            y=alt.Y("model:N", title=None, sort=models),
            color=alt.Color("model:N", scale=model_scale(models), legend=None),
        )
        .properties(height=60 * len(models) + 40)
    )


def question_grid(attempts: pd.DataFrame, models: list[str]) -> alt.Chart:
    cells = (
        attempts.groupby(["question_id", "model"])
        .agg(
            sonuç=("sonuç", lambda s: s.mode().iloc[0]),
            doğru=("outcome", lambda s: int((s == "correct").sum())),
            deneme=("outcome", "size"),
            cevap=("cevap", "last"),
            saniye=("saniye", "median"),
        )
        .reset_index()
    )
    cells["doğru / deneme"] = cells["doğru"].astype(str) + "/" + cells["deneme"].astype(str)
    labels = [label for label, _ in OUTCOMES.values()]
    colors = [color for _, color in OUTCOMES.values()]
    return (
        alt.Chart(cells)
        .mark_rect(stroke=palette()[0], strokeWidth=2, cornerRadius=3)
        .encode(
            x=alt.X("model:N", title=None, sort=models, axis=alt.Axis(orient="top", labelAngle=0)),
            y=alt.Y("question_id:N", title=None),
            color=alt.Color(
                "sonuç:N",
                scale=alt.Scale(domain=labels, range=colors),
                legend=alt.Legend(orient="bottom", title=None),
            ),
            tooltip=[
                alt.Tooltip("question_id:N", title="soru"),
                "model",
                "sonuç",
                "doğru / deneme",
                alt.Tooltip("cevap:N", title="son cevap"),
                alt.Tooltip("saniye:Q", format=".1f", title="medyan sn"),
            ],
        )
        .properties(height=26 * cells["question_id"].nunique() + 30)
    )


def attempts_frame(attempts: list[AttemptOutcome]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "attempt_id": str(a.attempt_id),
                "question_id": a.question_id,
                "model": a.model_id,
                "konu": TOPICS.get(a.topic, a.topic),
                "zorluk": DIFFICULTIES.get(a.difficulty, a.difficulty),
                "outcome": a.outcome,
                "sonuç": OUTCOMES[a.outcome][0],
                "cevap": a.final_answer or "—",
                "saniye": round(a.elapsed_ms / 1000, 2),
            }
            for a in attempts
        ]
    )


theme.hero(
    "Deney sonuçları",
    "Modellerin doğruluk oranları, güven aralıkları ve hata dağılımları.",
)

try:
    experiments = EXPERIMENTS.validate_python(fetch("/experiments"))
except (ApiError, ValidationError) as exc:
    st.error(str(exc) if isinstance(exc, ApiError) else "Deney listesi beklenen biçimde değil.")
    st.stop()

show_mock = st.toggle("Sahte model deneylerini de göster", key="show_mock")
visible = [e for e in experiments if show_mock or not e.is_mock]
if not visible:
    st.info(
        "Gösterilecek gerçek model deneyi yok. Deney çalıştırmak için:\n\n"
        "`uv run --locked --env-file .env python -m scripts.run_experiment`"
    )
    st.stop()

by_id = {str(e.id): e for e in visible}
experiment = by_id[
    st.selectbox(
        "Deney", list(by_id), format_func=lambda i: experiment_label(by_id[i]), key="experiment"
    )
]
try:
    summary = ExperimentSummary.model_validate(fetch(f"/experiments/{experiment.id}/summary"))
    attempt_list = ATTEMPTS.validate_python(fetch(f"/experiments/{experiment.id}/attempts"))
except (ApiError, ValidationError) as exc:
    st.error(str(exc) if isinstance(exc, ApiError) else "Deney özeti beklenen biçimde değil.")
    st.stop()
if not summary.models:
    st.info("Bu deneyde henüz kayıtlı deneme yok.")
    st.stop()

config = summary.configuration
settings = config.get("settings", {})
if experiment.is_mock:
    st.warning("**Sahte model deneyi.** Sonuçlar gerçek model başarımı olarak yorumlanmamalıdır.")
if summary.planned_attempts and summary.completed_attempts < summary.planned_attempts:
    st.warning(
        f"Deney tamamlanmamış: {summary.completed_attempts}/{summary.planned_attempts} deneme. "
        "Sayılar yalnız kayıtlı denemeleri kapsar."
    )
if experiment.reverified_from:
    st.info(
        f"Bu deney, `{experiment.reverified_from}` deneyindeki kayıtlı model yanıtlarının "
        f"doğrulayıcı v{experiment.verifier_version} ile yeniden doğrulanmasıdır; "
        "modeller yeniden çağrılmadı, süreler kaynak deneye aittir."
    )
digests = config.get("model_digests") or {}
st.caption(
    " · ".join(
        [
            f"Sağlayıcı: {config.get('provider')}",
            f"prompt `{config.get('prompt_version')}`",
            f"doğrulayıcı v{config.get('verifier_version') or '1'}",
            f"sıcaklık {settings.get('temperature')}",
            f"seed {settings.get('seed')}",
            f"veri `{config.get('dataset_version')}` "
            f"(`{str(config.get('dataset_sha256', ''))[:12]}`)",
            *(f"{m} `{(d or 'digest yok')[:12]}`" for m, d in digests.items()),
        ]
    )
)

models = [m.model_id for m in summary.models]
attempts = attempts_frame(attempt_list)

st.subheader("Genel bakış")
for column, model in zip(st.columns(len(summary.models)), summary.models, strict=True):
    with column.container(border=True):
        st.markdown(f"**{model.model_id}**")
        accuracy, valid_only = st.columns(2)
        accuracy.metric(
            "Doğruluk",
            percent(model.accuracy),
            f"{model.outcomes['correct']}/{model.attempts} deneme",
            delta_color="off",
            help="Doğru / tüm denemeler. Hatalı ve doğrulanamayan denemeler paydada kalır.",
        )
        valid = model.outcomes["correct"] + model.outcomes["incorrect"]
        valid_only.metric(
            "Geçerli cevaplarda",
            percent(model.accuracy_valid_only),
            f"{model.outcomes['correct']}/{valid} cevap",
            delta_color="off",
            help="Doğru / (doğru + yanlış). Doğrulanamayan ve hatalı yanıtlar hariçtir.",
        )
        median, p95 = st.columns(2)
        median.metric("Medyan süre", f"{model.median_ms / 1000:.1f} sn")
        p95.metric("p95 süre", f"{model.p95_ms / 1000:.1f} sn")
st.caption(DENOMINATOR_NOTE)

st.subheader("Belirsizlik")
try:
    analysis = ExperimentAnalysis.model_validate(fetch(f"/experiments/{experiment.id}/analysis"))
except (ApiError, ValidationError):
    st.info("Belirsizlik analizi alınamadı.")
else:
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "Model": m.model_id,
                    "Doğruluk": percent(m.accuracy.estimate),
                    "%95 güven aralığı": f"{percent(m.accuracy.low)} – {percent(m.accuracy.high)}",
                    "Tekrarları tutarlı soru": f"{m.consistent_questions}/{analysis.questions}",
                    "Her tekrarda doğru": m.all_correct_questions,
                    "Hiç doğru değil": m.none_correct_questions,
                }
                for m in analysis.models
            ]
        ),
        hide_index=True,
        width="stretch",
    )
    for d in analysis.differences:
        diff = d.difference
        st.markdown(
            f"**{d.model_a} − {d.model_b}:** {diff.estimate:+.1%} "
            f"(%95 GA {diff.low:+.1%} – {diff.high:+.1%}) · "
            f"{d.model_a} {d.a_better_questions} soruda, {d.model_b} "
            f"{d.b_better_questions} soruda daha iyi"
        )
    st.caption(
        f"Doğruluk = doğru / planlanan deneme ({analysis.questions} soru × {analysis.repeats} "
        f"tekrar); kaydı olmayan deneme doğru sayılmaz. Güven aralıkları sorular üzerinden "
        f"eşleştirilmiş bootstrap ile ({analysis.samples} örnek, seed {analysis.seed}) "
        "hesaplanır; tekrarlar bağımsız soru sayılmaz. Aralık sıfırı içeriyorsa fark "
        "bu örneklemle ayırt edilemez."
    )

repeats = config.get("repeats", 1)
if len(models) > 1 or repeats > 1:
    st.subheader("Oylama")
    query = {"experiment": str(experiment.id)}
    try:
        combined = ConsensusSummary.model_validate(fetch(f"/consensus?{urlencode(query)}"))
        per_model = {
            m: ConsensusSummary.model_validate(
                fetch(f"/consensus?{urlencode({**query, 'model': m})}")
            )
            for m in models
        }
    except (ApiError, ValidationError):
        st.info("Oylama sonucu alınamadı.")
    else:
        rows = [consensus_row(f"{m} (kendi tekrarları)", repeats, c) for m, c in per_model.items()]
        if len(models) > 1:
            rows.append(consensus_row("Tüm modeller", len(models) * repeats, combined))
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        missed = [r for r in combined.results if r.outcome != "correct"]
        if missed:
            with st.expander(f"Oylamanın doğru cevap vermediği {len(missed)} soru"):
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Soru": r.question_id,
                                "Sonuç": CONSENSUS_OUTCOMES[r.outcome],
                                "Oylar": ", ".join(f"{k.answer}×{k.votes}" for k in r.clusters)
                                or "—",
                                "Anahtar": r.expected,
                            }
                            for r in missed
                        ]
                    ),
                    hide_index=True,
                    width="stretch",
                )
        st.caption(
            "Her deneme bir oydur; cevaplar anahtar kullanılmadan matematiksel eşitliğe göre "
            "gruplanır, en çok oy alan cevap tek başına öndeyse oylamanın cevabıdır. Eşitlikte "
            "cevap verilmez ve soru doğru sayılmaz. Bozuk ve okunamayan cevaplar çekimserdir. "
            "Oylama doğruluğu = doğru / tüm sorular. Ayrıntı: docs/CONSENSUS.md."
        )

st.subheader("Sonuç dağılımı")
st.altair_chart(outcome_chart(summary), width="stretch")

topic, difficulty = st.columns(2, gap="large")
with topic:
    st.subheader("Konuya göre doğruluk")
    st.altair_chart(group_chart(summary, "by_topic", TOPICS), width="stretch")
with difficulty:
    st.subheader("Zorluğa göre doğruluk")
    st.altair_chart(group_chart(summary, "by_difficulty", DIFFICULTIES), width="stretch")
st.caption("Çubuk üstündeki sayılar doğru / deneme sayısıdır; küçük gruplarda oranlar oynaktır.")

st.subheader("Model süreleri")
st.altair_chart(latency_chart(attempts, models), width="stretch")
st.caption("Kutu: çeyrekler arası aralık, çizgi: medyan, uçlar: en kısa ve en uzun deneme.")

st.subheader("Soru bazında sonuçlar")
st.altair_chart(question_grid(attempts, models), width="stretch")

st.subheader("Denemeler")
model_filter, topic_filter, outcome_filter = st.columns(3)
picked_models = model_filter.multiselect("Model", models, default=models, key="f_model")
picked_topics = topic_filter.multiselect(
    "Konu", sorted(attempts["konu"].unique()), default=None, key="f_topic", placeholder="Tümü"
)
picked_outcomes = outcome_filter.multiselect(
    "Sonuç", sorted(attempts["sonuç"].unique()), default=None, key="f_outcome", placeholder="Tümü"
)
rows = attempts[attempts["model"].isin(picked_models)]
if picked_topics:
    rows = rows[rows["konu"].isin(picked_topics)]
if picked_outcomes:
    rows = rows[rows["sonuç"].isin(picked_outcomes)]
rows = rows.reset_index(drop=True)
table = st.dataframe(
    rows.drop(columns=["attempt_id", "outcome"]).rename(
        columns={"question_id": "soru", "saniye": "süre (sn)"}
    ),
    hide_index=True,
    width="stretch",
    on_select="rerun",
    selection_mode="single-row",
    key=f"attempts_{experiment.id}",
)
st.caption(f"{len(rows)} deneme gösteriliyor. Ayrıntı için bir satır seç.")

export_csv, export_json = st.columns(2)
export_csv.download_button(
    "Denemeleri CSV indir",
    attempts.drop(columns=["outcome"]).to_csv(index=False).encode("utf-8"),
    file_name=f"deney-{experiment.id}.csv",
    mime="text/csv",
    width="stretch",
)
export_json.download_button(
    "Özeti JSON indir",
    json.dumps(summary.model_dump(mode="json"), ensure_ascii=False, indent=2).encode("utf-8"),
    file_name=f"deney-{experiment.id}-ozet.json",
    mime="application/json",
    width="stretch",
)

if table.selection.rows:
    attempt_id = rows.iloc[table.selection.rows[0]]["attempt_id"]
    try:
        detail = AttemptResponse.model_validate(fetch(f"/attempts/{attempt_id}"))
    except (ApiError, ValidationError):
        st.error("Deneme ayrıntısı yüklenemedi.")
    else:
        with st.container(border=True):
            show_result(detail)
