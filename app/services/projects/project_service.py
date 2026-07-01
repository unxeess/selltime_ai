from app.repositories.project_repository import ProjectRepository


class ProjectService:
    def __init__(self):
        self.repo = ProjectRepository()

    async def list_projects(self) -> dict:
        projects = await self.repo.list_projects()
        return {
            "status": "ok",
            "rows": len(projects),
            "items": [
                {
                    "id": p.id,
                    "name": p.name,
                    "description": p.description,
                    "created_at": str(p.created_at),
                }
                for p in projects
            ],
        }

    async def create_project(self, name: str, description: str | None = None) -> dict:
        p = await self.repo.create_project(name=name, description=description)
        return {
            "status": "ok",
            "item": {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "created_at": str(p.created_at),
            },
        }