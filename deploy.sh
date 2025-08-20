#!/bin/bash

# Скрипт для деплоя Rieltor Bidder на Hetzner VPS

set -e  # Выход при любой ошибке

# Цвета для вывода
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Функция для вывода цветных сообщений
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Проверка, что мы находимся в правильной директории
if [ ! -f "docker-compose.yml" ]; then
    log_error "docker-compose.yml не найден. Убедитесь, что вы находитесь в корневой директории проекта."
    exit 1
fi

log_info "Начинаем деплой Rieltor Bidder..."

# Проверяем наличие .env файла
if [ ! -f ".env" ]; then
    if [ -f ".env.production" ]; then
        log_warning "Файл .env не найден. Копируем .env.production как .env"
        cp .env.production .env
        log_warning "ВНИМАНИЕ: Отредактируйте .env файл с правильными значениями ключей!"
        echo
        echo "Выполните следующие команды для генерации безопасных ключей:"
        echo "JWT_SECRET_KEY: openssl rand -base64 32"
        echo "CLI_MASTER_KEY: openssl rand -base64 32"
        echo
        read -p "Нажмите Enter после редактирования .env файла..."
    else
        log_error "Ни .env, ни .env.production файлы не найдены!"
        exit 1
    fi
fi

# Создаем необходимые директории
log_info "Создаем директории для данных и логов..."
mkdir -p data logs ssl

# Устанавливаем правильные права доступа
chmod 755 data logs
chmod 600 .env 2>/dev/null || true

# Проверяем, что Docker и Docker Compose установлены
if ! command -v docker &> /dev/null; then
    log_error "Docker не установлен. Установите Docker перед продолжением."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    log_error "Docker Compose не установлен. Установите Docker Compose перед продолжением."
    exit 1
fi

# Останавливаем существующие контейнеры
log_info "Останавливаем существующие контейнеры..."
docker-compose down || true

# Собираем новый образ
log_info "Собираем Docker образ..."
docker-compose build --no-cache

# Запускаем сервисы
log_info "Запускаем сервисы..."
docker-compose up -d

# Ждем запуска приложения
log_info "Ждем запуска приложения..."
sleep 10

# Проверяем статус
log_info "Проверяем статус сервисов..."
docker-compose ps

# Проверяем health check
log_info "Проверяем работоспособность приложения..."
if curl -f -s http://localhost:8000/api/bidder/status > /dev/null; then
    log_success "Приложение успешно запущено!"
else
    log_warning "Приложение может быть еще не готово. Проверьте логи: docker-compose logs"
fi

# Показываем логи
log_info "Последние логи приложения:"
docker-compose logs --tail=20 rieltor-bidder

echo
log_success "Деплой завершен!"
echo
echo "Полезные команды:"
echo "- Просмотр логов: docker-compose logs -f"
echo "- Перезапуск: docker-compose restart"
echo "- Остановка: docker-compose down"
echo "- Обновление: git pull && ./deploy.sh"
echo
echo "Приложение доступно по адресу: http://$(curl -s ifconfig.me):8000"
echo
log_warning "Не забудьте настроить SSL сертификаты для продакшн использования!"

# Показываем статус в конце
echo
log_info "Статус сервисов:"
docker-compose ps