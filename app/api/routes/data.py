from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.services.analytics.dataset_profile import DatasetProfileService
from app.services.data_quality.validators import DataQualityService
from app.services.training.data_ingestion import DataIngestionService

router = APIRouter(tags=["data"])


@router.get("/data/status")
async def data_status():
    service = DataIngestionService()
    return {
        "module": "data",
        "dataset_exists": service.dataset_exists(),
        "dataset_path": str(service.get_dataset_path()),
    }


@router.get("/data/profile")
async def data_profile():
    return JSONResponse(content=DatasetProfileService().build_profile())


@router.get("/data/quality")
async def data_quality():
    return JSONResponse(content=DataQualityService().validate())