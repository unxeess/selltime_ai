from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm
from datetime import timedelta
from typing import Optional
from jose import JWTError
from pydantic import BaseModel, EmailStr
from datetime import datetime

from app.core.auth import (
    authenticate_user, create_access_token, create_refresh_token,
    get_current_active_user, get_user_by_username, get_user_by_email,
    get_password_hash, get_current_user_optional, jwt_manager,
    get_current_user
)
from app.core.config import settings
from app.core.logging import get_logger
from app.core.security.rate_limit import rate_limit, rate_limiter
from app.core.security.csrf import csrf, csrf_protect
from app.core.security.password import password_manager
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.services.audit.audit_service import AuditService

router = APIRouter(tags=["auth"])
logger = get_logger(__name__)

class Token(BaseModel):
    access_token: str
    token_type: str
    expires_in: int
    refresh_token: Optional[str] = None
    csrf_token: Optional[str] = None

class UserCreate(BaseModel):
    username: str
    password: str
    email: EmailStr
    full_name: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    full_name: Optional[str] = None
    is_active: bool
    is_admin: bool

    class Config:
        from_attributes = True

class RefreshRequest(BaseModel):
    refresh_token: str

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

@router.post("/auth/login", response_model=Token)
@rate_limit(limit=5, window=60)
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends()
):
    ip = request.client.host if request.client else "unknown"

    if rate_limiter.is_banned(ip):
        raise HTTPException(
            status_code=429,
            detail="Too many failed attempts. Please try again later."
        )

    user = await authenticate_user(form_data.username, form_data.password, request)

    if not user:
        await AuditService().log(
            event_type="login_failed",
            entity_type="user",
            status="failed",
            message=f"Failed login for {form_data.username} from {ip}"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    async with AsyncSessionLocal() as session:
        db_user = await session.get(User, user.id)
        if db_user:
            db_user.last_login = datetime.utcnow()
            await session.commit()

    access_token = jwt_manager.create_access_token(
        user_id=user.id,
        username=user.username
    )

    refresh_token = jwt_manager.create_refresh_token(
        user_id=user.id,
        username=user.username
    )

    csrf_token = csrf.generate_token(user.id)

    await AuditService().log(
        event_type="login_success",
        entity_type="user",
        entity_id=str(user.id),
        status="success",
        message=f"User {user.username} logged in from {ip}"
    )

    logger.info(f"User logged in: {user.username} from {ip}")

    response = {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.jwt_access_token_expire_minutes * 60,
        "refresh_token": refresh_token,
        "csrf_token": csrf_token
    }

    return response

@router.post("/auth/register", response_model=UserResponse)
async def register(user_data: UserCreate, request: Request):
    ip = request.client.host if request.client else "unknown"

    is_valid, errors = password_manager.validate_password_strength(user_data.password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=" ".join(errors)
        )

    existing_user = await get_user_by_username(user_data.username)
    if existing_user:
        await AuditService().log(
            event_type="registration_failed",
            entity_type="user",
            status="failed",
            message=f"Username already exists: {user_data.username} from {ip}"
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )

    existing_email = await get_user_by_email(user_data.email)
    if existing_email:
        await AuditService().log(
            event_type="registration_failed",
            entity_type="user",
            status="failed",
            message=f"Email already exists: {user_data.email} from {ip}"
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )

    async with AsyncSessionLocal() as session:
        new_user = User(
            username=user_data.username,
            email=user_data.email,
            hashed_password=get_password_hash(user_data.password),
            full_name=user_data.full_name,
            is_active=True,
            is_admin=False,
        )
        session.add(new_user)
        await session.commit()
        await session.refresh(new_user)

        await AuditService().log(
            event_type="registration_success",
            entity_type="user",
            entity_id=str(new_user.id),
            status="success",
            message=f"New user registered: {new_user.username} from {ip}"
        )

        logger.info(f"New user registered: {new_user.username} from {ip}")
        return new_user

@router.post("/auth/refresh", response_model=Token)
async def refresh_access_token(request: RefreshRequest):
    try:
        new_access_token = jwt_manager.refresh_access_token(request.refresh_token)
        new_refresh_token = jwt_manager.create_refresh_token(
            user_id=jwt_manager.decode_token(new_access_token)["user_id"],
            username=jwt_manager.decode_token(new_access_token)["sub"]
        )

        payload = jwt_manager.decode_token(new_access_token)
        user_id = payload["user_id"]
        csrf_token = csrf.generate_token(user_id)

        return {
            "access_token": new_access_token,
            "token_type": "bearer",
            "expires_in": settings.jwt_access_token_expire_minutes * 60,
            "refresh_token": new_refresh_token,
            "csrf_token": csrf_token
        }
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )

@router.post("/auth/logout")
async def logout(
    request: Request,
    current_user: User = Depends(get_current_user)
):
    token = request.headers.get("Authorization")
    if token and token.startswith("Bearer "):
        jwt_manager.revoke_token(token[7:])

    await AuditService().log(
        event_type="logout",
        entity_type="user",
        entity_id=str(current_user.id),
        status="success",
        message=f"User {current_user.username} logged out"
    )

    logger.info(f"User logged out: {current_user.username}")
    return {"message": "Successfully logged out"}

@router.get("/auth/me", response_model=UserResponse)
async def get_current_user_endpoint(
    current_user: User = Depends(get_current_active_user)
):
    return current_user

@router.get("/auth/status")
async def auth_status(
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    if current_user:
        csrf_token = csrf.generate_token(current_user.id)
        return {
            "authenticated": True,
            "username": current_user.username,
            "is_admin": current_user.is_admin,
            "csrf_token": csrf_token
        }
    return {"authenticated": False}

@router.post("/auth/change-password")
@csrf_protect()
async def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user)
):
    if not verify_password(request.current_password, current_user.hashed_password):
        await AuditService().log(
            event_type="password_change_failed",
            entity_type="user",
            entity_id=str(current_user.id),
            status="failed",
            message="Invalid current password"
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )

    is_valid, errors = password_manager.validate_password_strength(request.new_password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=" ".join(errors)
        )

    async with AsyncSessionLocal() as session:
        user = await session.get(User, current_user.id)
        if user:
            user.hashed_password = get_password_hash(request.new_password)
            await session.commit()

    await AuditService().log(
        event_type="password_changed",
        entity_type="user",
        entity_id=str(current_user.id),
        status="success",
        message="Password changed successfully"
    )

    logger.info(f"Password changed for user: {current_user.username}")
    return {"message": "Password changed successfully"}