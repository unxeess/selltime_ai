from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.repositories.base_repository import BaseRepository
from app.repositories.interfaces import IUserRepository


class UserRepository(BaseRepository[User], IUserRepository):
    def __init__(self):
        super().__init__(User)

    async def get_by_username(self, username: str) -> Optional[User]:
        async with AsyncSessionLocal() as session:
            stmt = select(User).where(User.username == username)
            result = await session.scalar(stmt)
            return result

    async def get_by_email(self, email: str) -> Optional[User]:
        async with AsyncSessionLocal() as session:
            stmt = select(User).where(User.email == email)
            result = await session.scalar(stmt)
            return result

    async def create(self, user_data: dict) -> User:
        return await super().create(**user_data)

    async def update(self, id: int, data: dict) -> Optional[User]:
        async with AsyncSessionLocal() as session:
            user = await session.get(User, id)
            if not user:
                return None

            for key, value in data.items():
                if hasattr(user, key):
                    setattr(user, key, value)

            await session.commit()
            await session.refresh(user)
            return user

    async def delete(self, id: int) -> bool:
        return await super().delete(id)

    async def list_active(self, limit: int = 100) -> list[User]:
        async with AsyncSessionLocal() as session:
            stmt = select(User).where(User.is_active == True).limit(limit)
            result = await session.scalars(stmt)
            return list(result.all())