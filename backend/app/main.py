"""
Application FastAPI principale â€” Tuteur PÃ©dagogique Intelligent.
Couche 2 : API avec authentification, sessions, HTTPS et streaming SSE.
"""
import sys
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if sys.stderr and hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import time
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.database import init_db

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialisation au dÃ©marrage."""
    log.info("Starting Tuteur PÃ©dagogique Intelligent", env=settings.environment)

    # Initialiser la base de donnÃ©es
    try:
        await init_db()
        log.info("Database initialized")
    except Exception as e:
        log.error("Database initialization failed", error=str(e))
        raise RuntimeError("Database initialization failed; check PostgreSQL and DATABASE_URL") from e

    # CrÃ©er les comptes de dÃ©monstration si activÃ©
    if settings.demo_mode:
        try:
            from app.core.demo import create_demo_accounts
            await create_demo_accounts()
            log.info("Demo accounts ready")
        except Exception as e:
            log.warning("Demo account creation failed (non-blocking)", error=str(e))

    # VÃ©rifier la configuration LLM
    if not settings.has_llm:
        log.warning(
            "LLM_NOT_CONFIGURED",
            hint="Configure GEMINI_API_KEY or OPENROUTER_API_KEY for free-first inference, or enable local Ollama in .env",
        )

    yield

    log.info("Shutting down")


app = FastAPI(
    title="Tuteur PÃ©dagogique Intelligent",
    description="API du tuteur pÃ©dagogique intelligent â€” BF1 Ã  BF8, T1 Ã  T10",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ===== Middleware =====

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def add_timing_header(request: Request, call_next):
    """Mesure la latence de chaque requÃªte (BNF2)."""
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = int((time.perf_counter() - start) * 1000)
    response.headers["X-Response-Time"] = f"{duration_ms}ms"
    return response


# ===== Gestionnaire d'erreurs =====

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    try:
        log.error("Unhandled exception", path=request.url.path, error=str(exc), exc_info=True)
    except Exception:
        pass
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Une erreur interne est survenue. Veuillez réessayer."},
    )


# ===== Routes =====

from app.api.routes import auth, chat, exercises, courses, progress, teacher
from app.api.routes import learning_path, notifications, achievements, assignments

app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(exercises.router)
app.include_router(courses.router)
app.include_router(progress.router)
app.include_router(teacher.router)
app.include_router(learning_path.router)
app.include_router(notifications.router)
app.include_router(achievements.router)
app.include_router(assignments.router)


@app.get("/", tags=["SantÃ©"])
async def root():
    return {
        "app": "Tuteur PÃ©dagogique Intelligent",
        "version": "1.0.0",
        "status": "opÃ©rationnel",
        "llm_configured": settings.has_llm,
        "llm_providers": [provider for provider, _ in settings.llm_candidates()],
        "llm_model": settings.active_llm_model if settings.has_llm else "non configurÃ©",
        "docs": "/docs",
    }


@app.get("/health", tags=["SantÃ©"])
async def health():
    """Verify the API and its PostgreSQL connection before reporting healthy."""
    from sqlalchemy import text
    from app.core.database import AsyncSessionLocal

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception as exc:
        log.warning("Health check database unavailable", error=str(exc))
        raise HTTPException(status_code=503, detail="Database unavailable") from exc
    return {"status": "ok", "environment": settings.environment, "database": "ok"}
