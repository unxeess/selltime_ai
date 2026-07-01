from __future__ import annotations
from io import BytesIO
from pathlib import Path
import pandas as pd

from app.core.config import settings
from app.repositories.history_repository import HistoryRepository
from app.services.prediction.predictor import ModelPredictor
from app.services.validation.input_validator import InputValidator


class PredictionService:
    def __init__(self):
        self.predictor = ModelPredictor()
        self.history_repository = HistoryRepository()
        self.validator = InputValidator()
        self._dashboard_cache = None
        self._status_cache = None
        self._history_cache = None
        self._history_limit = 0

    def status(self) -> dict:
        if self._status_cache is not None:
            return self._status_cache

        if not self.predictor.model_repository.exists():
            self._status_cache = {
                "model_ready": False,
                "trained_at": None,
                "model_type": None,
                "metrics": None,
            }
            return self._status_cache

        bundle = self.predictor.model_repository.load_bundle()
        meta = bundle.get("metadata", {})
        self._status_cache = {
            "model_ready": True,
            "trained_at": meta.get("trained_at"),
            "model_type": meta.get("model_type"),
            "metrics": meta.get("metrics"),
        }
        return self._status_cache

    async def dashboard_summary(self) -> dict:
        if self._dashboard_cache is not None:
            return self._dashboard_cache
        self._dashboard_cache = await self.history_repository.dashboard_summary()
        return self._dashboard_cache

    async def get_history(self, limit: int = 500) -> dict:
        if self._history_cache is not None and self._history_limit == limit:
            return self._history_cache

        items = await self.history_repository.load_history(limit=limit)
        self._history_cache = {
            "status": "ok",
            "rows": len(items),
            "items": items,
        }
        self._history_limit = limit
        return self._history_cache

    def clear_cache(self):
        self._dashboard_cache = None
        self._status_cache = None
        self._history_cache = None
        self._history_limit = 0

    async def predict(self, payload: dict) -> dict:
        try:
            self.validator.validate_listing_payload(payload)
        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "predicted_days": None,
                "speed_class": None,
                "confidence_interval_low": None,
                "confidence_interval_high": None,
                "explanation": [],
                "recommendations": [],
            }

        try:
            result = self.predictor.predict_single(payload)
        except Exception as e:
            return {
                "status": "error",
                "message": f"Ошибка прогнозирования: {str(e)}",
                "predicted_days": None,
                "speed_class": None,
                "confidence_interval_low": None,
                "confidence_interval_high": None,
                "explanation": [],
                "recommendations": [],
            }

        self.clear_cache()

        try:
            history_record = {
                "request_type": "single_prediction",
                "title": payload.get("title"),
                "price": float(payload.get("price") or 0),
                "category_name": payload.get("category_name"),
                "parent_category_name": payload.get("parent_category_name"),
                "region": payload.get("region"),
                "city": payload.get("city"),
                "user_type": payload.get("user_type"),
                "deal_probability": 0.0,
                "predicted_days": result.get("predicted_days"),
                "speed_class": result.get("speed_class"),
            }
            await self.history_repository.append_records([history_record])
        except Exception:
            pass

        return result

    async def scenario_by_price(self, payload: dict) -> dict:
        scenario_prices = payload.get("scenario_prices") or []
        base_payload = dict(payload)
        base_payload.pop("scenario_prices", None)

        base_prediction = await self.predict(base_payload)

        if base_prediction.get("status") == "error":
            return base_prediction

        scenarios = []
        for price in scenario_prices:
            try:
                variant = dict(base_payload)
                variant["price"] = float(price)
                result = await self.predict(variant)
                if result.get("status") != "error":
                    scenarios.append({
                        "price": float(price),
                        "predicted_days": result.get("predicted_days"),
                        "speed_class": result.get("speed_class"),
                        "confidence_interval_low": result.get("confidence_interval_low"),
                        "confidence_interval_high": result.get("confidence_interval_high"),
                    })
            except Exception:
                continue

        best_scenario = min(scenarios, key=lambda x: x["predicted_days"]) if scenarios else None
        recommendation = None
        if best_scenario:
            recommendation = f"Для ускорения продажи стоит рассмотреть цену около {int(best_scenario['price'])} ₽."

        return {
            "status": "ok",
            "base_prediction": base_prediction,
            "scenarios": scenarios,
            "best_scenario": best_scenario,
            "scenario_recommendation": recommendation,
        }

    async def predict_batch_csv_bytes(self, content: bytes, filename: str) -> dict:
        try:
            df = self.validator.validate_batch_csv_bytes(content)
        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "rows_processed": 0,
                "export_path": None,
                "speed_class_distribution": {},
                "preview": [],
            }

        rows = []
        errors = []

        for idx, row in df.iterrows():
            try:
                payload = {
                    "title": str(row.get("title", "")),
                    "description": str(row.get("description", "")),
                    "price": float(row.get("price", 0)),
                    "category_name": str(row.get("category_name", "")),
                    "parent_category_name": str(row.get("parent_category_name", "")),
                    "region": str(row.get("region", "")),
                    "city": str(row.get("city", "")),
                    "user_type": str(row.get("user_type", "")),
                    "item_seq_number": float(row.get("item_seq_number", 0)),
                    "param_1": str(row.get("param_1", "")) or None,
                    "param_2": str(row.get("param_2", "")) or None,
                    "param_3": str(row.get("param_3", "")) or None,
                    "image": str(row.get("image", "")) or None,
                    "deal_probability": 0.0,
                    "brand": str(row.get("brand", "")),
                    "model_name": str(row.get("model_name", "")),
                    "condition": str(row.get("condition", "")),
                    "completeness": str(row.get("completeness", "")),
                    "defects": str(row.get("defects", "")),
                }

                try:
                    pred = await self.predict(payload)
                    if pred.get("status") == "error":
                        errors.append(f"Строка {idx+1}: {pred.get('message')}")
                        pred = {
                            "predicted_days": None,
                            "speed_class": "error",
                            "confidence_interval_low": None,
                            "confidence_interval_high": None,
                            "quality_score": None,
                            "quality_class": None,
                            "publication_ready": None,
                        }
                except Exception as e:
                    errors.append(f"Строка {idx+1}: {str(e)}")
                    pred = {
                        "predicted_days": None,
                        "speed_class": "error",
                        "confidence_interval_low": None,
                        "confidence_interval_high": None,
                        "quality_score": None,
                        "quality_class": None,
                        "publication_ready": None,
                    }

                rows.append({
                    "title": payload["title"],
                    "price": payload["price"],
                    "category_name": payload["category_name"],
                    "parent_category_name": payload["parent_category_name"],
                    "region": payload["region"],
                    "city": payload["city"],
                    "user_type": payload["user_type"],
                    "predicted_days": pred.get("predicted_days"),
                    "speed_class": pred.get("speed_class"),
                    "confidence_interval_low": pred.get("confidence_interval_low"),
                    "confidence_interval_high": pred.get("confidence_interval_high"),
                    "quality_score": pred.get("quality_score"),
                    "quality_class": pred.get("quality_class"),
                    "publication_ready": pred.get("publication_ready"),
                })
            except Exception as e:
                errors.append(f"Строка {idx+1}: {str(e)}")

        if not rows:
            return {
                "status": "error",
                "message": "Не удалось обработать ни одной строки.",
                "rows_processed": 0,
                "export_path": None,
                "speed_class_distribution": {},
                "preview": [],
                "errors": errors[:10],
            }

        export_df = pd.DataFrame(rows)
        export_dir = Path(settings.exports_dir)
        export_dir.mkdir(parents=True, exist_ok=True)
        export_path = export_dir / f"predictions_{Path(filename).stem}.csv"
        export_df.to_csv(export_path, index=False, encoding="utf-8-sig")

        valid_rows = export_df[export_df["speed_class"] != "error"]
        speed_dist = valid_rows["speed_class"].value_counts().to_dict() if not valid_rows.empty else {}

        return {
            "status": "ok" if not errors else "partial",
            "rows_processed": int(len(rows)),
            "errors_count": len(errors),
            "errors": errors[:10],
            "export_path": str(export_path),
            "speed_class_distribution": speed_dist,
            "preview": export_df.head(10).to_dict(orient="records"),
        }