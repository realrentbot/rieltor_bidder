import logging
import requests
from typing import Optional, Dict, List
from requests.sessions import Session

from config import config
from models import User
from database import Database

logger = logging.getLogger(__name__)


class RieltorAuth:
    """Класс для аутентификации на Rieltor.ua"""
    
    def __init__(self, db: Database = None):
        self.session = Session()
        self.session.headers.update(config.get_headers())
        self._authenticated_users: Dict[int, Session] = {}
        self.db = db or Database()
    
    def login(self, user: User) -> bool:
        """
        Авторизация пользователя на Rieltor.ua
        
        Args:
            user: Пользователь с учетными данными
            
        Returns:
            bool: True если авторизация прошла успешно
        """
        try:
            # Получаем расшифрованный пароль
            plain_password = self.db.get_user_plain_password(user.id)
            if not plain_password:
                logger.error(f"Failed to get decrypted password for user {user.id}")
                return False
            
            # Создаем отдельную сессию для пользователя
            user_session = Session()
            user_session.headers.update(config.get_headers())
            
            login_data = {
                "password": plain_password,
                "phone": user.phone,
                "utmParams": "[]",
            }
            
            logger.info(f"Attempting login for user {user.id} (phone: {user.phone})")
            
            response = user_session.post(
                f"{config.rieltor_base_url}/api/users/login-password/",
                json=login_data,
                timeout=config.api_timeout
            )
            
            if response.status_code == 200:
                logger.info(f"Successfully logged in user {user.id}")
                self._authenticated_users[user.id] = user_session
                return True
            else:
                logger.warning(f"Login failed for user {user.id} (phone: {user.phone}). Status: {response.status_code}")
                # Логируем только статус код и длину ответа, не содержимое
                logger.debug(f"Response length: {len(response.text)} chars")
                return False
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error during login for user {user.id}: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during login for user {user.id}: {e}")
            return False
    
    def get_user_session(self, user_id: int) -> Optional[Session]:
        """
        Получение аутентифицированной сессии пользователя
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Session или None если пользователь не аутентифицирован
        """
        return self._authenticated_users.get(user_id)
    
    def is_authenticated(self, user_id: int) -> bool:
        """Проверка аутентификации пользователя"""
        return user_id in self._authenticated_users
    
    def logout(self, user_id: int) -> None:
        """Выход пользователя"""
        if user_id in self._authenticated_users:
            self._authenticated_users[user_id].close()
            del self._authenticated_users[user_id]
            logger.info(f"User {user_id} logged out")
    
    def logout_all(self) -> None:
        """Выход всех пользователей"""
        for user_id in list(self._authenticated_users.keys()):
            self.logout(user_id)
        logger.info("All users logged out")
    
    def get_cookies_for_playwright(self, user_id: int) -> List[Dict]:
        """
        Получение cookies в формате для Playwright
        (если понадобится для автоматизации браузера)
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Список cookies в формате Playwright
        """
        session = self.get_user_session(user_id)
        if not session:
            return []
        
        cookies = []
        for name, value in session.cookies.items():
            cookies.append({
                "name": name,
                "value": value,
                "url": config.rieltor_base_url
            })
        
        return cookies
    
    def test_connection(self) -> bool:
        """Тест соединения с Rieltor.ua"""
        try:
            response = self.session.get(
                config.rieltor_base_url,
                timeout=config.api_timeout
            )
            return response.status_code == 200
        except:
            return False