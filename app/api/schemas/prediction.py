from pydantic import BaseModel, Field, field_validator
from typing import Optional, Any
from datetime import datetime


class PredictionRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=500)
    description: Optional[str] = Field(None, max_length=5000)
    price: Optional[float] = Field(None, ge=0, le=1_000_000_000)
    category_name: Optional[str] = Field(None, max_length=255)
    parent_category_name: Optional[str] = Field(None, max_length=255)
    region: Optional[str] = Field(None, max_length=255)
    city: Optional[str] = Field(None, max_length=255)
    user_type: Optional[str] = Field(None, max_length=255)
    item_seq_number: Optional[float] = Field(None, ge=0)
    param_1: Optional[str] = None
    param_2: Optional[str] = None
    param_3: Optional[str] = None
    image: Optional[str] = None
    deal_probability: Optional[float] = Field(None, ge=0, le=1)
    brand: Optional[str] = None
    model_name: Optional[str] = None
    condition: Optional[str] = None
    completeness: Optional[str] = None
    defects: Optional[str] = None

    @field_validator('price')
    @classmethod
    def validate_price(cls, v: Optional[float]) -> Optional[float]:
        if v is not None and v < 0:
            raise ValueError('Price must be non-negative')
        return v


class ScenarioRequest(PredictionRequest):
    scenario_prices: list[float] = Field(default_factory=list, max_length=20)

    @field_validator('scenario_prices')
    @classmethod
    def validate_scenario_prices(cls, v: list[float]) -> list[float]:
        if not v:
            raise ValueError('At least one scenario price required')
        if len(v) > 20:
            raise ValueError('Maximum 20 scenario prices allowed')
        for price in v:
            if price < 0:
                raise ValueError('Scenario price must be non-negative')
        return v


class PredictionResponse(BaseModel):
    status: str = "ok"
    predicted_days: float
    confidence_interval_low: float
    confidence_interval_high: float
    speed_class: str
    explanation: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    model_type: Optional[str] = None
    trained_at: Optional[str] = None
    quality_score: Optional[int] = None
    quality_class: Optional[str] = None
    publication_ready: Optional[bool] = None
    best_model_name: Optional[str] = None
    calibration_factor: Optional[float] = None
    used_specialist: bool = False
    specialist_name: Optional[str] = None
    base_predicted_days: Optional[float] = None
    price_ratio: Optional[float] = None
    price_correction_factor: Optional[float] = None
    price_signal: Optional[str] = None
    price_explanation: Optional[str] = None
    market_median_price: Optional[float] = None