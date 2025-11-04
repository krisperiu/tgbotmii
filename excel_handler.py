import os
from datetime import datetime
from typing import List, Optional, Tuple
from openpyxl import load_workbook, Workbook
from openpyxl.utils import get_column_letter
import config


def get_or_create_file(direction: str) -> str:
    """Получение или создание файла для направления"""
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        raise ValueError(f"Неизвестное направление: {direction}")
    
    filepath = os.path.join('data', filename)
    os.makedirs('data', exist_ok=True)
    
    # Проверяем, есть ли пример файла в корне
    example_path = filename
    if os.path.exists(example_path) and not os.path.exists(filepath):
        # Копируем пример файла
        import shutil
        shutil.copy(example_path, filepath)
        return filepath
    
    if not os.path.exists(filepath):
        # Создаем новый файл с двумя листами
        wb = Workbook()
        wb.remove(wb.active)  # Удаляем дефолтный лист
        
        # Создаем лист ПроверкаРП
        ws_rp = wb.create_sheet(config.SHEET_RP)
        # Добавляем заголовки в 3 строку: ФИО проверяющего(1), Дисциплина(2), ФИО преподавателя(3), Дата(4), Время(5)
        ws_rp.cell(row=3, column=1, value='ФИО проверяющего')
        ws_rp.cell(row=3, column=2, value='Дисциплина')
        ws_rp.cell(row=3, column=3, value='ФИО преподавателя')
        ws_rp.cell(row=3, column=4, value='Дата')
        ws_rp.cell(row=3, column=5, value='Время')
        
        # Создаем лист ПроверкаОМ
        ws_om = wb.create_sheet(config.SHEET_OM)
        # Добавляем заголовки во 2 строку: ФИО проверяющего(1), Дисциплина(2), ФИО преподавателя(3), Дата(4), Время(5)
        ws_om.cell(row=2, column=1, value='ФИО проверяющего')
        ws_om.cell(row=2, column=2, value='Дисциплина')
        ws_om.cell(row=2, column=3, value='ФИО преподавателя')
        ws_om.cell(row=2, column=4, value='Дата')
        ws_om.cell(row=2, column=5, value='Время')
        
        wb.save(filepath)
    
    return filepath


def get_questions(direction: str, sheet_name: str) -> List[str]:
    """Получение списка вопросов из указанного листа"""
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        return []
    
    filepath = os.path.join('data', filename)
    # Проверяем также пример файла в корне
    example_path = filename
    if not os.path.exists(filepath) and os.path.exists(example_path):
        filepath = example_path
    
    if not os.path.exists(filepath):
        return []
    
    wb = load_workbook(filepath)
    
    # Убеждаемся, что лист существует
    ensure_sheet_exists(wb, sheet_name, filepath)
    
    ws = wb[sheet_name]
    
    questions = []
    if sheet_name == config.SHEET_RP:
        # Вопросы в 3 строке, порядок столбцов: ФИО проверяющего(1), Дисциплина(2), ФИО преподавателя(3), Дата(4), Время(5), вопросы(6+)
        question_row = 3
        # Столбцы начинаются с 6 (после ФИО проверяющего=1, Дисциплина=2, ФИО преподавателя=3, Дата=4, Время=5)
        # Читаем все столбцы до max_column включительно
        for col in range(6, ws.max_column + 1):
            cell_value = ws.cell(row=question_row, column=col).value
            if cell_value:
                questions.append(str(cell_value).strip())
    elif sheet_name == config.SHEET_OM:
        # Вопросы во 2 строке, порядок столбцов: ФИО проверяющего(1), Дисциплина(2), ФИО преподавателя(3), Дата(4), Время(5), вопросы(6+)
        question_row = 2
        # Столбцы начинаются с 6 (после ФИО проверяющего=1, Дисциплина=2, ФИО преподавателя=3, Дата=4, Время=5)
        # Читаем все столбцы до max_column включительно
        for col in range(6, ws.max_column + 1):
            cell_value = ws.cell(row=question_row, column=col).value
            if cell_value:
                questions.append(str(cell_value).strip())
    
    wb.close()
    return questions


