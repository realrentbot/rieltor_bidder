from dataclasses import dataclass
from typing import Optional
from datetime import datetime


@dataclass
class WebUser:
    """Пользователь веб-интерфейса"""
    id: int
    email: str
    password_hash: str
    rieltor_user_id: int
    is_active: bool = True
    role: str = 'user'
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


@dataclass
class WebUserCreate:
    """Модель для создания веб-пользователя"""
    email: str
    password: str
    rieltor_user_id: int


@dataclass
class WebUserResponse:
    """Модель ответа с информацией о веб-пользователе"""
    id: int
    email: str
    rieltor_user_id: int
    is_active: bool
    role: str = 'user'
    rieltor_phone: Optional[str] = None
    rieltor_name: Optional[str] = None


@dataclass
class Token:
    """JWT токен"""
    access_token: str
    token_type: str = "bearer"


@dataclass
class TokenData:
    """Данные из JWT токена"""
    user_id: Optional[int] = None
    email: Optional[str] = None