import numpy as np
import pandas as pd

from app.core.exceptions import ModelNotReadyError
from app.repositories.model_repository import ModelRepository
from app.services.feature_store.feature_builder import FeatureBuilder


class InferenceService:
    def __init__(self):
        self.model_repository = ModelRepository()
        self.feature_builder = FeatureBuilder()

    def _ensure_model_ready(self):
        if not self.model_repository.regressor_exists():
            raise ModelNotReadyError(
                "Модель ещё не обучена."
            )

    def predict_single(self, payload: dict) -> float:
        self._ensure_model_ready()
        pipeline = self.model_repository.load_regressor()
        frame = pd.DataFrame([payload])
        features = self.feature_builder.transform(frame)
        pred_log = pipeline.predict(features)[0]
        predicted_days = float(np.expm1(pred_log))
        return max(1.0, round(predicted_days, 2))
