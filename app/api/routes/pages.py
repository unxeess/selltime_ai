from __future__ import annotations
from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.security.rate_limit import rate_limit, rate_limiter
from app.core.config import settings
from app.core.context import build_base_context
from app.core.auth import (
    authenticate_user,
    create_access_token,
    get_user_by_username,
    get_user_by_email,
    get_password_hash,
    get_current_user_from_request,
    verify_password,
    jwt_manager,
)
from app.core.security.csrf import csrf
from app.core.security.password import password_manager
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.repositories.history_repository import HistoryRepository
from app.services.analytics.business_advisor import build_business_advice
from app.services.analytics.listing_quality_service import ListingQualityService
from app.services.prediction.service import PredictionService
from app.services.training.pipeline import TrainPipeline
from app.services.validation.input_validator import InputValidator, ValidationError

import secrets
from datetime import datetime, timedelta
from app.models.password_reset import PasswordReset
from app.core.logging import get_logger
from app.services.audit.audit_service import AuditService

router = APIRouter(tags=["pages"])
templates = Jinja2Templates(directory=str(settings.templates_dir))
logger = get_logger(__name__)
validator = InputValidator()
quality_service = ListingQualityService()
prediction_service = PredictionService()


def _compose_description(description, brand, model_name, condition, completeness, defects):
    base = (description or "").strip()
    extra_parts = []
    if brand:
        extra_parts.append(f"Бренд: {brand}")
    if model_name:
        extra_parts.append(f"Модель: {model_name}")
    if condition:
        extra_parts.append(f"Состояние: {condition}")
    if completeness:
        extra_parts.append(f"Комплектация: {completeness}")
    if defects:
        extra_parts.append(f"Дефекты: {defects}")
    if not extra_parts:
        return base
    extra_block = "\n".join(extra_parts)
    if base:
        return f"{base}\n{extra_block}"
    return extra_block


def _listing_payload(title, description, price, category_name, parent_category_name, region, city, user_type,
                     item_seq_number, image, brand="", model_name="", condition="", completeness="", defects=""):
    final_description = _compose_description(
        description=description,
        brand=brand,
        model_name=model_name,
        condition=condition,
        completeness=completeness,
        defects=defects,
    )
    return {
        "title": title,
        "description": final_description,
        "price": price,
        "category_name": category_name,
        "parent_category_name": parent_category_name,
        "region": region,
        "city": city,
        "user_type": user_type,
        "item_seq_number": item_seq_number,
        "param_1": brand or None,
        "param_2": model_name or None,
        "param_3": condition or None,
        "image": image or None,
        "deal_probability": 0.0,
        "brand": brand or "",
        "model_name": model_name or "",
        "condition": condition or "",
        "completeness": completeness or "",
        "defects": defects or "",
    }


async def _get_user(request: Request):
    user = getattr(request.state, 'user', None)
    if user:
        return user
    return await get_current_user_from_request(request)


@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    context = await build_base_context(request)
    dashboard = await prediction_service.dashboard_summary()
    context["dashboard"] = dashboard
    if hasattr(request.state, 'user') and request.state.user:
        context["csrf_token"] = csrf.generate_token(request.state.user.id)
    return templates.TemplateResponse(request=request, name="dashboard.html", context=context)


@router.post("/train", response_class=HTMLResponse)
async def train_redirect():
    pipeline = TrainPipeline()
    await pipeline.run_training()
    return RedirectResponse(url="/model", status_code=303)


@router.get("/predict", response_class=HTMLResponse)
async def predict_page(request: Request):
    user = await _get_user(request)
    context = await build_base_context(request)
    context["form"] = {}
    context["result"] = None
    context["advice"] = None
    context["error_message"] = None
    context["quality"] = None
    if user:
        context["csrf_token"] = csrf.generate_token(user.id)
    return templates.TemplateResponse(request=request, name="predict.html", context=context)


