from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.prediction_record import PredictionRecord


class ProjectPredictionRepository:
    async def add_prediction_for_listing(
        self,
        listing_id: int,
        request_type: str,
        title: str | None,
        price: float | None,
        category_name: str | None,
        parent_category_name: str | None,
        region: str | None,
        city: str | None,
        user_type: str | None,
        deal_probability: float | None,
        predicted_days: float | None,
        speed_class: str | None,
    ) -> PredictionRecord:
        async with AsyncSessionLocal() as session:
            row = PredictionRecord(
                listing_id=listing_id,
                request_type=request_type,
                title=title,
                price=price,
                category_name=category_name,
                parent_category_name=parent_category_name,
                region=region,
                city=city,
                user_type=user_type,
                deal_probability=deal_probability,
                predicted_days=predicted_days,
                speed_class=speed_class,
            )
            session.add(row)
            await session.commit()
            await session.refresh(row)
            return row

    async def list_by_listing_ids(self, listing_ids: list[int]) -> list[PredictionRecord]:
        if not listing_ids:
            return []
        async with AsyncSessionLocal() as session:
            stmt = (
                select(PredictionRecord)
                .where(PredictionRecord.listing_id.in_(listing_ids))
                .order_by(PredictionRecord.created_at.desc())
            )
            result = await session.scalars(stmt)
            return list(result.all())