def levenshtein_distance(s1: str, s2: str) -> int:
    """Вычисляет расстояние Левенштейна между двумя строками"""
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    
    if len(s2) == 0:
        return len(s1)
    
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    
    return previous_row[-1]


def similarity_score(s1: str, s2: str) -> float:
    """Вычисляет коэффициент схожести между двумя строками (0-1)
    Улучшенный алгоритм для работы с опечатками в длинных названиях
    """
    if not s1 or not s2:
        return 0.0
    
    s1_lower = s1.lower().strip()
    s2_lower = s2.lower().strip()
    
    # Точное совпадение
    if s1_lower == s2_lower:
        return 1.0
    
    # Проверка по словам (для длинных названий)
    s1_words = set(s1_lower.split())
    s2_words = set(s2_lower.split())
    
    if s1_words and s2_words:
        # Вычисляем пересечение слов
        common_words = s1_words.intersection(s2_words)
        word_similarity = len(common_words) / max(len(s1_words), len(s2_words))
        
        # Если много общих слов, повышаем оценку
        if word_similarity > 0.5:
            base_score = word_similarity * 0.7  # Базовая оценка от слов
    
    # Расстояние Левенштейна
    distance = levenshtein_distance(s1_lower, s2_lower)
    max_len = max(len(s1_lower), len(s2_lower))
    levenshtein_score = 1.0 - (distance / max_len) if max_len > 0 else 0.0
    
    # Комбинированная оценка
    if s1_words and s2_words:
        common_words = s1_words.intersection(s2_words)
        if common_words:
            word_similarity = len(common_words) / max(len(s1_words), len(s2_words))
            # Комбинируем оценку Левенштейна и схожесть по словам
            combined_score = (levenshtein_score * 0.6) + (word_similarity * 0.4)
            return max(levenshtein_score, combined_score)
    
    return levenshtein_score


def find_similar_discipline(direction: str, sheet_name: str, discipline: str) -> List[Tuple[int, str]]:
    """Поиск похожих дисциплин (с возможными опечатками)"""
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        return []
    
    filepath = os.path.join('data', filename)
    # Проверяем также пример файла в корне
    example_path = filename
    if not os.path.exists(filepath) and os.path.exists(example_path):
        filepath = example_path
    
    if not os.path.exists(filepath):
        return []
    
    wb = load_workbook(filepath)
    
    # Убеждаемся, что лист существует
    ensure_sheet_exists(wb, sheet_name, filepath)
    
    ws = wb[sheet_name]
    
    similar = []
    discipline_lower = discipline.lower().strip()
    
    # Ищем дисциплины в столбце 2 (Дисциплина) - столбец 1 теперь ФИО проверяющего
    start_row = 4 if sheet_name == config.SHEET_RP else 3
    for row in range(start_row, ws.max_row + 1):
        cell_value = ws.cell(row=row, column=2).value
        if cell_value:
            cell_str = str(cell_value).strip()
            cell_str_lower = cell_str.lower()
            
            # Проверяем несколько критериев схожести
            is_similar = False
            score = 0.0
            
            # 1. Точное совпадение (игнорируя регистр)
            if discipline_lower == cell_str_lower:
                is_similar = True
                score = 1.0
            # 2. Одна строка содержится в другой
            elif discipline_lower in cell_str_lower or cell_str_lower in discipline_lower:
                is_similar = True
                score = 0.8
            # 3. Проверяем коэффициент схожести (для опечаток)
            else:
                score = similarity_score(discipline_lower, cell_str_lower)
                # Для длинных названий используем более низкий порог (0.4)
                # Для коротких - 0.5
                min_len = min(len(discipline_lower), len(cell_str_lower))
                threshold = 0.4 if min_len > 15 else 0.5
                
                if score > threshold:
                    is_similar = True
            
            if is_similar:
                similar.append((row, cell_str, score))
    
    wb.close()
    
    # Сортируем по коэффициенту схожести (от большего к меньшему)
    similar.sort(key=lambda x: x[2], reverse=True)
    
    # Возвращаем только (row, name), без score
    return [(row, name) for row, name, score in similar]


