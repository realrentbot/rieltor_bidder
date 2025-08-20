from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from passlib.hash import bcrypt
import secrets
import os
import logging

from .models import TokenData

logger = logging.getLogger(__name__)

# Конфигурация для хеширования паролей
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Настройки JWT
SECRET_KEY = os.getenv("JWT_SECRET_KEY")
if not SECRET_KEY:
    logger.warning("JWT_SECRET_KEY not set, generating random key. This will invalidate all tokens on restart!")
    SECRET_KEY = secrets.token_urlsafe(32)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = int(os.getenv("ACCESS_TOKEN_EXPIRE_HOURS", "24"))

# Определяем режим production по наличию специальных переменных
IS_PRODUCTION = os.getenv("PRODUCTION", "false").lower() == "true" or \
                os.getenv("ENVIRONMENT", "development").lower() == "production"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверка пароля"""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Получение хеша пароля"""
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Создание JWT токена"""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def verify_token(token: str) -> Optional[TokenData]:
    """Проверка JWT токена"""
    import logging
    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger(__name__)
    
    logger.error(f"verify_token called with SECRET_KEY: {SECRET_KEY[:20]}...")
    logger.error(f"verify_token token: {token[:50]}...")
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        logger.error(f"JWT decode successful: {payload}")
        user_id_str = payload.get("sub")
        email: str = payload.get("email")
        
        if user_id_str is None:
            logger.error("No user_id in token payload")
            return None
        
        # Convert string user_id back to int
        user_id: int = int(user_id_str)
        
        token_data = TokenData(user_id=user_id, email=email)
        logger.error(f"Token data created: {token_data}")
        return token_data
    except JWTError as e:
        logger.error(f"JWT decode error: {e}")
        return None


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Проверка силы пароля"""
    if len(password) < 8:
        return False, "Пароль должен содержать минимум 8 символов"
    
    if not any(c.isdigit() for c in password):
        return False, "Пароль должен содержать хотя бы одну цифру"
    
    if not any(c.islower() for c in password):
        return False, "Пароль должен содержать хотя бы одну строчную букву"
    
    if not any(c.isupper() for c in password):
        return False, "Пароль должен содержать хотя бы одну заглавную букву"
    
    return True, "Пароль соответствует требованиям"