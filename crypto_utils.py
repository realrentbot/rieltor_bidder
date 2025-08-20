"""
Утилиты для шифрования/дешифрования паролей CLI пользователей
"""
import os
import base64
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import logging

logger = logging.getLogger(__name__)


class PasswordCrypto:
    """Класс для шифрования/дешифрования паролей CLI пользователей"""
    
    def __init__(self, master_key: str = None):
        """
        Инициализация с мастер-ключом
        
        Args:
            master_key: Мастер-ключ для шифрования. Если не указан, 
                       используется переменная окружения CLI_MASTER_KEY
        """
        if master_key is None:
            master_key = os.getenv("CLI_MASTER_KEY")
            
        if not master_key:
            logger.warning("CLI_MASTER_KEY not set, using default key. Set this in production!")
            master_key = "default_insecure_key_change_in_production"
            
        # Генерируем ключ из мастер-ключа
        self.salt = b'rieltor_bidder_salt_2024'  # Фиксированная соль для постоянства
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=self.salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(master_key.encode()))
        self.fernet = Fernet(key)
    
    def encrypt_password(self, password: str) -> str:
        """
        Шифрование пароля
        
        Args:
            password: Пароль в открытом виде
            
        Returns:
            Зашифрованный пароль в base64
        """
        encrypted = self.fernet.encrypt(password.encode())
        return base64.urlsafe_b64encode(encrypted).decode()
    
    def decrypt_password(self, encrypted_password: str) -> str:
        """
        Дешифрование пароля
        
        Args:
            encrypted_password: Зашифрованный пароль в base64
            
        Returns:
            Пароль в открытом виде
        """
        try:
            encrypted_bytes = base64.urlsafe_b64decode(encrypted_password.encode())
            decrypted = self.fernet.decrypt(encrypted_bytes)
            return decrypted.decode()
        except Exception as e:
            logger.error(f"Failed to decrypt password: {e}")
            raise ValueError("Failed to decrypt password")


# Глобальный экземпляр
password_crypto = PasswordCrypto()