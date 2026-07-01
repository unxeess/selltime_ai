from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.audit_log import AuditLog


class AuditLogRepository:
    async def add_event(
        self,
        event_type: str,
        entity_type: str = "system",
        entity_id: str | None = None,
        status: str = "completed",
        message: str | None = None,
    ) -> AuditLog:
        async with AsyncSessionLocal() as session:
            row = AuditLog(
                event_type=event_type,
                entity_type=entity_type,
                entity_id=entity_id,
                status=status,
                message=message,
            )
            session.add(row)
            await session.commit()
            await session.refresh(row)
            return row

    async def list_recent(self, limit: int = 200) -> list[AuditLog]:
        async with AsyncSessionLocal() as session:
            stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
            result = await session.scalars(stmt)
            return list(result.all())