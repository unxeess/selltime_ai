from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.project import Project
from app.repositories.base_repository import BaseRepository
from app.repositories.interfaces import IProjectRepository


class ProjectRepository(BaseRepository[Project], IProjectRepository):
    def __init__(self):
        super().__init__(Project)

    async def create_project(self, name: str, description: Optional[str] = None) -> Project:
        return await self.create(name=name, description=description)

    async def get_by_id(self, id: int) -> Optional[Project]:
        return await self.get(id)

    async def get_by_name(self, name: str) -> Optional[Project]:
        async with AsyncSessionLocal() as session:
            stmt = select(Project).where(Project.name == name)
            result = await session.scalar(stmt)
            return result

    async def list_projects(self) -> list[Project]:
        async with AsyncSessionLocal() as session:
            stmt = select(Project).order_by(Project.created_at.desc())
            result = await session.scalars(stmt)
            return list(result.all())