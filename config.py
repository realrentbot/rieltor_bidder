import os
from dataclasses import dataclass
from typing import Optional
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()


@dataclass
class Config:
    """Конфигурация приложения"""
    # База данных
    database_path: str = os.getenv('DATABASE_PATH', 'rieltor.db')
    
    # Настройки логирования
    log_level: str = os.getenv('LOG_LEVEL', 'INFO')
    log_file: str = os.getenv('LOG_FILE', 'rieltor.log')
    log_to_console: bool = os.getenv('LOG_TO_CONSOLE', 'true').lower() == 'true'
    
    # API настройки
    rieltor_base_url: str = 'https://rieltor.ua'
    api_timeout: int = int(os.getenv('API_TIMEOUT', '30'))
    max_retries: int = int(os.getenv('MAX_RETRIES', '3'))
    
    # Настройки bidder'а
    bidder_interval: int = int(os.getenv('BIDDER_INTERVAL', '300'))  # 5 минут
    min_bid_increment: int = int(os.getenv('MIN_BID_INCREMENT', '1'))
    
    # User-Agent для запросов
    user_agent: str = os.getenv('USER_AGENT', 
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
        '(KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36')
    
    # Уведомления (опционально)
    telegram_bot_token: Optional[str] = os.getenv('TELEGRAM_BOT_TOKEN')
    telegram_chat_id: Optional[str] = os.getenv('TELEGRAM_CHAT_ID')
    
    def get_headers(self) -> dict:
        """Получение заголовков для HTTP запросов"""
        return {
            'User-Agent': self.user_agent,
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'uk-UA,uk;q=0.9,en;q=0.8',
            'Content-Type': 'application/json',
        }


# Глобальный экземпляр конфигурации
config = Config()