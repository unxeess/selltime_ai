from app.services.training.data_ingestion import DataIngestionService
from app.repositories.dataset_repository import DatasetRepository


class DataQualityService:
    REQUIRED_COLUMNS = [
        "item_id", "region", "city", "parent_category_name", "category_name",
        "title", "description", "price", "activation_date", "user_type",
        "deal_probability", "days_to_sale", "sale_date"
    ]

    def __init__(self):
        self.ingestion = DataIngestionService()
        self.repository = DatasetRepository()

    def validate(self) -> dict:
        self.ingestion.ensure_dataset_exists()
        df = self.repository.load_head(nrows=50000)
        columns = set(df.columns)
        missing_required = [c for c in self.REQUIRED_COLUMNS if c not in columns]
        return {
            "status": "ok" if not missing_required else "warning",
            "rows_checked": int(len(df)),
            "missing_required_columns": missing_required,
        }
