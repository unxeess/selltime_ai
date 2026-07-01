from fastapi import Request, HTTPException
from functools import wraps
import time
from collections import defaultdict
from typing import Optional, Callable, Any
from datetime import datetime, timedelta
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

class RateLimiter:
    def __init__(self):
        self._requests = defaultdict(list)
        self._banned = {}
        self._login_attempts = defaultdict(list)
        self._captcha_required = set()

    async def check(self, request: Request, limit: int = None, window: int = None) -> bool:
        limit = limit or settings.rate_limit_login
        window = window or settings.rate_limit_window

        client_ip = request.client.host

        if client_ip in self._banned:
            ban_until = self._banned[client_ip]
            if datetime.utcnow() < ban_until:
                logger.warning(f"Blocked request from banned IP: {client_ip}")
                return False
            else:
                del self._banned[client_ip]

        now = time.time()
        window_start = now - window

        self._requests[client_ip] = [t for t in self._requests[client_ip] if t > window_start]

        if len(self._requests[client_ip]) >= limit:
            ban_until = datetime.utcnow() + timedelta(minutes=settings.rate_limit_block_minutes)
            self._banned[client_ip] = ban_until
            logger.warning(f"IP {client_ip} banned until {ban_until}")
            return False

        self._requests[client_ip].append(now)
        return True

    def unban(self, ip: str) -> None:
        self._banned.pop(ip, None)
        self._requests.pop(ip, None)
        self._login_attempts.pop(ip, None)
        self._captcha_required.discard(ip)

    def get_ban_status(self, ip: str) -> Optional[datetime]:
        return self._banned.get(ip)

    def is_banned(self, ip: str) -> bool:
        if ip in self._banned:
            if datetime.utcnow() < self._banned[ip]:
                return True
            del self._banned[ip]
        return False

rate_limiter = RateLimiter()

def rate_limit(limit: int = None, window: int = None):
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            request = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            if not request:
                request = kwargs.get('request')
            if not request:
                return await func(*args, **kwargs)

            if not await rate_limiter.check(request, limit, window):
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests. Please try again later."
                )
            return await func(*args, **kwargs)
        return wrapper
    return decorator