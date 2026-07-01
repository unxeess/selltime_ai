import re
import numpy as np
import pandas as pd
from functools import lru_cache

from app.services.feature_store.domain_feature_extractor import DomainFeatureExtractor

FEATURE_COLUMNS = [
    "price",
    "log_price",
    "price_scaled",
    "price_to_category_median",
    "price_to_category_mean",
    "price_to_category_q25",
    "price_to_category_q75",
    "price_above_q75_flag",
    "price_below_q25_flag",
    "price_zscore_category",
    "price_to_parent_category_median",
    "price_to_city_median",
    "price_to_region_median",
    "price_to_city_category_median",
    "price_to_region_category_median",
    "price_to_user_type_median",
    "price_gap_to_category_median",
    "price_gap_to_city_category_median",
    "price_gap_to_user_type_median",
    "price_position_score",
    "is_price_aggressive",
    "is_price_premium",
    "price_segment_code",
    "price_log_category_ratio",
    "title_text",
    "description_text",
    "phone_brand_detected",
    "item_seq_number",
    "title_len",
    "description_len",
    "title_word_count",
    "description_word_count",
    "title_upper_share",
    "description_digit_share",
    "has_image",
    "param_filled_count",
    "description_to_title_ratio",
    "is_short_title",
    "is_short_description",
    "has_poor_params",
    "category_days_mean",
    "parent_category_days_mean",
    "city_days_mean",
    "region_days_mean",
    "category_count_share",
    "region_count_share",
    "city_count_share",
    "phone_storage_gb",
    "phone_battery_percent",
    "phone_has_full_kit",
    "phone_has_damage_mentions",
    "phone_good_condition_flag",
    "flat_rooms",
    "flat_area",
    "flat_floor",
    "flat_has_renovation",
    "flat_is_studio",
    "flat_has_center_mentions",
    "flat_total_floors",
    "flat_floor_ratio",
    "flat_has_balcony",
    "flat_has_furniture",
    "flat_has_appliances",
    "flat_is_new_building",
    "flat_is_secondary",
    "flat_has_elevator",
    "flat_has_mortgage",
    "flat_free_sale_flag",
    "listing_fill_score",
    "positive_signal_count",
    "negative_signal_count",
    "quality_signal_count",
    "spec_signal_count",
    "urgency_flag",
    "negotiation_flag",
    "new_condition_flag",
    "premium_condition_flag",
]


