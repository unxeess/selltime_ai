from fastapi import APIRouter, Response
from app.core.metrics import get_metrics, get_metrics_headers

router = APIRouter(tags=["metrics"])


@router.get("/metrics")
async def metrics():
    return Response(content=get_metrics(), headers=get_metrics_headers())