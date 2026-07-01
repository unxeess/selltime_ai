from pydantic import BaseModel, Field
from typing import Optional, Any, Generic, TypeVar
from datetime import datetime

T = TypeVar('T')

class BaseResponse(BaseModel):
    status: str = Field(default="ok")
    message: Optional[str] = None

class PaginatedResponse(BaseModel, Generic[T]):
    status: str = "ok"
    items: list[T]
    total: int
    page: int = 1
    per_page: int = 100

class ErrorResponse(BaseModel):
    status: str = "error"
    message: str
    details: Optional[dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    database: str
    timestamp: datetime