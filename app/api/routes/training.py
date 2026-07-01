from fastapi import APIRouter, HTTPException
from app.services.training.pipeline import TrainPipeline

router = APIRouter(tags=["training"])

@router.get("/training/status")
async def training_status():
    return TrainPipeline().status()

@router.post("/training/run")
async def training_run():
    try:
        pipeline = TrainPipeline()
        result = await pipeline.run_training()
        return result
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))