@router.post("/predict", response_class=HTMLResponse)
async def predict_submit(
        request: Request,
        title: str = Form(default=""),
        description: str = Form(default=""),
        price: float = Form(default=0),
        category_name: str = Form(default=""),
        parent_category_name: str = Form(default=""),
        region: str = Form(default=""),
        city: str = Form(default=""),
        user_type: str = Form(default=""),
        item_seq_number: float = Form(default=0),
        image: str = Form(default=""),
        brand: str = Form(default=""),
        model_name: str = Form(default=""),
        condition: str = Form(default=""),
        completeness: str = Form(default=""),
        defects: str = Form(default=""),
        csrf_token: str = Form(default=""),
):
    user = await _get_user(request)

    payload = _listing_payload(
        title=title,
        description=description,
        price=price,
        category_name=category_name,
        parent_category_name=parent_category_name,
        region=region,
        city=city,
        user_type=user_type,
        item_seq_number=item_seq_number,
        image=image,
        brand=brand,
        model_name=model_name,
        condition=condition,
        completeness=completeness,
        defects=defects,
    )

    context = await build_base_context(request)
    context["form"] = payload
    context["result"] = None
    context["advice"] = None
    context["error_message"] = None
    context["quality"] = quality_service.evaluate(payload)
    if user:
        context["csrf_token"] = csrf.generate_token(user.id)

    if user and csrf_token and not csrf.validate_token(csrf_token, user.id):
        context["error_message"] = "Недействительный CSRF токен. Обновите страницу."
        return templates.TemplateResponse(request=request, name="predict.html", context=context)

    try:
        validator.validate_listing_payload(payload)
        result = await prediction_service.predict(payload)
        prediction_service.clear_cache()
        context["result"] = result
        context["advice"] = build_business_advice(result)
    except ValidationError as exc:
        context["error_message"] = exc.message
    except Exception as exc:
        logger.error(f"Prediction error: {exc}")
        context["error_message"] = f"Не удалось построить прогноз: {str(exc)}"

    return templates.TemplateResponse(request=request, name="predict.html", context=context)


@router.get("/scenario", response_class=HTMLResponse)
async def scenario_page(request: Request):
    user = await _get_user(request)
    context = await build_base_context(request)
    context["form"] = {}
    context["result"] = None
    context["error_message"] = None
    context["quality"] = None
    if user:
        context["csrf_token"] = csrf.generate_token(user.id)
    return templates.TemplateResponse(request=request, name="scenario.html", context=context)


@router.post("/scenario", response_class=HTMLResponse)
async def scenario_submit(
        request: Request,
        title: str = Form(default=""),
        description: str = Form(default=""),
        price: float = Form(default=0),
        category_name: str = Form(default=""),
        parent_category_name: str = Form(default=""),
        region: str = Form(default=""),
        city: str = Form(default=""),
        user_type: str = Form(default=""),
        item_seq_number: float = Form(default=0),
        image: str = Form(default=""),
        brand: str = Form(default=""),
        model_name: str = Form(default=""),
        condition: str = Form(default=""),
        completeness: str = Form(default=""),
        defects: str = Form(default=""),
        scenario_prices: str = Form(default=""),
        csrf_token: str = Form(default=""),
):
    user = await _get_user(request)

    prices = []
    for part in (scenario_prices or "").replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            prices.append(float(part))
        except ValueError:
            pass

    payload = _listing_payload(
        title=title,
        description=description,
        price=price,
        category_name=category_name,
        parent_category_name=parent_category_name,
        region=region,
        city=city,
        user_type=user_type,
        item_seq_number=item_seq_number,
        image=image,
        brand=brand,
        model_name=model_name,
        condition=condition,
        completeness=completeness,
        defects=defects,
    )
    payload["scenario_prices"] = prices

    context = await build_base_context(request)
    context["form"] = {**payload, "scenario_prices": scenario_prices}
    context["result"] = None
    context["error_message"] = None
    context["quality"] = quality_service.evaluate(payload)
    if user:
        context["csrf_token"] = csrf.generate_token(user.id)

    if user and csrf_token and not csrf.validate_token(csrf_token, user.id):
        context["error_message"] = "Недействительный CSRF токен. Обновите страницу."
        return templates.TemplateResponse(request=request, name="scenario.html", context=context)

    try:
        validator.validate_listing_payload(payload)
        validator.validate_scenario_prices(prices)
        context["result"] = await prediction_service.scenario_by_price(payload)
        prediction_service.clear_cache()
    except ValidationError as exc:
        context["error_message"] = exc.message
    except Exception as exc:
        logger.error(f"Scenario error: {exc}")
        context["error_message"] = f"Не удалось построить сценарии: {str(exc)}"

    return templates.TemplateResponse(request=request, name="scenario.html", context=context)


