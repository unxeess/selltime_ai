from typing import Optional
from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.prediction_record import PredictionRecord
from app.repositories.base_repository import BaseRepository
from app.repositories.interfaces import IPredictionRepository


class PredictionRepository(BaseRepository[PredictionRecord], IPredictionRepository):
    def __init__(self):
        super().__init__(PredictionRecord)

    async def add_records(self, records: list[dict]) -> None:
        if not records:
            return
        async with AsyncSessionLocal() as session:
            session.add_all([PredictionRecord(**r) for r in records])
            await session.commit()

    async def get_by_listing_ids(self, listing_ids: list[int]) -> list[PredictionRecord]:
        if not listing_ids:
            return []
        async with AsyncSessionLocal() as session:
            stmt = select(PredictionRecord).where(
                PredictionRecord.listing_id.in_(listing_ids)
            ).order_by(PredictionRecord.created_at.desc())
            result = await session.scalars(stmt)
            return list(result.all())

    async def list_recent(self, limit: int = 100) -> list[PredictionRecord]:
        async with AsyncSessionLocal() as session:
            stmt = select(PredictionRecord).order_by(
                PredictionRecord.created_at.desc()
            ).limit(limit)
            result = await session.scalars(stmt)
            return list(result.all())

    async def dashboard_summary(self) -> dict:
        async with AsyncSessionLocal() as session:
            total = await session.scalar(select(func.count()).select_from(PredictionRecord)) or 0
            avg_days = await session.scalar(
                select(func.avg(PredictionRecord.predicted_days))
            ) if total else None

            speed_rows = await session.execute(
                select(PredictionRecord.speed_class, func.count())
                .group_by(PredictionRecord.speed_class)
            )

            category_rows = await session.execute(
                select(PredictionRecord.category_name, func.count())
                .group_by(PredictionRecord.category_name)
                .order_by(func.count().desc())
                .limit(10)
            )

        return {
            "status": "ok",
            "history_count": int(total),
            "average_predicted_days": round(float(avg_days), 2) if avg_days is not None else None,
            "speed_class_distribution": {str(k or "unknown"): int(v) for k, v in speed_rows},
            "top_categories": {str(k or "Не указано"): int(v) for k, v in category_rows},
        }

    async def clear_all(self) -> int:
        async with AsyncSessionLocal() as session:
            total = await session.scalar(select(func.count()).select_from(PredictionRecord)) or 0
            await session.execute(delete(PredictionRecord))
            await session.commit()
            return int(total)