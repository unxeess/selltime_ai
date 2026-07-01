import numpy as np
import pandas as pd
from datetime import datetime
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.core.config import settings


class ModelTrainer:
    def __init__(self):
        self.random_state = settings.train_random_state

    def _make_onehot(self):
        try:
            return OneHotEncoder(handle_unknown="ignore", sparse_output=False)
        except TypeError:
            return OneHotEncoder(handle_unknown="ignore", sparse=False)

    def _build_preprocessor(self):
        numeric_features = [
            "price", "log_price", "item_seq_number", "title_len", "description_len",
            "title_word_count", "description_word_count", "title_upper_share",
            "description_digit_share", "has_image", "param_filled_count",
            "description_to_title_ratio", "is_short_title", "is_short_description",
            "has_poor_params", "price_to_category_median", "price_to_parent_category_median",
            "price_to_city_median", "price_to_region_median", "category_days_mean",
            "parent_category_days_mean", "city_days_mean", "region_days_mean",
            "category_count_share", "region_count_share", "city_count_share",
            "price_segment_code", "phone_storage_gb", "phone_battery_percent",
            "phone_has_full_kit", "phone_has_damage_mentions", "phone_good_condition_flag",
            "flat_rooms", "flat_area", "flat_floor", "flat_has_renovation",
            "flat_is_studio", "flat_has_center_mentions", "price_to_city_category_median",
            "price_to_region_category_median", "price_to_user_type_median",
            "price_gap_to_category_median", "price_gap_to_city_category_median",
            "price_gap_to_user_type_median", "price_position_score", "is_price_aggressive",
            "is_price_premium", "listing_fill_score", "positive_signal_count",
            "negative_signal_count", "quality_signal_count", "spec_signal_count",
            "urgency_flag", "negotiation_flag", "new_condition_flag",
            "premium_condition_flag", "flat_total_floors", "flat_floor_ratio",
            "flat_has_balcony", "flat_has_furniture", "flat_has_appliances",
            "flat_is_new_building", "flat_is_secondary", "flat_has_elevator",
            "flat_has_mortgage", "flat_free_sale_flag"
        ]

        categorical_features = [
            "phone_brand_detected"
        ]

        return ColumnTransformer(
            transformers=[
                (
                    "num",
                    Pipeline([
                        ("imputer", SimpleImputer(strategy="median")),
                        ("scaler", StandardScaler()),
                    ]),
                    numeric_features,
                ),
                (
                    "cat",
                    Pipeline([
                        ("imputer", SimpleImputer(strategy="most_frequent")),
                        ("onehot", self._make_onehot()),
                    ]),
                    categorical_features,
                ),
                (
                    "title_tfidf",
                    Pipeline([
                        ("tfidf", TfidfVectorizer(max_features=2200, ngram_range=(1, 2))),
                        ("svd", TruncatedSVD(n_components=60, random_state=self.random_state)),
                    ]),
                    "title_text",
                ),
                (
                    "description_tfidf",
                    Pipeline([
                        ("tfidf", TfidfVectorizer(max_features=4000, ngram_range=(1, 2))),
                        ("svd", TruncatedSVD(n_components=90, random_state=self.random_state)),
                    ]),
                    "description_text",
                ),
            ],
            remainder="drop",
        )

    def _make_hist_model(self):
        return HistGradientBoostingRegressor(
            learning_rate=0.045,
            max_depth=12,
            max_iter=360,
            min_samples_leaf=12,
            l2_regularization=0.35,
            random_state=self.random_state,
        )

    def _make_catboost_model(self):
        try:
            from catboost import CatBoostRegressor
            return CatBoostRegressor(
                iterations=700,
                depth=8,
                learning_rate=0.045,
                loss_function="RMSE",
                eval_metric="RMSE",
                verbose=False,
                random_seed=self.random_state,
            )
        except Exception:
            return None

    def _evaluate_model(self, pipeline, X_train, y_train, X_valid, y_valid):
        pipeline.fit(X_train, y_train)

        pred_log = pipeline.predict(X_valid)
        pred = np.maximum(np.expm1(pred_log), 0)
        y_valid_real = np.maximum(np.expm1(np.asarray(y_valid)), 0)

        mae = float(mean_absolute_error(y_valid_real, pred))
        rmse = float(np.sqrt(mean_squared_error(y_valid_real, pred)))
        r2 = float(r2_score(y_valid_real, pred))
        abs_errors = np.abs(y_valid_real - pred)
        error_p90 = float(np.quantile(abs_errors, 0.90)) if len(abs_errors) else 5.0

        return {
            "pipeline": pipeline,
            "pred": pred,
            "y_real": y_valid_real,
            "mae": mae,
            "rmse": rmse,
            "r2": r2,
            "error_p90_days": error_p90,
        }

    def train_models(self, X_train, y_train, X_valid, y_valid):
        leaderboard = []
        trained_models = {}
        valid_predictions = {}

        hist_pipeline = Pipeline([
            ("preprocessor", self._build_preprocessor()),
            ("model", self._make_hist_model()),
        ])
        hist_result = self._evaluate_model(hist_pipeline, X_train, y_train, X_valid, y_valid)
        trained_models["hist"] = hist_result["pipeline"]
        valid_predictions["hist"] = hist_result["pred"]
        leaderboard.append({
            "model": "HistGradientBoostingRegressor",
            "key": "hist",
            "mae": round(hist_result["mae"], 4),
            "rmse": round(hist_result["rmse"], 4),
            "r2": round(hist_result["r2"], 4),
            "error_p90_days": round(hist_result["error_p90_days"], 4),
        })

        cat_model = self._make_catboost_model()
        if cat_model is not None:
            cat_pipeline = Pipeline([
                ("preprocessor", self._build_preprocessor()),
                ("model", cat_model),
            ])
            cat_result = self._evaluate_model(cat_pipeline, X_train, y_train, X_valid, y_valid)
            trained_models["catboost"] = cat_result["pipeline"]
            valid_predictions["catboost"] = cat_result["pred"]
            leaderboard.append({
                "model": "CatBoostRegressor",
                "key": "catboost",
                "mae": round(cat_result["mae"], 4),
                "rmse": round(cat_result["rmse"], 4),
                "r2": round(cat_result["r2"], 4),
                "error_p90_days": round(cat_result["error_p90_days"], 4),
            })

        leaderboard_sorted = sorted(leaderboard, key=lambda x: x["rmse"])
        best_model_key = leaderboard_sorted[0]["key"]
        best_model_name = leaderboard_sorted[0]["model"]

        blend_weights = None
        if len(valid_predictions) >= 2:
            rmse_map = {item["key"]: item["rmse"] for item in leaderboard}
            inv = {k: 1.0 / max(v, 1e-6) for k, v in rmse_map.items()}
            denom = sum(inv.values())
            blend_weights = {k: inv[k] / denom for k in inv}

            final_pred = np.zeros_like(next(iter(valid_predictions.values())))
            for key, pred_arr in valid_predictions.items():
                final_pred += pred_arr * blend_weights[key]
        else:
            final_pred = valid_predictions[best_model_key]

        y_valid_real = np.maximum(np.expm1(np.asarray(y_valid)), 0)

        return {
            "trained_models": trained_models,
            "leaderboard": leaderboard_sorted,
            "best_model_name": best_model_name,
            "best_model_key": best_model_key,
            "blend_weights": blend_weights,
            "mae": float(mean_absolute_error(y_valid_real, final_pred)),
            "rmse": float(np.sqrt(mean_squared_error(y_valid_real, final_pred))),
            "r2": float(r2_score(y_valid_real, final_pred)),
            "error_p90_days": float(np.quantile(np.abs(y_valid_real - final_pred), 0.90)) if len(y_valid_real) else 5.0,
        }

    def train_specialist(self, X_sub, y_sub):
        split_idx = int(len(X_sub) * 0.8)
        X_train = X_sub.iloc[:split_idx].copy()
        y_train = y_sub.iloc[:split_idx].copy()
        X_valid = X_sub.iloc[split_idx:].copy()
        y_valid = y_sub.iloc[split_idx:].copy()

        return self.train_models(X_train, y_train, X_valid, y_valid)