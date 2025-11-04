import os
from dotenv import load_dotenv

load_dotenv()

# Токен Telegram бота
BOT_TOKEN = os.getenv('BOT_TOKEN', '')

# Направления
DIRECTIONS = {
    '09.03.03': 'svod_09_03_03.xlsx',
    '09.04.03': 'svod_09_04_03.xlsx',
    '09.03.02': 'svod_09_03_02.xlsx',
    '09.04.02': 'svod_09_04_02.xlsx',
    '38.04.05': 'svod_38_04_05.xlsx'
}

# Имена листов
SHEET_RP = 'ПроверкаРП'
SHEET_OM = 'ПроверкаОМ'

# Диапазоны вопросов
RP_QUESTIONS_RANGE = 'A3:AD3'  # 3 строка
OM_QUESTIONS_RANGE = 'A2:S2'   # 2 строка

# Лог файл
LOG_FILE = 'activity.log'

