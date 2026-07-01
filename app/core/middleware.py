from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import RedirectResponse
from app.core.auth import get_current_user_from_cookie
from app.core.security.rate_limit import rate_limiter
from app.core.logging import get_logger

logger = get_logger(__name__)

PUBLIC_ROUTES = {
    "/",
    "/login",
    "/register",
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/static",
    "/forgot-password",
    "/reset-password",
}

PUBLIC_API_ROUTES = {
    "/api/health",
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/refresh",
    "/api/auth/status",
}

class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        is_public = any(
            path == route or path.startswith(route)
            for route in PUBLIC_ROUTES
        ) or any(
            path.startswith(route) for route in PUBLIC_API_ROUTES
        )

        ip = request.client.host if request.client else "unknown"

        if rate_limiter.is_banned(ip):
            if path.startswith("/api/"):
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please try again later."}
                )
            return RedirectResponse(url="/login?error=too_many_attempts", status_code=303)

        if is_public:
            return await call_next(request)

        user = await get_current_user_from_cookie(request)

        if not user:
            if path.startswith("/api/"):
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Not authenticated"}
                )
            return RedirectResponse(url="/login", status_code=303)

        request.state.user = user
        request.state.is_admin = user.is_admin

        return await call_next(request)