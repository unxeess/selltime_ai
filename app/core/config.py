from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os

BASE_DIR = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    app_title: str = "SellTime AI"
    app_version: str = "1.0.0"
    app_url: str = "http://localhost:8000"
    environment: str = "development"

    data_dir: Path = BASE_DIR / "data"
    raw_data_dir: Path = BASE_DIR / "data" / "raw"
    models_dir: Path = BASE_DIR / "models"
    model_artifacts_dir: Path = BASE_DIR / "models" / "artifacts"
    static_dir: Path = BASE_DIR / "app" / "static"
    templates_dir: Path = BASE_DIR / "app" / "templates"
    storage_dir: Path = BASE_DIR / "storage"
    exports_dir: Path = BASE_DIR / "storage" / "exports"
    history_dir: Path = BASE_DIR / "storage" / "history"
    logs_dir: Path = BASE_DIR / "storage" / "logs"

    dataset_filename: str = "train_diplom.csv"
    bundle_filename: str = "sale_time_bundle.joblib"

    train_sample_limit: int = 700000
    train_random_state: int = 42
    history_limit_default: int = 100

    jwt_secret_key: str
    jwt_refresh_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    password_salt: str

    log_level: str = "INFO"
    log_json: bool = False
    log_max_bytes: int = 10_000_000
    log_backup_count: int = 5

    max_upload_size: int = 10_485_760
    prediction_timeout: int = 30
    training_timeout: int = 3600

    allowed_origins: list[str] = ["http://localhost:8000", "http://localhost:3000"]

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "postgres"
    postgres_password: str = "postgres"
    postgres_database: str = "selltime_ai"

    redis_url: str = "redis://localhost:6379"
    redis_cache_ttl: int = 300

    rate_limit_login: int = 5
    rate_limit_window: int = 60
    rate_limit_block_minutes: int = 5

    csrf_secret: str

    mlflow_tracking_uri: Optional[str] = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def dataset_path(self) -> Path:
        return self.raw_data_dir / self.dataset_filename

    @property
    def bundle_path(self) -> Path:
        self.model_artifacts_dir.mkdir(parents=True, exist_ok=True)
        return self.model_artifacts_dir / self.bundle_filename

    @property
    def database_url(self) -> str:
        return f"postgresql://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_database}"

    @property
    def async_database_url(self) -> str:
        return f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}@{self.postgres_host}:{self.postgres_port}/{self.postgres_database}"

    @property
    def history_path(self) -> Path:
        self.history_dir.mkdir(parents=True, exist_ok=True)
        return self.history_dir / "prediction_history.csv"

    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_secrets(self) -> None:
        if self.is_production():
            if len(self.jwt_secret_key) < 32:
                raise ValueError("JWT_SECRET_KEY must be at least 32 characters")
            if len(self.jwt_refresh_secret_key) < 32:
                raise ValueError("JWT_REFRESH_SECRET_KEY must be at least 32 characters")
            if len(self.password_salt) < 16:
                raise ValueError("PASSWORD_SALT must be at least 16 characters")
            if len(self.csrf_secret) < 32:
                raise ValueError("CSRF_SECRET must be at least 32 characters")

settings = Settings()

if settings.is_production():
    settings.validate_secrets()