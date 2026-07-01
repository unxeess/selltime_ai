import joblib
from pathlib import Path
from typing import Optional
from app.core.config import settings
from app.repositories.interfaces import IModelRepository


class ModelRepository(IModelRepository):
    def __init__(self):
        self._metadata_cache = None
        self._market_context_cache = None
        self._specialists_cache = None

    def get_bundle_path(self) -> Path:
        settings.model_artifacts_dir.mkdir(parents=True, exist_ok=True)
        return settings.bundle_path

    def exists(self) -> bool:
        return self.get_bundle_path().exists()

    def save_bundle(self, bundle: dict) -> None:
        joblib.dump(bundle, self.get_bundle_path())
        self.clear_cache()

    def load_bundle(self) -> dict:
        return joblib.load(self.get_bundle_path())

    def get_metadata(self) -> Optional[dict]:
        if self._metadata_cache is not None:
            return self._metadata_cache

        if not self.exists():
            return None
        bundle = self.load_bundle()
        self._metadata_cache = bundle.get("metadata", {})
        return self._metadata_cache

    def get_market_context(self) -> Optional[dict]:
        if self._market_context_cache is not None:
            return self._market_context_cache

        if not self.exists():
            return None
        bundle = self.load_bundle()
        self._market_context_cache = bundle.get("market_context", {})
        return self._market_context_cache

    def get_specialists(self) -> dict:
        if self._specialists_cache is not None:
            return self._specialists_cache

        if not self.exists():
            return {}
        bundle = self.load_bundle()
        self._specialists_cache = bundle.get("specialists", {})
        return self._specialists_cache

    def clear_cache(self):
        self._metadata_cache = None
        self._market_context_cache = None
        self._specialists_cache = None