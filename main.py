#!/usr/bin/env python3
"""
Rieltor Bidder - Автоматический переставлятель ставок для Rieltor.ua

Использование:
    python main.py --help
    python main.py user add --phone "+380501234567" --password "mypass" --name "John Doe"
    python main.py ad add --user-id 1 --ad-id 12345 --max-bid 1000
    python main.py bidder run
    python main.py bidder run --continuous --interval 300
"""

import logging
import sys
from pathlib import Path

import click

from config import config
from database import Database
from models import User, RieltorAd
from bidder import RieltorBidder


# Настройка логирования
def setup_logging():
    """Настройка системы логирования"""
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Создаем логгер
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, config.log_level.upper()))
    
    # Добавляем форматтер
    formatter = logging.Formatter(log_format)
    
    # Логирование в консоль
    if config.log_to_console:
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    # Логирование в файл
    if config.log_file:
        file_handler = logging.FileHandler(config.log_file)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)


@click.group()
@click.version_option(version='1.0.0')
def cli():
    """Rieltor Bidder - автоматический переставлятель ставок для Rieltor.ua"""
    setup_logging()


@cli.group()
def user():
    """Управление пользователями"""
    pass


@user.command('add')
@click.option('--phone', required=True, help='Номер телефона для входа на Rieltor.ua')
@click.option('--password', required=True, help='Пароль для входа на Rieltor.ua')
@click.option('--name', help='Имя пользователя (опционально)')
def user_add(phone: str, password: str, name: str = None):
    """Добавление нового пользователя"""
    db = Database()
    
    try:
        user_id = db.create_user(phone, password, name)
        click.echo(f"✓ Пользователь создан с ID: {user_id}")
        click.echo(f"  Телефон: {phone}")
        click.echo(f"  Имя: {name or 'Не указано'}")
    except Exception as e:
        click.echo(f"✗ Ошибка создания пользователя: {e}", err=True)
        sys.exit(1)


@user.command('list')
def user_list():
    """Список всех пользователей"""
    db = Database()
    users = db.get_all_users()
    
    if not users:
        click.echo("Пользователи не найдены")
        return
    
    click.echo(f"Найдено пользователей: {len(users)}")
    click.echo()
    
    for user in users:
        click.echo(f"ID: {user.id}")
        click.echo(f"  Телефон: {user.phone}")
        click.echo(f"  Имя: {user.name or 'Не указано'}")
        
        # Показываем объявления пользователя
        ads = db.get_ads_by_user(user.id)
        click.echo(f"  Объявлений: {len(ads)} (активных: {len([a for a in ads if a.automatic_rebid])})")
        click.echo()


@cli.group()
def ad():
    """Управление объявлениями"""
    pass


@ad.command('add')
@click.option('--user-id', required=True, type=int, help='ID пользователя')
@click.option('--ad-id', required=True, type=int, help='ID объявления на Rieltor.ua')
@click.option('--max-bid', required=True, type=int, help='Максимальная ставка в гривнах')
@click.option('--auto-rebid/--no-auto-rebid', default=True, help='Включить автопереставление')
def ad_add(user_id: int, ad_id: int, max_bid: int, auto_rebid: bool):
    """Добавление объявления для отслеживания"""
    db = Database()
    
    # Проверяем существование пользователя
    user = db.get_user(user_id)
    if not user:
        click.echo(f"✗ Пользователь с ID {user_id} не найден", err=True)
        sys.exit(1)
    
    try:
        rieltor_ad = RieltorAd(
            ad_id=ad_id,
            user_id=user_id,
            max_bid=max_bid,
            automatic_rebid=auto_rebid
        )
        
        db.create_ad(rieltor_ad)
        click.echo(f"✓ Объявление {ad_id} добавлено для пользователя {user_id}")
        click.echo(f"  Максимальная ставка: {max_bid} грн")
        click.echo(f"  Автопереставление: {'Включено' if auto_rebid else 'Отключено'}")
    except Exception as e:
        click.echo(f"✗ Ошибка добавления объявления: {e}", err=True)
        sys.exit(1)


