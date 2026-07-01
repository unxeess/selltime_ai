from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.listing import Listing


class ListingRepository:
    async def list_by_project(self, project_id: int) -> list[Listing]:
        async with AsyncSessionLocal() as session:
            stmt = (
                select(Listing)
                .where(Listing.project_id == project_id)
                .order_by(Listing.created_at.desc())
            )
            result = await session.scalars(stmt)
            return list(result.all())

    async def create_listing(
        self,
        project_id: int,
        title: str | None,
        category_name: str | None,
        parent_category_name: str | None,
        region: str | None,
        city: str | None,
        user_type: str | None,
        price: float | None,
        deal_probability: float | None,
    ) -> Listing:
        async with AsyncSessionLocal() as session:
            item = Listing(
                project_id=project_id,
                title=title,
                category_name=category_name,
                parent_category_name=parent_category_name,
                region=region,
                city=city,
                user_type=user_type,
                price=price,
                deal_probability=deal_probability,
            )
            session.add(item)
            await session.commit()
            await session.refresh(item)
            return item

    async def get(self, listing_id: int) -> Listing | None:
        async with AsyncSessionLocal() as session:
            return await session.get(Listing, listing_id)