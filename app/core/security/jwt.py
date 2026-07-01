from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import secrets
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

class JWTManager:
    def __init__(self):
        self._blacklist = {}
        self._device_sessions = {}

    def create_access_token(self, user_id: int, username: str, device_id: str = None) -> str:
        device_id = device_id or secrets.token_urlsafe(16)
        payload = {
            "sub": username,
            "user_id": user_id,
            "device_id": device_id,
            "exp": datetime.utcnow() + timedelta(minutes=settings.jwt_access_token_expire_minutes),
            "iat": datetime.utcnow(),
            "jti": secrets.token_urlsafe(16),
            "type": "access"
        }
        token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        self._device_sessions[token] = {
            "user_id": user_id,
            "device_id": device_id,
            "created_at": datetime.utcnow()
        }
        return token

    def create_refresh_token(self, user_id: int, username: str) -> str:
        payload = {
            "sub": username,
            "user_id": user_id,
            "type": "refresh",
            "exp": datetime.utcnow() + timedelta(days=settings.jwt_refresh_token_expire_days),
            "iat": datetime.utcnow(),
            "jti": secrets.token_urlsafe(16)
        }
        return jwt.encode(payload, settings.jwt_refresh_secret_key, algorithm=settings.jwt_algorithm)

    def decode_token(self, token: str, is_refresh: bool = False) -> Dict[str, Any]:
        secret = settings.jwt_refresh_secret_key if is_refresh else settings.jwt_secret_key
        try:
            payload = jwt.decode(token, secret, algorithms=[settings.jwt_algorithm])
            return payload
        except JWTError as e:
            logger.warning(f"Token decode failed: {e}")
            raise

    def revoke_token(self, token: str) -> None:
        try:
            payload = self.decode_token(token)
            self._blacklist[payload["jti"]] = datetime.utcnow()
            self._device_sessions.pop(token, None)
            logger.info(f"Token revoked: {payload['jti']}")
        except Exception as e:
            logger.error(f"Failed to revoke token: {e}")

    def is_token_revoked(self, jti: str) -> bool:
        return jti in self._blacklist

    def refresh_access_token(self, refresh_token: str, device_id: str = None) -> str:
        payload = self.decode_token(refresh_token, is_refresh=True)

        if payload.get("type") != "refresh":
            raise ValueError("Invalid token type")

        if self.is_token_revoked(payload["jti"]):
            raise ValueError("Token revoked")

        user_id = payload["user_id"]
        username = payload["sub"]

        return self.create_access_token(user_id, username, device_id)

    def get_device_id(self, token: str) -> Optional[str]:
        try:
            payload = self.decode_token(token)
            return payload.get("device_id")
        except Exception:
            return None

    def cleanup_expired_tokens(self) -> None:
        now = datetime.utcnow()
        expired = [
            jti for jti, revoked_at in self._blacklist.items()
            if (now - revoked_at).days > 7
        ]
        for jti in expired:
            del self._blacklist[jti]

jwt_manager = JWTManager()