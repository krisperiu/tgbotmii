import os
from datetime import datetime
from typing import Optional
import config


def log_activity(user_fio: str, direction: str, discipline: str, filename: str = None):
    """Логирование активности пользователя бота
    Формат: дата, время, код измененного файла, дисциплина, ФИО изменившего
    """
    os.makedirs('logs', exist_ok=True)
    log_file = os.path.join('logs', config.LOG_FILE)
    
    now = datetime.now()
    date = now.strftime('%Y-%m-%d')
    time = now.strftime('%H:%M:%S')
    
    if filename is None:
        filename = config.DIRECTIONS.get(direction, '')
    
    log_entry = f"{date} | {time} | {filename} | {discipline} | {user_fio}\n"
    
    with open(log_file, 'a', encoding='utf-8') as f:
        f.write(log_entry)