def ensure_sheet_exists(wb, sheet_name: str, filepath: str = None):
    """Проверка и создание листа, если его нет"""
    sheet_created = False
    if sheet_name not in wb.sheetnames:
        ws = wb.create_sheet(sheet_name)
        sheet_created = True
        if sheet_name == config.SHEET_RP:
            # Заголовки в 3 строке для РП: ФИО проверяющего(1), Дисциплина(2), ФИО преподавателя(3), Дата(4), Время(5)
            ws.cell(row=3, column=1, value='ФИО проверяющего')
            ws.cell(row=3, column=2, value='Дисциплина')
            ws.cell(row=3, column=3, value='ФИО преподавателя')
            ws.cell(row=3, column=4, value='Дата')
            ws.cell(row=3, column=5, value='Время')
        elif sheet_name == config.SHEET_OM:
            # Заголовки во 2 строке для ОМ: ФИО проверяющего(1), Дисциплина(2), ФИО преподавателя(3), Дата(4), Время(5)
            ws.cell(row=2, column=1, value='ФИО проверяющего')
            ws.cell(row=2, column=2, value='Дисциплина')
            ws.cell(row=2, column=3, value='ФИО преподавателя')
            ws.cell(row=2, column=4, value='Дата')
            ws.cell(row=2, column=5, value='Время')
        # Сохраняем если указан путь
        if filepath:
            wb.save(filepath)
    return sheet_created


def add_new_discipline(direction: str, sheet_name: str, discipline: str, teacher_fio: str, checker_fio: str = None) -> int:
    """Добавление новой дисциплины в файл
    checker_fio - ФИО проверяющего (кто заполняет), если не указано, нужно заполнить отдельно
    """
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        raise ValueError(f"Неизвестное направление: {direction}")
    
    filepath = get_or_create_file(direction)
    wb = load_workbook(filepath)
    
    # Убеждаемся, что лист существует
    ensure_sheet_exists(wb, sheet_name, filepath)
    
    ws = wb[sheet_name]
    
    # Определяем стартовую строку
    start_row = 4 if sheet_name == config.SHEET_RP else 3
    new_row = ws.max_row + 1 if ws.max_row >= start_row else start_row
    
    # Заполняем в порядке: ФИО проверяющего(1), Дисциплина(2), ФИО преподавателя(3), Дата(4), Время(5)
    now = datetime.now()
    if checker_fio:
        ws.cell(row=new_row, column=1, value=checker_fio)  # ФИО проверяющего
    ws.cell(row=new_row, column=2, value=discipline)  # Дисциплина
    ws.cell(row=new_row, column=3, value=teacher_fio)  # ФИО преподавателя
    ws.cell(row=new_row, column=4, value=now.strftime('%d.%m.%Y'))  # Дата
    ws.cell(row=new_row, column=5, value=now.strftime('%H:%M'))  # Время
    
    wb.save(filepath)
    wb.close()
    
    return new_row


def update_discipline_row(direction: str, sheet_name: str, row: int, checker_fio: str = None):
    """Обновление даты и времени для существующей строки
    checker_fio - ФИО проверяющего, если указано, обновляется тоже
    """
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        raise ValueError(f"Неизвестное направление: {direction}")
    
    filepath = os.path.join('data', filename)
    wb = load_workbook(filepath)
    
    # Убеждаемся, что лист существует
    ensure_sheet_exists(wb, sheet_name, filepath)
    
    ws = wb[sheet_name]
    
    # Обновляем ФИО проверяющего(1), если указано
    if checker_fio:
        ws.cell(row=row, column=1, value=checker_fio)  # ФИО проверяющего
    
    # Обновляем Дата(4) и Время(5)
    now = datetime.now()
    ws.cell(row=row, column=4, value=now.strftime('%d.%m.%Y'))  # Дата
    ws.cell(row=row, column=5, value=now.strftime('%H:%M'))  # Время
    
    wb.save(filepath)
    wb.close()


