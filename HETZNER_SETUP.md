# 🚀 Быстрая настройка на Hetzner VPS

## 1. Создание VPS на Hetzner Cloud

1. Перейдите на https://console.hetzner.cloud/
2. Создайте новый проект или выберите существующий
3. Нажмите "Add Server"
4. Выберите:
   - **Location:** Ближайший к вам регион (например, Nuremberg)
   - **Image:** Ubuntu 22.04
   - **Type:** CX21 (2 vCPU, 4 GB RAM, 40 GB SSD) - минимум для стабильной работы
   - **SSH Key:** Добавьте ваш публичный SSH ключ
5. Нажмите "Create & Buy now"

## 2. Первоначальная настройка сервера

```bash
# Подключение к серверу
ssh root@YOUR_SERVER_IP

# Обновление системы
apt update && apt upgrade -y

# Установка базовых пакетов
apt install -y curl wget git htop nano ufw

# Настройка файрвола
ufw allow ssh
ufw allow http
ufw allow https
ufw allow 8000  # для тестирования
ufw --force enable
```

## 3. Установка Docker

```bash
# Установка Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Установка Docker Compose
curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose

# Проверка установки
docker --version
docker-compose --version
```

## 4. Деплой приложения

```bash
# Клонирование репозитория
git clone https://github.com/realrentbot/rieltor_bidder.git
cd rieltor_bidder

# Настройка окружения
cp .env.production .env

# Генерация безопасных ключей
echo "JWT_SECRET_KEY=$(openssl rand -base64 32)"
echo "CLI_MASTER_KEY=$(openssl rand -base64 32)"

# Отредактируйте .env файл с сгенерированными ключами
nano .env

# Запуск деплоя
chmod +x deploy.sh
./deploy.sh
```

## 5. Проверка работы

```bash
# Проверка статуса контейнеров
docker-compose ps

# Проверка логов
docker-compose logs -f

# Тест API
curl http://localhost:8000/api/bidder/status

# Просмотр внешнего IP
curl ifconfig.me
```

Приложение будет доступно по адресу: `http://YOUR_SERVER_IP:8000`

## 6. Настройка GitHub Actions (опционально)

Для автоматического деплоя при push в main:

1. В настройках GitHub репозитория перейдите в **Settings > Secrets and variables > Actions**
2. Добавьте секреты:
   - `SSH_PRIVATE_KEY` - ваш приватный SSH ключ
   - `SERVER_HOST` - IP адрес вашего сервера
   - `SERVER_USER` - имя пользователя (обычно `root`)

## 7. Настройка домена и SSL (опционально)

```bash
# Установка Certbot
apt install certbot python3-certbot-nginx -y

# Получение SSL сертификата
certbot certonly --standalone -d your-domain.com

# Обновление nginx.conf с доменом
nano nginx.conf

# Перезапуск с SSL
docker-compose restart nginx
```

## 🔧 Полезные команды

```bash
# Просмотр логов
docker-compose logs -f rieltor-bidder

# Перезапуск приложения
docker-compose restart rieltor-bidder

# Обновление кода
git pull origin main
docker-compose down
docker-compose build --no-cache  
docker-compose up -d

# Мониторинг ресурсов
docker stats
htop

# Резервное копирование базы данных
cp data/rieltor.db /root/backups/rieltor-$(date +%Y%m%d).db
```

## ⚡ Быстрый старт одной командой

```bash
# Полная установка одной командой (после создания VPS)
curl -fsSL https://raw.githubusercontent.com/realrentbot/rieltor_bidder/main/scripts/quick-install.sh | bash
```

---

**Время установки:** ~10-15 минут  
**Стоимость VPS:** от €4.51/месяц на Hetzner Cloud