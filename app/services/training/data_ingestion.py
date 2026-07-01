from pathlib import Path
from app.core.exceptions import DatasetNotFoundError
from app.repositories.dataset_repository import DatasetRepository


class DataIngestionService:
    def __init__(self):
        self.repository = DatasetRepository()
        self._dataset_exists_cache = None
        self._dataset_path_cache = None

    def get_dataset_path(self) -> Path:
        if self._dataset_path_cache is not None:
            return self._dataset_path_cache

        self._dataset_path_cache = self.repository.get_dataset_path()
        return self._dataset_path_cache

    def dataset_exists(self) -> bool:
        if self._dataset_exists_cache is not None:
            return self._dataset_exists_cache

        self._dataset_exists_cache = self.repository.dataset_exists()
        return self._dataset_exists_cache

    def ensure_dataset_exists(self) -> Path:
        path = self.get_dataset_path()
        if not path.exists():
            raise DatasetNotFoundError(f"Датасет не найден: {path}")
        return path

    def clear_cache(self):
        self._dataset_exists_cache = None
        self._dataset_path_cache = None