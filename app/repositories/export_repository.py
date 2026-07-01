from __future__ import annotations

from datetime import datetime
from pathlib import Path
import pandas as pd

from app.core.config import settings


class ExportRepository:
    def save_batch_result(self, df: pd.DataFrame, original_name: str) -> Path:
        settings.exports_dir.mkdir(parents=True, exist_ok=True)
        safe_name = Path(original_name).stem or "batch"
        ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        path = settings.exports_dir / f"{safe_name}_predictions_{ts}.csv"
        df.to_csv(path, index=False)
        return path
