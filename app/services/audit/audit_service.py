from app.repositories.audit_log_repository import AuditLogRepository


class AuditService:
    def __init__(self):
        self.repo = AuditLogRepository()

    async def log(
            self,
            event_type: str,
            entity_type: str = "system",
            entity_id: str | None = None,
            status: str = "completed",
            message: str | None = None,
    ) -> None:
        await self.repo.add_event(
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            status=status,
            message=message,
        )

    async def list_recent(self, limit: int = 200) -> dict:
        try:
            items = await self.repo.list_recent(limit=limit)
            if not items:
                return {"rows": 0, "items": []}

            result_items = []
            for x in items:
                result_items.append({
                    "id": x.id,
                    "event_type": x.event_type,
                    "entity_type": x.entity_type,
                    "entity_id": x.entity_id,
                    "status": x.status,
                    "message": x.message,
                    "created_at": str(x.created_at),
                })

            return {
                "status": "ok",
                "rows": len(result_items),
                "items": result_items,
            }
        except Exception:
            return {"rows": 0, "items": []}