from fastapi import APIRouter, Depends, HTTPException, Request, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, delete

from app.core.config import settings
from app.core.context import build_base_context
from app.core.deps import get_prediction_service, get_reference_data_service
from app.core.auth import get_current_user_from_request, get_current_admin_user
from app.core.security.csrf import csrf, csrf_protect
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.prediction_record import PredictionRecord
from app.models.batch_job import BatchJob
from app.models.training_job import TrainingJob
from app.models.listing import Listing
from app.models.project import Project
from app.models.user import User as UserModel
from app.repositories.history_repository import HistoryRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.batch_job_repository import BatchJobRepository
from app.repositories.dataset_repository import DatasetRepository
from app.repositories.model_repository import ModelRepository
from app.services.audit.audit_service import AuditService

router = APIRouter(tags=["admin"])
templates = Jinja2Templates(directory=str(settings.templates_dir))

async def get_admin_user_from_request(request: Request) -> User:
    user = await get_current_user_from_request(request)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return user

@router.get("/admin/users", response_class=HTMLResponse)
async def admin_users(
        request: Request,
        current_user: User = Depends(get_admin_user_from_request),
):
    async with AsyncSessionLocal() as session:
        stmt = select(User).order_by(User.created_at.desc())
        result = await session.scalars(stmt)
        users = list(result.all())

    context = await build_base_context(request, user=current_user)
    context["users"] = users
    context["csrf_token"] = csrf.generate_token(current_user.id)
    return templates.TemplateResponse(request, "admin/users.html", context)

@router.post("/admin/users/{user_id}/toggle-status")
@csrf_protect()
async def toggle_user_status(
        user_id: int,
        request: Request,
        current_user: User = Depends(get_admin_user_from_request),
):
    if current_user.id == user_id:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "message": "Нельзя изменить статус самого себя"}
        )

    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if not user:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Пользователь не найден"}
            )

        user.is_active = not user.is_active
        await session.commit()

        await AuditService().log(
            event_type="user_status_changed",
            entity_type="user",
            entity_id=str(user_id),
            status="success",
            message=f"User {user.username} status changed to {'active' if user.is_active else 'inactive'} by {current_user.username}"
        )

        return JSONResponse(
            content={"status": "ok", "message": "Статус пользователя изменен"}
        )

@router.post("/admin/users/{user_id}/toggle-role")
@csrf_protect()
async def toggle_user_role(
        user_id: int,
        request: Request,
        current_user: User = Depends(get_admin_user_from_request),
):
    if current_user.id == user_id:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "message": "Нельзя изменить роль самого себя"}
        )

    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if not user:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Пользователь не найден"}
            )

        user.is_admin = not user.is_admin
        await session.commit()

        await AuditService().log(
            event_type="user_role_changed",
            entity_type="user",
            entity_id=str(user_id),
            status="success",
            message=f"User {user.username} role changed to {'admin' if user.is_admin else 'user'} by {current_user.username}"
        )

        return JSONResponse(
            content={"status": "ok", "message": "Роль пользователя изменена"}
        )

@router.delete("/api/admin/users/{user_id}")
@csrf_protect()
async def delete_user(
        user_id: int,
        request: Request,
        current_user: User = Depends(get_admin_user_from_request),
):
    if current_user.id == user_id:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "message": "Нельзя удалить самого себя"}
        )

    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if not user:
            return JSONResponse(
                status_code=404,
                content={"status": "error", "message": "Пользователь не найден"}
            )

        username = user.username
        await session.delete(user)
        await session.commit()

        await AuditService().log(
            event_type="user_deleted",
            entity_type="user",
            entity_id=str(user_id),
            status="success",
            message=f"User {username} deleted by {current_user.username}"
        )

        return JSONResponse(
            content={"status": "ok", "message": "Пользователь удален"}
        )

@router.get("/admin/settings", response_class=HTMLResponse)
async def admin_settings(
        request: Request,
        current_user: User = Depends(get_admin_user_from_request),
):
    async with AsyncSessionLocal() as session:
        stmt = select(UserModel)
        result = await session.scalars(stmt)
        users_count = len(list(result.all()))

    history_repo = HistoryRepository()
    project_repo = ProjectRepository()
    batch_repo = BatchJobRepository()
    dataset_repo = DatasetRepository()
    model_repo = ModelRepository()

    dashboard = await history_repo.dashboard_summary()
    model_status = model_repo.exists()
    model_metrics = None
    model_trained_at = None

    if model_status:
        bundle = model_repo.load_bundle()
        meta = bundle.get("metadata", {})
        model_metrics = meta.get("metrics")
        model_trained_at = meta.get("trained_at")

    context = await build_base_context(request, user=current_user)
    context.update({
        "app_version": settings.app_version,
        "environment": "development",
        "db_status": "Подключена",
        "dataset_status": "Доступен" if dataset_repo.dataset_exists() else "Отсутствует",
        "model_status": "Готова" if model_status else "Не обучена",
        "users_count": users_count,
        "predictions_count": dashboard.get("history_count", 0),
        "projects_count": len(await project_repo.list_projects()),
        "batch_jobs_count": len(await batch_repo.list_recent(limit=1000)),
        "model_trained": "Да" if model_status else "Нет",
        "model_metrics": model_metrics,
        "model_trained_at": model_trained_at,
        "csrf_token": csrf.generate_token(current_user.id),
    })

    return templates.TemplateResponse(request, "admin/settings.html", context)

@router.post("/admin/settings/clear-cache")
@csrf_protect()
async def clear_cache(
        request: Request,
        current_user: User = Depends(get_admin_user_from_request),
):
    get_prediction_service().clear_cache()
    get_reference_data_service().clear_cache()

    await AuditService().log(
        event_type="cache_cleared",
        entity_type="system",
        status="success",
        message=f"Cache cleared by {current_user.username}"
    )

    return JSONResponse(
        content={"status": "ok", "message": "Кэш очищен"}
    )

@router.post("/admin/settings/clear-history")
@csrf_protect()
async def clear_history(
        request: Request,
        current_user: User = Depends(get_admin_user_from_request),
):
    history_repo = HistoryRepository()
    await history_repo.clear_all()

    get_prediction_service().clear_cache()

    await AuditService().log(
        event_type="history_cleared",
        entity_type="history",
        status="success",
        message=f"History cleared by {current_user.username}"
    )

    return JSONResponse(
        content={"status": "ok", "message": "История прогнозов очищена"}
    )

@router.post("/admin/settings/clear-database")
@csrf_protect()
async def clear_database(
        request: Request,
        current_user: User = Depends(get_admin_user_from_request),
):
    async with AsyncSessionLocal() as session:
        await session.execute(delete(PredictionRecord))
        await session.execute(delete(BatchJob))
        await session.execute(delete(TrainingJob))
        await session.execute(delete(Listing))
        await session.execute(delete(Project))
        await session.commit()

    get_prediction_service().clear_cache()
    get_reference_data_service().clear_cache()

    await AuditService().log(
        event_type="database_cleared",
        entity_type="system",
        status="success",
        message=f"Database cleared by {current_user.username}"
    )

    return JSONResponse(
        content={"status": "ok", "message": "База данных очищена"}
    )