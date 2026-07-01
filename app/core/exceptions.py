from typing import Optional

class AppException(Exception):
    def __init__(self, message: str, status_code: int = 400, details: Optional[dict] = None):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)

class DatasetNotFoundError(AppException):
    def __init__(self, path: str):
        super().__init__(
            message=f"Dataset not found: {path}",
            status_code=404,
            details={"path": path}
        )

class ModelNotReadyError(AppException):
    def __init__(self):
        super().__init__(
            message="Model is not trained yet. Please run training first.",
            status_code=503,
        )

class ValidationError(AppException):
    def __init__(self, message: str, field: Optional[str] = None):
        super().__init__(
            message=message,
            status_code=422,
            details={"field": field} if field else {}
        )

class NotFoundError(AppException):
    def __init__(self, entity: str, id: Optional[int] = None):
        super().__init__(
            message=f"{entity} not found" + (f" (id={id})" if id else ""),
            status_code=404,
        )

class PermissionDeniedError(AppException):
    def __init__(self, message: str = "Permission denied"):
        super().__init__(
            message=message,
            status_code=403,
        )

class BusinessLogicError(AppException):
    def __init__(self, message: str):
        super().__init__(
            message=message,
            status_code=400,
        )