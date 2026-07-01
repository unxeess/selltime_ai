from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
import time
from app.core.metrics import http_requests_total, http_request_duration, predictions_active
from app.core.cache.redis_cache import cache

class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        predictions_active.inc()
        start = time.time()

        try:
            response = await call_next(request)
            duration = time.time() - start

            http_requests_total.labels(
                method=request.method,
                path=request.url.path,
                status_code=str(response.status_code)
            ).inc()

            http_request_duration.labels(
                method=request.method,
                path=request.url.path
            ).observe(duration)

            return response
        finally:
            predictions_active.dec()

class CacheMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.method == "GET" and request.url.path.startswith("/api/"):
            cache_key = f"response:{request.url.path}:{request.query_params}"

            cached_response = await cache.get(cache_key)
            if cached_response:
                from fastapi.responses import JSONResponse
                return JSONResponse(content=cached_response)

            response = await call_next(request)

            if response.status_code == 200:
                import json
                try:
                    if hasattr(response, "body"):
                        content = json.loads(response.body)
                        await cache.set(cache_key, content, 60)
                except Exception:
                    pass

            return response

        return await call_next(request)