@ad.command('list')
@click.option('--user-id', type=int, help='Показать объявления только этого пользователя')
def ad_list(user_id: int = None):
    """Список объявлений"""
    db = Database()
    
    if user_id:
        ads = db.get_ads_by_user(user_id)
        user = db.get_user(user_id)
        if not user:
            click.echo(f"✗ Пользователь {user_id} не найден", err=True)
            sys.exit(1)
        click.echo(f"Объявления пользователя {user.name or user.phone} (ID: {user_id}):")
    else:
        ads = db.get_ads_for_rebid()  # Показываем только активные
        click.echo("Активные объявления для автопереставления:")
    
    if not ads:
        click.echo("Объявления не найдены")
        return
    
    click.echo(f"Найдено: {len(ads)}")
    click.echo()
    
    for ad in ads:
        user = db.get_user(ad.user_id)
        click.echo(f"ID объявления: {ad.ad_id}")
        click.echo(f"  Пользователь: {user.name or user.phone} (ID: {ad.user_id})")
        click.echo(f"  Макс. ставка: {ad.max_bid} грн")
        click.echo(f"  Текущая ставка: {ad.current_rate} грн")
        click.echo(f"  Автопереставление: {'✓' if ad.automatic_rebid else '✗'}")
        click.echo()


@ad.command('toggle')
@click.option('--user-id', required=True, type=int, help='ID пользователя')
@click.option('--ad-id', required=True, type=int, help='ID объявления')
def ad_toggle(user_id: int, ad_id: int):
    """Включить/выключить автопереставление для объявления"""
    db = Database()
    
    ads = db.get_ads_by_user(user_id)
    ad = next((a for a in ads if a.ad_id == ad_id), None)
    
    if not ad:
        click.echo(f"✗ Объявление {ad_id} не найдено для пользователя {user_id}", err=True)
        sys.exit(1)
    
    if ad.automatic_rebid:
        db.turn_off_autorebid(user_id, ad_id)
        click.echo(f"✓ Автопереставление для объявления {ad_id} отключено")
    else:
        # Включаем автопереставление (обновляем запись)
        ad.automatic_rebid = True
        db.create_ad(ad)
        click.echo(f"✓ Автопереставление для объявления {ad_id} включено")


@ad.command('update-max-bid')
@click.option('--user-id', required=True, type=int, help='ID пользователя')
@click.option('--ad-id', required=True, type=int, help='ID объявления')
@click.option('--max-bid', required=True, type=int, help='Новая максимальная ставка')
def ad_update_max_bid(user_id: int, ad_id: int, max_bid: int):
    """Обновить максимальную ставку для объявления"""
    db = Database()
    
    ads = db.get_ads_by_user(user_id)
    ad = next((a for a in ads if a.ad_id == ad_id), None)
    
    if not ad:
        click.echo(f"✗ Объявление {ad_id} не найдено для пользователя {user_id}", err=True)
        sys.exit(1)
    
    old_max_bid = ad.max_bid
    ad.max_bid = max_bid
    db.create_ad(ad)
    
    click.echo(f"✓ Максимальная ставка для объявления {ad_id} обновлена: {old_max_bid} → {max_bid} грн")


@ad.command('delete')
@click.option('--user-id', required=True, type=int, help='ID пользователя')
@click.option('--ad-id', required=True, type=int, help='ID объявления')
@click.confirmation_option(prompt='Вы уверены что хотите удалить объявление из отслеживания?')
def ad_delete(user_id: int, ad_id: int):
    """Удалить объявление из отслеживания"""
    db = Database()
    
    ads = db.get_ads_by_user(user_id)
    ad = next((a for a in ads if a.ad_id == ad_id), None)
    
    if not ad:
        click.echo(f"✗ Объявление {ad_id} не найдено для пользователя {user_id}", err=True)
        sys.exit(1)
    
    db.delete_ad(user_id, ad_id)
    click.echo(f"✓ Объявление {ad_id} удалено из отслеживания")


@cli.group()
def bidder():
    """Управление автопереставлятелем"""
    pass


