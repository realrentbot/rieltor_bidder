# 🏠 Rieltor Bidder - Автоматизация торгов на Rieltor.ua

Система автоматического управления ставками для платформы недвижимости Rieltor.ua с веб-интерфейсом и CLI.

[![Docker](https://img.shields.io/badge/Docker-20.10+-2496ED?logo=docker)](https://www.docker.com/)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-009688?logo=fastapi)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-3.36+-003B57?logo=sqlite)](https://www.sqlite.org/)

## ✨ Особенности

- **🤖 Умные торги** - Автоматическая система ставок с учетом ценовых зон Rieltor.ua
- **🎯 Оптимизация лидерства** - Предотвращение избыточных ставок при лидирующих позициях
- **👥 Детекция ограничений** - Обнаружение групповых ограничений на статус представителя
- **💰 Защита бюджета** - Контроль максимальных лимитов и автоотключение при превышении
- **🌐 Веб-интерфейс** - Удобная панель управления с JWT аутентификацией
- **⚡ CLI инструменты** - Полнофункциональный интерфейс командной строки
- **📊 Мониторинг** - Детальная история торгов и статистика
- **🔄 Реальная синхронизация** - Обновление текущих ставок из API Rieltor.ua

## 🚀 Быстрый старт

### Docker Compose (Рекомендуется)

```bash
# Клонирование репозитория
git clone https://github.com/realrentbot/rieltor_bidder.git
cd rieltor_bidder

# Настройка окружения
cp .env.production .env
nano .env  # Отредактируйте конфигурацию

# Запуск приложения
./deploy.sh
```

Приложение будет доступно по адресу: http://localhost:8000

### Локальная установка

```bash
# Создание виртуального окружения
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# Установка зависимостей
pip install -r requirements.txt

# Настройка конфигурации
cp .env.example .env
nano .env

# Тестирование подключения
python main.py test

# Запуск торгового бота
python main.py bidder run --continuous
```

## 📋 Архитектура

### Технический стек
- **Backend:** Python 3.12, FastAPI, SQLite
- **Frontend:** HTML5, CSS3, JavaScript (Vanilla)
- **Authentication:** JWT токены, bcrypt хеширование
- **Deployment:** Docker, Docker Compose, Nginx
- **CI/CD:** GitHub Actions

### Компоненты системы
- **CLI Interface** (`main.py`) - Интерфейс командной строки
- **Web Interface** (`web/`) - Веб-приложение с REST API
- **Smart Bidder** (`bidder.py`) - Алгоритмы умных торгов
- **API Client** (`api.py`) - Интеграция с Rieltor.ua
- **Database** (`database.py`) - Управление данными SQLite

## 💼 Бизнес-логика

### Ценовые зоны Rieltor.ua
- **< 248 UAH:** Стандартное размещение
- **248-647 UAH:** Функция "Быстро" (ставка - 99 UAH)
- **648-746 UAH:** "Птица Premium" (ставка - 499 UAH)
- **747+ UAH:** Комбинированные функции (ставка - 598 UAH)

### Алгоритм умных торгов
1. **Проверка статуса представителя** - Остановка при `representability == 1`
2. **Анализ лидерства** - Сравнение `current_rate >= repr_rate`
3. **Синхронизация данных** - Обновление `current_rate` из API
4. **Расчет конкурентной ставки** - Определение минимальной ставки для лидерства
5. **Применение ценовых зон** - Автоматический расчет дополнительных функций
6. **Защита бюджета** - Проверка против максимального лимита

## 🔧 Конфигурация

### Переменные окружения
```env
# База данных
DATABASE_PATH=data/rieltor.db

# Аутентификация
JWT_SECRET_KEY=your-super-secret-key-here
ACCESS_TOKEN_EXPIRE_HOURS=24

# Торговый бот
BIDDER_INTERVAL=300
MIN_BID_INCREMENT=1
MAX_RETRIES=3

# Логирование
LOG_LEVEL=INFO
LOG_FILE=logs/rieltor.log

# Telegram уведомления (опционально)
TELEGRAM_BOT_TOKEN=your-bot-token
TELEGRAM_CHAT_ID=your-chat-id
```

## 📊 API Endpoints

### REST API
- `GET /api/bidder/status` - Статус системы торгов
- `GET /api/users/{user_id}/ads` - Объявления пользователя
- `POST /api/users/{user_id}/ads` - Добавление объявления
- `PUT /api/ads/{ad_id}/max-bid` - Обновление лимита ставки
- `DELETE /api/ads/{ad_id}` - Удаление объявления

### Аутентификация
- `POST /auth/register` - Регистрация нового пользователя
- `POST /auth/login` - Вход в систему
- `POST /auth/logout` - Выход из системы

## 🛠️ CLI Команды

### Управление пользователями
```bash
python main.py user add --phone "+380501234567" --password "password" --name "Name"
```

### Управление объявлениями
```bash
python main.py ad add --user-id 1 --ad-id 12345 --max-bid 1000
python main.py ad toggle --user-id 1 --ad-id 12345
python main.py ad update-max-bid --user-id 1 --ad-id 12345 --max-bid 2000
python main.py ad delete --user-id 1 --ad-id 12345
python main.py ad list --user-id 1
```

### Торговые операции
```bash
# Одиночный запуск
python main.py bidder run

# Непрерывный режим
python main.py bidder run --continuous --interval 180

# Проверка статуса
python main.py bidder status
python main.py history --limit 50
```

## 🗄️ Структура базы данных

### Таблица `users`
- `id` - уникальный ID пользователя
- `phone` - номер телефона для входа на Rieltor.ua
- `password` - пароль для входа
- `name` - имя пользователя (опционально)

### Таблица `rieltor_ads`  
- `ad_id` - ID объявления на Rieltor.ua
- `user_id` - ID пользователя-владельца
- `max_bid` - максимальная ставка в гривнах
- `automatic_rebid` - включено ли автопереставление
- `current_rate` - текущая ставка (синхронизируется с API)
- `representability` - статус представителя
- `bird_premium`, `quickly` - активные опции

### Таблица `bid_history`
- История всех попыток ставок с результатами и ошибками

## 🔧 Разработка

### Структура проекта

```
rieltor/
├── main.py           # CLI интерфейс
├── auth.py          # Аутентификация на Rieltor.ua  
├── api.py           # API интеграция
├── bidder.py        # Логика автопереставления
├── models.py        # Модели данных
├── database.py      # Работа с SQLite
├── config.py        # Конфигурация
├── requirements.txt # Зависимости
└── README.md        # Документация
```

### Логирование

Все операции логируются в файл `rieltor.log` и консоль. Уровни:
- `INFO` - обычные операции
- `WARNING` - предупреждения  
- `ERROR` - ошибки
- `DEBUG` - отладочная информация

### Расширение функционала

Для добавления новых возможностей:

1. **Новые команды CLI** - добавьте в `main.py`
2. **Новые API методы** - расширьте `api.py`
3. **Изменение логики ставок** - модифицируйте `bidder.py`
4. **Новые модели данных** - добавьте в `models.py` и `database.py`

## 🛠️ Troubleshooting

### Частые проблемы

1. **Ошибка аутентификации** - проверьте правильность логина/пароля
2. **Сетевые ошибки** - проверьте интернет соединение и доступность Rieltor.ua
3. **База данных заблокирована** - убедитесь что не запущено несколько экземпляров
4. **Неактуальные ставки** - система автоматически синхронизирует данные с API
5. **Лишние ставки** - проверьте логи, система должна останавливать ставки при лидерстве
6. **Превышение лимита** - увеличьте max_bid или система автоматически отключится
7. **Групповые ограничения** - система автоматически определяет "group_has_a_promoted_realty"

### Отладка

```bash
# Включить подробные логи
export LOG_LEVEL=DEBUG

# Тест соединения
python main.py test

# Проверить конкретного пользователя
python main.py user list

# Проверить синхронизацию ставок
python main.py ad list --user-id 1

# Обновить лимит ставки
python main.py ad update-max-bid --user-id 1 --ad-id 12345 --max-bid 2000

# Удалить объявление из отслеживания
python main.py ad delete --user-id 1 --ad-id 12345
```

## 📝 Лицензия

Проект создан для автоматизации работы с Rieltor.ua. Используйте в соответствии с правилами сайта.

---

**⚠️ Важно**: Убедитесь что использование автоматизации соответствует правилам Rieltor.ua

## 🔧 Последние улучшения

- ✅ **Умное определение лидерства** - система не делает лишние ставки когда вы уже лидер
- ✅ **Синхронизация в реальном времени** - актуальные ставки загружаются из API
- ✅ **Правильная логика представителя** - точное определение статуса через `representability`
- ✅ **Обнаружение групповых ограничений** - определение `representability = -3` (невозможно стать представителем)
- ✅ **Защита бюджета** - автоматическое отключение при превышении лимитов
- ✅ **Функция удаления** - `ad delete` для безопасного удаления объявлений из отслеживания
- ✅ **Новая команда** - `ad update-max-bid` для обновления лимитов ставок
- ✅ **Улучшенное логирование** - понятные сообщения о причинах действий системы
- ✅ **Исправление веб-интерфейса** - корректное удаление объявлений через веб-панель