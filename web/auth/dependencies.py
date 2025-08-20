from fastapi import Depends, HTTPException, status, Cookie
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional

from database import Database
from .security import verify_token
from .models import WebUserResponse, TokenData

# HTTP Bearer для получения токена из заголовка Authorization
security = HTTPBearer(auto_error=False)

def get_database():
    """Dependency для получения экземпляра базы данных"""
    return Database()


def get_token_from_cookie_or_header(
    authorization: Optional[HTTPAuthorizationCredentials] = Depends(security),
    access_token: Optional[str] = Cookie(None)
) -> Optional[str]:
    """Получение токена из Cookie или Authorization header"""
    if authorization and authorization.credentials:
        return authorization.credentials
    elif access_token:
        return access_token
    return None


def get_current_user(
    token: Optional[str] = Depends(get_token_from_cookie_or_header),
    db: Database = Depends(get_database)
) -> WebUserResponse:
    """Получение текущего аутентифицированного пользователя"""
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Не найден токен аутентификации",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token_data: TokenData = verify_token(token)
    if token_data is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный токен аутентификации",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user = db.get_web_user_by_id(token_data.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пользователь не найден"
        )
    
    return WebUserResponse(
        id=user["id"],
        email=user["email"],
        rieltor_user_id=user["rieltor_user_id"],
        is_active=user["is_active"],
        role=user.get("role", "user"),
        rieltor_phone=user.get("phone"),
        rieltor_name=user.get("name")
    )


def get_current_active_user(
    current_user: WebUserResponse = Depends(get_current_user)
) -> WebUserResponse:
    """Получение активного пользователя"""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Неактивный пользователь"
        )
    return current_user


def get_optional_current_user(
    token: Optional[str] = Depends(get_token_from_cookie_or_header),
    db: Database = Depends(get_database)
) -> Optional[WebUserResponse]:
    """Получение текущего пользователя (опционально, без ошибки если не авторизован)"""
    
    import logging
    import traceback
    logging.basicConfig(level=logging.DEBUG)
    logger = logging.getLogger(__name__)
    
    logger.error(f"get_optional_current_user called with token: {token[:50] + '...' if token else 'None'}")
    
    if not token:
        logger.error("No token provided")
        return None
    
    try:
        token_data: TokenData = verify_token(token)
        logger.error(f"Token verification result: {token_data}")
        if token_data is None:
            logger.error("Token verification failed")
            return None
        
        user = db.get_web_user_by_id(token_data.user_id)
        logger.error(f"User from database: {user}")
        if user is None:
            logger.error("User not found in database")
            return None
        
        result = WebUserResponse(
            id=user["id"],
            email=user["email"],
            rieltor_user_id=user["rieltor_user_id"],
            is_active=user["is_active"],
            role=user.get("role", "user"),
            rieltor_phone=user.get("phone"),
            rieltor_name=user.get("name")
        )
        logger.error(f"Returning user: {result}")
        return result
    except Exception as e:
        logger.error(f"Exception in get_optional_current_user: {e}")
        logger.error(f"Traceback: {traceback.format_exc()}")
        return None


def get_admin_user(
    current_user: WebUserResponse = Depends(get_current_user)
) -> WebUserResponse:
    """Получение пользователя с правами администратора"""
    if current_user.role != 'admin':
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав"
        )
    return current_user


def is_admin_user(current_user: WebUserResponse = Depends(get_optional_current_user)) -> bool:
    """Проверка является ли пользователь администратором"""
    return current_user and current_user.role == 'admin'