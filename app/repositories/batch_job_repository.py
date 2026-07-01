from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.batch_job import BatchJob


class BatchJobRepository:
    async def create_job(self, source_filename: str | None = None) -> BatchJob:
        async with AsyncSessionLocal() as session:
            job = BatchJob(source_filename=source_filename, status="created")
            session.add(job)
            await session.commit()
            await session.refresh(job)
            return job

    async def finalize_job(self, job_id: int, export_path: str, rows_processed: int, status: str = "completed") -> None:
        async with AsyncSessionLocal() as session:
            job = await session.get(BatchJob, job_id)
            if job is None:
                return
            job.export_path = export_path
            job.rows_processed = rows_processed
            job.status = status
            await session.commit()

    async def list_recent(self, limit: int = 50) -> list[BatchJob]:
        async with AsyncSessionLocal() as session:
            stmt = select(BatchJob).order_by(BatchJob.created_at.desc()).limit(limit)
            result = await session.scalars(stmt)
            return list(result.all())