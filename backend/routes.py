from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.analysis import ExperimentAnalysis, analyze_experiment
from backend.api_models import (
    AttemptResponse,
    CascadeAttempt,
    CascadeResponse,
    CascadeSolveRequest,
    DatasetId,
    PerturbSolveRequest,
    PerturbSolveResponse,
    PhotoAttemptInfo,
    PhotoPoolQuestion,
    PhotoReadRequest,
    PhotoReadResponse,
    PhotoSolveRequest,
    PhotoSolveResponse,
    ProviderInfo,
    PublicQuestion,
    SolveCustomRequest,
    SolveRequest,
    SubjectSolveRequest,
    SubjectSolveResponse,
    VisionSolveRequest,
)
from backend.attempts import add_attempt, solve_question
from backend.consensus import ConsensusSummary, cached_consensus
from backend.database import get_session
from backend.db_models import AttemptRow, ExperimentRow, QuestionRow, VerificationRow
from backend.experiments import (
    AttemptOutcome,
    ExperimentInfo,
    ExperimentSummary,
    list_experiments,
    load_outcomes,
    summarize_experiment,
)
from backend.live import LiveInfo, snapshot
from backend.perturbation import can_perturb, perturb_question
from backend.providers.models import ProviderResponse
from backend.providers.ollama import ollama_models
from backend.questions import Question
from backend.verification.grouping import GroupRequest, GroupResult, group_answers
from backend.verification.models import VerificationResult
from backend.verification.steps import verify_solution_steps

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]


def not_found(code: str, message: str) -> HTTPException:
    return HTTPException(status_code=404, detail={"code": code, "message": message})


def public_question(row: QuestionRow) -> PublicQuestion:
    question = Question.model_validate(row.payload)
    return PublicQuestion(
        id=question.id,
        text=question.text,
        topic=question.topic,
        difficulty=question.difficulty,
        domain=question.domain,
        assumptions=question.assumptions,
        dataset_id=row.dataset_id,
        dataset_version=row.dataset_version,
        dataset_sha256=row.dataset_sha256,
    )


@router.get("/questions", response_model=list[PublicQuestion], tags=["Sorular"])
def list_questions(
    session: SessionDep,
    dataset_version: str = Query(default="1.0.0", pattern=r"^\d+\.\d+\.\d+$", max_length=30),
    dataset_id: DatasetId = "bmu-development",
):
    rows = session.scalars(
        select(QuestionRow)
        .where(
            QuestionRow.dataset_id == dataset_id,
            QuestionRow.dataset_version == dataset_version,
        )
        .order_by(QuestionRow.question_id)
    ).all()
    return [public_question(row) for row in rows]


@router.get("/providers", response_model=list[ProviderInfo], tags=["Çözümler"])
def list_providers():
    return [
        ProviderInfo(id="mock", label="Sahte model", models=["mock-v1"], is_mock=True),
        ProviderInfo(
            id="ollama", label="Yerel model (Ollama)", models=list(ollama_models()), is_mock=False
        ),
    ]


@router.get("/live/{session_id}", response_model=LiveInfo, tags=["Çözümler"])
def live(session_id: str):
    """`X-Canli-Id` başlığıyla başlatılan çözümün o anki durumu; bekleme ekranı içindir."""
    return snapshot(session_id)


