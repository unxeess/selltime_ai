from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.context import build_base_context
from app.services.audit.audit_service import AuditService

router = APIRouter(tags=["audit"])
templates = Jinja2Templates(directory=str(settings.templates_dir))


@router.get("/audit", response_class=HTMLResponse)
async def audit_page(request: Request):
    context = await build_base_context(request)
    audit_data = await AuditService().list_recent(limit=300)
    context["audit_items"] = audit_data.get("items", [])
    context["audit_count"] = audit_data.get("rows", 0)
    return templates.TemplateResponse(request=request, name="audit.html", context=context)