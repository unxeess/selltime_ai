from abc import ABC, abstractmethod
from typing import Optional, Any
import pandas as pd


class BasePredictor(ABC):
    @abstractmethod
    def predict(self, payload: dict) -> dict:
        pass

    @abstractmethod
    def predict_batch(self, df: pd.DataFrame) -> pd.DataFrame:
        pass

    @abstractmethod
    def status(self) -> dict:
        pass