@router.post("/solve", response_model=AttemptResponse, status_code=201, tags=["Çözümler"])
def solve(body: SolveRequest, session: SessionDep):
    row = session.get(QuestionRow, (body.dataset_id, body.dataset_version, body.question_id))
    if row is None:
        raise not_found("question_not_found", "Soru veya veri kümesi sürümü bulunamadı.")
    question = Question.model_validate(row.payload)
    public = public_question(row)
    session.commit()  # Sağlayıcı beklenirken DB transaction/bağlantısı tutulmaz.
    scenario = body.scenario if body.provider == "mock" else None
    provider, verification = solve_question(
        question, body.provider, body.model_id, body.settings, scenario
    )
    now, attempt_id, experiment_id = datetime.now(UTC), uuid4(), uuid4()
    # Deney, deneme ve doğrulama ya birlikte kaydedilir ya da tamamı geri alınır.
    with session.begin():
        session.add(
            ExperimentRow(
                id=experiment_id,
                created_at=now,
                kind="interactive",
                configuration={
                    "dataset_id": body.dataset_id,
                    "dataset_version": body.dataset_version,
                    "dataset_sha256": public.dataset_sha256,
                    "provider": body.provider,
                    "model_id": body.model_id,
                    "prompt_version": provider.prompt_version,
                    "scenario": scenario,
                    "settings": body.settings.model_dump(mode="json"),
                    "is_mock": provider.is_mock,
                },
            )
        )
        session.flush()
        add_attempt(
            session,
            attempt_id=attempt_id,
            experiment_id=experiment_id,
            created_at=now,
            dataset_id=body.dataset_id,
            dataset_version=body.dataset_version,
            question_id=body.question_id,
            provider=provider,
            verification=verification,
        )
    step_verification = (
        verify_solution_steps(provider.solution.steps) if provider.solution else None
    )
    reflection = None
    if (
        body.enable_reflection
        and provider.solution
        and step_verification
        and step_verification.has_calculation_error
    ):
        from backend.verification.reflection import run_reflection_loop

        reflection = run_reflection_loop(
            question=question,
            original_solution=provider.solution,
            step_analysis=step_verification,
            provider_id=body.provider,
            model_id=body.model_id,
            settings=body.settings,
            original_raw_response=provider.raw_response or "",
            original_verification=verification,
        )

    return AttemptResponse(
        id=attempt_id,
        experiment_id=experiment_id,
        created_at=now,
        question=public,
        provider=provider,
        verification=verification,
        step_verification=step_verification,
        reflection=reflection,
    )


@router.post("/solve_v3", response_model=CascadeResponse, tags=["Çözümler"])
def solve_v3(body: CascadeSolveRequest, session: SessionDep):
    """v3 kademeli çözücü: hızlı model 3 kez çözer, oybirliği yoksa güçlü modele aktarılır.

    Karar cevap anahtarı kullanmaz; anahtar (kayıtlı sorunun anahtarı ya da `expected`)
    yalnız son cevabı puanlamak için kullanılır.
    """
    from backend import cascade
    from backend.cascade import in_english
    from backend.live import TRANSLATION
    from backend.live import current as live_session
    from backend.options import text_options
    from backend.providers import question_input
    from backend.providers.models import QuestionInput
    from backend.translation import turkish_steps
    from backend.verification import verify_answer
    from backend.verification.models import VerificationRequest

    expected = body.expected.strip() if body.expected else None
    if body.question_id is not None:
        row = session.get(QuestionRow, (body.dataset_id, body.dataset_version, body.question_id))
        if row is None:
            raise not_found("question_not_found", "Soru veya veri kümesi sürümü bulunamadı.")
        question = Question.model_validate(row.payload)
        session.commit()
        q_input, expected = question_input(question), expected or question.answer.value
    else:
        session.commit()
        q_input = QuestionInput(
            id="CUSTOM-001", text=body.text.strip(), domain="real", assumptions=("Reel sayılar",)
        )
    result = cascade.solve(q_input, use_cache=body.use_cache)
    shown = result.solution
    if (session_live := live_session.get()) and shown and in_english(shown.steps):
        session_live.track(TRANSLATION)
    steps, translated = turkish_steps(shown.steps, shown.model) if shown else ([], False)

    def attempt(a: cascade.Attempt) -> CascadeAttempt:
        return CascadeAttempt(
            model=a.model,
            seed=a.seed,
            elapsed_s=a.elapsed_s,
            status=a.status,
            final_answer=a.final_answer,
            output_tokens=a.output_tokens,
        )

    options = text_options(q_input.text)
    chosen = options.get(result.final_answer or "")
    letter = expected.rstrip(").").upper() if expected else ""
    if letter in options:
        expected = options[letter]
    verification = (
        verify_answer(
            VerificationRequest(candidate=chosen or result.final_answer, expected=expected)
        )
        if expected and result.final_answer
        else None
    )
    if verification and chosen and letter in options:
        same = result.final_answer == letter
        verification.status = "correct" if same else "incorrect"
        verification.reason = "option_match" if same else "option_mismatch"
        verification.normalized_expected = f"{letter}) {expected}"
    return CascadeResponse(
        final_answer=result.final_answer,
        choice_value=chosen,
        confidence=result.confidence,
        escalated=result.escalated,
        elapsed_s=result.elapsed_s,
        restatement=shown.restatement if shown else None,
        steps=steps,
        steps_translated=translated,
        solved_by=shown.model if shown else None,
        stage1=[attempt(a) for a in result.stage1],
        stage2=attempt(result.stage2) if result.stage2 else None,
        verification=verification,
        step_verification=verify_solution_steps(steps) if steps else None,
        cache_hit=result.cache_hit,
    )


