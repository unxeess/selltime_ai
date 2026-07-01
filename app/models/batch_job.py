from sqlalchemy import String, Integer, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class BatchJob(Base):
    __tablename__ = "batch_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    source_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    export_path: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    rows_processed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="created")
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now(), nullable=False)