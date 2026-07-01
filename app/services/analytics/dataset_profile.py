import pandas as pd
from app.services.training.data_ingestion import DataIngestionService
from app.repositories.dataset_repository import DatasetRepository


class DatasetProfileService:
    def __init__(self):
        self.ingestion = DataIngestionService()
        self.repository = DatasetRepository()

    def build_profile(self) -> dict:
        self.ingestion.ensure_dataset_exists()
        df = self.repository.load_head(nrows=50000)

        out = {
            "status": "ok",
            "rows_sampled": int(len(df)),
            "columns_count": int(len(df.columns)),
            "columns": list(df.columns),
        }

        if "price" in df.columns:
            p = df["price"].fillna(0)
            out["price_stats"] = {
                "mean": float(p.mean()),
                "median": float(p.median()),
                "min": float(p.min()),
                "max": float(p.max()),
            }

        if "days_to_sale" in df.columns:
            d = df["days_to_sale"].fillna(0)
            out["days_to_sale_stats"] = {
                "mean": float(d.mean()),
                "median": float(d.median()),
                "p90": float(d.quantile(0.9)),
            }

        return out