def _prepared_photo(image: str) -> str:
    from backend.photo import PhotoError, normalize_image

    try:
        return normalize_image(image)
    except PhotoError as exc:
        raise HTTPException(422, {"code": "bad_photo", "message": str(exc)}) from exc


@router.get("/photo/pool", response_model=list[PhotoPoolQuestion], tags=["Fotoğraf"])
def photo_pool_questions():
    """Bu bilgisayardaki fotoğraflı sorular; yerel klasör yoksa boş liste döner."""
    from backend.photo_pool import load

    return load()


@router.get("/photo/pool/{question_id}.png", response_class=FileResponse, tags=["Fotoğraf"])
def photo_pool_image(question_id: str):
    from backend.photo_pool import image_path

    path = image_path(question_id)
    if path is None:
        raise HTTPException(404, {"code": "photo_not_found", "message": "Soru görseli yok."})
    headers = {"Cache-Control": "private, max-age=86400"}
    return FileResponse(path, media_type="image/png", headers=headers)


@router.post("/photo/read", response_model=PhotoReadResponse, tags=["Fotoğraf"])
def photo_read(body: PhotoReadRequest):
    """Fotoğraftaki soruyu yazıya döker; arayüz metni kullanıcıya düzeltmesi için gösterir."""
    from time import perf_counter

    from backend.photo import PhotoError, read_photo, reader_model

    image, started = _prepared_photo(body.image), perf_counter()
    try:
        reading = read_photo(image)
    except PhotoError as exc:
        raise HTTPException(502, {"code": "photo_unreadable", "message": str(exc)}) from exc
    return PhotoReadResponse(
        text=reading.as_text(),
        has_figure=bool(reading.sekil.strip()),
        model=reader_model(),
        elapsed_s=perf_counter() - started,
    )


@router.post("/photo/solve", response_model=PhotoSolveResponse, tags=["Fotoğraf"])
def photo_solve(body: PhotoSolveRequest):
    """Fotoğraftaki (şekilli) soruyu çözer; cevaplar anahtar kullanılmadan oylanır."""
    from backend.options import text_options
    from backend.photo import matches_key, solve_photo
    from backend.translation import turkish_steps

    text = body.text.strip() if body.text else None
    options = text_options(text or body.read_text or "")
    result = solve_photo(_prepared_photo(body.image), text or None, options=options)
    shown = result.solution
    steps, translated = turkish_steps(shown.steps, shown.model) if shown else ([], False)
    expected = body.expected.strip() if body.expected else None
    return PhotoSolveResponse(
        answer=result.answer,
        choice=shown.choice if shown else None,
        result=shown.result if shown else None,
        level=result.level,
        votes=result.votes,
        elapsed_s=result.elapsed_s,
        steps=steps,
        steps_translated=translated,
        attempts=[
            PhotoAttemptInfo(
                model=a.model,
                seed=a.seed,
                elapsed_s=a.elapsed_s,
                status=a.status,
                choice=a.choice,
                result=a.result,
                out_of_time=a.out_of_time,
            )
            for a in result.attempts
        ],
        correct=matches_key(shown, expected) if shown and expected else None,
    )


@router.post("/v3/warm", tags=["Çözümler"])
def v3_warm() -> dict[str, bool]:
    """Hızlı modeli önceden yükler; arayüz, soru seçilince çağırır."""
    from backend import cascade

    return {"ready": cascade.warm_up()}


