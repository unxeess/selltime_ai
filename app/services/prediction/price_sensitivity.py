from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass
class PriceSensitivityResult:
    corrected_days: float
    price_ratio: float
    correction_factor: float
    price_signal: str
    explanation: str


class PriceSensitivityCorrector:
    MIN_DAYS = 1.0
    MAX_DAYS = 365.0

    def __init__(self):
        self._market_context = None

    def set_market_context(self, market_context: dict):
        self._market_context = market_context

    def apply(
        self,
        base_days: float,
        category_name: str,
        parent_category_name: str | None,
        price: float,
        market_median_price: float | None = None,
        title: str | None = None,
        description: str | None = None,
        condition: str | None = None,
        completeness: str | None = None,
        defects: str | None = None,
    ) -> PriceSensitivityResult:
        base_days = self._safe_float(base_days, default=30.0)
        price = self._safe_float(price, default=0.0)
        market_median_price = self._safe_float(market_median_price, default=0.0)

        category = str(category_name or "")
        text = self._make_text(title, description, condition, completeness, defects)

        if base_days <= 0:
            base_days = 30.0

        if price <= 0:
            return self._fallback_correction(base_days, category)

        if market_median_price <= 0:
            market_median_price = self._get_category_median_price(category)

        if market_median_price <= 0:
            return self._fallback_correction(base_days, category)

        price_ratio = price / market_median_price

        if price_ratio < 0.3:
            factor = 0.04
            signal = "very_low"
            explanation = "Цена значительно ниже рыночного уровня, продажа должна быть быстрой."
        elif price_ratio < 0.5:
            factor = 0.08
            signal = "low"
            explanation = "Цена ниже рыночного уровня, продажа ускорится."
        elif price_ratio < 0.7:
            factor = 0.15
            signal = "below_market"
            explanation = "Цена немного ниже рынка."
        elif price_ratio <= 1.2:
            factor = 0.25
            signal = "market"
            explanation = "Цена близка к рыночному уровню."
        elif price_ratio <= 1.6:
            factor = 0.40
            signal = "above_market"
            explanation = "Цена выше рынка, продажа может замедлиться."
        elif price_ratio <= 2.5:
            factor = 0.70
            signal = "high"
            explanation = "Цена значительно выше рынка, продажа затянется."
        else:
            factor = 1.50
            signal = "very_high"
            explanation = "Цена сильно завышена, продажа будет очень долгой."

        # Корректировка в зависимости от категории
        if self._is_real_estate(category):
            factor = self._apply_real_estate_factor(price_ratio, factor)
        elif self._is_phone(category):
            factor = self._apply_phone_factor(price_ratio, factor, text)
        elif self._is_car(category):
            factor = self._apply_car_factor(price_ratio, factor)

        corrected = base_days * factor

        # Ограничения в зависимости от категории
        min_days = self._get_min_days(category)
        corrected = max(corrected, min_days)

        max_days = self._get_max_days(category)
        corrected = min(corrected, max_days)

        return PriceSensitivityResult(
            corrected_days=round(corrected, 2),
            price_ratio=round(price_ratio, 4),
            correction_factor=round(factor, 4),
            price_signal=signal,
            explanation=explanation,
        )

    def _fallback_correction(self, base_days: float, category: str) -> PriceSensitivityResult:
        factor = self._get_category_factor(category)
        corrected = base_days * factor
        min_days = self._get_min_days(category)
        corrected = max(corrected, min_days)
        max_days = self._get_max_days(category)
        corrected = min(corrected, max_days)

        return PriceSensitivityResult(
            corrected_days=round(corrected, 2),
            price_ratio=1.0,
            correction_factor=round(factor, 4),
            price_signal="unknown",
            explanation=f"Скорректировано по категории: {category}"
        )

    def _get_category_median_price(self, category: str) -> float:
        if self._market_context:
            median_map = self._market_context.get("category_price_median", {})
            return float(median_map.get(category, 0.0))
        return 0.0

    def _get_category_factor(self, category: str) -> float:
        factors = {
            "Смартфоны": 0.08,
            "Мобильные телефоны": 0.10,
            "Телефоны": 0.10,
            "Чехлы": 0.06,
            "Зарядные устройства": 0.07,
            "Наушники": 0.06,
            "Ноутбуки": 0.12,
            "Телевизоры": 0.15,
            "Бытовая техника": 0.18,
            "Велосипеды": 0.10,
            "Легковые автомобили": 0.15,
            "Мотоциклы": 0.18,
            "Квартиры": 0.35,
            "Квартира": 0.35,
            "Комнаты": 0.30,
            "Дома": 0.40,
            "Земельные участки": 0.50,
            "Мебель и интерьер": 0.25,
            "Детские товары": 0.15,
            "Музыкальные инструменты": 0.20,
            "Спорт и отдых": 0.18,
            "Фото и видео": 0.20,
            "Бижутерия и часы": 0.15,
            "Компьютеры и комплектующие": 0.10,
            "Книги и журналы": 0.08,
            "Игры и приставки": 0.08,
        }
        return factors.get(category, 0.40)

    def _get_min_days(self, category: str) -> float:
        min_days_by_category = {
            "Смартфоны": 2,
            "Мобильные телефоны": 2,
            "Телефоны": 2,
            "Наушники": 1,
            "Ноутбуки": 3,
            "Телевизоры": 5,
            "Велосипеды": 2,
            "Легковые автомобили": 5,
            "Квартиры": 30,
            "Квартира": 30,
            "Комнаты": 20,
            "Дома": 45,
            "Земельные участки": 60,
            "Мебель и интерьер": 5,
            "Детские товары": 3,
            "Компьютеры и комплектующие": 2,
            "Игры и приставки": 2,
        }
        return min_days_by_category.get(category, 3)

    def _get_max_days(self, category: str) -> float:
        max_days_by_category = {
            "Квартиры": 365,
            "Квартира": 365,
            "Дома": 365,
            "Земельные участки": 365,
            "Легковые автомобили": 180,
            "Комнаты": 300,
        }
        return max_days_by_category.get(category, 120)

    def _apply_real_estate_factor(self, price_ratio: float, base_factor: float) -> float:
        if price_ratio < 0.5:
            return 0.15
        if price_ratio < 0.7:
            return 0.25
        if price_ratio <= 1.1:
            return 0.40
        if price_ratio <= 1.5:
            return 0.70
        if price_ratio <= 2.0:
            return 1.20
        return 2.00

    def _apply_phone_factor(self, price_ratio: float, base_factor: float, text: str) -> float:
        condition_score = self._phone_condition_score(text)

        if price_ratio < 0.3:
            factor = 0.04
        elif price_ratio < 0.5:
            factor = 0.06
        elif price_ratio < 0.7:
            factor = 0.10
        elif price_ratio <= 1.1:
            factor = 0.15
        elif price_ratio <= 1.5:
            factor = 0.30
        elif price_ratio <= 2.0:
            factor = 0.60
        else:
            factor = 1.20

        if condition_score >= 2 and price_ratio <= 1.1:
            factor = factor * 0.7

        return factor

    def _apply_car_factor(self, price_ratio: float, base_factor: float) -> float:
        if price_ratio < 0.5:
            return 0.08
        if price_ratio < 0.7:
            return 0.15
        if price_ratio <= 1.2:
            return 0.25
        if price_ratio <= 1.8:
            return 0.50
        return 1.00

    def _phone_condition_score(self, text: str) -> int:
        score = 0
        good_words = [
            "как новый", "идеальное состояние", "отличное состояние",
            "хорошее состояние", "без сколов", "без трещин",
            "без дефектов", "полный комплект", "коробка", "чек", "гарантия"
        ]
        bad_words = [
            "разбит", "трещин", "скол", "сколы", "царапин",
            "не работает", "неисправ", "на запчасти",
            "требует ремонта", "заблокирован"
        ]
        for word in good_words:
            if word in text:
                score += 1
        for word in bad_words:
            if word in text:
                score -= 1
        return score

    def _make_text(self, title, description, condition, completeness, defects) -> str:
        return " ".join(str(x or "") for x in [title, description, condition, completeness, defects]).lower()

    def _safe_float(self, value: Any, default: float = 0.0) -> float:
        try:
            if value is None:
                return default
            result = float(value)
            if math.isnan(result) or math.isinf(result):
                return default
            return result
        except Exception:
            return default

    def _is_phone(self, category: str) -> bool:
        phone_keywords = ["телефон", "смартфон", "iphone", "айфон", "samsung", "xiaomi", "мобиль"]
        return any(word in category.lower() for word in phone_keywords)

    def _is_real_estate(self, category: str) -> bool:
        realty_keywords = ["квартир", "недвиж", "комнат", "дом", "студия", "жиль", "земель"]
        return any(word in category.lower() for word in realty_keywords)

    def _is_car(self, category: str) -> bool:
        car_keywords = ["автомобил", "car", "транспорт", "легков"]
        return any(word in category.lower() for word in car_keywords)