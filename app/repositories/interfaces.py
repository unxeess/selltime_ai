from abc import ABC, abstractmethod
from typing import Optional, Any
from datetime import datetime


class IRepository(ABC):
    @abstractmethod
    def get(self, id: int) -> Optional[Any]:
        pass

    @abstractmethod
    def list(self, limit: int = 100, offset: int = 0) -> list[Any]:
        pass


class IUserRepository(IRepository):
    @abstractmethod
    def get_by_username(self, username: str) -> Optional[Any]:
        pass

    @abstractmethod
    def get_by_email(self, email: str) -> Optional[Any]:
        pass

    @abstractmethod
    def create(self, user_data: dict) -> Any:
        pass

    @abstractmethod
    def update(self, id: int, data: dict) -> Optional[Any]:
        pass

    @abstractmethod
    def delete(self, id: int) -> bool:
        pass


class IPredictionRepository(IRepository):
    @abstractmethod
    def add_records(self, records: list[dict]) -> None:
        pass

    @abstractmethod
    def get_by_listing_ids(self, listing_ids: list[int]) -> list[Any]:
        pass

    @abstractmethod
    def dashboard_summary(self) -> dict:
        pass

    @abstractmethod
    def clear_all(self) -> int:
        pass


class IModelRepository(ABC):
    @abstractmethod
    def exists(self) -> bool:
        pass

    @abstractmethod
    def save_bundle(self, bundle: dict) -> None:
        pass

    @abstractmethod
    def load_bundle(self) -> dict:
        pass

    @abstractmethod
    def get_bundle_path(self) -> str:
        pass


class IProjectRepository(IRepository):
    @abstractmethod
    def create_project(self, name: str, description: Optional[str] = None) -> Any:
        pass

    @abstractmethod
    def get_by_id(self, id: int) -> Optional[Any]:
        pass

    @abstractmethod
    def get_by_name(self, name: str) -> Optional[Any]:
        pass