@router.get("/batch", response_class=HTMLResponse)
async def batch_page(request: Request):
    context = await build_base_context(request)
    context["batch_result"] = None
    return templates.TemplateResponse(request=request, name="batch.html", context=context)


@router.post("/batch", response_class=HTMLResponse)
async def batch_submit(
    request: Request,
    file: UploadFile = File(...),
):
    context = await build_base_context(request)
    context["batch_result"] = None

    if file is None or not file.filename:
        context["batch_result"] = {"status": "error", "message": "Файл не был выбран."}
        return templates.TemplateResponse(request=request, name="batch.html", context=context)

    content = await file.read()

    try:
        validator.validate_batch_csv_bytes(content)
        context["batch_result"] = await prediction_service.predict_batch_csv_bytes(content, file.filename or "batch.csv")
        prediction_service.clear_cache()
    except ValidationError as exc:
        context["batch_result"] = {"status": "error", "message": exc.message}
    except Exception as exc:
        logger.error(f"Batch error: {exc}")
        context["batch_result"] = {"status": "error", "message": f"Не удалось обработать batch CSV: {str(exc)}"}

    return templates.TemplateResponse(request=request, name="batch.html", context=context)


@router.get("/history", response_class=HTMLResponse)
async def history_page(request: Request):
    context = await build_base_context(request)
    context["history"] = await prediction_service.get_history(limit=500)
    user = await _get_user(request)
    if user:
        context["csrf_token"] = csrf.generate_token(user.id)
    return templates.TemplateResponse(request=request, name="history.html", context=context)


@router.post("/history/clear", response_class=HTMLResponse)
async def clear_history(request: Request):
    user = await _get_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    history_repo = HistoryRepository()
    await history_repo.clear_all()
    prediction_service.clear_cache()

    await AuditService().log(
        event_type="history_cleared",
        entity_type="history",
        entity_id=str(user.id),
        status="completed",
        message=f"History cleared by {user.username}"
    )

    return RedirectResponse(url="/history?message=История+очищена", status_code=303)


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: str = None, message: str = None):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "request": request,
            "title": "Вход | SellTime AI",
            "error": error,
            "message": message,
        }
    )


@router.post("/login", response_class=HTMLResponse)
@rate_limit(limit=5, window=60)
async def login_submit(
        request: Request,
        username: str = Form(...),
        password: str = Form(...),
):
    ip = request.client.host if request.client else "unknown"

    if rate_limiter.is_banned(ip):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "request": request,
                "title": "Вход | SellTime AI",
                "error": "Слишком много попыток. Попробуйте позже.",
                "username": username,
            }
        )

    user = await authenticate_user(username, password, request)

    if not user:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "request": request,
                "title": "Вход | SellTime AI",
                "error": "Неверное имя пользователя или пароль",
                "username": username,
            }
        )

    access_token = jwt_manager.create_access_token(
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

    response = RedirectResponse(url="/", status_code=303)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        secure=settings.is_production(),
        samesite="lax",
    )
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=False,
        max_age=3600,
        secure=settings.is_production(),
        samesite="lax",
    )
    return response


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request, error: str = None):
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={
            "request": request,
            "title": "Регистрация | SellTime AI",
            "error": error,
        }
    )


