import sqlite3
import logging
from pathlib import Path
from typing import List, Optional
from contextlib import contextmanager
from passlib.context import CryptContext

from models import User, RieltorAd
from crypto_utils import password_crypto

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path: str = "rieltor.db"):
        self.db_path = db_path
        self.pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        self.init_db()
    
    def init_db(self):
        """Создание таблиц базы данных"""
        with self.get_connection() as conn:
            conn.executescript('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    phone TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    password_hash TEXT,
                    encrypted_password TEXT,
                    name TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS rieltor_ads (
                    ad_id INTEGER PRIMARY KEY,
                    user_id INTEGER NOT NULL,
                    max_bid INTEGER NOT NULL,
                    automatic_rebid BOOLEAN DEFAULT 1,
                    autoupdate BOOLEAN DEFAULT 0,
                    bird_premium BOOLEAN DEFAULT 0,
                    daily_cost INTEGER DEFAULT 0,
                    representability BOOLEAN DEFAULT 0,
                    quickly BOOLEAN DEFAULT 0,
                    current_rate INTEGER DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                );
                
                CREATE TABLE IF NOT EXISTS bid_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ad_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    old_rate INTEGER,
                    new_rate INTEGER,
                    representability_rate INTEGER,
                    success BOOLEAN,
                    error_message TEXT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (ad_id) REFERENCES rieltor_ads (ad_id),
                    FOREIGN KEY (user_id) REFERENCES users (id)
                );
                
                CREATE TABLE IF NOT EXISTS web_users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    rieltor_user_id INTEGER NOT NULL,
                    is_active BOOLEAN DEFAULT 1,
                    role TEXT DEFAULT 'user',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (rieltor_user_id) REFERENCES users (id)
                );
            ''')
            conn.commit()
            
            # Выполняем миграции для существующих данных
            self._migrate_existing_passwords()
            self._migrate_user_roles()

    @contextmanager
    def get_connection(self):
        """Контекстный менеджер для работы с БД"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    # User operations
    def create_user(self, phone: str, password: str, name: str = None) -> int:
        """Создание нового пользователя с зашифрованным паролем"""
        password_hash = self.pwd_context.hash(password)
        encrypted_password = password_crypto.encrypt_password(password)
        with self.get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO users (phone, password, password_hash, encrypted_password, name) VALUES (?, ?, ?, ?, ?)",
                (phone, password, password_hash, encrypted_password, name)
            )
            conn.commit()
            return cursor.lastrowid

    def _migrate_existing_passwords(self):
        """Миграция существующих паролей в хешированный и зашифрованный формат"""
        with self.get_connection() as conn:
            # Сначала проверяем, есть ли новые колонки
            cursor = conn.execute("PRAGMA table_info(users)")
            columns = [row[1] for row in cursor.fetchall()]
            
            # Добавляем недостающие колонки, если их нет
            if 'password_hash' not in columns:
                conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")
                logger.info("Added password_hash column to users table")
            
            if 'encrypted_password' not in columns:
                conn.execute("ALTER TABLE users ADD COLUMN encrypted_password TEXT") 
                logger.info("Added encrypted_password column to users table")
                
            if 'created_at' not in columns:
                conn.execute("ALTER TABLE users ADD COLUMN created_at DATETIME")
                conn.execute("UPDATE users SET created_at = CURRENT_TIMESTAMP WHERE created_at IS NULL")
                logger.info("Added created_at column to users table")
                
            if 'updated_at' not in columns:
                conn.execute("ALTER TABLE users ADD COLUMN updated_at DATETIME")
                conn.execute("UPDATE users SET updated_at = CURRENT_TIMESTAMP WHERE updated_at IS NULL")
                logger.info("Added updated_at column to users table")
            
            conn.commit()
            
            # Теперь проверяем, есть ли пользователи без хешированных/зашифрованных паролей
            try:
                rows = conn.execute(
                    "SELECT id, password FROM users WHERE password_hash IS NULL OR password_hash = '' OR encrypted_password IS NULL OR encrypted_password = ''"
                ).fetchall()
                
                for row in rows:
                    user_id = row['id']
                    plain_password = row['password']
                    if plain_password:
                        password_hash = self.pwd_context.hash(plain_password)
                        encrypted_password = password_crypto.encrypt_password(plain_password)
                        conn.execute(
                            "UPDATE users SET password_hash = ?, encrypted_password = ? WHERE id = ?",
                            (password_hash, encrypted_password, user_id)
                        )
                        logger.info(f"Migrated password hash and encryption for user {user_id}")
                
                if rows:
                    conn.commit()
                    logger.info(f"Password migration completed for {len(rows)} users")
            except Exception as e:
                logger.error(f"Migration error: {e}")
                # Если миграция не удалась, продолжаем работу

    def _migrate_user_roles(self):
        """Миграция ролей пользователей - добавление роли админа первому пользователю"""
        with self.get_connection() as conn:
            # Проверяем, есть ли колонка role в web_users
            cursor = conn.execute("PRAGMA table_info(web_users)")
            columns = [row[1] for row in cursor.fetchall()]
            
            if 'role' not in columns:
                conn.execute("ALTER TABLE web_users ADD COLUMN role TEXT DEFAULT 'user'")
                logger.info("Added role column to web_users table")
                conn.commit()
            
            # Устанавливаем первого пользователя как admin
            try:
                admin_user = conn.execute("SELECT id FROM web_users ORDER BY id LIMIT 1").fetchone()
                if admin_user:
                    conn.execute("UPDATE web_users SET role = 'admin' WHERE id = ?", (admin_user['id'],))
                    conn.commit()
                    logger.info(f"Set user {admin_user['id']} as admin")
            except Exception as e:
                logger.error(f"Role migration error: {e}")

    def verify_user_password(self, user_id: int, password: str) -> bool:
        """Проверка пароля пользователя"""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT password_hash FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            
            if row and row['password_hash']:
                return self.pwd_context.verify(password, row['password_hash'])
            return False

    def update_user_password(self, user_id: int, new_password: str) -> bool:
        """Обновление пароля пользователя"""
        password_hash = self.pwd_context.hash(new_password)
        encrypted_password = password_crypto.encrypt_password(new_password)
        with self.get_connection() as conn:
            cursor = conn.execute(
                "UPDATE users SET password = ?, password_hash = ?, encrypted_password = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (new_password, password_hash, encrypted_password, user_id)
            )
            conn.commit()
            return cursor.rowcount > 0

    def get_user_plain_password(self, user_id: int) -> Optional[str]:
        """
        Безопасное получение пароля в открытом виде для CLI аутентификации
        
        Args:
            user_id: ID пользователя
            
        Returns:
            Пароль в открытом виде или None если пользователь не найден
        """
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT encrypted_password FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            
            if row and row['encrypted_password']:
                try:
                    return password_crypto.decrypt_password(row['encrypted_password'])
                except Exception as e:
                    logger.error(f"Failed to decrypt password for user {user_id}: {e}")
                    return None
            return None

    def get_user(self, user_id: int) -> Optional[User]:
        """Получение пользователя по ID"""
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if row:
                return User(id=row['id'], phone=row['phone'], 
                           password=row['password'], name=row['name'])
            return None

    def get_all_users(self) -> List[User]:
        """Получение всех пользователей"""
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM users").fetchall()
            return [User(id=row['id'], phone=row['phone'], 
                        password=row['password'], name=row['name']) for row in rows]

    # RieltorAd operations
    def create_ad(self, ad: RieltorAd) -> None:
        """Создание объявления для отслеживания"""
        with self.get_connection() as conn:
            conn.execute('''
                INSERT OR REPLACE INTO rieltor_ads 
                (ad_id, user_id, max_bid, automatic_rebid, autoupdate, 
                 bird_premium, daily_cost, representability, quickly, current_rate)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (ad.ad_id, ad.user_id, ad.max_bid, ad.automatic_rebid,
                  ad.autoupdate, ad.bird_premium, ad.daily_cost, 
                  ad.representability, ad.quickly, ad.current_rate))
            conn.commit()

    def get_ads_for_rebid(self) -> List[RieltorAd]:
        """Получение объявлений с включенным автопереставлением"""
        with self.get_connection() as conn:
            rows = conn.execute('''
                SELECT * FROM rieltor_ads 
                WHERE automatic_rebid = 1
            ''').fetchall()
            
            return [RieltorAd(
                ad_id=row['ad_id'],
                user_id=row['user_id'],
                max_bid=row['max_bid'],
                automatic_rebid=bool(row['automatic_rebid']),
                autoupdate=bool(row['autoupdate']),
                bird_premium=bool(row['bird_premium']),
                daily_cost=row['daily_cost'],
                representability=bool(row['representability']),
                quickly=bool(row['quickly']),
                current_rate=row['current_rate']
            ) for row in rows]

    def get_ads_by_user(self, user_id: int) -> List[RieltorAd]:
        """Получение объявлений пользователя"""
        with self.get_connection() as conn:
            rows = conn.execute('''
                SELECT * FROM rieltor_ads WHERE user_id = ?
            ''', (user_id,)).fetchall()
            
            return [RieltorAd(
                ad_id=row['ad_id'],
                user_id=row['user_id'],
                max_bid=row['max_bid'],
                automatic_rebid=bool(row['automatic_rebid']),
                autoupdate=bool(row['autoupdate']),
                bird_premium=bool(row['bird_premium']),
                daily_cost=row['daily_cost'],
                representability=bool(row['representability']),
                quickly=bool(row['quickly']),
                current_rate=row['current_rate']
            ) for row in rows]

    def turn_off_autorebid(self, user_id: int, ad_id: int):
        """Отключение автопереставления для объявления"""
        with self.get_connection() as conn:
            conn.execute('''
                UPDATE rieltor_ads 
                SET automatic_rebid = 0, updated_at = CURRENT_TIMESTAMP
                WHERE user_id = ? AND ad_id = ?
            ''', (user_id, ad_id))
            conn.commit()
    
    def delete_ad(self, user_id: int, ad_id: int):
        """Полное удаление объявления из отслеживания"""
        with self.get_connection() as conn:
            conn.execute('''
                DELETE FROM rieltor_ads 
                WHERE user_id = ? AND ad_id = ?
            ''', (user_id, ad_id))
            conn.commit()

    def update_ad_rate(self, ad_id: int, new_rate: int):
        """Обновление текущей ставки объявления"""
        with self.get_connection() as conn:
            conn.execute('''
                UPDATE rieltor_ads 
                SET current_rate = ?, updated_at = CURRENT_TIMESTAMP
                WHERE ad_id = ?
            ''', (new_rate, ad_id))
            conn.commit()

    # Bid history operations
    def log_bid_attempt(self, ad_id: int, user_id: int, old_rate: int, 
                       new_rate: int, repr_rate: int, success: bool, error: str = None):
        """Логирование попытки ставки"""
        with self.get_connection() as conn:
            conn.execute('''
                INSERT INTO bid_history 
                (ad_id, user_id, old_rate, new_rate, representability_rate, success, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (ad_id, user_id, old_rate, new_rate, repr_rate, success, error))
            conn.commit()

    def get_bid_history(self, ad_id: int = None, limit: int = 100) -> List[dict]:
        """Получение истории ставок"""
        with self.get_connection() as conn:
            if ad_id:
                rows = conn.execute('''
                    SELECT * FROM bid_history 
                    WHERE ad_id = ?
                    ORDER BY timestamp DESC 
                    LIMIT ?
                ''', (ad_id, limit)).fetchall()
            else:
                rows = conn.execute('''
                    SELECT * FROM bid_history 
                    ORDER BY timestamp DESC 
                    LIMIT ?
                ''', (limit,)).fetchall()
            
            return [dict(row) for row in rows]

    # Web User operations
    def create_web_user(self, email: str, password_hash: str, rieltor_user_id: int) -> int:
        """Создание веб-пользователя"""
        with self.get_connection() as conn:
            cursor = conn.execute('''
                INSERT INTO web_users (email, password_hash, rieltor_user_id)
                VALUES (?, ?, ?)
            ''', (email, password_hash, rieltor_user_id))
            conn.commit()
            return cursor.lastrowid

    def get_web_user_by_email(self, email: str):
        """Получение веб-пользователя по email"""
        with self.get_connection() as conn:
            row = conn.execute('''
                SELECT * FROM web_users WHERE email = ? AND is_active = 1
            ''', (email,)).fetchone()
            
            if row:
                return dict(row)
            return None

    def get_web_user_by_id(self, user_id: int):
        """Получение веб-пользователя по ID"""
        with self.get_connection() as conn:
            row = conn.execute('''
                SELECT wu.*, u.phone, u.name 
                FROM web_users wu
                LEFT JOIN users u ON wu.rieltor_user_id = u.id
                WHERE wu.id = ? AND wu.is_active = 1
            ''', (user_id,)).fetchone()
            
            if row:
                return dict(row)
            return None

    def update_web_user_password(self, user_id: int, password_hash: str) -> bool:
        """Обновление пароля веб-пользователя"""
        with self.get_connection() as conn:
            cursor = conn.execute('''
                UPDATE web_users 
                SET password_hash = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (password_hash, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def deactivate_web_user(self, user_id: int) -> bool:
        """Деактивация веб-пользователя"""
        with self.get_connection() as conn:
            cursor = conn.execute('''
                UPDATE web_users 
                SET is_active = 0, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
            ''', (user_id,))
            conn.commit()
            return cursor.rowcount > 0