import pandas as pd
from datetime import datetime
import numpy as np

from app.core.config import settings
from app.repositories.dataset_repository import DatasetRepository
from app.repositories.model_repository import ModelRepository
from app.repositories.model_version_repository import ModelVersionRepository
from app.repositories.training_job_repository import TrainingJobRepository
from app.services.audit.audit_service import AuditService
from app.services.feature_store.feature_builder import FeatureBuilder
from app.services.feature_store.market_context import MarketContextBuilder
from app.services.training.model_trainer import ModelTrainer


class TrainPipeline:
    SPECIALIST_MIN_ROWS = 8000
    SPECIALIST_TOP_K = 6

    def __init__(self):
        self.dataset_repository = DatasetRepository()
        self.model_repository = ModelRepository()
        self.model_version_repository = ModelVersionRepository()
        self.context_builder = MarketContextBuilder()
        self.feature_builder = FeatureBuilder()
        self.training_job_repository = TrainingJobRepository()
        self.audit_service = AuditService()
        self.trainer = ModelTrainer()

    def status(self) -> dict:
        bundle = self.model_repository.load_bundle() if self.model_repository.exists() else None
        meta = bundle.get("metadata", {}) if bundle else {}

        latest_version = self.model_version_repository.latest()
        jobs = self.training_job_repository.list_recent(limit=20)

        return {
            "module": "training",
            "dataset_exists": self.dataset_repository.dataset_exists(),
            "model_ready": self.model_repository.exists(),
            "bundle_path": str(settings.bundle_path),
            "sample_limit": settings.train_sample_limit,
            "trained_at": meta.get("trained_at"),
            "metrics": meta.get("metrics"),
            "best_model_name": meta.get("best_model_name"),
            "leaderboard": meta.get("leaderboard"),
            "specialist_categories": meta.get("specialist_categories"),
            "latest_model_version": latest_version.version_label if latest_version else None,
            "recent_jobs": jobs,
        }

    def _load_training_frame(self):
        df = self.dataset_repository.load_full()
        if "days_to_sale" not in df.columns:
            raise ValueError("В датасете нет столбца days_to_sale.")

        df = df.dropna(subset=["days_to_sale"]).copy()
        y_raw = pd.to_numeric(df["days_to_sale"], errors="coerce").fillna(0.0)
        upper = float(y_raw.quantile(0.98))
        df["days_to_sale"] = y_raw.clip(lower=0, upper=max(upper, 1.0))

        if len(df) > settings.train_sample_limit:
            df = df.sample(settings.train_sample_limit, random_state=settings.train_random_state)

        return df

    def _build_category_calibration(self, X_valid, y_valid_real, pred):
        valid_df = X_valid.copy()
        valid_df["y_true"] = np.asarray(y_valid_real)
        valid_df["y_pred"] = np.asarray(pred)

        if "category_name" not in valid_df.columns:
            return {}

        grouped = valid_df.groupby("category_name")[["y_true", "y_pred"]].mean()
        calibration = {}

        for category, row in grouped.iterrows():
            pred_mean = float(row["y_pred"])
            true_mean = float(row["y_true"])
            factor = 1.0 if pred_mean <= 0 else true_mean / pred_mean
            factor = min(max(factor, 0.75), 1.25)
            calibration[str(category)] = round(factor, 4)

        return calibration

    def _fit_specialists(self, df: pd.DataFrame, market_context: dict):
        specialists = {}
        specialist_info = []

        if "category_name" not in df.columns:
            return specialists, specialist_info

        counts = (
            df["category_name"]
            .fillna("Не указано")
            .astype(str)
            .value_counts()
            .head(self.SPECIALIST_TOP_K)
        )

        for category_name, count in counts.items():
            if int(count) < self.SPECIALIST_MIN_ROWS:
                continue

            sub_df = df[df["category_name"].fillna("Не указано").astype(str) == str(category_name)].copy()
            if len(sub_df) < self.SPECIALIST_MIN_ROWS:
                continue

            X_sub, y_sub = self.feature_builder.build_for_training(sub_df, market_context)
            y_sub = np.log1p(y_sub.clip(lower=0))

            specialist_result = self.trainer.train_specialist(X_sub, y_sub)

            specialists[str(category_name)] = {
                "trained_models": specialist_result["trained_models"],
                "best_model_key": specialist_result["best_model_key"],
                "best_model_name": specialist_result["best_model_name"],
                "blend_weights": specialist_result["blend_weights"],
                "error_p90_days": round(specialist_result["error_p90_days"], 4),
                "metrics": {
                    "mae": round(specialist_result["mae"], 4),
                    "rmse": round(specialist_result["rmse"], 4),
                    "r2": round(specialist_result["r2"], 4),
                },
                "rows_used": int(len(sub_df)),
            }

            specialist_info.append({
                "category_name": str(category_name),
                "rows_used": int(len(sub_df)),
                "best_model_name": specialist_result["best_model_name"],
                "mae": round(specialist_result["mae"], 4),
                "rmse": round(specialist_result["rmse"], 4),
                "r2": round(specialist_result["r2"], 4),
            })

        return specialists, specialist_info

    async def run_training(self) -> dict:
        job = await self.training_job_repository.create_job()
        await self.training_job_repository.update_job(job.id, status="running", message="Обучение запущено")
        await self.audit_service.log(
            event_type="training_started",
            entity_type="training_job",
            entity_id=str(job.id),
            status="running",
            message="Запущено обучение общей и specialist-моделей",
        )

        try:
            df = self._load_training_frame()
            market_context = self.context_builder.fit(df)
            X, y = self.feature_builder.build_for_training(df, market_context)
            y_transformed = np.log1p(y.clip(lower=0))

            split_idx = int(len(X) * 0.8)
            X_train = X.iloc[:split_idx].copy()
            y_train = y_transformed.iloc[:split_idx].copy()
            X_valid = X.iloc[split_idx:].copy()
            y_valid = y_transformed.iloc[split_idx:].copy()

            if len(X_valid) == 0:
                X_train, y_train, X_valid, y_valid = X.copy(), y_transformed.copy(), X.copy(), y_transformed.copy()

            global_result = self.trainer.train_models(X_train, y_train, X_valid, y_valid)

            if global_result["blend_weights"]:
                pred_map = {}
                for key, model in global_result["trained_models"].items():
                    pred_log = model.predict(X_valid)
                    pred_map[key] = np.maximum(np.expm1(pred_log), 0)

                final_pred = np.zeros_like(next(iter(pred_map.values())))
                for key, pred_arr in pred_map.items():
                    final_pred += pred_arr * global_result["blend_weights"][key]
            else:
                best_model = global_result["trained_models"][global_result["best_model_key"]]
                final_pred = np.maximum(np.expm1(best_model.predict(X_valid)), 0)

            y_valid_real = np.maximum(np.expm1(np.asarray(y_valid)), 0)
            category_calibration = self._build_category_calibration(X_valid, y_valid_real, final_pred)

            specialists, specialist_info = self._fit_specialists(df, market_context)

            metadata = {
                "trained_at": datetime.utcnow().isoformat(),
                "rows_used": int(len(df)),
                "train_rows": int(len(X_train)),
                "valid_rows": int(len(X_valid)),
                "metrics": {
                    "mae": round(global_result["mae"], 4),
                    "rmse": round(global_result["rmse"], 4),
                    "r2": round(global_result["r2"], 4),
                },
                "feature_columns": list(X.columns),
                "model_type": "Global + Specialist Models + TFIDF + Stage29 Price Intelligence + log-target",
                "best_model_name": global_result["best_model_name"],
                "best_model_key": global_result["best_model_key"],
                "leaderboard": global_result["leaderboard"],
                "blend_weights": global_result["blend_weights"],
                "error_p90_days": round(global_result["error_p90_days"], 4),
                "category_calibration": category_calibration,
                "specialist_categories": specialist_info,
                "notes": "global model with specialists, tfidf, stage28 domain features, stage29 price intelligence and listing quality signals",
            }

            bundle = {
                "trained_models": global_result["trained_models"],
                "primary_pipeline": global_result["trained_models"][global_result["best_model_key"]],
                "market_context": market_context,
                "metadata": metadata,
                "specialists": specialists,
            }
            self.model_repository.save_bundle(bundle)

            version_label = datetime.utcnow().strftime("model_%Y%m%d_%H%M%S")
            await self.model_version_repository.add_version(
                version_label=version_label,
                model_type=metadata["model_type"],
                mae=metadata["metrics"]["mae"],
                rmse=metadata["metrics"]["rmse"],
                r2=metadata["metrics"]["r2"],
                rows_used=metadata["rows_used"],
            )

            await self.training_job_repository.update_job(
                job.id,
                status="completed",
                rows_used=metadata["rows_used"],
                mae=metadata["metrics"]["mae"],
                rmse=metadata["metrics"]["rmse"],
                r2=metadata["metrics"]["r2"],
                message=f"Обучение завершено. Global winner: {global_result['best_model_name']}, specialists: {len(specialists)}",
            )

            await self.audit_service.log(
                event_type="training_completed",
                entity_type="training_job",
                entity_id=str(job.id),
                status="completed",
                message=f"Global winner: {global_result['best_model_name']}, specialists={len(specialists)}",
            )

            return {
                "status": "ok",
                "message": f"Обучение завершено. Global winner: {global_result['best_model_name']}. Specialists: {len(specialists)}.",
                **metadata,
            }

        except Exception as exc:
            await self.training_job_repository.update_job(job.id, status="failed", message=str(exc))
            await self.audit_service.log(
                event_type="training_failed",
                entity_type="training_job",
                entity_id=str(job.id),
                status="failed",
                message=str(exc),
            )
            raise