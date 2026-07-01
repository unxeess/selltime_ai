from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError
from pydantic import BaseModel

from app.core.config import settings
from app.core.logging import get_logger
from app.core.deps import get_user_repository
from app.core.security.password import password_manager
from app.core.security.jwt import jwt_manager
from app.core.security.rate_limit import rate_limiter
from app.core.security.csrf import csrf
from app.repositories.user_repository import UserRepository
from app.models.user import User

logger = get_logger(__name__)
security = HTTPBearer()

class TokenData(BaseModel):
    username: Optional[str] = None
    user_id: Optional[int] = None

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return password_manager.verify_password(plain_password, hashed_password)
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    return password_manager.hash_password(password)

async def get_user_by_username(username: str) -> Optional[User]:
    repo = get_user_repository()
    return await repo.get_by_username(username)

async def get_user_by_email(email: str) -> Optional[User]:
    repo = get_user_repository()
    return await repo.get_by_email(email)

async def authenticate_user(username: str, password: str, request: Request = None) -> Optional[User]:
    repo = get_user_repository()
    user = await repo.get_by_username(username)
    if not user:
        if request:
            ip = request.client.host if request.client else "unknown"
            logger.warning(f"Failed login attempt for non-existent user: {username} from {ip}")
        return None
    if not verify_password(password, user.hashed_password):
        if request:
            ip = request.client.host if request.client else "unknown"
            logger.warning(f"Failed login attempt for user: {username} from {ip}")
        return None
    if not user.is_active:
        logger.warning(f"Login attempt for inactive user: {username}")
        return None
    return user

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    to_encode.update({"exp": expire, "iat": datetime.utcnow()})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=settings.jwt_refresh_token_expire_days)
    to_encode.update({"exp": expire, "iat": datetime.utcnow(), "type": "refresh"})
    return jwt.encode(to_encode, settings.jwt_refresh_secret_key, algorithm=settings.jwt_algorithm)

async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    repo: UserRepository = Depends(get_user_repository),
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt_manager.decode_token(token)
        if jwt_manager.is_token_revoked(payload.get("jti", "")):
            raise credentials_exception
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        token_data = TokenData(username=username)
    except JWTError as e:
        logger.warning(f"Invalid token: {e}")
        raise credentials_exception

    user = await repo.get_by_username(token_data.username)
    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    return user

async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    repo: UserRepository = Depends(get_user_repository),
) -> Optional[User]:
    if credentials is None:
        return None
    try:
        return await get_current_user(credentials, repo)
    except HTTPException:
        return None

async def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    return current_user

async def get_current_admin_user(
    current_user: User = Depends(get_current_active_user)
) -> User:
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions. Admin access required."
        )
    return current_user

async def get_current_user_from_cookie(request: Request) -> Optional[User]:
    token = request.cookies.get("access_token")
    if not token:
        return None

    try:
        repo = get_user_repository()
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        return await get_current_user(credentials, repo)
    except HTTPException:
        return None

async def get_current_user_from_request(request: Request) -> Optional[User]:
    token = request.cookies.get("access_token")
    if not token:
        return None

    try:
        repo = get_user_repository()
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        return await get_current_user(credentials, repo)
    except HTTPException:
        return None

def get_user_from_token_sync(token: str) -> Optional[User]:
    try:
        payload = jwt_manager.decode_token(token)
        username = payload.get("sub")
        if not username:
            return None
        repo = get_user_repository()
        import asyncio
        return asyncio.run(repo.get_by_username(username))
    except Exception:
        return None