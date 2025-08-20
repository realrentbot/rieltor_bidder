# 🚀 Deployment Guide - Rieltor Bidder на Hetzner VPS

## 📋 Содержание
- [Требования](#требования)
- [Подготовка VPS](#подготовка-vps)
- [Деплой приложения](#деплой-приложения)
- [Настройка SSL](#настройка-ssl)
- [Мониторинг](#мониторинг)
- [Обслуживание](#обслуживание)

## 🛠️ Требования

### Система
- **VPS:** Hetzner Cloud (минимум 2GB RAM, 20GB SSD)
- **ОС:** Ubuntu 20.04+ или Debian 11+
- **Docker:** 20.10+
- **Docker Compose:** 2.0+

### Домен (опционально)
- Зарегистрированный домен
- DNS записи, указывающие на IP вашего VPS

## 🖥️ Подготовка VPS

### 1. Подключение к серверу
```bash
ssh root@YOUR_SERVER_IP
```

### 2. Обновление системы
```bash
apt update && apt upgrade -y
```

### 3. Установка Docker
```bash
# Установка Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sh get-docker.sh

# Добавление пользователя в группу docker (если не root)
usermod -aG docker $USER

# Установка Docker Compose
curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose
```

### 4. Настройка файрвола
```bash
ufw allow ssh
ufw allow http
ufw allow https
ufw allow 8000  # временно, для тестирования
ufw --force enable
```

### 5. Создание пользователя для приложения (рекомендуется)
```bash
adduser rieltor
usermod -aG docker rieltor
su - rieltor
```

## 🚀 Деплой приложения

### 1. Клонирование репозитория
```bash
git clone https://github.com/YOUR_USERNAME/rieltor-bidder.git
cd rieltor-bidder
```

### 2. Настройка переменных окружения
```bash
# Копируем шаблон конфигурации
cp .env.production .env

# Генерируем безопасные ключи
echo "JWT_SECRET_KEY=$(openssl rand -base64 32)"
echo "CLI_MASTER_KEY=$(openssl rand -base64 32)"

# Редактируем .env файл
nano .env
```

**Обязательно измените следующие значения:**
```env
JWT_SECRET_KEY=YOUR_GENERATED_JWT_SECRET
CLI_MASTER_KEY=YOUR_GENERATED_CLI_MASTER_KEY
PRODUCTION=true
```

### 3. Запуск деплоя
```bash
./deploy.sh
```

### 4. Проверка работы
```bash
# Проверка статуса контейнеров
docker-compose ps

# Проверка логов
docker-compose logs -f

# Тест API
curl http://localhost:8000/api/bidder/status
```

## 🔐 Настройка SSL (Let's Encrypt)

### 1. Установка Certbot
```bash
apt install certbot python3-certbot-nginx -y
```

### 2. Изменение nginx.conf
Отредактируйте `nginx.conf`:
```nginx
server_name your-domain.com;  # Замените на ваш домен
```

### 3. Получение SSL сертификата
```bash
# Остановите nginx в compose
docker-compose stop nginx

# Получите сертификат
certbot certonly --standalone -d your-domain.com

# Скопируйте сертификаты
mkdir -p ssl
cp /etc/letsencrypt/live/your-domain.com/fullchain.pem ssl/
cp /etc/letsencrypt/live/your-domain.com/privkey.pem ssl/

# Перезапустите nginx
docker-compose up -d nginx
```

### 4. Автообновление сертификатов
```bash
# Добавьте в crontab
crontab -e

# Добавьте строку:
0 2 * * * certbot renew --quiet && docker-compose restart nginx
```

## 📊 Мониторинг

### Полезные команды
```bash
# Статус сервисов
docker-compose ps

# Логи в реальном времени
docker-compose logs -f rieltor-bidder

# Использование ресурсов
docker stats

# Проверка места на диске
df -h
du -sh data/ logs/
```

### Health Check
Приложение автоматически проверяется через:
```bash
curl http://localhost:8000/api/bidder/status
```

### Логирование
Логи сохраняются в:
- `logs/rieltor.log` - логи приложения
- `docker-compose logs` - логи контейнеров

## 🔧 Обслуживание

### Резервное копирование
```bash
# Бэкап базы данных
cp data/rieltor.db backups/rieltor-$(date +%Y%m%d).db

# Бэкап конфигурации
tar -czf config-backup-$(date +%Y%m%d).tar.gz .env docker-compose.yml nginx.conf
```

### Обновление приложения
```bash
# Обновить код из Git
git pull origin main

# Перезапустить приложение
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

### Очистка логов
```bash
# Очистка Docker логов
docker system prune -f

# Ротация логов приложения
logrotate -f /etc/logrotate.d/rieltor-bidder
```

## 🚨 Решение проблем

### Приложение не запускается
```bash
# Проверьте логи
docker-compose logs rieltor-bidder

# Проверьте порты
netstat -tlnp | grep :8000

# Перезапустите
docker-compose restart
```

### База данных повреждена
```bash
# Восстановите из бэкапа
cp backups/rieltor-YYYYMMDD.db data/rieltor.db
docker-compose restart rieltor-bidder
```

### Проблемы с SSL
```bash
# Проверьте сертификаты
openssl x509 -in ssl/fullchain.pem -text -noout

# Обновите сертификаты
certbot renew --force-renewal
```

## 📞 Поддержка

При возникновении проблем:
1. Проверьте логи: `docker-compose logs`
2. Убедитесь в правильности конфигурации
3. Проверьте файрвол и сетевые настройки
4. Создайте issue в GitHub репозитории

---

## 🔗 Полезные ссылки

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [Let's Encrypt](https://letsencrypt.org/)
- [Hetzner Cloud Docs](https://docs.hetzner.com/cloud/)

---

**Автор:** Rieltor Bidder Team  
**Версия:** 1.0.0  
**Обновлено:** 2025