@router.get("/v3/status", tags=["Çözümler"])
def v3_status():
    """Aktif kademeli çözücü ayarları, önbellek istatistikleri ve yerel model durumu."""
    from backend import cascade
    from backend.providers.ollama import model_digests

    config = cascade.CascadeConfig.from_env()
    models = sorted({config.stage1.model, config.stage2.model, *ollama_models()})
    digests = model_digests(models)
    return {
        "prompt": config.prompt,
        "early_stop": config.early_stop,
        "stage1": {
            "model": config.stage1.model,
            "think": config.stage1.think,
            "samples": config.stage1.samples,
            "num_predict": config.stage1.num_predict,
            "num_ctx": config.stage1.num_ctx,
            "installed": digests.get(config.stage1.model) is not None,
        },
        "stage2": {
            "model": config.stage2.model,
            "think": config.stage2.think,
            "num_predict": config.stage2.num_predict,
            "num_ctx": config.stage2.num_ctx,
            "installed": digests.get(config.stage2.model) is not None,
        },
        "cache": cascade.cache_stats(),
        "models": [
            {"id": m, "installed": digests.get(m) is not None, "digest": digests.get(m)}
            for m in models
        ],
    }


@router.post("/solve_subject", response_model=SubjectSolveResponse, tags=["Çözümler"])
def solve_subject(body: SubjectSolveRequest):
    """Çoklu ders (Fizik, Kimya, Biyoloji, Türkçe, Tarih, Coğrafya, Genel) çözümü.

    Matematik soruları için SymPy doğrulamalı `/solve_v3` ucu tercih edilmelidir.
    """
    from time import perf_counter

    import httpx

    from backend import cascade
    from backend.providers.ollama import ollama_url, token_usage
    from backend.providers.parsing import parse_solution
    from backend.providers.prompts import build_subject_messages

    config = cascade.CascadeConfig.from_env()
    model_id = body.model_id or config.stage1.model
    schema = {
        "type": "object",
        "properties": {
            "restatement": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "string"}, "maxItems": 12},
            "final_answer": {"type": ["string", "number"]},
        },
        "required": ["restatement", "steps", "final_answer"],
    }
    payload = {
        "model": model_id,
        "messages": build_subject_messages(body.subject, body.text.strip()),
        "stream": False,
        "keep_alive": "30m",
        "format": schema,
        "options": {
            "temperature": body.temperature,
            "num_predict": body.max_output_tokens,
            "num_ctx": 8192,
        },
    }
    if body.think is not None:
        payload["think"] = body.think
    started = perf_counter()
    try:
        reply = httpx.post(f"{ollama_url()}/api/chat", json=payload, timeout=300)
        reply.raise_for_status()
        data = reply.json()
    except httpx.TimeoutException:
        return SubjectSolveResponse(
            subject=body.subject,
            model=model_id,
            status="timeout",
            elapsed_s=perf_counter() - started,
        )
    except (httpx.HTTPError, ValueError):
        return SubjectSolveResponse(
            subject=body.subject,
            model=model_id,
            status="provider_error",
            elapsed_s=perf_counter() - started,
        )
    elapsed = perf_counter() - started
    usage = token_usage(data)
    tokens = usage.output_tokens if usage else None
    if data.get("done_reason") == "length":
        return SubjectSolveResponse(
            subject=body.subject,
            model=model_id,
            status="truncated",
            elapsed_s=elapsed,
            output_tokens=tokens,
        )
    try:
        sol = parse_solution(data.get("message", {}).get("content", ""))
    except ValueError:
        return SubjectSolveResponse(
            subject=body.subject,
            model=model_id,
            status="malformed_json",
            elapsed_s=elapsed,
            output_tokens=tokens,
        )
    return SubjectSolveResponse(
        subject=body.subject,
        model=model_id,
        status="success",
        restatement=sol.restatement,
        steps=list(sol.steps),
        final_answer=sol.final_answer,
        elapsed_s=elapsed,
        output_tokens=tokens,
    )


