from fastapi import APIRouter

router = APIRouter(tags=["batch"])


@router.get("/batch/status")
def batch_status():
    return {"module": "batch", "status": "planned"}
