import json
import os
from typing import Dict, Optional

DB_FILE = 'users_db.json'


def init_db():
    """Инициализация базы данных пользователей"""
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump({'users': {}, 'admins': []}, f, ensure_ascii=False, indent=2)


def load_db() -> Dict:
    """Загрузка базы данных"""
    init_db()
    with open(DB_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_db(data: Dict):
    """Сохранение базы данных"""
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def is_admin(user_id: int) -> bool:
    """Проверка, является ли пользователь админом"""
    db = load_db()
    return user_id in db['admins']


def add_admin(user_id: int, admin_user_id: int) -> bool:
    """Добавление нового админа (только существующим админом)"""
    if not is_admin(admin_user_id):
        return False
    
    db = load_db()
    if user_id not in db['admins']:
        db['admins'].append(user_id)
        save_db(db)
    return True


def get_user_info(user_id: int) -> Optional[Dict]:
    """Получение информации о пользователе"""
    db = load_db()
    return db['users'].get(str(user_id))


def save_user_info(user_id: int, fio: str):
    """Сохранение информации о пользователе"""
    db = load_db()
    db['users'][str(user_id)] = {'fio': fio, 'user_id': user_id}
    save_db(db)