@router.post("/solve_vision", response_model=SubjectSolveResponse, tags=["Çözümler"])
def solve_vision(body: VisionSolveRequest):
    """Görselden (fotoğraf/şekil) yerel Vision modeliyle (varsayılan gemma4:12b) soru çözer."""
    import os
    from time import perf_counter

    import httpx

    from backend.providers.ollama import ollama_url, token_usage
    from backend.providers.parsing import parse_solution
    from backend.providers.prompts import SUBJECT_LABELS

    model_id = body.model_id or os.environ.get("BMU_VISION_MODEL", "gemma4:12b")
    label = SUBJECT_LABELS.get(body.subject, "Genel")
    schema = {
        "type": "object",
        "properties": {
            "restatement": {"type": "string"},
            "steps": {"type": "array", "items": {"type": "string"}, "maxItems": 12},
            "final_answer": {"type": ["string", "number"]},
        },
        "required": ["restatement", "steps", "final_answer"],
    }
    image_b64 = body.image_base64.strip()
    if "," in image_b64 and image_b64.startswith("data:"):
        image_b64 = image_b64.split(",", 1)[1]
    payload = {
        "model": model_id,
        "messages": [
            {
                "role": "system",
                "content": (
                    f"Deneyimli bir YKS {label} öğretmenisin. Görseldeki soruyu dikkatle "
                    "oku ve Türkçe olarak adım adım çöz. Yanıtın yalnız şu JSON nesnesi olsun: "
                    '{"restatement": "...", "steps": ["..."], "final_answer": ...}.'
                ),
            },
            {
                "role": "user",
                "content": body.text.strip(),
                "images": [image_b64],
            },
        ],
        "stream": False,
        "keep_alive": "15m",
        "format": schema,
        "think": body.think,
        "options": {
            "temperature": body.temperature,
            "num_predict": body.max_output_tokens,
            "num_ctx": 8192,
        },
    }
    started = perf_counter()
    try:
        reply = httpx.post(f"{ollama_url()}/api/chat", json=payload, timeout=300)
        reply.raise_for_status()
        data = reply.json()
    except httpx.TimeoutException:
        return SubjectSolveResponse(
            subject=body.subject,
            model=model_id,
            status="timeout",
            elapsed_s=perf_counter() - started,
        )
    except (httpx.HTTPError, ValueError):
        return SubjectSolveResponse(
            subject=body.subject,
            model=model_id,
            status="provider_error",
            elapsed_s=perf_counter() - started,
        )
    elapsed = perf_counter() - started
    usage = token_usage(data)
    tokens = usage.output_tokens if usage else None
    if data.get("done_reason") == "length":
        return SubjectSolveResponse(
            subject=body.subject,
            model=model_id,
            status="truncated",
            elapsed_s=elapsed,
            output_tokens=tokens,
        )
    try:
        sol = parse_solution(data.get("message", {}).get("content", ""))
    except ValueError:
        return SubjectSolveResponse(
            subject=body.subject,
            model=model_id,
            status="malformed_json",
            elapsed_s=elapsed,
            output_tokens=tokens,
        )
    return SubjectSolveResponse(
        subject=body.subject,
        model=model_id,
        status="success",
        restatement=sol.restatement,
        steps=list(sol.steps),
        final_answer=sol.final_answer,
        elapsed_s=elapsed,
        output_tokens=tokens,
    )


