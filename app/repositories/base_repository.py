from typing import Optional, Type, TypeVar, Generic
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import SQLAlchemyError
from app.db.session import AsyncSessionLocal
from app.db.base import Base
from app.core.logging import get_logger

T = TypeVar('T', bound=Base)
logger = get_logger(__name__)


class RepositoryError(Exception):
    pass


class BaseRepository(Generic[T]):
    def __init__(self, model: Type[T]):
        self.model = model

    async def get(self, id: int) -> Optional[T]:
        try:
            async with AsyncSessionLocal() as session:
                return await session.get(self.model, id)
        except SQLAlchemyError as e:
            logger.error(f"Database error in get: {e}")
            raise RepositoryError(f"Failed to get {self.model.__name__}: {e}")

    async def list(self, limit: int = 100, offset: int = 0) -> list[T]:
        try:
            async with AsyncSessionLocal() as session:
                stmt = select(self.model).offset(offset).limit(limit)
                result = await session.scalars(stmt)
                return list(result.all())
        except SQLAlchemyError as e:
            logger.error(f"Database error in list: {e}")
            raise RepositoryError(f"Failed to list {self.model.__name__}: {e}")

    async def create(self, **kwargs) -> T:
        try:
            async with AsyncSessionLocal() as session:
                instance = self.model(**kwargs)
                session.add(instance)
                await session.commit()
                await session.refresh(instance)
                return instance
        except SQLAlchemyError as e:
            logger.error(f"Database error in create: {e}")
            raise RepositoryError(f"Failed to create {self.model.__name__}: {e}")

    async def delete(self, id: int) -> bool:
        try:
            async with AsyncSessionLocal() as session:
                instance = await session.get(self.model, id)
                if not instance:
                    return False
                await session.delete(instance)
                await session.commit()
                return True
        except SQLAlchemyError as e:
            logger.error(f"Database error in delete: {e}")
            raise RepositoryError(f"Failed to delete {self.model.__name__}: {e}")

    async def count(self) -> int:
        try:
            async with AsyncSessionLocal() as session:
                result = await session.scalar(select(func.count()).select_from(self.model))
                return result or 0
        except SQLAlchemyError as e:
            logger.error(f"Database error in count: {e}")
            raise RepositoryError(f"Failed to count {self.model.__name__}: {e}")