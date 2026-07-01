from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool
from app.core.config import settings
from app.db.base import Base
from app.models.user import User
from app.models.project import Project
from app.models.listing import Listing
from app.models.prediction_record import PredictionRecord
from app.models.batch_job import BatchJob
from app.models.model_version import ModelVersion
from app.models.audit_log import AuditLog
from app.models.training_job import TrainingJob
from app.models.password_reset import PasswordReset


async def init_db():
    engine = create_async_engine(
        settings.async_database_url,
        echo=False,
        future=True,
        poolclass=NullPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()


async def drop_db():
    engine = create_async_engine(
        settings.async_database_url,
        echo=False,
        future=True,
        poolclass=NullPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()