@router.post("/solve_custom", response_model=AttemptResponse, status_code=201, tags=["Çözümler"])
def solve_custom(body: SolveCustomRequest):
    """Kullanıcının serbestçe girdiği matematik sorusunu seçilen modele çözdürür ve doğrular."""
    from backend.attempts import make_provider
    from backend.providers.models import ProviderRequest, QuestionInput
    from backend.providers.prompts import CURRENT_PROMPT, MOCK_PROMPT
    from backend.verification import verify_answer
    from backend.verification.models import VerificationRequest

    expected_val = body.expected.strip() if body.expected else None
    q_input = QuestionInput(
        id="DEV-ARI-001" if body.provider == "mock" else "CUSTOM-001",
        text=body.text.strip(),
        domain="real",
        assumptions=("Reel sayılar",),
    )
    req = ProviderRequest(
        question=q_input,
        model_id=body.model_id,
        prompt_version=MOCK_PROMPT if body.provider == "mock" else CURRENT_PROMPT,
        settings=body.settings,
    )
    if body.provider == "mock":
        from backend.providers.models import Solution

        mock_sol = Solution(
            restatement="Özel soru çözümü",
            steps=["1. adım: Özel soru adımı."],
            final_answer=expected_val or "7",
        )
        provider = ProviderResponse(
            status="success",
            provider_id="mock",
            model_id=body.model_id,
            prompt_version=MOCK_PROMPT,
            settings=body.settings,
            is_mock=True,
            scenario="correct",
            elapsed_ms=10.0,
            raw_response=mock_sol.model_dump_json(),
            solution=mock_sol,
        )
    else:
        provider = make_provider(body.provider, None).generate(req)
    verification = (
        verify_answer(
            VerificationRequest(
                candidate=provider.solution.final_answer,
                expected=expected_val,
            )
        )
        if expected_val and provider.solution
        else None
    )

    step_verification = (
        verify_solution_steps(provider.solution.steps) if provider.solution else None
    )
    reflection = None
    if (
        body.enable_reflection
        and provider.solution
        and step_verification
        and step_verification.has_calculation_error
    ):
        from backend.verification.reflection import run_reflection_loop

        reflection = run_reflection_loop(
            question=q_input,
            original_solution=provider.solution,
            step_analysis=step_verification,
            provider_id=body.provider,
            model_id=body.model_id,
            settings=body.settings,
            original_raw_response=provider.raw_response or "",
            original_verification=verification,
            expected_answer=expected_val,
        )

    now, attempt_id, experiment_id = datetime.now(UTC), uuid4(), uuid4()
    public = PublicQuestion(
        id="OZEL-001",
        text=body.text.strip(),
        topic="Özel Soru",
        difficulty="Serbest",
        domain="real",
        assumptions=["Reel sayılar"],
        dataset_id="custom",
        dataset_version="1.0.0",
        dataset_sha256="",
    )
    return AttemptResponse(
        id=attempt_id,
        experiment_id=experiment_id,
        created_at=now,
        question=public,
        provider=provider,
        verification=verification,
        step_verification=step_verification,
        reflection=reflection,
    )


@router.get("/attempts/{attempt_id}", response_model=AttemptResponse, tags=["Çözümler"])
def get_attempt(attempt_id: UUID, session: SessionDep):
    row = session.get(AttemptRow, attempt_id)
    if row is None:
        raise not_found("attempt_not_found", "Çözüm kaydı bulunamadı.")
    question = session.get(QuestionRow, (row.dataset_id, row.dataset_version, row.question_id))
    verification = session.get(VerificationRow, attempt_id)
    provider_resp = ProviderResponse.model_validate(row.provider_response)
    step_verification = (
        verify_solution_steps(provider_resp.solution.steps) if provider_resp.solution else None
    )
    return AttemptResponse(
        id=row.id,
        experiment_id=row.experiment_id,
        created_at=row.created_at,
        question=public_question(question),
        provider=provider_resp,
        verification=VerificationResult.model_validate(verification.payload)
        if verification
        else None,
        step_verification=step_verification,
    )


@router.get("/experiments", response_model=list[ExperimentInfo], tags=["Deneyler"])
def experiments(
    session: SessionDep, kind: Annotated[Literal["batch", "interactive"] | None, Query()] = "batch"
):
    return list_experiments(session, kind)


@router.get(
    "/experiments/{experiment_id}/attempts",
    response_model=list[AttemptOutcome],
    tags=["Deneyler"],
)
def experiment_attempts(experiment_id: UUID, session: SessionDep):
    if session.get(ExperimentRow, experiment_id) is None:
        raise not_found("experiment_not_found", "Deney bulunamadı.")
    return load_outcomes(session, experiment_id)


@router.get(
    "/experiments/{experiment_id}/summary", response_model=ExperimentSummary, tags=["Deneyler"]
)
def experiment_summary(experiment_id: UUID, session: SessionDep):
    summary = summarize_experiment(session, experiment_id)
    if summary is None:
        raise not_found("experiment_not_found", "Deney bulunamadı.")
    return summary


@router.get(
    "/experiments/{experiment_id}/analysis", response_model=ExperimentAnalysis, tags=["Deneyler"]
)
def experiment_analysis(experiment_id: UUID, session: SessionDep):
    """Soru düzeyinde eşleştirilmiş bootstrap; tekrarlar bağımsız soru sayılmaz."""
    analysis = analyze_experiment(session, experiment_id)
    if analysis is None:
        raise not_found("experiment_not_found", "Toplu deney bulunamadı.")
    return analysis


