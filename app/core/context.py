from typing import Optional
from fastapi import Request
from app.core.config import settings
from app.core.deps import (
    get_prediction_service,
    get_reference_data_service,
    get_data_ingestion_service,
)
from app.core.auth import get_current_user_from_request


async def build_base_context(
        request: Request,
        user: Optional = None,
        extra: Optional[dict] = None,
) -> dict:
    if user is None:
        user = await get_current_user_from_request(request)

    service = get_prediction_service()
    ref_service = get_reference_data_service()
    ingestion = get_data_ingestion_service()

    dashboard = await service.dashboard_summary()

    context = {
        "request": request,
        "title": settings.app_title,
        "version": settings.app_version,
        "dashboard": dashboard,
        "model_status": service.status(),
        "dataset_ready": ingestion.dataset_exists(),
        "refs": ref_service.get_reference_data(),
        "user": user,
        "current_user": user,
    }

    if extra:
        context.update(extra)

    return context