@bidder.command('run')
@click.option('--continuous', is_flag=True, help='Запуск в непрерывном режиме')
@click.option('--interval', type=int, default=None, help='Интервал между циклами (сек)')
def bidder_run(continuous: bool, interval: int):
    """Запуск переставлятеля ставок"""
    db = Database()
    rieltor_bidder = RieltorBidder(db)
    
    if continuous:
        click.echo("🚀 Запуск в непрерывном режиме...")
        click.echo(f"   Интервал: {interval or config.bidder_interval} секунд")
        click.echo("   Для остановки нажмите Ctrl+C")
        try:
            rieltor_bidder.run_continuous(interval)
        except KeyboardInterrupt:
            click.echo("\n⏹️  Переставлятель остановлен пользователем")
    else:
        click.echo("🎯 Запуск одного цикла переставления...")
        stats = rieltor_bidder.run_single_cycle()
        
        click.echo("\n📊 Результаты:")
        click.echo(f"   Всего объявлений: {stats['total_ads']}")
        click.echo(f"   Обработано: {stats['processed']}")
        click.echo(f"   Пользователей: {stats['users_processed']}")
        click.echo(f"   Ошибок: {stats['errors']}")


@bidder.command('status')
def bidder_status():
    """Статус переставлятеля"""
    db = Database()
    rieltor_bidder = RieltorBidder(db)
    
    stats = rieltor_bidder.get_stats()
    
    click.echo("📈 Статус Rieltor Bidder:")
    click.echo(f"   Активных объявлений: {stats['active_ads']}")
    click.echo(f"   Всего пользователей: {stats['total_users']}")
    click.echo(f"   Успешных ставок (недавно): {stats['recent_bids']}")
    click.echo(f"   Ошибок (недавно): {stats['recent_errors']}")


@cli.command('test')
def test_connection():
    """Тест соединения с Rieltor.ua"""
    from auth import RieltorAuth
    
    db = Database()
    auth = RieltorAuth(db)
    if auth.test_connection():
        click.echo("✓ Соединение с Rieltor.ua работает")
    else:
        click.echo("✗ Не удается подключиться к Rieltor.ua", err=True)
        sys.exit(1)


@cli.command('history')
@click.option('--ad-id', type=int, help='Показать историю для конкретного объявления')
@click.option('--limit', type=int, default=20, help='Количество записей')
def show_history(ad_id: int, limit: int):
    """Показать историю ставок"""
    db = Database()
    
    history = db.get_bid_history(ad_id, limit)
    
    if not history:
        click.echo("История ставок пуста")
        return
    
    click.echo(f"📋 История ставок (последние {len(history)} записей):")
    click.echo()
    
    for record in history:
        status = "✓" if record['success'] else "✗"
        click.echo(f"{status} {record['timestamp']}")
        click.echo(f"   Объявление: {record['ad_id']}, Пользователь: {record['user_id']}")
        click.echo(f"   Ставка: {record['old_rate']} → {record['new_rate']} (представник: {record['representability_rate']})")
        if record['error_message']:
            click.echo(f"   Ошибка: {record['error_message']}")
        click.echo()


@cli.command('web')
@click.option('--host', default='127.0.0.1', help='Host для привязки')
@click.option('--port', default=8000, type=int, help='Порт для привязки')  
@click.option('--reload', is_flag=True, help='Автоперезагрузка при изменениях')
def run_web(host: str, port: int, reload: bool):
    """Запуск веб-интерфейса"""
    try:
        import uvicorn
        click.echo(f"🌐 Запуск веб-сервера на http://{host}:{port}")
        click.echo("   Для остановки нажмите Ctrl+C")
        uvicorn.run(
            "web.app:app",
            host=host,
            port=port,
            reload=reload,
            log_level="info"
        )
    except ImportError:
        click.echo("❌ Ошибка: не установлены веб-зависимости", err=True)
        click.echo("Установите: pip install fastapi uvicorn[standard] jinja2", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Ошибка запуска веб-сервера: {e}", err=True)
        sys.exit(1)


if __name__ == '__main__':
    cli()