@router.get("/consensus", response_model=ConsensusSummary, tags=["Deneyler"])
def consensus(
    session: SessionDep,
    experiment: Annotated[list[UUID], Query(min_length=1, max_length=10)],
    model: Annotated[list[str] | None, Query(max_length=10)] = None,
):
    """Seçilen deneylerin denemeleriyle soru başına oylama; modelleri yeniden çağırmaz.

    `model` verilirse yalnız o modellerin oyları sayılır.
    """
    try:
        return cached_consensus(session, experiment, model)
    except LookupError as exc:
        raise not_found("experiment_not_found", "Deney bulunamadı.") from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail={"code": "invalid_consensus", "message": str(exc)}
        ) from exc


@router.post("/group", response_model=GroupResult, tags=["Çözümler"])
def group(request: GroupRequest) -> GroupResult:
    """Cevapları anahtar kullanmadan eşdeğerliğe göre kümeler; canlı oylama ekranı içindir."""
    return group_answers([request])[0]


@router.post(
    "/questions/{question_id}/perturb-solve",
    response_model=PerturbSolveResponse,
    tags=["Çözümler"],
)
def perturb_and_solve_question(
    question_id: str,
    body: PerturbSolveRequest,
    session: SessionDep,
) -> PerturbSolveResponse:
    """Sorudaki katsayıları değiştirerek modelin ezber mi yaptığını canlı analiz eder."""
    row = session.get(QuestionRow, (body.dataset_id, body.dataset_version, question_id))
    if row is None:
        raise not_found("question_not_found", f"Soru bulunamadı: {question_id}")
    question = Question.model_validate(row.payload)

    if not can_perturb(question):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "unsupported_question_type",
                "message": (
                    f"Bu soru türü ({question.problem.kind}) pertürbasyon için uygun değildir. "
                    "Yalnızca aritmetik, lineer denklem ve polinom soruları pertürbe edilebilir."
                ),
            },
        )

    # 1. Orijinal soruyu çöz
    provider_orig, verif_orig = solve_question(
        question=question,
        provider_id=body.provider,
        model_id=body.model_id,
        settings=body.settings,
    )
    orig_cand = provider_orig.solution.final_answer if provider_orig.solution else None
    orig_ok = verif_orig is not None and verif_orig.status == "correct"
    orig_steps = provider_orig.solution.steps if provider_orig.solution else []

    # 2. Pertürbe et ve çöz
    perturbed = perturb_question(question, delta=body.delta)
    provider_pert, verif_pert = solve_question(
        question=perturbed,
        provider_id=body.provider,
        model_id=body.model_id,
        settings=body.settings,
    )
    pert_cand = provider_pert.solution.final_answer if provider_pert.solution else None
    pert_ok = verif_pert is not None and verif_pert.status == "correct"
    pert_steps = provider_pert.solution.steps if provider_pert.solution else []

    # Teşhis
    memorized = orig_ok and not pert_ok
    if orig_ok and pert_ok:
        verdict = "robust_reasoning"
        msg = (
            "🌟 Saf Akıl Yürütme: Model sayısal katsayılar değiştiğinde de "
            "doğru sonuca ulaştı (Ezber yok, genelleştirme başarılı)."
        )
    elif memorized:
        verdict = "memorization_detected"
        msg = (
            "⚠️ Ezber / Kirlenme Tespit Edildi: Model orijinal soruyu bildiği halde "
            "sayılar değiştiğinde başarısız oldu (Sayılara şartlanma)."
        )
    elif not orig_ok and not pert_ok:
        verdict = "failed_both"
        msg = "Model bu sorunun her iki varyantında da doğru sonuca ulaşamadı."
    else:
        verdict = "perturbed_only"
        msg = "Model orijinal soruda takıldı ancak pertürbe edilmiş varyantı doğru çözdü."

    return PerturbSolveResponse(
        question_id=question.id,
        topic=question.topic,
        can_perturb=True,
        delta=body.delta,
        original_text=question.text,
        original_expected=question.answer.value,
        original_answer=orig_cand,
        original_correct=orig_ok,
        original_steps=orig_steps,
        perturbed_text=perturbed.text,
        perturbed_expected=perturbed.answer.value,
        perturbed_answer=pert_cand,
        perturbed_correct=pert_ok,
        perturbed_steps=pert_steps,
        memorization_detected=memorized,
        verdict=verdict,
        verdict_message=msg,
    )
