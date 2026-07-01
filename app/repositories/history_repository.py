from app.repositories.prediction_repository import PredictionRepository


class HistoryRepository:
    def __init__(self):
        self.db_repo = PredictionRepository()

    async def append_records(self, records: list[dict]) -> None:
        await self.db_repo.add_records(records)

    async def load_history(self, limit: int = 100):
        rows = await self.db_repo.list_recent(limit=limit)
        return [
            {
                "id": r.id,
                "created_at": str(r.created_at),
                "request_type": r.request_type,
                "title": r.title,
                "price": r.price,
                "category_name": r.category_name,
                "parent_category_name": r.parent_category_name,
                "region": r.region,
                "city": r.city,
                "user_type": r.user_type,
                "deal_probability": r.deal_probability,
                "predicted_days": r.predicted_days,
                "speed_class": r.speed_class,
            }
            for r in rows
        ]

    async def clear_all(self) -> int:
        return await self.db_repo.clear_all()

    async def dashboard_summary(self) -> dict:
        return await self.db_repo.dashboard_summary()