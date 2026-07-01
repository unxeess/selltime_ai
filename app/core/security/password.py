from passlib.context import CryptContext
import re
from typing import Tuple, List
from app.core.config import settings

class PasswordManager:
    def __init__(self):
        self.pwd_context = CryptContext(
            schemes=["bcrypt", "argon2"],
            deprecated="auto",
            bcrypt__rounds=12
        )
        self.pepper = settings.password_salt
        self._common_passwords = {
            "password", "12345678", "qwerty123", "admin123",
            "qwerty", "123456789", "password1", "abc123",
            "123456", "admin", "letmein", "welcome"
        }

    def hash_password(self, password: str) -> str:
        peppered = password + self.pepper
        return self.pwd_context.hash(peppered)

    def verify_password(self, password: str, hashed: str) -> bool:
        peppered = password + self.pepper
        try:
            return self.pwd_context.verify(peppered, hashed)
        except Exception:
            return False

    def validate_password_strength(self, password: str) -> Tuple[bool, List[str]]:
        errors = []

        if len(password) < 8:
            errors.append("Пароль должен содержать минимум 8 символов")

        if not any(c.isupper() for c in password):
            errors.append("Пароль должен содержать хотя бы одну заглавную букву")

        if not any(c.islower() for c in password):
            errors.append("Пароль должен содержать хотя бы одну строчную букву")

        if not any(c.isdigit() for c in password):
            errors.append("Пароль должен содержать хотя бы одну цифру")

        if not any(c in "!@#$%^&*()_+-=[]{}|;:,.<>?" for c in password):
            errors.append("Пароль должен содержать хотя бы один спецсимвол")

        if password.lower() in self._common_passwords:
            errors.append("Пароль слишком простой")

        return len(errors) == 0, errors

    def generate_reset_token(self) -> str:
        import secrets
        return secrets.token_urlsafe(32)

password_manager = PasswordManager()