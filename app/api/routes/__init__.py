from app.api.routes.pages import router as pages_router
from app.api.routes.health import router as health_router
from app.api.routes.data import router as data_router
from app.api.routes.training import router as training_router
from app.api.routes.prediction import router as prediction_router
from app.api.routes.projects import router as projects_router
from app.api.routes.audit import router as audit_router
from app.api.routes.auth import router as auth_router
from app.api.routes.admin import router as admin_router
from app.api.routes.metrics import router as metrics_router

__all__ = [
    "pages_router",
    "health_router",
    "data_router",
    "training_router",
    "prediction_router",
    "projects_router",
    "audit_router",
    "auth_router",
    "admin_router",
    "metrics_router",
]