import pandas as pd
import numpy as np


class MarketContextBuilder:
    def fit(self, df: pd.DataFrame) -> dict:
        data = df.copy()
        data["price"] = pd.to_numeric(data.get("price"), errors="coerce").fillna(0.0)
        data["days_to_sale"] = pd.to_numeric(data.get("days_to_sale"), errors="coerce").fillna(0.0)

        for col in ["category_name", "parent_category_name", "city", "region", "user_type"]:
            if col not in data.columns:
                data[col] = "Не указано"
            data[col] = data[col].fillna("Не указано").astype(str)

        def agg_dict(group_col: str, value_col: str, func):
            s = data.groupby(group_col)[value_col].agg(func)
            return {str(k): float(v) for k, v in s.to_dict().items()}

        def count_dict(group_col: str):
            s = data.groupby(group_col).size()
            return {str(k): int(v) for k, v in s.to_dict().items()}

        def agg_pair_dict(group_cols: list[str], value_col: str, func):
            s = data.groupby(group_cols)[value_col].agg(func)
            out = {}
            for key, val in s.to_dict().items():
                if isinstance(key, tuple):
                    out["|||".join(str(x) for x in key)] = float(val)
                else:
                    out[str(key)] = float(val)
            return out

        return {
            "global_price_median": float(data["price"].median()),
            "global_days_mean": float(data["days_to_sale"].mean()),
            "global_count": int(len(data)),

            "category_price_median": agg_dict("category_name", "price", "median"),
            "category_price_mean": agg_dict("category_name", "price", "mean"),
            "category_price_std": agg_dict("category_name", "price", "std"),
            "category_price_q25": agg_dict("category_name", "price", lambda x: x.quantile(0.25)),
            "category_price_q75": agg_dict("category_name", "price", lambda x: x.quantile(0.75)),
            "category_price_count": agg_dict("category_name", "price", "count"),

            "parent_category_price_median": agg_dict("parent_category_name", "price", "median"),
            "city_price_median": agg_dict("city", "price", "median"),
            "region_price_median": agg_dict("region", "price", "median"),

            "category_days_mean": agg_dict("category_name", "days_to_sale", "mean"),
            "category_days_median": agg_dict("category_name", "days_to_sale", "median"),
            "category_days_std": agg_dict("category_name", "days_to_sale", "std"),

            "parent_category_days_mean": agg_dict("parent_category_name", "days_to_sale", "mean"),
            "city_days_mean": agg_dict("city", "days_to_sale", "mean"),
            "region_days_mean": agg_dict("region", "days_to_sale", "mean"),

            "category_count": count_dict("category_name"),
            "parent_category_count": count_dict("parent_category_name"),
            "city_count": count_dict("city"),
            "region_count": count_dict("region"),

            "city_category_price_median": agg_pair_dict(["city", "category_name"], "price", "median"),
            "region_category_price_median": agg_pair_dict(["region", "category_name"], "price", "median"),
            "user_type_category_price_median": agg_pair_dict(["user_type", "category_name"], "price", "median"),

            "city_category_days_mean": agg_pair_dict(["city", "category_name"], "days_to_sale", "mean"),
            "region_category_days_mean": agg_pair_dict(["region", "category_name"], "days_to_sale", "mean"),
            "user_type_category_days_mean": agg_pair_dict(["user_type", "category_name"], "days_to_sale", "mean"),

            "city_category_count": agg_pair_dict(["city", "category_name"], "price", "count"),
            "region_category_count": agg_pair_dict(["region", "category_name"], "price", "count"),
            "user_type_category_count": agg_pair_dict(["user_type", "category_name"], "price", "count"),
        }