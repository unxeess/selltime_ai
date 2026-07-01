import secrets
import hashlib
import hmac
from fastapi import Request, HTTPException
from datetime import datetime, timedelta
from typing import Optional
from app.core.config import settings
from app.core.logging import get_logger
from typing import Optional, Callable, Any
from functools import wraps

logger = get_logger(__name__)

class CSRFProtection:
    def __init__(self):
        self._secret = settings.csrf_secret
        self._tokens = {}

    def generate_token(self, user_id: int) -> str:
        timestamp = int(datetime.utcnow().timestamp())
        random_part = secrets.token_urlsafe(16)
        token_data = f"{user_id}:{timestamp}:{random_part}"
        signature = hmac.new(
            self._secret.encode(),
            token_data.encode(),
            hashlib.sha256
        ).hexdigest()
        token = f"{token_data}:{signature}"
        self._tokens[token] = {
            "user_id": user_id,
            "timestamp": timestamp,
            "used": False
        }
        return token

    def validate_token(self, token: str, user_id: int) -> bool:
        if not token:
            return False

        if token not in self._tokens:
            return False

        token_data = self._tokens[token]
        if token_data["used"]:
            return False

        if token_data["user_id"] != user_id:
            return False

        token_age = datetime.utcnow().timestamp() - token_data["timestamp"]
        if token_age > 3600:
            return False

        parts = token.split(":")
        if len(parts) != 4:
            return False

        expected_signature = hmac.new(
            self._secret.encode(),
            f"{parts[0]}:{parts[1]}:{parts[2]}".encode(),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(parts[3], expected_signature):
            return False

        self._tokens[token]["used"] = True
        return True

    def invalidate_token(self, token: str) -> None:
        self._tokens.pop(token, None)

    def cleanup(self) -> None:
        now = datetime.utcnow().timestamp()
        expired = [
            token for token, data in self._tokens.items()
            if now - data["timestamp"] > 3600
        ]
        for token in expired:
            del self._tokens[token]

csrf = CSRFProtection()

def csrf_protect():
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

            user = getattr(request.state, 'user', None)
            if not user:
                raise HTTPException(status_code=401, detail="Authentication required")

            token = request.headers.get("X-CSRF-Token")
            if not token:
                token = request.cookies.get("csrf_token")
            if not token:
                token = request.query_params.get("csrf_token")

            if not csrf.validate_token(token, user.id):
                raise HTTPException(status_code=403, detail="Invalid CSRF token")

            return await func(*args, **kwargs)
        return wrapper
    return decorator