def save_answer(direction: str, sheet_name: str, row: int, question_index: int, answer: str):
    """Сохранение ответа на вопрос"""
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        raise ValueError(f"Неизвестное направление: {direction}")
    
    filepath = os.path.join('data', filename)
    wb = load_workbook(filepath)
    
    # Убеждаемся, что лист существует
    ensure_sheet_exists(wb, sheet_name, filepath)
    
    ws = wb[sheet_name]
    
    # Столбец для ответа (6 + question_index, т.к. первые 5 - ФИО проверяющего, Дисциплина, ФИО преподавателя, Дата, Время)
    col = 6 + question_index
    ws.cell(row=row, column=col, value=answer)
    
    wb.save(filepath)
    wb.close()


def get_blocks(direction: str, sheet_name: str) -> List[Tuple[str, int, int]]:
    """Получение списка блоков из строки 2 (только для ПроверкаРП)
    Возвращает список кортежей: (название_блока, начальный_столбец, конечный_столбец)
    """
    if sheet_name != config.SHEET_RP:
        return []
    
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        return []
    
    filepath = os.path.join('data', filename)
    example_path = filename
    if not os.path.exists(filepath) and os.path.exists(example_path):
        filepath = example_path
    
    if not os.path.exists(filepath):
        return []
    
    wb = load_workbook(filepath)
    
    # Убеждаемся, что лист существует
    ensure_sheet_exists(wb, sheet_name, filepath)
    
    ws = wb[sheet_name]
    
    blocks = []
    block_row = 2  # Блоки находятся во 2 строке
    last_block = None
    start_col = None
    
    # Столбцы начинаются с 6 (после ФИО проверяющего=1, Дисциплина=2, ФИО преподавателя=3, Дата=4, Время=5)
    # Найдем максимальный столбец с вопросами в строке 3
    max_col = 6
    question_row = 3
    for col in range(6, ws.max_column + 1):
        if ws.cell(row=question_row, column=col).value:
            max_col = col
    
    for col in range(6, max_col + 1):
        cell_value = ws.cell(row=block_row, column=col).value
        current_block = str(cell_value).strip() if cell_value else None
        
        # Если текущая ячейка содержит блок, это начало нового блока
        if current_block:
            # Если был предыдущий блок, сохраняем его до текущего столбца - 1
            if last_block and start_col is not None:
                blocks.append((last_block, start_col, col - 1))
            last_block = current_block
            start_col = col
        # Если текущей ячейки нет, но есть последний блок - продолжаем его
        elif last_block and start_col is not None:
            # Продолжаем текущий блок (пустая ячейка между блоками считается частью предыдущего)
            continue
    
    # Сохраняем последний блок до максимального столбца с вопросами
    if last_block and start_col is not None:
        blocks.append((last_block, start_col, max_col))
    
    wb.close()
    return blocks


def get_block_questions(direction: str, sheet_name: str, block_name: str) -> List[Tuple[str, int]]:
    """Получение вопросов конкретного блока
    Возвращает список кортежей: (вопрос, индекс_в_общем_списке)
    """
    if sheet_name != config.SHEET_RP:
        return []
    
    blocks = get_blocks(direction, sheet_name)
    
    # Находим нужный блок
    target_block = None
    for block_info in blocks:
        if block_info[0] == block_name:
            target_block = block_info
            break
    
    if not target_block:
        return []
    
    block_name, start_col, end_col = target_block
    
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        return []
    
    filepath = os.path.join('data', filename)
    example_path = filename
    if not os.path.exists(filepath) and os.path.exists(example_path):
        filepath = example_path
    
    if not os.path.exists(filepath):
        return []
    
    wb = load_workbook(filepath)
    
    # Убеждаемся, что лист существует
    ensure_sheet_exists(wb, sheet_name, filepath)
    
    ws = wb[sheet_name]
    
    questions = []
    question_row = 3  # Вопросы находятся в 3 строке
    
    # Получаем вопросы из диапазона столбцов блока
    for col in range(start_col, end_col + 1):
        cell_value = ws.cell(row=question_row, column=col).value
        if cell_value:
            # Индекс в общем списке (col - 6, т.к. столбцы начинаются с 6)
            question_index = col - 6
            questions.append((str(cell_value).strip(), question_index))
    
    wb.close()
    return questions


