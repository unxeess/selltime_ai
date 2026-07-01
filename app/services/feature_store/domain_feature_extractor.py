import re
import pandas as pd


class DomainFeatureExtractor:
    PHONE_BRANDS = [
        "apple", "iphone", "samsung", "xiaomi", "redmi", "honor",
        "huawei", "realme", "oppo", "vivo", "poco", "tecno",
    ]

    RENOVATION_WORDS = [
        "ремонт", "евроремонт", "косметический", "дизайнерский",
        "без ремонта", "требует ремонта",
    ]

    COMPLETE_WORDS = [
        "полный комплект", "коробка", "чек", "гарантия", "кабель", "зарядка"
    ]

    DAMAGE_WORDS = [
        "трещин", "сколов", "царапин", "дефект", "неисправ", "разбит"
    ]

    GOOD_CONDITION_WORDS = [
        "отличное состояние", "хорошее состояние", "без сколов", "без трещин"
    ]

    BALCONY_WORDS = [
        "балкон", "лоджия"
    ]

    FURNITURE_WORDS = [
        "мебель", "с мебелью", "диван", "шкаф", "кухня"
    ]

    APPLIANCE_WORDS = [
        "техника", "холодильник", "стиральная машина", "посудомоечная", "кондиционер"
    ]

    NEW_BUILDING_WORDS = [
        "новостройка", "новый дом", "дом сдан", "жк", "от застройщика"
    ]

    SECONDARY_WORDS = [
        "вторичка", "вторичное", "вторичное жилье"
    ]

    ELEVATOR_WORDS = [
        "лифт", "пассажирский лифт", "грузовой лифт"
    ]

    MORTGAGE_WORDS = [
        "ипотека", "ипотеку", "под ипотеку"
    ]

    FREE_SALE_WORDS = [
        "свободная продажа", "чистая продажа", "без обременений"
    ]

    def _safe_text(self, row: pd.Series) -> str:
        title = str(row.get("title_text") or row.get("title") or "")
        description = str(row.get("description_text") or row.get("description") or "")
        param1 = str(row.get("param_1") or "")
        param2 = str(row.get("param_2") or "")
        param3 = str(row.get("param_3") or "")
        return f"{title} {description} {param1} {param2} {param3}".lower()

    def _extract_storage_gb(self, text: str) -> float:
        patterns = [
            r"(\d{2,4})\s*gb",
            r"(\d{2,4})\s*гб",
            r"(\d{2,4})gb",
            r"(\d{2,4})гб",
        ]
        values = []
        for pattern in patterns:
            for match in re.findall(pattern, text):
                try:
                    val = float(match)
                    if 8 <= val <= 2048:
                        values.append(val)
                except Exception:
                    pass
        return max(values) if values else 0.0

    def _extract_battery_percent(self, text: str) -> float:
        patterns = [
            r"аккумулятор\s*(\d{2,3})\s*%",
            r"battery\s*(\d{2,3})\s*%",
            r"(\d{2,3})\s*%",
        ]
        values = []
        for pattern in patterns:
            for match in re.findall(pattern, text):
                try:
                    val = float(match)
                    if 50 <= val <= 100:
                        values.append(val)
                except Exception:
                    pass
        return max(values) if values else 0.0

    def _extract_rooms(self, text: str) -> float:
        patterns = [
            r"(\d+)[-\s]*к",
            r"(\d+)[-\s]*комнат",
            r"(\d+)\s*комн",
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text)
            if matches:
                try:
                    val = float(matches[0])
                    if 1 <= val <= 10:
                        return val
                except Exception:
                    pass
        if "студия" in text:
            return 0.0
        return 0.0

    def _extract_area(self, text: str) -> float:
        patterns = [
            r"(\d+(?:[.,]\d+)?)\s*м²",
            r"(\d+(?:[.,]\d+)?)\s*м2",
            r"(\d+(?:[.,]\d+)?)\s*кв",
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text)
            if matches:
                raw = str(matches[0]).replace(",", ".")
                try:
                    val = float(raw)
                    if 10 <= val <= 500:
                        return val
                except Exception:
                    pass
        return 0.0

    def _extract_floor(self, text: str) -> float:
        patterns = [
            r"(\d+)\s*этаж",
            r"этаж\s*(\d+)",
            r"(\d+)\s*/\s*\d+\s*этаж",
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text)
            if matches:
                try:
                    val = float(matches[0])
                    if 1 <= val <= 100:
                        return val
                except Exception:
                    pass
        return 0.0

    def _extract_total_floors(self, text: str) -> float:
        patterns = [
            r"\d+\s*/\s*(\d+)\s*этаж",
            r"из\s*(\d+)\s*этаж",
            r"(\d+)-этаж",
            r"(\d+)\s*этажн",
        ]
        for pattern in patterns:
            matches = re.findall(pattern, text)
            if matches:
                try:
                    val = float(matches[0])
                    if 1 <= val <= 100:
                        return val
                except Exception:
                    pass
        return 0.0

    def enrich(self, df: pd.DataFrame) -> pd.DataFrame:
        result = df.copy()
        texts = result.apply(self._safe_text, axis=1)

        result["phone_brand_detected"] = texts.apply(
            lambda text: next((brand for brand in self.PHONE_BRANDS if brand in text), "unknown")
        )
        result["phone_storage_gb"] = texts.apply(self._extract_storage_gb)
        result["phone_battery_percent"] = texts.apply(self._extract_battery_percent)
        result["phone_has_full_kit"] = texts.apply(
            lambda text: int(any(word in text for word in self.COMPLETE_WORDS))
        )
        result["phone_has_damage_mentions"] = texts.apply(
            lambda text: int(any(word in text for word in self.DAMAGE_WORDS))
        )
        result["phone_good_condition_flag"] = texts.apply(
            lambda text: int(any(word in text for word in self.GOOD_CONDITION_WORDS))
        )

        result["flat_rooms"] = texts.apply(self._extract_rooms)
        result["flat_area"] = texts.apply(self._extract_area)
        result["flat_floor"] = texts.apply(self._extract_floor)
        result["flat_total_floors"] = texts.apply(self._extract_total_floors)
        result["flat_floor_ratio"] = result.apply(
            lambda row: float(row["flat_floor"]) / float(row["flat_total_floors"])
            if float(row["flat_total_floors"]) > 0 else 0.0,
            axis=1,
        )
        result["flat_has_renovation"] = texts.apply(
            lambda text: int(any(word in text for word in self.RENOVATION_WORDS))
        )
        result["flat_is_studio"] = texts.apply(lambda text: int("студия" in text))
        result["flat_has_center_mentions"] = texts.apply(
            lambda text: int(("центр" in text) or ("метро" in text) or ("рядом" in text))
        )
        result["flat_has_balcony"] = texts.apply(
            lambda text: int(any(word in text for word in self.BALCONY_WORDS))
        )
        result["flat_has_furniture"] = texts.apply(
            lambda text: int(any(word in text for word in self.FURNITURE_WORDS))
        )
        result["flat_has_appliances"] = texts.apply(
            lambda text: int(any(word in text for word in self.APPLIANCE_WORDS))
        )
        result["flat_is_new_building"] = texts.apply(
            lambda text: int(any(word in text for word in self.NEW_BUILDING_WORDS))
        )
        result["flat_is_secondary"] = texts.apply(
            lambda text: int(any(word in text for word in self.SECONDARY_WORDS))
        )
        result["flat_has_elevator"] = texts.apply(
            lambda text: int(any(word in text for word in self.ELEVATOR_WORDS))
        )
        result["flat_has_mortgage"] = texts.apply(
            lambda text: int(any(word in text for word in self.MORTGAGE_WORDS))
        )
        result["flat_free_sale_flag"] = texts.apply(
            lambda text: int(any(word in text for word in self.FREE_SALE_WORDS))
        )

        return result