"""Request id + access logging, body-size limit and in-memory rate limiting."""
from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from .config import get_settings
from .logging_setup import request_id_var

log = logging.getLogger("embrace.http")


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        token = request_id_var.set(rid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled error", extra={"path": request.url.path})
            response = JSONResponse({"detail": "Internal error", "request_id": rid}, status_code=500)
        finally:
            request_id_var.reset(token)
        response.headers["x-request-id"] = rid
        log.info("request", extra={"method": request.method, "path": request.url.path, "status": response.status_code,
                                   "ms": round((time.perf_counter() - start) * 1000, 1), "request_id": rid})
        return response


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        limit = get_settings().max_body_bytes
        cl = request.headers.get("content-length")
        if cl and cl.isdigit() and int(cl) > limit:
            return JSONResponse({"detail": f"Request body too large (max {limit} bytes)"}, status_code=413)
        if request.method in ("POST", "PUT", "PATCH") and not cl:
            body = await request.body()  # chunked upload: enforce the limit on the real size
            if len(body) > limit:
                return JSONResponse({"detail": f"Request body too large (max {limit} bytes)"}, status_code=413)
        return await call_next(request)


class RateLimiter:
    """Sliding-window limiter, per process. For multi-instance deployments put a shared
    limiter (e.g. Redis or the API gateway) in front; this is documented in docs/deployment.md."""

    def __init__(self):
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, limit: int, window: float = 60.0) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        s = get_settings()
        path = request.url.path
        ip = request.client.host if request.client else "unknown"
        auth = request.headers.get("authorization", "")[-24:]  # token tail as a cheap per-principal key
        if path.startswith("/v1/auth"):
            key, limit = f"auth:{ip}", s.rate_limit_auth_per_min
        elif path.startswith(("/v1/chat", "/v1/story")):
            key, limit = f"chat:{auth or ip}", s.rate_limit_chat_per_min
        elif path.startswith("/health"):
            return await call_next(request)
        else:
            key, limit = f"default:{auth or ip}", s.rate_limit_default_per_min
        if not limiter.allow(key, limit):
            return JSONResponse({"detail": "Too many requests. Please wait a minute."}, status_code=429, headers={"Retry-After": "60"})
        return await call_next(request)
