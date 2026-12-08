"""Embrace API entry point:  uvicorn app.main:app --host 0.0.0.0 --port 8000"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .logging_setup import configure_logging
from .middleware import BodySizeLimitMiddleware, RateLimitMiddleware, RequestContextMiddleware
from .routes import auth, caregiver, child, system
from .services.llm import LLMClient

log = logging.getLogger("embrace")


def create_app(llm: LLMClient | None = None) -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level, s.log_json, s.log_file)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        from .safety.classifier import get_classifier

        get_classifier()  # warm up exemplar embeddings
        log.info("embrace api started", extra={"env": s.env, "llm_providers": app.state.llm.names,
                                               "db": s.database_url.split("://")[0]})
        if not app.state.llm.available:
            log.warning("no LLM provider key configured: chat uses curated fallback replies; safety uses rules + classifier")
        yield

    app = FastAPI(title="Embrace API", version="1.0.0", lifespan=lifespan,
                  docs_url=None if s.env == "production" else "/docs", redoc_url=None)
    app.state.llm = llm or LLMClient()

    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type", "Authorization", "X-Request-Id"],
    )
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        # Do not echo submitted values back (they may contain child text).
        errors = [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

    for r in (system.router, auth.router, caregiver.router, child.router):
        app.include_router(r)
    return app


app = create_app()
