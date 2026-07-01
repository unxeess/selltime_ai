from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.model_version import ModelVersion


class ModelVersionRepository:
    async def add_version(
        self,
        version_label: str,
        model_type: str | None,
        mae: float | None,
        rmse: float | None,
        r2: float | None,
        rows_used: int | None,
    ) -> ModelVersion:
        async with AsyncSessionLocal() as session:
            version = ModelVersion(
                version_label=version_label,
                model_type=model_type,
                mae=mae,
                rmse=rmse,
                r2=r2,
                rows_used=rows_used,
            )
            session.add(version)
            await session.commit()
            await session.refresh(version)
            return version

    async def latest(self) -> ModelVersion | None:
        async with AsyncSessionLocal() as session:
            stmt = select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(1)
            result = await session.scalars(stmt)
            return result.first()

    async def list_recent(self, limit: int = 20) -> list[ModelVersion]:
        async with AsyncSessionLocal() as session:
            stmt = select(ModelVersion).order_by(ModelVersion.created_at.desc()).limit(limit)
            result = await session.scalars(stmt)
            return list(result.all())