class FeatureBuilder:
    POSITIVE_WORDS = [
        "отличное состояние", "хорошее состояние", "идеальное состояние",
        "как новый", "новый", "в идеале", "без сколов", "без трещин",
        "полный комплект", "коробка", "чек", "гарантия", "евроремонт",
        "дизайнерский", "после ремонта",
    ]

    NEGATIVE_WORDS = [
        "трещин", "сколов", "царапин", "дефект", "неисправ", "разбит",
        "требует ремонта", "без ремонта", "плохо", "проблема",
    ]

    URGENCY_WORDS = ["срочно", "срочная продажа", "срочно продам"]
    NEGOTIATION_WORDS = ["торг", "договоримся", "обсуждаема", "обсуждается", "разумный торг"]
    NEW_CONDITION_WORDS = ["новый", "новая", "новое", "новые", "не использовался", "не использовалась"]
    PREMIUM_CONDITION_WORDS = ["как новый", "идеальное состояние", "в идеале", "отличное состояние", "премиум", "флагман"]

    def __init__(self):
        self.domain_extractor = DomainFeatureExtractor()
        self._cache = {}

    def _safe_ratio(self, a, b):
        a_arr = np.asarray(a, dtype=float)
        b_arr = np.asarray(b, dtype=float)
        result = np.ones_like(a_arr, dtype=float)
        mask = np.isfinite(b_arr) & (b_arr > 0)
        result[mask] = a_arr[mask] / b_arr[mask]
        return result

    def _share(self, series: pd.Series, condition):
        text = series.fillna("").astype(str)
        lengths = text.str.len().replace(0, 1)
        vals = text.apply(lambda x: sum(1 for ch in x if condition(ch)))
        return vals / lengths

    def _price_segment(self, ratio_series: pd.Series) -> pd.Series:
        def encode(x: float) -> int:
            if x < 0.8:
                return 0
            if x <= 1.2:
                return 1
            return 2
        return ratio_series.fillna(1.0).astype(float).apply(encode)

    def _combined_text(self, result: pd.DataFrame) -> pd.Series:
        return (
            result["title_text"].fillna("").astype(str) + " " +
            result["description_text"].fillna("").astype(str) + " " +
            result.get("param_1", pd.Series("", index=result.index)).fillna("").astype(str) + " " +
            result.get("param_2", pd.Series("", index=result.index)).fillna("").astype(str) + " " +
            result.get("param_3", pd.Series("", index=result.index)).fillna("").astype(str)
        ).str.lower()

    def _count_keyword_hits(self, texts: pd.Series, keywords: list[str]) -> pd.Series:
        def count_hits(text: str) -> int:
            total = 0
            for kw in keywords:
                if kw in text:
                    total += 1
            return total
        return texts.apply(count_hits).astype(float)

    def _compute_listing_fill_score(self, result: pd.DataFrame) -> pd.Series:
        score = pd.Series(0.0, index=result.index)
        score += (result["title_len"] >= 12).astype(float)
        score += (result["description_len"] >= 80).astype(float)
        score += (result["price"] > 0).astype(float)
        score += result["has_image"].astype(float)
        score += (result["param_filled_count"] >= 2).astype(float)
        score += (result["category_name"].fillna("").astype(str) != "Не указано").astype(float)
        score += (result["region"].fillna("").astype(str) != "Не указано").astype(float)
        score += (result["city"].fillna("").astype(str) != "Не указано").astype(float)
        score += (result["user_type"].fillna("").astype(str) != "Не указано").astype(float)
        return (score / 9.0).clip(0.0, 1.0)

    def prepare_common_features(self, df: pd.DataFrame, market_context: dict | None = None) -> pd.DataFrame:
        cache_key = hash(str(df.values.tobytes()) + str(market_context))
        if cache_key in self._cache:
            return self._cache[cache_key].copy()

        result = df.copy()

        defaults = [
            ("title", ""), ("description", ""), ("image", None),
            ("param_1", None), ("param_2", None), ("param_3", None),
            ("item_seq_number", 0), ("price", 0.0),
        ]
        for col, default in defaults:
            if col not in result.columns:
                result[col] = default

        for col in ["region", "city", "parent_category_name", "category_name", "user_type"]:
            if col not in result.columns:
                result[col] = "Не указано"
            result[col] = result[col].fillna("Не указано").astype(str)

        result["price"] = pd.to_numeric(result["price"], errors="coerce").fillna(0.0)
        result["item_seq_number"] = pd.to_numeric(result["item_seq_number"], errors="coerce").fillna(0.0)
        result["title_text"] = result["title"].fillna("").astype(str)
        result["description_text"] = result["description"].fillna("").astype(str)
        result["title_len"] = result["title_text"].str.len()
        result["description_len"] = result["description_text"].str.len()
        result["title_word_count"] = result["title_text"].str.split().str.len().fillna(0)
        result["description_word_count"] = result["description_text"].str.split().str.len().fillna(0)
        result["title_upper_share"] = self._share(result["title_text"], lambda ch: ch.isupper())
        result["description_digit_share"] = self._share(result["description_text"], lambda ch: ch.isdigit())
        result["has_image"] = result["image"].notna().astype(int)
        result["param_filled_count"] = result[["param_1", "param_2", "param_3"]].notna().sum(axis=1)
        result["log_price"] = np.log1p(result["price"].clip(lower=0))
        result["description_to_title_ratio"] = self._safe_ratio(
            result["description_len"].clip(lower=0),
            result["title_len"].replace(0, 1),
        )
        result["is_short_title"] = (result["title_len"] < 12).astype(int)
        result["is_short_description"] = (result["description_len"] < 80).astype(int)
        result["has_poor_params"] = (result["param_filled_count"] < 2).astype(int)

        result = self.domain_extractor.enrich(result)

        if "phone_brand_detected" not in result.columns:
            result["phone_brand_detected"] = "unknown"

        for col in [
            "phone_storage_gb", "phone_battery_percent", "phone_has_full_kit",
            "phone_has_damage_mentions", "phone_good_condition_flag",
            "flat_rooms", "flat_area", "flat_floor", "flat_total_floors",
            "flat_floor_ratio", "flat_has_renovation", "flat_is_studio",
            "flat_has_center_mentions", "flat_has_balcony", "flat_has_furniture",
            "flat_has_appliances", "flat_is_new_building", "flat_is_secondary",
            "flat_has_elevator", "flat_has_mortgage", "flat_free_sale_flag",
        ]:
            if col not in result.columns:
                result[col] = 0.0

        ctx = market_context or {}
        gpm = float(ctx.get("global_price_median", 1.0) or 1.0)
        gdm = float(ctx.get("global_days_mean", 1.0) or 1.0)
        gcount = float(ctx.get("global_count", 1) or 1)

        def mapped(col, mapping, fallback):
            return result[col].map(mapping).fillna(fallback).astype(float)

        def mapped_pair(key_series: pd.Series, mapping: dict, fallback: float):
            return key_series.map(mapping).fillna(fallback).astype(float)

        result["category_price_median"] = mapped("category_name", ctx.get("category_price_median", {}), gpm)
        result["category_price_mean"] = mapped("category_name", ctx.get("category_price_mean", {}), gpm)
        result["category_price_std"] = mapped("category_name", ctx.get("category_price_std", {}), 1.0)
        result["category_price_q25"] = mapped("category_name", ctx.get("category_price_q25", {}), gpm * 0.5)
        result["category_price_q75"] = mapped("category_name", ctx.get("category_price_q75", {}), gpm * 1.5)
        result["category_price_count"] = mapped("category_name", ctx.get("category_price_count", {}), 1)

        result["parent_category_price_median"] = mapped("parent_category_name", ctx.get("parent_category_price_median", {}), gpm)
        result["city_price_median"] = mapped("city", ctx.get("city_price_median", {}), gpm)
        result["region_price_median"] = mapped("region", ctx.get("region_price_median", {}), gpm)

        result["price_to_category_median"] = self._safe_ratio(result["price"], result["category_price_median"])
        result["price_to_category_mean"] = self._safe_ratio(result["price"], result["category_price_mean"])
        result["price_to_parent_category_median"] = self._safe_ratio(result["price"], result["parent_category_price_median"])
        result["price_to_city_median"] = self._safe_ratio(result["price"], result["city_price_median"])
        result["price_to_region_median"] = self._safe_ratio(result["price"], result["region_price_median"])
        result["price_to_category_q25"] = self._safe_ratio(result["price"], result["category_price_q25"])
        result["price_to_category_q75"] = self._safe_ratio(result["price"], result["category_price_q75"])

        result["price_zscore_category"] = self._safe_ratio(
            result["price"] - result["category_price_mean"],
            result["category_price_std"].replace(0, 1)
        )

        result["price_above_q75_flag"] = (result["price"] > result["category_price_q75"]).astype(int)
        result["price_below_q25_flag"] = (result["price"] < result["category_price_q25"]).astype(int)

        result["price_scaled"] = self._safe_ratio(result["price"], result["category_price_median"])
        result["price_log_category_ratio"] = np.log1p(result["price"]) / np.log1p(result["category_price_median"])

        result["category_days_mean"] = mapped("category_name", ctx.get("category_days_mean", {}), gdm)
        result["category_days_median"] = mapped("category_name", ctx.get("category_days_median", {}), gdm)
        result["parent_category_days_mean"] = mapped("parent_category_name", ctx.get("parent_category_days_mean", {}), gdm)
        result["city_days_mean"] = mapped("city", ctx.get("city_days_mean", {}), gdm)
        result["region_days_mean"] = mapped("region", ctx.get("region_days_mean", {}), gdm)

        result["category_count_share"] = mapped("category_name", ctx.get("category_count", {}), 1.0) / gcount
        result["region_count_share"] = mapped("region", ctx.get("region_count", {}), 1.0) / gcount
        result["city_count_share"] = mapped("city", ctx.get("city_count", {}), 1.0) / gcount

        city_category_key = result["city"].astype(str) + "|||" + result["category_name"].astype(str)
        region_category_key = result["region"].astype(str) + "|||" + result["category_name"].astype(str)
        user_type_category_key = result["user_type"].astype(str) + "|||" + result["category_name"].astype(str)

        result["city_category_price_median"] = mapped_pair(
            city_category_key, ctx.get("city_category_price_median", {}), gpm
        )
        result["region_category_price_median"] = mapped_pair(
            region_category_key, ctx.get("region_category_price_median", {}), gpm
        )
        result["user_type_category_price_median"] = mapped_pair(
            user_type_category_key, ctx.get("user_type_category_price_median", {}), gpm
        )

        result["price_to_city_category_median"] = self._safe_ratio(result["price"], result["city_category_price_median"])
        result["price_to_region_category_median"] = self._safe_ratio(result["price"], result["region_category_price_median"])
        result["price_to_user_type_median"] = self._safe_ratio(result["price"], result["user_type_category_price_median"])

        result["price_gap_to_category_median"] = result["price"] - result["category_price_median"]
        result["price_gap_to_city_category_median"] = result["price"] - result["city_category_price_median"]
        result["price_gap_to_user_type_median"] = result["price"] - result["user_type_category_price_median"]

        result["price_position_score"] = (
            0.45 * result["price_to_category_median"].astype(float) +
            0.35 * result["price_to_city_category_median"].astype(float) +
            0.20 * result["price_to_user_type_median"].astype(float)
        )

        result["is_price_aggressive"] = (result["price_position_score"] < 0.9).astype(float)
        result["is_price_premium"] = (result["price_position_score"] > 1.15).astype(float)
        result["price_segment_code"] = self._price_segment(result["price_to_category_median"])

        texts = self._combined_text(result)
        result["positive_signal_count"] = self._count_keyword_hits(texts, self.POSITIVE_WORDS)
        result["negative_signal_count"] = self._count_keyword_hits(texts, self.NEGATIVE_WORDS)
        result["urgency_flag"] = texts.apply(lambda x: float(any(word in x for word in self.URGENCY_WORDS)))
        result["negotiation_flag"] = texts.apply(lambda x: float(any(word in x for word in self.NEGOTIATION_WORDS)))
        result["new_condition_flag"] = texts.apply(lambda x: float(any(word in x for word in self.NEW_CONDITION_WORDS)))
        result["premium_condition_flag"] = texts.apply(
            lambda x: float(any(word in x for word in self.PREMIUM_CONDITION_WORDS))
        )
        result["listing_fill_score"] = self._compute_listing_fill_score(result)

        domain_signal_cols = [
            "phone_storage_gb", "phone_battery_percent", "phone_has_full_kit",
            "phone_has_damage_mentions", "phone_good_condition_flag",
            "flat_rooms", "flat_area", "flat_floor", "flat_has_renovation",
            "flat_is_studio", "flat_has_center_mentions", "flat_total_floors",
            "flat_floor_ratio", "flat_has_balcony", "flat_has_furniture",
            "flat_has_appliances", "flat_is_new_building", "flat_is_secondary",
            "flat_has_elevator", "flat_has_mortgage", "flat_free_sale_flag",
        ]
        result["spec_signal_count"] = (result[domain_signal_cols].fillna(0).astype(float) > 0).sum(axis=1).astype(float)

        result["quality_signal_count"] = (
            result["positive_signal_count"] +
            result["urgency_flag"] +
            result["negotiation_flag"] +
            result["new_condition_flag"] +
            result["premium_condition_flag"] -
            result["negative_signal_count"]
        ).clip(lower=0.0)

        self._cache[cache_key] = result.copy()
        return result

    def build_for_training(self, df: pd.DataFrame, market_context: dict):
        result = self.prepare_common_features(df, market_context)
        y = pd.to_numeric(result["days_to_sale"], errors="coerce").fillna(0.0)
        return result[FEATURE_COLUMNS].copy(), y

    def build_for_inference(self, df: pd.DataFrame, market_context: dict):
        result = self.prepare_common_features(df, market_context)
        return result[FEATURE_COLUMNS].copy(), result

    def clear_cache(self):
        self._cache.clear()