from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.training_job import TrainingJob


class TrainingJobRepository:
    async def create_job(self) -> TrainingJob:
        async with AsyncSessionLocal() as session:
            row = TrainingJob(status="created")
            session.add(row)
            await session.commit()
            await session.refresh(row)
            return row

    async def update_job(
        self,
        job_id: int,
        status: str,
        rows_used: int | None = None,
        mae: float | None = None,
        rmse: float | None = None,
        r2: float | None = None,
        message: str | None = None,
    ) -> TrainingJob | None:
        async with AsyncSessionLocal() as session:
            row = await session.get(TrainingJob, job_id)
            if row is None:
                return None
            row.status = status
            row.rows_used = rows_used
            row.mae = mae
            row.rmse = rmse
            row.r2 = r2
            row.message = message
            await session.commit()
            await session.refresh(row)
            return row

    async def list_recent(self, limit: int = 50) -> list[TrainingJob]:
        async with AsyncSessionLocal() as session:
            stmt = select(TrainingJob).order_by(TrainingJob.created_at.desc()).limit(limit)
            result = await session.scalars(stmt)
            return list(result.all())