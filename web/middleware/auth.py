from fastapi import Request, Response, HTTPException, status
from fastapi.responses import RedirectResponse
from starlette.middleware.base import BaseHTTPMiddleware
import logging

from database import Database
from web.auth.security import verify_token

logger = logging.getLogger(__name__)

class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware для проверки аутентификации на защищенных роутах
    """
    
    # Публичные маршруты, не требующие аутентификации
    PUBLIC_PATHS = {
        "/",
        "/login", 
        "/register",
        "/static",
        "/api/auth/login",
        "/api/auth/register",
        "/favicon.ico"
    }
    
    # API маршруты, требующие аутентификации
    PROTECTED_API_PATHS = {
        "/api/users",
        "/api/ads", 
        "/api/bidder",
        "/api/auth/me",
        "/api/auth/logout",
        "/api/auth/change-password"
    }
    
    # Веб-страницы, требующие аутентификации  
    PROTECTED_WEB_PATHS = {
        "/dashboard",
        "/ads",
        "/history",
        "/profile",
        "/users"
    }

    async def dispatch(self, request: Request, call_next):
        """Основная логика middleware"""
        
        path = request.url.path
        
        # Пропускаем публичные маршруты
        if self._is_public_path(path):
            return await call_next(request)
        
        # Получаем токен из cookie или header
        token = self._get_token_from_request(request)
        current_user = None
        
        if token:
            try:
                token_data = verify_token(token)
                if token_data:
                    # Получаем пользователя из БД
                    db = Database()
                    user_data = db.get_web_user_by_id(token_data.user_id)
                    if user_data and user_data["is_active"]:
                        current_user = user_data
            except Exception as e:
                logger.warning(f"Ошибка проверки токена: {e}")
        
        # Проверяем доступ к защищенным маршрутам
        if self._is_protected_path(path):
            if not current_user:
                return self._handle_unauthorized(request, path)
        
        # Добавляем информацию о пользователе в request state
        request.state.current_user = current_user
        
        response = await call_next(request)
        return response

    def _is_public_path(self, path: str) -> bool:
        """Проверка, является ли маршрут публичным"""
        # Точное совпадение
        if path in self.PUBLIC_PATHS:
            return True
        
        # Проверка префиксов для статических файлов
        for public_path in self.PUBLIC_PATHS:
            if path.startswith(public_path + "/"):
                return True
        
        return False

    def _is_protected_path(self, path: str) -> bool:
        """Проверка, является ли маршрут защищенным"""
        # Проверяем API маршруты
        for protected_path in self.PROTECTED_API_PATHS:
            if path.startswith(protected_path):
                return True
        
        # Проверяем веб-страницы
        for protected_path in self.PROTECTED_WEB_PATHS:
            if path.startswith(protected_path):
                return True
        
        return False

    def _get_token_from_request(self, request: Request) -> str:
        """Извлечение токена из запроса"""
        # Сначала проверяем cookie
        token = request.cookies.get("access_token")
        if token:
            return token
        
        # Затем проверяем Authorization header
        authorization = request.headers.get("authorization")
        if authorization and authorization.startswith("Bearer "):
            return authorization.split(" ")[1]
        
        return None

    def _handle_unauthorized(self, request: Request, path: str) -> Response:
        """Обработка неавторизованного доступа"""
        
        # Для API маршрутов возвращаем JSON ошибку
        if path.startswith("/api/"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Требуется аутентификация",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Для веб-страниц перенаправляем на страницу входа
        return RedirectResponse(
            url=f"/login?next={path}",
            status_code=status.HTTP_302_FOUND
        )


class AdminModeMiddleware(BaseHTTPMiddleware):
    """
    Middleware для поддержки администраторского режима
    (временный, для переходного периода)
    """
    
    def __init__(self, app, admin_mode: bool = False):
        super().__init__(app)
        self.admin_mode = admin_mode

    async def dispatch(self, request: Request, call_next):
        """Проверка административного режима"""
        
        # Если включен админ-режим, пропускаем проверки авторизации
        if self.admin_mode:
            request.state.admin_mode = True
            request.state.current_user = None
        else:
            request.state.admin_mode = False
        
        return await call_next(request)