def get_questions_with_blocks(direction: str, sheet_name: str) -> List[Tuple[str, int, Optional[str]]]:
    """Получение всех вопросов с указанием блоков
    Возвращает список кортежей: (вопрос, индекс_в_общем_списке, название_блока или None)
    Для ПроверкаРП - с блоками, для ОМ - без блоков (None)
    """
    if sheet_name == config.SHEET_RP:
        # Получаем блоки
        blocks = get_blocks(direction, sheet_name)
        
        if not blocks:
            # Если блоков нет, используем обычную функцию
            questions = get_questions(direction, sheet_name)
            return [(q, i, None) for i, q in enumerate(questions)]
        
        filename = config.DIRECTIONS.get(direction)
        if not filename:
            return []
        
        filepath = os.path.join('data', filename)
        example_path = filename
        if not os.path.exists(filepath) and os.path.exists(example_path):
            filepath = example_path
        
        if not os.path.exists(filepath):
            return []
        
        wb = load_workbook(filepath)
        ensure_sheet_exists(wb, sheet_name, filepath)
        ws = wb[sheet_name]
        
        questions_with_blocks = []
        question_row = 3
        
        # Создаем словарь: столбец -> блок
        col_to_block = {}
        for block_name, start_col, end_col in blocks:
            for col in range(start_col, end_col + 1):
                col_to_block[col] = block_name
        
        # Получаем все вопросы с указанием блока
        # Находим максимальный столбец с вопросами
        max_col = 6
        for col in range(6, ws.max_column + 1):
            if ws.cell(row=question_row, column=col).value:
                max_col = col
        
        current_block = None
        for col in range(6, max_col + 1):
            cell_value = ws.cell(row=question_row, column=col).value
            if cell_value:
                question_index = col - 6
                block_name = col_to_block.get(col, None)
                
                # Если блок изменился, используем новый блок
                if block_name:
                    current_block = block_name
                
                questions_with_blocks.append((str(cell_value).strip(), question_index, current_block))
        
        wb.close()
        return questions_with_blocks
    else:
        # Для ОМ просто возвращаем вопросы без блоков
        questions = get_questions(direction, sheet_name)
        return [(q, i, None) for i, q in enumerate(questions)]


def get_filled_blocks(direction: str, sheet_name: str, row: int) -> List[str]:
    """Получение списка уже заполненных блоков для указанной строки"""
    if sheet_name != config.SHEET_RP:
        return []
    
    blocks = get_blocks(direction, sheet_name)
    if not blocks:
        return []
    
    filename = config.DIRECTIONS.get(direction)
    if not filename:
        return []
    
    filepath = os.path.join('data', filename)
    if not os.path.exists(filepath):
        return []
    
    wb = load_workbook(filepath)
    
    # Убеждаемся, что лист существует
    ensure_sheet_exists(wb, sheet_name, filepath)
    
    ws = wb[sheet_name]
    
    filled_blocks = []
    
    # Проверяем каждый блок
    for block_name, start_col, end_col in blocks:
        # Проверяем, есть ли хотя бы один заполненный ответ в блоке
        has_filled = False
        for col in range(start_col, end_col + 1):
            cell_value = ws.cell(row=row, column=col).value
            if cell_value and str(cell_value).strip():
                has_filled = True
                break
        
        if has_filled:
            filled_blocks.append(block_name)
    
    wb.close()
    return filled_blocks