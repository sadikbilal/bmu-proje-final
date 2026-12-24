"""FastAPI uygulamasının giriş noktası."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import JSONResponse, RedirectResponse

from backend.database import make_engine
from backend.live import LiveMiddleware
from backend.routes import router


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


def health() -> HealthResponse:
    """API'nin çalıştığını bildirir; veritabanı veya model bağlantısını kontrol etmez."""
    return HealthResponse()


class WebFiles(StaticFiles):
    """Tarayıcı her açılışta sürümü sorar; güncellenen arayüzün eski kopyası gösterilmez."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


WEB_DIR = Path(__file__).resolve().parents[1] / "web"


def create_app(engine: Engine | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = engine if engine is not None else make_engine()
        try:
            yield
        finally:
            if engine is None:
                app.state.engine.dispose()

    app = FastAPI(
        title="BMU — Soru Çözümü ve Cevap Doğrulama",
        description="Matematik çözümleri ve model karşılaştırmaları için API.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_api_route("/health", health, response_model=HealthResponse, tags=["Sistem"])
    app.include_router(router)
    app.add_middleware(LiveMiddleware)
    # Laptoptan uzaktan bağlanınca ilk açılış hızlansın: metin ve JSON sıkıştırılır.
    app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=6)
    # Tek sayfalık web arayüzü; aynı kaynaktan API'yi çağırır.
    app.mount("/app", WebFiles(directory=WEB_DIR, html=True), name="web")
    app.add_api_route("/", lambda: RedirectResponse("/app/"), include_in_schema=False)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request, exc):
        # SQL, bağlantı adresi ve parolayı HTTP yanıtına taşımayız.
        return JSONResponse(
            status_code=503,
            content={
                "detail": {
                    "code": "database_unavailable",
                    "message": "Veritabanı işlemi tamamlanamadı.",
                }
            },
        )

    return app


app = create_app()