@router.post("/register", response_class=HTMLResponse)
async def register_submit(
        request: Request,
        username: str = Form(...),
        email: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
        full_name: str = Form(default=""),
):
    ip = request.client.host if request.client else "unknown"

    is_valid, errors = password_manager.validate_password_strength(password)
    if not is_valid:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "request": request,
                "title": "Регистрация | SellTime AI",
                "error": " ".join(errors),
                "username": username,
                "email": email,
                "full_name": full_name,
            }
        )

    if password != confirm_password:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "request": request,
                "title": "Регистрация | SellTime AI",
                "error": "Пароли не совпадают",
                "username": username,
                "email": email,
                "full_name": full_name,
            }
        )

    existing_user = await get_user_by_username(username)
    if existing_user:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "request": request,
                "title": "Регистрация | SellTime AI",
                "error": "Пользователь с таким именем уже существует",
                "username": username,
                "email": email,
                "full_name": full_name,
            }
        )

    existing_email = await get_user_by_email(email)
    if existing_email:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "request": request,
                "title": "Регистрация | SellTime AI",
                "error": "Пользователь с таким email уже существует",
                "username": username,
                "email": email,
                "full_name": full_name,
            }
        )

    async with AsyncSessionLocal() as session:
        new_user = User(
            username=username,
            email=email,
            hashed_password=get_password_hash(password),
            full_name=full_name or None,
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
        message=f"New user registered: {username} from {ip}"
    )

    return RedirectResponse(
        url="/login?message=Регистрация+успешна%21+Войдите+в+систему.",
        status_code=303
    )


@router.get("/logout", response_class=HTMLResponse)
async def logout(request: Request):
    user = await _get_user(request)
    if user:
        token = request.cookies.get("access_token")
        if token:
            jwt_manager.revoke_token(token)
        await AuditService().log(
            event_type="logout",
            entity_type="user",
            entity_id=str(user.id),
            status="success",
            message=f"User {user.username} logged out"
        )

    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie("access_token")
    response.delete_cookie("csrf_token")
    return response


@router.get("/profile", response_class=HTMLResponse)
async def profile_page(request: Request):
    user = await _get_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    context = await build_base_context(request, user=user)
    context["user"] = user
    context["csrf_token"] = csrf.generate_token(user.id)
    return templates.TemplateResponse(request, "profile.html", context)


@router.post("/profile/update", response_class=HTMLResponse)
async def profile_update(
        request: Request,
        email: str = Form(...),
        full_name: str = Form(default=""),
        csrf_token: str = Form(default=""),
):
    user = await _get_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    if not csrf.validate_token(csrf_token, user.id):
        return RedirectResponse(url="/profile?error=Invalid+CSRF+token", status_code=303)

    async with AsyncSessionLocal() as session:
        db_user = await session.get(User, user.id)
        if not db_user:
            return RedirectResponse(url="/login", status_code=303)

        from sqlalchemy import select
        stmt = select(User).where(User.email == email, User.id != user.id)
        existing = await session.scalar(stmt)
        if existing:
            return RedirectResponse(url="/profile?error=Пользователь+с+таким+email+уже+существует", status_code=303)

        db_user.email = email
        db_user.full_name = full_name or None
        await session.commit()
        await session.refresh(db_user)

    await AuditService().log(
        event_type="profile_updated",
        entity_type="user",
        entity_id=str(user.id),
        status="success",
        message=f"Profile updated for {user.username}"
    )

    return RedirectResponse(url="/profile?message=Данные+успешно+обновлены", status_code=303)


@router.post("/profile/change-password", response_class=HTMLResponse)
async def profile_change_password(
        request: Request,
        current_password: str = Form(...),
        new_password: str = Form(...),
        confirm_password: str = Form(...),
        csrf_token: str = Form(default=""),
):
    user = await _get_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    if not csrf.validate_token(csrf_token, user.id):
        return RedirectResponse(url="/profile?error=Invalid+CSRF+token", status_code=303)

    is_valid, errors = password_manager.validate_password_strength(new_password)
    if not is_valid:
        return RedirectResponse(url=f"/profile?error={'+'.join(errors)}", status_code=303)

    if new_password != confirm_password:
        return RedirectResponse(url="/profile?error=Пароли+не+совпадают", status_code=303)

    async with AsyncSessionLocal() as session:
        db_user = await session.get(User, user.id)
        if not db_user:
            return RedirectResponse(url="/login", status_code=303)

        if not verify_password(current_password, db_user.hashed_password):
            return RedirectResponse(url="/profile?error=Текущий+пароль+введен+неверно", status_code=303)

        db_user.hashed_password = get_password_hash(new_password)
        await session.commit()
        await session.refresh(db_user)

    await AuditService().log(
        event_type="password_changed",
        entity_type="user",
        entity_id=str(user.id),
        status="success",
        message=f"Password changed for {user.username}"
    )

    return RedirectResponse(url="/profile?message=Пароль+успешно+изменен", status_code=303)


