from pathlib import Path
import pandas as pd
from app.core.config import settings


class DatasetRepository:
    def get_dataset_path(self) -> Path:
        return settings.dataset_path

    def dataset_exists(self) -> bool:
        return self.get_dataset_path().exists()

    def load_head(self, nrows: int = 5000) -> pd.DataFrame:
        return pd.read_csv(self.get_dataset_path(), nrows=nrows)

    def load_full(self) -> pd.DataFrame:
        return pd.read_csv(self.get_dataset_path())
