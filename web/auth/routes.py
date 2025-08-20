from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from typing import Optional
import logging
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from database import Database
from .models import Token, WebUserCreate, WebUserResponse
from .security import verify_password, get_password_hash, create_access_token, validate_password_strength, IS_PRODUCTION
from .dependencies import get_database, get_current_active_user

logger = logging.getLogger(__name__)

# Rate limiter
limiter = Limiter(key_func=get_remote_address)
router = APIRouter()

# Pydantic модели для запросов
class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserRegister(BaseModel):
    email: EmailStr
    password: str
    rieltor_user_id: int

class PasswordChange(BaseModel):
    current_password: str
    new_password: str


@router.post("/login", response_model=Token)
@limiter.limit("5/minute")
async def login(
    request: Request,
    user_data: UserLogin,
    response: Response,
    db: Database = Depends(get_database)
):
    """Вход в систему"""
    
    # Поиск пользователя по email
    user = db.get_web_user_by_email(user_data.email)
    if not user:
        logger.warning(f"Login attempt with non-existent email: {user_data.email} from IP: {get_remote_address(request)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль"
        )
    
    # Проверка пароля
    if not verify_password(user_data.password, user["password_hash"]):
        logger.warning(f"Failed login attempt for user {user['email']} (ID: {user['id']}) from IP: {get_remote_address(request)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный email или пароль"
        )
    
    # Проверка активности пользователя
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Аккаунт деактивирован"
        )
    
    # Логируем успешный вход
    logger.info(f"Successful login for user {user['email']} (ID: {user['id']}) from IP: {get_remote_address(request)}")
    
    # Создание токена  
    access_token = create_access_token(
        data={"sub": str(user["id"]), "email": user["email"]}
    )
    
    # Установка cookie с токеном
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=IS_PRODUCTION,  # True для HTTPS в продакшене
        samesite="strict" if IS_PRODUCTION else "lax",
        max_age=24 * 60 * 60  # 24 часа
    )
    
    return Token(access_token=access_token, token_type="bearer")


@router.post("/register", response_model=WebUserResponse)
@limiter.limit("3/minute")
async def register(
    request: Request,
    user_data: UserRegister,
    db: Database = Depends(get_database)
):
    """Регистрация нового пользователя"""
    
    # Проверка силы пароля
    is_valid, message = validate_password_strength(user_data.password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    # Проверка, что email не занят
    existing_user = db.get_web_user_by_email(user_data.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким email уже существует"
        )
    
    # Проверка существования Rieltor пользователя
    rieltor_user = db.get_user(user_data.rieltor_user_id)
    if not rieltor_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь Rieltor не найден"
        )
    
    # Проверка, что Rieltor пользователь не привязан к другому веб-аккаунту
    with db.get_connection() as conn:
        existing_web_user = conn.execute('''
            SELECT id FROM web_users WHERE rieltor_user_id = ? AND is_active = 1
        ''', (user_data.rieltor_user_id,)).fetchone()
        
        if existing_web_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Этот аккаунт Rieltor уже привязан к другому веб-пользователю"
            )
    
    # Хеширование пароля
    password_hash = get_password_hash(user_data.password)
    
    # Создание пользователя
    try:
        user_id = db.create_web_user(
            email=user_data.email,
            password_hash=password_hash,
            rieltor_user_id=user_data.rieltor_user_id
        )
        
        # Получение созданного пользователя
        created_user = db.get_web_user_by_id(user_id)
        
        return WebUserResponse(
            id=created_user["id"],
            email=created_user["email"],
            rieltor_user_id=created_user["rieltor_user_id"],
            is_active=created_user["is_active"],
            rieltor_phone=created_user.get("phone"),
            rieltor_name=created_user.get("name")
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ошибка создания пользователя: {str(e)}"
        )


@router.post("/logout")
async def logout(response: Response):
    """Выход из системы"""
    response.delete_cookie(key="access_token")
    return {"message": "Успешный выход из системы"}


@router.get("/me", response_model=WebUserResponse)
async def get_current_user_info(
    current_user: WebUserResponse = Depends(get_current_active_user)
):
    """Получение информации о текущем пользователе"""
    return current_user


@router.post("/change-password")
async def change_password(
    password_data: PasswordChange,
    current_user: WebUserResponse = Depends(get_current_active_user),
    db: Database = Depends(get_database)
):
    """Смена пароля"""
    
    # Получение текущего пользователя из БД
    user = db.get_web_user_by_email(current_user.email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден"
        )
    
    # Проверка текущего пароля
    if not verify_password(password_data.current_password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Неверный текущий пароль"
        )
    
    # Проверка силы нового пароля
    is_valid, message = validate_password_strength(password_data.new_password)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    # Обновление пароля
    new_password_hash = get_password_hash(password_data.new_password)
    success = db.update_web_user_password(current_user.id, new_password_hash)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ошибка обновления пароля"
        )
    
    return {"message": "Пароль успешно изменен"}