@router.get("/forgot-password", response_class=HTMLResponse)
async def forgot_password_page(request: Request, error: str = None, message: str = None):
    return templates.TemplateResponse(
        request=request,
        name="forgot_password.html",
        context={
            "request": request,
            "title": "Восстановление пароля | SellTime AI",
            "error": error,
            "message": message,
        }
    )


@router.post("/forgot-password", response_class=HTMLResponse)
@rate_limit(limit=3, window=300)
async def forgot_password_submit(
        request: Request,
        email: str = Form(...),
):
    user = await get_user_by_email(email)

    if not user:
        return await forgot_password_page(
            request,
            error="Пользователь с таким email не найден"
        )

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        stmt = select(PasswordReset).where(
            PasswordReset.user_id == user.id,
            PasswordReset.used == False,
            PasswordReset.expires_at > datetime.utcnow()
        )
        existing = await session.scalar(stmt)

        if existing:
            await session.delete(existing)
            await session.commit()

        token = secrets.token_urlsafe(32)
        expires_at = datetime.utcnow() + timedelta(hours=1)

        reset = PasswordReset(
            user_id=user.id,
            token=token,
            expires_at=expires_at,
            used=False
        )
        session.add(reset)
        await session.commit()

    reset_link = f"{settings.app_url}/reset-password?token={token}"
    logger.info(f"Password reset requested for: {email}")
    logger.info(f"Reset link: {reset_link}")

    await AuditService().log(
        event_type="password_reset_requested",
        entity_type="user",
        entity_id=str(user.id),
        status="pending",
        message=f"Password reset requested for {email}"
    )

    return await forgot_password_page(
        request,
        message=f"Ссылка для сброса пароля отправлена на {email}"
    )


@router.get("/reset-password", response_class=HTMLResponse)
async def reset_password_page(request: Request, token: str = None, error: str = None):
    if not token:
        return RedirectResponse(url="/forgot-password", status_code=303)

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        stmt = select(PasswordReset).where(
            PasswordReset.token == token,
            PasswordReset.used == False,
            PasswordReset.expires_at > datetime.utcnow()
        )
        reset = await session.scalar(stmt)

        if not reset:
            return await forgot_password_page(
                request,
                error="Ссылка недействительна или истекла. Запросите сброс пароля заново."
            )

    return templates.TemplateResponse(
        request=request,
        name="reset_password.html",
        context={
            "request": request,
            "title": "Сброс пароля | SellTime AI",
            "token": token,
            "error": error,
        }
    )


@router.post("/reset-password", response_class=HTMLResponse)
async def reset_password_submit(
        request: Request,
        token: str = Form(...),
        password: str = Form(...),
        confirm_password: str = Form(...),
):
    is_valid, errors = password_manager.validate_password_strength(password)
    if not is_valid:
        return await reset_password_page(
            request,
            token=token,
            error=" ".join(errors)
        )

    if password != confirm_password:
        return await reset_password_page(
            request,
            token=token,
            error="Пароли не совпадают"
        )

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        stmt = select(PasswordReset).where(
            PasswordReset.token == token,
            PasswordReset.used == False,
            PasswordReset.expires_at > datetime.utcnow()
        )
        reset = await session.scalar(stmt)

        if not reset:
            return await forgot_password_page(
                request,
                error="Ссылка недействительна или истекла. Запросите сброс пароля заново."
            )

        user = await session.get(User, reset.user_id)
        if not user:
            return await forgot_password_page(
                request,
                error="Пользователь не найден"
            )

        user.hashed_password = get_password_hash(password)
        reset.used = True
        await session.commit()

    await AuditService().log(
        event_type="password_reset_completed",
        entity_type="user",
        entity_id=str(user.id),
        status="success",
        message=f"Password reset completed for {user.username}"
    )

    return RedirectResponse(
        url="/login?message=Пароль+успешно+изменен.+Войдите+в+систему.",
        status_code=303
    )