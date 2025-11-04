import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
import asyncio
import config
import database
import excel_handler
import logger

# Состояния FSM
class Form(StatesGroup):
    choosing_direction = State()
    choosing_type = State()
    entering_discipline = State()
    handling_discipline = State()
    entering_teacher_fio = State()  # ФИО преподавателя (кто ведет дисциплину)
    filling_questions = State()

# Хранение временных данных пользователей
user_data = {}


def get_direction_keyboard():
    """Клавиатура для выбора направления"""
    keyboard = [
        [InlineKeyboardButton(text="09.03.03", callback_data="dir_09.03.03")],
        [InlineKeyboardButton(text="09.04.03", callback_data="dir_09.04.03")],
        [InlineKeyboardButton(text="09.03.02", callback_data="dir_09.03.02")],
        [InlineKeyboardButton(text="09.04.02", callback_data="dir_09.04.02")],
        [InlineKeyboardButton(text="38.04.05", callback_data="dir_38.04.05")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_type_keyboard():
    """Клавиатура для выбора типа проверки"""
    keyboard = [
        [InlineKeyboardButton(text="Рабочая программа", callback_data="type_RP")],
        [InlineKeyboardButton(text="Оценочные материалы", callback_data="type_OM")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_answer_keyboard():
    """Клавиатура для ответа на вопрос (1 или 0)"""
    keyboard = [
        [
            InlineKeyboardButton(text="1", callback_data="answer_1"),
            InlineKeyboardButton(text="0", callback_data="answer_0")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


async def start_handler(message: Message, state: FSMContext):
    """Обработчик команды /start"""
    print(f"[START] Получена команда /start от {message.from_user.id}")
    
    user_id = message.from_user.id
    is_admin_user = database.is_admin(user_id)
    
    # Очищаем состояние
    await state.clear()
    if user_id in user_data:
        del user_data[user_id]
    
    text = "Добро пожаловать! Выберите направление:"
    if is_admin_user:
        text += "\n\nВы администратор. Доступны команды: /download, /add_admin, /clear"
    
    await message.answer(text, reply_markup=get_direction_keyboard())
    await state.set_state(Form.choosing_direction)
    print(f"[START] Ответ отправлен пользователю {user_id}")


async def direction_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик выбора направления"""
    try:
        await callback.answer()
    except Exception:
        pass
    
    direction = callback.data.replace("dir_", "")
    user_id = callback.from_user.id
    
    if user_id not in user_data:
        user_data[user_id] = {}
    
    user_data[user_id]['direction'] = direction
    
    await callback.message.edit_text(
        f"Выбрано направление: {direction}\n\n"
        "Вы будете проверять рабочую программу или оценочные материалы?",
        reply_markup=get_type_keyboard()
    )
    await state.set_state(Form.choosing_type)


async def type_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик выбора типа проверки"""
    try:
        await callback.answer()
    except Exception:
        pass
    
    check_type = callback.data.replace("type_", "")
    user_id = callback.from_user.id
    
    user_data[user_id]['check_type'] = check_type
    
    await callback.message.edit_text("Введите название дисциплины:")
    await state.set_state(Form.entering_discipline)


async def discipline_handler(message: Message, state: FSMContext):
    """Обработчик ввода названия дисциплины"""
    discipline = message.text
    user_id = message.from_user.id
    
    direction = user_data[user_id]['direction']
    check_type = user_data[user_id]['check_type']
    sheet_name = config.SHEET_RP if check_type == "RP" else config.SHEET_OM
    
    # Ищем похожие дисциплины
    similar = excel_handler.find_similar_discipline(direction, sheet_name, discipline)
    
    if similar:
        # Найдены похожие дисциплины
        # Сохраняем дисциплину в user_data, чтобы не передавать длинное название в callback_data
        user_data[user_id]['discipline'] = discipline
        user_data[user_id]['similar_disciplines'] = similar
        
        keyboard = []
        for idx, (row, disc_name) in enumerate(similar):
            # Используем индекс вместо полного названия для callback_data
            keyboard.append([InlineKeyboardButton(
                text=f"Исправить: {disc_name}",
                callback_data=f"disc_row_{row}_{idx}"
            )])
        keyboard.append([InlineKeyboardButton(
            text="Создать новый",
            callback_data="disc_new"
        )])
        
        await message.answer(
            "Найдены похожие дисциплины. Выберите действие:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard)
        )
        await state.set_state(Form.handling_discipline)
    else:
        # Новая дисциплина - всегда спрашиваем ФИО преподавателя
        await message.answer("Введите ФИО преподавателя (кто ведет эту дисциплину):")
        user_data[user_id]['discipline'] = discipline
        await state.set_state(Form.entering_teacher_fio)


async def discipline_choice_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик выбора действия с дисциплиной"""
    try:
        await callback.answer()
    except Exception:
        pass
    
    user_id = callback.from_user.id
    direction = user_data[user_id]['direction']
    check_type = user_data[user_id]['check_type']
    sheet_name = config.SHEET_RP if check_type == "RP" else config.SHEET_OM
    
    data = callback.data
    
    if data == "disc_new":
        # Создаем новую дисциплину
        discipline = user_data[user_id].get('discipline', '')
        await callback.message.edit_text("Введите ФИО преподавателя (кто ведет эту дисциплину):")
        await state.set_state(Form.entering_teacher_fio)
    elif data.startswith("disc_row_"):
        # Исправляем существующую строку - спрашиваем ФИО преподавателя
        # Формат: disc_row_{row}_{idx}
        parts = data.replace("disc_row_", "").split("_")
        row = int(parts[0])
        idx = int(parts[1])
        
        # Получаем название дисциплины из сохраненного списка
        similar = user_data[user_id].get('similar_disciplines', [])
        if idx < len(similar):
            _, disc_name = similar[idx]
            discipline = disc_name
        else:
            discipline = user_data[user_id].get('discipline', '')
        
        await callback.message.edit_text("Введите ФИО преподавателя (кто ведет эту дисциплину):")
        user_data[user_id]['row'] = row
        user_data[user_id]['discipline'] = discipline
        await state.set_state(Form.entering_teacher_fio)
    else:
        # Старый формат для обратной совместимости
        data = data.replace("disc_", "")
        if data.startswith("new_"):
            discipline = user_data[user_id].get('discipline', '')
            await callback.message.edit_text("Введите ФИО преподавателя (кто ведет эту дисциплину):")
            await state.set_state(Form.entering_teacher_fio)
        else:
            parts = data.split("_", 1)
            row = int(parts[0])
            discipline = parts[1] if len(parts) > 1 else user_data[user_id].get('discipline', '')
            
            await callback.message.edit_text("Введите ФИО преподавателя (кто ведет эту дисциплину):")
            user_data[user_id]['row'] = row
            user_data[user_id]['discipline'] = discipline
            await state.set_state(Form.entering_teacher_fio)


async def teacher_fio_handler(message: Message, state: FSMContext):
    """Обработчик ввода ФИО преподавателя (кто ведет дисциплину)"""
    teacher_fio = message.text  # ФИО преподавателя
    user_id = message.from_user.id
    
    # Получаем ФИО пользователя бота (для лога)
    user_info = database.get_user_info(user_id)
    user_fio = user_info['fio'] if user_info else message.from_user.first_name or "Неизвестно"
    
    # Если ФИО пользователя бота не сохранено, сохраняем
    if not user_info:
        database.save_user_info(user_id, user_fio)
    
    direction = user_data[user_id]['direction']
    check_type = user_data[user_id]['check_type']
    sheet_name = config.SHEET_RP if check_type == "RP" else config.SHEET_OM
    discipline = user_data[user_id]['discipline']
    
    if 'row' not in user_data[user_id]:
        # Создаем новую строку: ФИО проверяющего, Дисциплина, ФИО преподавателя, Дата, Время заполняются автоматически
        row = excel_handler.add_new_discipline(direction, sheet_name, discipline, teacher_fio, user_fio)
        user_data[user_id]['row'] = row
    else:
        # Обновляем существующую строку: ФИО проверяющего, дату, время и ФИО преподавателя
        row = user_data[user_id]['row']
        excel_handler.update_discipline_row(direction, sheet_name, row, user_fio)
        # Обновляем ФИО преподавателя в строке (столбец 3)
        from openpyxl import load_workbook
        filepath = excel_handler.get_or_create_file(direction)
        wb = load_workbook(filepath)
        ws = wb[sheet_name]
        ws.cell(row=row, column=3, value=teacher_fio)  # Обновляем ФИО преподавателя в столбце 3
        wb.save(filepath)
        wb.close()
    
    # Сохраняем ФИО пользователя бота для логирования
    user_data[user_id]['user_fio'] = user_fio
    
    # Получаем все вопросы с указанием блоков
    questions_with_blocks = excel_handler.get_questions_with_blocks(direction, sheet_name)
    
    if not questions_with_blocks:
        await message.answer("Вопросы не найдены в файле. Обратитесь к администратору.")
        await state.clear()
        return
    
    user_data[user_id]['questions_with_blocks'] = questions_with_blocks
    user_data[user_id]['question_index'] = 0
    
    # Отправляем первый вопрос
    first_question, first_index, first_block = questions_with_blocks[0]
    answer_keyboard = get_answer_keyboard()
    
    if first_block:
        # Если есть блок, отправляем название блока и первый вопрос
        await message.answer(
            f"📋 Блок: {first_block}\n\nВопрос 1/{len(questions_with_blocks)}:\n{first_question}",
            reply_markup=answer_keyboard
        )
    else:
        await message.answer(
            f"Вопрос 1/{len(questions_with_blocks)}:\n{first_question}",
            reply_markup=answer_keyboard
        )
    
    await state.set_state(Form.filling_questions)


async def process_answer(user_id: int, answer: str, direction: str, sheet_name: str, row: int, questions_with_blocks: list, message_or_callback):
    """Общая функция обработки ответа на вопрос"""
    question_index = user_data[user_id]['question_index']
    discipline = user_data[user_id]['discipline']
    
    if question_index < len(questions_with_blocks):
        # Сохраняем ответ
        question_text, global_index, current_block = questions_with_blocks[question_index]
        excel_handler.save_answer(direction, sheet_name, row, global_index, answer)
        
        question_index += 1
        
        if question_index < len(questions_with_blocks):
            # Получаем следующий вопрос
            next_question, next_index, next_block = questions_with_blocks[question_index]
            answer_keyboard = get_answer_keyboard()
            
            user_data[user_id]['question_index'] = question_index
            
            # Проверяем, нужно ли показать название нового блока
            if next_block and current_block != next_block:
                # Новый блок - отправляем название блока отдельным сообщением
                if isinstance(message_or_callback, CallbackQuery):
                    await message_or_callback.message.answer(f"📋 Блок: {next_block}")
                    await message_or_callback.message.answer(
                        f"Вопрос {question_index + 1}/{len(questions_with_blocks)}:\n{next_question}",
                        reply_markup=answer_keyboard
                    )
                else:
                    await message_or_callback.answer(f"📋 Блок: {next_block}")
                    await message_or_callback.answer(
                        f"Вопрос {question_index + 1}/{len(questions_with_blocks)}:\n{next_question}",
                        reply_markup=answer_keyboard
                    )
            else:
                if isinstance(message_or_callback, CallbackQuery):
                    await message_or_callback.message.answer(
                        f"Вопрос {question_index + 1}/{len(questions_with_blocks)}:\n{next_question}",
                        reply_markup=answer_keyboard
                    )
                else:
                    await message_or_callback.answer(
                        f"Вопрос {question_index + 1}/{len(questions_with_blocks)}:\n{next_question}",
                        reply_markup=answer_keyboard
                    )
        else:
            # Все вопросы отвечены
            user_fio = user_data[user_id].get('user_fio')
            if not user_fio:
                user_info = database.get_user_info(user_id)
                user_fio = user_info['fio'] if user_info else "Неизвестно"
            
            filename = config.DIRECTIONS.get(direction, '')
            logger.log_activity(user_fio, direction, discipline, filename)
            
            if isinstance(message_or_callback, CallbackQuery):
                await message_or_callback.message.answer(
                    "✅ Спасибо! Все ответы сохранены.\n\n"
                    "Для начала новой проверки используйте команду /start"
                )
            else:
                await message_or_callback.answer(
                    "✅ Спасибо! Все ответы сохранены.\n\n"
                    "Для начала новой проверки используйте команду /start"
                )
            
            if user_id in user_data:
                del user_data[user_id]
            return True  # Завершено
    else:
        # Неожиданная ситуация
        if isinstance(message_or_callback, CallbackQuery):
            await message_or_callback.message.answer("Ошибка: все вопросы уже обработаны.")
        else:
            await message_or_callback.answer("Ошибка: все вопросы уже обработаны.")
        return True  # Завершено
    
    return False  # Продолжаем


async def answer_handler(message: Message, state: FSMContext):
    """Обработчик текстовых ответов на вопросы"""
    answer = message.text
    user_id = message.from_user.id
    
    direction = user_data[user_id]['direction']
    check_type = user_data[user_id]['check_type']
    sheet_name = config.SHEET_RP if check_type == "RP" else config.SHEET_OM
    row = user_data[user_id]['row']
    questions_with_blocks = user_data[user_id]['questions_with_blocks']
    
    is_finished = await process_answer(user_id, answer, direction, sheet_name, row, questions_with_blocks, message)
    if is_finished:
        await state.clear()


async def answer_button_callback(callback: CallbackQuery, state: FSMContext):
    """Обработчик нажатия кнопки ответа (1 или 0)"""
    # Пытаемся ответить на callback, но игнорируем ошибки если он уже истёк
    try:
        await callback.answer()
    except Exception:
        # Игнорируем ошибки истёкших callback'ов
        pass
    
    user_id = callback.from_user.id
    
    # Извлекаем значение из callback_data
    answer_value = callback.data.replace("answer_", "")
    
    direction = user_data[user_id]['direction']
    check_type = user_data[user_id]['check_type']
    sheet_name = config.SHEET_RP if check_type == "RP" else config.SHEET_OM
    row = user_data[user_id]['row']
    questions_with_blocks = user_data[user_id]['questions_with_blocks']
    
    is_finished = await process_answer(user_id, answer_value, direction, sheet_name, row, questions_with_blocks, callback)
    if is_finished:
        await state.clear()


async def cancel_handler(message: Message, state: FSMContext):
    """Обработчик отмены"""
    user_id = message.from_user.id
    if user_id in user_data:
        del user_data[user_id]
    
    await message.answer("Операция отменена. Используйте /start для начала.")
    await state.clear()


async def clear_handler(message: Message):
    """Обработчик команды /clear (только для админов) - очистка всех данных"""
    user_id = message.from_user.id
    
    if not database.is_admin(user_id):
        await message.answer("Эта команда доступна только администраторам.")
        return
    
    keyboard = []
    for direction, filename in config.DIRECTIONS.items():
        keyboard.append([
            InlineKeyboardButton(
                text=f"{direction} - РП",
                callback_data=f"clear_{direction}_RP"
            ),
            InlineKeyboardButton(
                text=f"{direction} - ОМ",
                callback_data=f"clear_{direction}_OM"
            )
        ])
    
    await message.answer(
        "Выберите файл и лист для очистки данных:\n\n"
        "⚠️ ВНИМАНИЕ: Будут удалены все данные (ответы), но строки с вопросами и заголовками останутся!",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard)
    )


async def clear_callback(callback: CallbackQuery):
    """Обработчик подтверждения очистки"""
    try:
        await callback.answer()
    except Exception:
        pass
    
    parts = callback.data.replace("clear_", "").split("_")
    if len(parts) < 2:
        await callback.message.edit_text("Ошибка: неверный формат команды.")
        return
    
    direction = parts[0]
    check_type = parts[1]
    sheet_name = config.SHEET_RP if check_type == "RP" else config.SHEET_OM
    filename = config.DIRECTIONS.get(direction)
    
    if not filename:
        await callback.message.edit_text("Ошибка: файл не найден.")
        return
    
    try:
        from openpyxl import load_workbook
        filepath = os.path.join('data', filename)
        
        if not os.path.exists(filepath):
            await callback.message.edit_text(f"Файл {filename} не найден.")
            return
        
        wb = load_workbook(filepath)
        if sheet_name not in wb.sheetnames:
            wb.close()
            await callback.message.edit_text(f"Лист '{sheet_name}' не найден в файле.")
            return
        
        ws = wb[sheet_name]
        
        # Определяем строку с вопросами и заголовками
        question_row = 3 if sheet_name == config.SHEET_RP else 2
        start_data_row = question_row + 1  # Данные начинаются после строки с вопросами
        
        cleared_count = 0
        
        # Очищаем все строки данных, начиная со start_data_row
        for row in range(start_data_row, ws.max_row + 1):
            # Очищаем все ячейки в строке, кроме тех, что могут быть в заголовках
            # (но мы уже знаем, что данные начинаются с start_data_row)
            for col in range(1, ws.max_column + 1):
                ws.cell(row=row, column=col).value = None
            cleared_count += 1
        
        wb.save(filepath)
        wb.close()
        
        # Логируем действие
        user_info = database.get_user_info(callback.from_user.id)
        user_fio = user_info['fio'] if user_info else callback.from_user.first_name or "Неизвестно"
        logger.log_activity(user_fio, direction, f"Очистка листа {sheet_name}", filename)
        
        await callback.message.edit_text(
            f"✅ Готово!\n\n"
            f"Файл: {filename}\n"
            f"Лист: {sheet_name}\n"
            f"Очищено строк: {cleared_count}\n\n"
            f"Строки с вопросами и заголовками сохранены."
        )
        
    except Exception as e:
        await callback.message.edit_text(f"Ошибка при очистке: {str(e)}")
        import traceback
        traceback.print_exc()


async def download_handler(message: Message):
    """Обработчик команды /download (только для админов)"""
    user_id = message.from_user.id
    
    if not database.is_admin(user_id):
        await message.answer("Эта команда доступна только администраторам.")
        return
    
    keyboard = []
    for direction, filename in config.DIRECTIONS.items():
        keyboard.append([InlineKeyboardButton(
            text=f"Скачать {direction}",
            callback_data=f"download_{direction}"
        )])
    keyboard.append([InlineKeyboardButton(
            text=f"Скачать логи",
            callback_data=f"download_activity.log"
        )])
    
    await message.answer(
        "Выберите файл для скачивания:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard)
    )


async def download_callback(callback: CallbackQuery):
    """Обработчик выбора файла для скачивания"""
    try:
        await callback.answer()
    except Exception:
        pass
    
    direction = callback.data.replace("download_", "")
    if direction == "activity.log":
        filepath = os.path.join('logs', direction)
        filename = "activity.log"
    else:
        filename = config.DIRECTIONS.get(direction)
    
        if not filename:
            await callback.message.edit_text("Ошибка: файл не найден.")
            return
    
        filepath = os.path.join('data', filename)
    
    if not os.path.exists(filepath):
        await callback.message.edit_text(f"Файл {filename} еще не создан.")
        return
    
    await callback.message.edit_text(f"Отправляю файл {filename}...")
    try:
        document = FSInputFile(filepath, filename=filename)
        await callback.message.answer_document(document)
    except Exception as e:
        await callback.message.answer(f"Ошибка при отправке файла: {str(e)}")


class AddAdminState(StatesGroup):
    waiting_admin_id = State()


async def add_admin_handler(message: Message, state: FSMContext):
    """Обработчик команды /add_admin (только для админов)"""
    user_id = message.from_user.id
    
    if not database.is_admin(user_id):
        await message.answer("Эта команда доступна только администраторам.")
        return
    
    await message.answer(
        "Для добавления нового администратора перешлите мне сообщение от пользователя или отправьте его user_id (число):"
    )
    await state.set_state(AddAdminState.waiting_admin_id)


async def admin_id_handler(message: Message, state: FSMContext):
    """Обработчик получения user_id нового админа"""
    user_id = message.from_user.id
    
    if not database.is_admin(user_id):
        await state.clear()
        return
    
    new_admin_id = None
    
    if message.forward_from:
        new_admin_id = message.forward_from.id
    elif message.text:
        text = message.text.strip()
        if text.startswith('@'):
            text = text[1:]
        if text.isdigit():
            new_admin_id = int(text)
    
    if new_admin_id:
        if database.add_admin(new_admin_id, user_id):
            await message.answer(f"Пользователь {new_admin_id} теперь администратор.")
        else:
            await message.answer("Ошибка при добавлении администратора.")
    else:
        await message.answer(
            "Не удалось определить user_id. Перешлите сообщение от пользователя или отправьте user_id числом."
        )
        return
    
    await state.clear()


async def main():
    """Главная функция запуска бота"""
    if not config.BOT_TOKEN:
        print("ОШИБКА: BOT_TOKEN не установлен! Создайте файл .env с токеном бота.")
        return
    
    database.init_db()
    
    print("Запуск бота на aiogram...")
    
    bot = Bot(token=config.BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    
    # Регистрация обработчиков
    dp.message.register(start_handler, Command("start"))
    dp.message.register(cancel_handler, Command("cancel"))
    dp.message.register(download_handler, Command("download"))
    dp.message.register(add_admin_handler, Command("add_admin"))
    dp.message.register(clear_handler, Command("clear"))
    
    # Callback handlers
    dp.callback_query.register(direction_callback, F.data.startswith("dir_"))
    dp.callback_query.register(type_callback, F.data.startswith("type_"))
    dp.callback_query.register(discipline_choice_callback, F.data.startswith("disc_"))
    dp.callback_query.register(answer_button_callback, F.data.startswith("answer_"))
    dp.callback_query.register(download_callback, F.data.startswith("download_"))
    dp.callback_query.register(clear_callback, F.data.startswith("clear_"))
    
    # State handlers
    dp.message.register(discipline_handler, Form.entering_discipline)
    dp.message.register(teacher_fio_handler, Form.entering_teacher_fio)
    dp.message.register(answer_handler, Form.filling_questions)
    dp.message.register(admin_id_handler, AddAdminState.waiting_admin_id)
    
    print("Бот запущен и ожидает сообщения...")
    print(f"Токен установлен: {'Да' if config.BOT_TOKEN else 'НЕТ!'}")
    print("Используйте /start в боте для начала работы")
    
    try:
        # Удаляем webhook если установлен
        await bot.delete_webhook(drop_pending_updates=True)
        print("Webhook сброшен.")
        
        await dp.start_polling(bot)
    except KeyboardInterrupt:
        print("\nБот остановлен пользователем.")
    except Exception as e:
        print(f"Ошибка при запуске бота: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await bot.session.close()


if __name__ == '__main__':
    asyncio.run(main())
