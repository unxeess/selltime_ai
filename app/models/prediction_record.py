from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, func, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PredictionRecord(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    listing_id: Mapped[int | None] = mapped_column(ForeignKey("listings.id"), nullable=True)
    request_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    category_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    parent_category_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    region: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(255), nullable=True)
    user_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
    deal_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    predicted_days: Mapped[float | None] = mapped_column(Float, nullable=True)
    speed_class: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    __table_args__ = (
        Index("idx_predictions_speed", "speed_class"),
        Index("idx_predictions_category", "category_name"),
        Index("idx_predictions_created", "created_at"),
        Index("idx_predictions_request_type", "request_type"),
    )