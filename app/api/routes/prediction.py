from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse

from app.api.schemas.prediction import PredictionRequest, ScenarioRequest
from app.services.prediction.service import PredictionService
from app.core.auth import get_current_active_user, User

router = APIRouter(tags=["prediction"])
service = PredictionService()


@router.get("/prediction/status")
async def prediction_status():
    return service.status()


@router.post("/prediction/predict")
async def predict(
    payload: PredictionRequest,
    current_user: User = Depends(get_current_active_user)
):
    try:
        return await service.predict(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@router.post("/prediction/scenario")
async def scenario(
    payload: ScenarioRequest,
    current_user: User = Depends(get_current_active_user)
):
    try:
        return service.scenario_by_price(payload.model_dump())
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/prediction/history")
async def prediction_history(
    limit: int = 100,
    current_user: User = Depends(get_current_active_user)
):
    try:
        return service.get_history(limit=limit)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/prediction/dashboard")
async def prediction_dashboard(
    current_user: User = Depends(get_current_active_user)
):
    try:
        return service.dashboard_summary()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/prediction/batch")
async def prediction_batch(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user)
):
    try:
        content = await file.read()
        result = service.predict_batch_csv_bytes(content, file.filename or "batch.csv")
        return JSONResponse(content=result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))