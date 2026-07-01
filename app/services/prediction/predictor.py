import numpy as np
import pandas as pd
from typing import Optional
from app.core.exceptions import ModelNotReadyError
from app.repositories.model_repository import ModelRepository
from app.services.feature_store.feature_builder import FeatureBuilder
from app.services.prediction.price_sensitivity import PriceSensitivityCorrector
from app.services.analytics.listing_quality_service import ListingQualityService
from app.services.prediction.postprocessing import map_speed_class, confidence_interval


class ModelPredictor:
    def __init__(self):
        self.model_repository = ModelRepository()
        self.feature_builder = FeatureBuilder()
        self.price_corrector = PriceSensitivityCorrector()
        self.quality_service = ListingQualityService()
        self._market_context = None

    def _load_bundle(self):
        if not self.model_repository.exists():
            raise ModelNotReadyError()
        return self.model_repository.load_bundle()

    def _speed_class(self, predicted_days: float) -> str:
        return map_speed_class(predicted_days)

    def _prediction_interval(self, prediction: float, metadata: dict) -> tuple:
        error_p90 = float(metadata.get("error_p90_days", 5.0) or 5.0)
        dynamic_error = max(error_p90, prediction * 0.15, 1.0)
        low = max(0.5, prediction - dynamic_error)
        high = prediction + dynamic_error
        return round(low, 2), round(high, 2)

    def _get_market_median_price(self, payload: dict, prepared_row=None) -> float:
        price = self._safe_float(payload.get("price"), default=0.0)
        if price <= 0:
            return 0.0

        category = str(payload.get("category_name") or "")

        if self._market_context:
            category_median = self._market_context.get("category_price_median", {})
            median = float(category_median.get(category, 0.0))
            if median > 0:
                return median

        if prepared_row is not None:
            for ratio_col in [
                "price_to_category_median",
                "price_to_city_median",
                "price_to_parent_category_median",
                "price_to_region_median",
            ]:
                try:
                    if ratio_col in prepared_row:
                        ratio = self._safe_float(prepared_row[ratio_col], default=0.0)
                        if ratio > 0:
                            restored_median = price / ratio
                            if restored_median > 100:
                                return restored_median
                except Exception:
                    pass

        category_lower = category.lower()
        title = str(payload.get("title", "")).lower()
        description = str(payload.get("description", "")).lower()

        if "квартир" in category_lower or "недвиж" in category_lower:
            if "москва" in title or "москва" in description:
                return 3500000.0
            return 2500000.0

        if "телефон" in category_lower or "смартфон" in category_lower:
            return 15000.0

        if "ноутбук" in category_lower:
            return 45000.0

        if "автомобил" in category_lower or "car" in category_lower:
            return 1200000.0

        if "велосипед" in category_lower:
            return 18000.0

        if "мебель" in category_lower:
            return 12000.0

        return max(price, 1.0)

    def _safe_float(self, value, default: float = 0.0) -> float:
        try:
            if value is None:
                return default
            result = float(value)
            if result != result:
                return default
            return result
        except Exception:
            return default

    def _build_explanations(self, row: pd.Series, quality: dict) -> tuple:
        explanation = []
        recommendations = []

        price_ratio = float(row.get("price_to_category_median", 1.0) or 1.0)
        if price_ratio > 1.2:
            explanation.append(f"Цена выше медианы категории примерно на {round((price_ratio - 1) * 100, 1)}%.")
            recommendations.append("Рассмотреть умеренное снижение цены относительно рынка.")
        elif price_ratio < 0.8:
            explanation.append(f"Цена ниже медианы категории примерно на {round((1 - price_ratio) * 100, 1)}%.")
            explanation.append("Низкая цена может ускорять продажу.")
        else:
            explanation.append("Цена находится близко к рыночному уровню для категории.")

        if int(row.get("has_image", 0)) == 1:
            explanation.append("Наличие изображения положительно влияет на качество объявления.")
        else:
            recommendations.append("Добавить изображение товара.")

        if int(row.get("is_short_title", 0)) == 1:
            explanation.append("Короткий заголовок может ухудшать восприятие объявления.")
            recommendations.append("Сделать заголовок более информативным.")

        if int(row.get("is_short_description", 0)) == 1:
            explanation.append("Краткое описание снижает информативность карточки.")
            recommendations.append("Расширить описание товара, состояния и комплектации.")

        if int(row.get("has_poor_params", 0)) == 1:
            recommendations.append("Заполнить больше характеристик объявления.")

        for item in quality.get("recommendations", []):
            if item not in recommendations:
                recommendations.append(item)

        if not recommendations:
            recommendations.append("Карточка выглядит достаточно сильной, критичных улучшений не обнаружено.")

        return explanation[:6], recommendations[:6]

    def predict_single(self, payload: dict) -> dict:
        bundle = self._load_bundle()
        market_context = bundle["market_context"]
        metadata = bundle.get("metadata", {})

        self._market_context = market_context
        self.price_corrector.set_market_context(market_context)

        df = pd.DataFrame([payload])
        X, prepared = self.feature_builder.build_for_inference(df, market_context)

        trained_models = bundle.get("trained_models")
        primary_pipeline = bundle.get("primary_pipeline") or bundle.get("pipeline")
        specialists = bundle.get("specialists") or {}

        model_type = str(metadata.get("model_type", ""))
        blend_weights = metadata.get("blend_weights") or {}
        category_calibration = metadata.get("category_calibration") or {}

        category_name = str(payload.get("category_name") or "")

        used_specialist = False
        specialist_name = None

        if category_name in specialists:
            spec = specialists[category_name]
            spec_models = spec.get("trained_models", {})
            spec_blend = spec.get("blend_weights") or {}
            spec_best_key = spec.get("best_model_key")

            if spec_models:
                preds = {}
                for key, model in spec_models.items():
                    try:
                        raw = model.predict(X)[0]
                        if isinstance(raw, (np.ndarray, list)):
                            raw = float(raw[0]) if len(raw) > 0 else 0.0
                        else:
                            raw = float(raw)
                        if "log-target" in model_type.lower():
                            raw = float(np.expm1(max(raw, 0)))
                        preds[key] = max(0.1, raw)
                    except Exception:
                        continue

                if preds:
                    if spec_blend:
                        predicted_days = 0.0
                        total_weight = 0.0
                        for key, pred_value in preds.items():
                            weight = float(spec_blend.get(key, 0.0))
                            predicted_days += pred_value * weight
                            total_weight += weight
                        if total_weight > 0:
                            predicted_days = predicted_days / total_weight
                        else:
                            predicted_days = list(preds.values())[0]
                    else:
                        predicted_days = preds.get(spec_best_key) or list(preds.values())[0]

                    used_specialist = True
                    specialist_name = spec.get("best_model_name")
                    spec_error = float(spec.get("error_p90_days", metadata.get("error_p90_days", 5.0)) or 5.0)
                    local_meta = dict(metadata)
                    local_meta["error_p90_days"] = spec_error
                else:
                    local_meta = metadata
            else:
                local_meta = metadata
        else:
            local_meta = metadata

        if not used_specialist:
            if trained_models:
                preds = {}
                for key, model in trained_models.items():
                    try:
                        raw = model.predict(X)[0]
                        if isinstance(raw, (np.ndarray, list)):
                            raw = float(raw[0]) if len(raw) > 0 else 0.0
                        else:
                            raw = float(raw)
                        if "log-target" in model_type.lower():
                            raw = float(np.expm1(max(raw, 0)))
                        preds[key] = max(0.1, raw)
                    except Exception:
                        continue

                if preds:
                    if blend_weights:
                        predicted_days = 0.0
                        total_weight = 0.0
                        for key, pred_value in preds.items():
                            weight = float(blend_weights.get(key, 0.0))
                            predicted_days += pred_value * weight
                            total_weight += weight
                        if total_weight > 0:
                            predicted_days = predicted_days / total_weight
                        else:
                            predicted_days = list(preds.values())[0]
                    else:
                        best_key = metadata.get("best_model_key")
                        predicted_days = preds.get(best_key) or list(preds.values())[0]
                else:
                    predicted_days = 30.0
            elif primary_pipeline:
                try:
                    pred_raw = primary_pipeline.predict(X)[0]
                    if isinstance(pred_raw, (np.ndarray, list)):
                        pred_raw = float(pred_raw[0]) if len(pred_raw) > 0 else 0.0
                    else:
                        pred_raw = float(pred_raw)
                    predicted_days = float(np.expm1(max(pred_raw, 0))) if "log-target" in model_type.lower() else float(pred_raw)
                    predicted_days = max(0.1, predicted_days)
                except Exception:
                    predicted_days = 30.0
            else:
                predicted_days = 30.0

        if not used_specialist:
            calibration_factor = float(category_calibration.get(category_name, 1.0) or 1.0)
            predicted_days = max(0.1, predicted_days * calibration_factor)
        else:
            calibration_factor = 1.0

        base_predicted_days = float(predicted_days)
        row = prepared.iloc[0]

        market_median_price = self._get_market_median_price(
            payload=payload,
            prepared_row=row,
        )

        price_correction = self.price_corrector.apply(
            base_days=base_predicted_days,
            category_name=str(payload.get("category_name") or ""),
            parent_category_name=str(payload.get("parent_category_name") or ""),
            price=self._safe_float(payload.get("price"), default=0.0),
            market_median_price=market_median_price,
            title=str(payload.get("title") or ""),
            description=str(payload.get("description") or ""),
            condition=str(payload.get("condition") or ""),
            completeness=str(payload.get("completeness") or ""),
            defects=str(payload.get("defects") or ""),
        )

        predicted_days = max(0.5, price_correction.corrected_days)
        low, high = self._prediction_interval(predicted_days, local_meta)
        speed_class = self._speed_class(predicted_days)

        quality = self.quality_service.evaluate(payload)
        row = prepared.iloc[0]
        explanation, recommendations = self._build_explanations(row, quality)

        if used_specialist:
            explanation.insert(0, f"Для категории используется specialist-модель: {specialist_name}.")
        else:
            explanation.insert(0, f"Используется глобальная модель: {metadata.get('best_model_name', 'модель по умолчанию')}.")

        return {
            "status": "ok",
            "predicted_days": round(predicted_days, 2),
            "confidence_interval_low": low,
            "confidence_interval_high": high,
            "speed_class": speed_class,
            "explanation": explanation[:6],
            "recommendations": recommendations,
            "model_type": metadata.get("model_type"),
            "trained_at": metadata.get("trained_at"),
            "quality_score": quality.get("score"),
            "quality_class": quality.get("quality_class"),
            "publication_ready": quality.get("publication_ready"),
            "best_model_name": metadata.get("best_model_name"),
            "calibration_factor": round(calibration_factor, 4),
            "used_specialist": used_specialist,
            "specialist_name": specialist_name,
            "base_predicted_days": round(base_predicted_days, 2),
            "price_ratio": price_correction.price_ratio,
            "price_correction_factor": price_correction.correction_factor,
            "price_signal": price_correction.price_signal,
            "price_explanation": price_correction.explanation,
            "market_median_price": round(market_median_price, 2),
        }