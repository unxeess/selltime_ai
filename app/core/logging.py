import logging
import sys
import json
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import datetime
from typing import Optional

from app.core.config import settings

LOG_LEVEL = getattr(logging, settings.log_level.upper(), logging.INFO)
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        if hasattr(record, "extra"):
            log_data.update(record.extra)

        return json.dumps(log_data, ensure_ascii=False)


def setup_logging() -> None:
    log_dir = settings.logs_dir
    log_dir.mkdir(parents=True, exist_ok=True)

    log_file = log_dir / f"app_{datetime.now().strftime('%Y%m%d')}.log"

    if settings.log_json:
        formatter = JSONFormatter()
    else:
        formatter = logging.Formatter(LOG_FORMAT, LOG_DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(LOG_LEVEL)
    console_handler.setFormatter(formatter)

    file_handler = RotatingFileHandler(
        log_file,
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    root_logger.handlers.clear()

    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    logging.getLogger("uvicorn").setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    root_logger.info(f"📋 Logging initialized. Level: {settings.log_level}, JSON: {settings.log_json}")


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)

class LoggingMiddleware:
    async def __call__(self, request, call_next):
        logger = get_logger("http")

        logger.info(
            f"→ {request.method} {request.url.path}",
            extra={"extra": {"method": request.method, "path": request.url.path}}
        )

        start_time = datetime.utcnow()

        try:
            response = await call_next(request)

            duration = (datetime.utcnow() - start_time).total_seconds()
            logger.info(
                f"← {request.method} {request.url.path} → {response.status_code} ({duration:.3f}s)",
                extra={"extra": {
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration": duration
                }}
            )

            return response

        except Exception as e:
            logger.error(
                f"✗ {request.method} {request.url.path} → ERROR: {e}",
                exc_info=True
            )
            raise

setup_logging()