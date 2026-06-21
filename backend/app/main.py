from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.dependencies import get_embedding_service, get_vector_service
from app.api.documents import router as documents_router
from app.api.history import router as history_router
from app.api.search import router as search_router
from app.api.upload import router as upload_router
from app.config.settings import get_settings
from app.database.session import init_db
from app.utils.logging import configure_logging

from contextlib import asynccontextmanager

configure_logging()
settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources, validate model reachability on startup, and release connections on shutdown."""
    init_db()
    get_embedding_service().load_model()
    get_vector_service()

    # Startup validation of LLM Provider and Model reachability
    from app.llm.provider import get_provider
    import httpx

    provider_name = settings.llm_provider
    env = {
        "LLM_PROVIDER": provider_name,
        "OLLAMA_MODEL": settings.ollama_model,
        "OLLAMA_BASE_URL": settings.ollama_base_url,
        "OPENAI_MODEL": settings.openai_model,
        "OPENAI_API_KEY": settings.openai_api_key,
        "NEMOTRON_MODEL": settings.nemotron_model,
        "NEMOTRON_BASE_URL": settings.nemotron_base_url,
        "NEMOTRON_API_KEY": settings.nemotron_api_key,
    }

    if provider_name == "ollama":
        from app.utils.model_utils import model_mode, is_cloud_model

        mode = model_mode(settings.ollama_model or "")
        logger.info(f"LLM Provider : {settings.llm_provider}")
        logger.info(f"Model        : {settings.ollama_model}")
        logger.info(f"Mode         : {mode}")
        logger.info(f"Server       : {settings.ollama_base_url}")

        # Step 1 — Verify Ollama server is reachable (always required)
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(f"{settings.ollama_base_url}/api/tags")
                resp.raise_for_status()
        except Exception as e:
            raise RuntimeError(
                f"Ollama server is not reachable at {settings.ollama_base_url}.\n"
                f"Ensure Ollama is running before starting the backend.\n"
                f"Error: {e}"
            )

        # Step 2 — Model validation
        if is_cloud_model(settings.ollama_model or ""):
            logger.info("Validation   : skipped (cloud model — deferred to first request)")
        else:
            try:
                is_available = False
                with httpx.Client(timeout=5.0) as client:
                    show_resp = client.post(f"{settings.ollama_base_url}/api/show", json={"name": settings.ollama_model})
                    if show_resp.status_code == 200:
                        is_available = True
                    else:
                        tags_resp = client.get(f"{settings.ollama_base_url}/api/tags")
                        models = [m.get("name") for m in tags_resp.json().get("models", [])]
                        is_available = (settings.ollama_model in models or f"{settings.ollama_model}:latest" in models)

                if not is_available:
                    with httpx.Client(timeout=5.0) as client:
                        tags_resp = client.get(f"{settings.ollama_base_url}/api/tags")
                        available = [m.get("name") for m in tags_resp.json().get("models", [])]
                    raise RuntimeError(
                        f"Model '{settings.ollama_model}' is not installed locally. "
                        f"Run: ollama pull {settings.ollama_model}\n"
                        f"Available models: {', '.join(available) or 'none'}"
                    )
                logger.info("Validation   : passed")
            except RuntimeError:
                raise
            except Exception as e:
                raise RuntimeError(
                    f"Error: Configured model '{settings.ollama_model}' is not available.\n"
                    f"Check OLLAMA_MODEL and ensure Ollama is running.\n"
                    f"Error: {e}"
                )

    elif provider_name == "openai" or provider_name == "nemotron":
        model_name = settings.openai_model if provider_name == "openai" else settings.nemotron_model
        env_var = "OPENAI_MODEL" if provider_name == "openai" else "NEMOTRON_MODEL"
        provider_friendly = "OpenAI" if provider_name == "openai" else "Nemotron"

        if not model_name:
            raise RuntimeError(
                f"Error: Configured model '{model_name}' is not available.\n"
                f"Check {env_var} and ensure {provider_friendly} is running."
            )
        try:
            provider = get_provider(env)
            if not provider.health_check():
                raise RuntimeError()
        except Exception:
            raise RuntimeError(
                f"Error: Configured model '{model_name}' is not available.\n"
                f"Check {env_var} and ensure {provider_friendly} is running."
            )

    yield

    from app.services.llm_service import LLMFactory
    await LLMFactory.close_all()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(upload_router, prefix=settings.api_v1_prefix)
app.include_router(documents_router, prefix=settings.api_v1_prefix)
app.include_router(search_router, prefix=settings.api_v1_prefix)
app.include_router(chat_router, prefix=settings.api_v1_prefix)
app.include_router(history_router, prefix=settings.api_v1_prefix)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Measure and log request latency."""

    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception as exc:
        logger.exception("request_failed", extra={"path": request.url.path})
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})
    duration_ms = (time.perf_counter() - start) * 1000
    logger.info("request_complete", extra={"path": request.url.path, "method": request.method, "duration_ms": round(duration_ms, 2), "status_code": response.status_code})
    return response


@app.get("/")
def health_check() -> dict[str, str]:
    """Basic health endpoint."""

    return {"status": "ok"}
