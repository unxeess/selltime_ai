import re
from typing import Any, Dict, List, Optional
import bleach

class InputSanitizer:
    SQL_PATTERN = re.compile(
        r'[\'";]|--|\b(select|insert|update|delete|drop|alter|exec|union|declare|create|truncate|grant|revoke)\b',
        re.I
    )

    XSS_PATTERN = re.compile(
        r'<script.*?>|javascript:|on\w+\s*=|expression\s*\(|url\s*\(',
        re.I
    )

    @staticmethod
    def sanitize_string(value: str) -> str:
        if not value:
            return value
        value = InputSanitizer.SQL_PATTERN.sub('', value)
        value = InputSanitizer.XSS_PATTERN.sub('', value)
        return value.strip()

    @staticmethod
    def sanitize_html(content: str) -> str:
        if not content:
            return content
        return bleach.clean(
            content,
            tags=[],
            attributes={},
            strip=True
        )

    @staticmethod
    def sanitize_dict(data: Dict[str, Any], fields: Optional[List[str]] = None) -> Dict[str, Any]:
        if not data:
            return data

        if fields is None:
            fields = list(data.keys())

        result = data.copy()
        for field in fields:
            if field in result and isinstance(result[field], str):
                result[field] = InputSanitizer.sanitize_string(result[field])
        return result

    @staticmethod
    def validate_email(email: str) -> bool:
        if not email:
            return False
        pattern = re.compile(
            r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        )
        return bool(pattern.match(email))

    @staticmethod
    def validate_phone(phone: str) -> bool:
        if not phone:
            return False
        cleaned = re.sub(r'[\s\-()]', '', phone)
        return re.match(r'^\+?[0-9]{10,15}$', cleaned) is not None

    @staticmethod
    def validate_input_length(value: str, max_length: int = 1000) -> bool:
        if not value:
            return True
        return len(value) <= max_length

    @staticmethod
    def validate_numeric_range(value: float, min_val: float = 0, max_val: float = 1e9) -> bool:
        try:
            return min_val <= float(value) <= max_val
        except (TypeError, ValueError):
            return False

sanitizer = InputSanitizer()