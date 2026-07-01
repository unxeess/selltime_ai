from functools import lru_cache
from typing import Optional
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.services.prediction.service import PredictionService
from app.services.analytics.reference_data_service import ReferenceDataService
from app.services.training.data_ingestion import DataIngestionService
from app.repositories.history_repository import HistoryRepository
from app.repositories.model_repository import ModelRepository
from app.repositories.project_repository import ProjectRepository
from app.repositories.user_repository import UserRepository
from app.repositories.prediction_repository import PredictionRepository


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


@lru_cache()
def get_user_repository() -> UserRepository:
    return UserRepository()


@lru_cache()
def get_model_repository() -> ModelRepository:
    return ModelRepository()


@lru_cache()
def get_history_repository() -> HistoryRepository:
    return HistoryRepository()


@lru_cache()
def get_project_repository() -> ProjectRepository:
    return ProjectRepository()


@lru_cache()
def get_prediction_repository() -> PredictionRepository:
    return PredictionRepository()


@lru_cache()
def get_prediction_service() -> PredictionService:
    return PredictionService()


@lru_cache()
def get_reference_data_service() -> ReferenceDataService:
    return ReferenceDataService()


@lru_cache()
def get_data_ingestion_service() -> DataIngestionService:
    return DataIngestionService()