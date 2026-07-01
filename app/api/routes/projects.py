from fastapi import APIRouter, Form, Request, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.core.config import settings
from app.core.context import build_base_context
from app.services.projects.project_service import ProjectService
from app.services.projects.project_workspace_service import ProjectWorkspaceService
from app.repositories.batch_job_repository import BatchJobRepository

router = APIRouter(tags=["projects"])
templates = Jinja2Templates(directory=str(settings.templates_dir))


@router.get("/projects", response_class=HTMLResponse)
async def projects_page(request: Request):
    context = await build_base_context(request)
    project_service = ProjectService()
    projects_data = await project_service.list_projects()
    context["project_items"] = projects_data.get("items", [])
    context["project_count"] = projects_data.get("rows", 0)
    batch_repo = BatchJobRepository()
    context["batch_jobs"] = await batch_repo.list_recent(limit=20)
    return templates.TemplateResponse(request=request, name="projects.html", context=context)


@router.post("/projects", response_class=HTMLResponse)
async def create_project(request: Request, name: str = Form(...), description: str = Form(default="")):
    project_service = ProjectService()
    await project_service.create_project(name=name, description=description or None)
    return RedirectResponse(url="/projects", status_code=303)


@router.get("/projects/{project_id}", response_class=HTMLResponse)
async def project_detail_page(request: Request, project_id: int, speed_filter: str = "", sort_by: str = ""):
    context = await build_base_context(request)
    workspace_service = ProjectWorkspaceService()
    workspace = await workspace_service.get_project_workspace(
        project_id,
        speed_filter=speed_filter or None,
        sort_by=sort_by or None,
    )
    context["workspace"] = workspace
    context["project"] = workspace.get("project")
    context["listings"] = workspace.get("listings", [])
    context["predictions"] = workspace.get("predictions", [])
    context["summary"] = workspace.get("summary", {})
    context["filters"] = workspace.get("filters", {})
    return templates.TemplateResponse(request=request, name="project_detail.html", context=context)


@router.post("/projects/{project_id}/listings", response_class=HTMLResponse)
async def create_project_listing(
    request: Request,
    project_id: int,
    title: str = Form(default=""),
    category_name: str = Form(default=""),
    parent_category_name: str = Form(default=""),
    region: str = Form(default=""),
    city: str = Form(default=""),
    user_type: str = Form(default=""),
    price: float = Form(default=0),
):
    workspace_service = ProjectWorkspaceService()
    await workspace_service.create_listing_for_project(
        project_id=project_id,
        title=title or None,
        category_name=category_name or None,
        parent_category_name=parent_category_name or None,
        region=region or None,
        city=city or None,
        user_type=user_type or None,
        price=price,
        deal_probability=0.0,
    )
    return RedirectResponse(url=f"/projects/{project_id}", status_code=303)


@router.post("/projects/{project_id}/import", response_class=HTMLResponse)
async def import_project_csv(request: Request, project_id: int, file: UploadFile = File(...)):
    content = await file.read()
    workspace_service = ProjectWorkspaceService()
    await workspace_service.import_listings_csv(project_id=project_id, content=content)
    return RedirectResponse(url=f"/projects/{project_id}", status_code=303)


@router.post("/projects/{project_id}/listings/{listing_id}/predict", response_class=HTMLResponse)
async def run_project_listing_prediction(request: Request, project_id: int, listing_id: int):
    workspace_service = ProjectWorkspaceService()
    await workspace_service.run_prediction_for_listing(listing_id=listing_id)
    return RedirectResponse(url=f"/projects/{project_id}", status_code=303)


@router.post("/projects/{project_id}/predict-all", response_class=HTMLResponse)
async def run_project_batch_prediction(request: Request, project_id: int):
    workspace_service = ProjectWorkspaceService()
    await workspace_service.run_batch_prediction_for_project(project_id=project_id)
    return RedirectResponse(url=f"/projects/{project_id}", status_code=303)


@router.get("/projects/{project_id}/export")
async def export_project_predictions(project_id: int):
    workspace_service = ProjectWorkspaceService()
    content = await workspace_service.export_predictions_csv(project_id=project_id)
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="project_{project_id}_predictions.csv"'},
    )