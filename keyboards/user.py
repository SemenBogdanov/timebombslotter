"""
Клавиатуры для обычных пользователей
"""
from typing import List, Dict, Any
from telebot import types

from constants import MAX_BUTTON_TEXT_LENGTH
from utils.formatters import format_date_with_weekday, format_slot_time


def get_user_menu() -> types.ReplyKeyboardMarkup:
    """
    Создание главного меню пользователя
    
    Returns:
        ReplyKeyboardMarkup с кнопками меню
    """
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    
    # Верхний ряд - Записаться + Мои записи
    keyboard.row(
        types.KeyboardButton('📅 Записаться'),
        types.KeyboardButton('📋 Мои записи')
    )
    
    # Нижний ряд - Отмена
    keyboard.add(types.KeyboardButton('❌ Отмена'))
    
    return keyboard


def get_calendars_keyboard(calendars: List[Dict[str, Any]]) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры списка доступных календарей
    
    Args:
        calendars: Список календарей
    
    Returns:
        InlineKeyboardMarkup со списком календарей
    """
    keyboard = types.InlineKeyboardMarkup()
    
    for calendar in calendars:
        calendar_name = calendar.get('name', 'Без названия')
        owner_username = calendar.get('owner_username', '')
        owner_first_name = calendar.get('owner_first_name', 'Неизвестно')
        
        # Формируем имя владельца
        owner_display = f"@{owner_username}" if owner_username else owner_first_name
        
        # Формируем текст кнопки
        button_text = f"{calendar_name} (by {owner_display})"
        
        # Ограничиваем длину
        if len(button_text) > MAX_BUTTON_TEXT_LENGTH:
            button_text = button_text[:MAX_BUTTON_TEXT_LENGTH - 3] + "..."
        
        keyboard.add(types.InlineKeyboardButton(
            button_text,
            callback_data=f"user_calendar_{calendar.get('id')}"
        ))
    
    return keyboard


def get_dates_keyboard(
    calendar_id: int,
    dates: List[str],
    back_callback: str = "back_to_calendars"
) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры выбора даты
    
    Args:
        calendar_id: ID календаря
        dates: Список дат в формате 'YYYY-MM-DD'
        back_callback: Callback для кнопки "Назад"
    
    Returns:
        InlineKeyboardMarkup с датами
    """
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    for date_str in dates:
        formatted_date = format_date_with_weekday(date_str)
        keyboard.add(types.InlineKeyboardButton(
            formatted_date,
            callback_data=f"user_date_{calendar_id}_{date_str}"
        ))
    
    keyboard.add(types.InlineKeyboardButton(
        "◀️ Назад",
        callback_data=back_callback
    ))
    
    return keyboard


def get_slots_keyboard(
    calendar_id: int,
    slots: List[Dict[str, Any]],
    row_width: int = 4
) -> types.InlineKeyboardMarkup:
    """
    Создание компактной клавиатуры выбора слотов
    
    Args:
        calendar_id: ID календаря
        slots: Список слотов
        row_width: Количество кнопок в ряду
    
    Returns:
        InlineKeyboardMarkup с сеткой слотов
    """
    keyboard = types.InlineKeyboardMarkup(row_width=row_width)
    
    # Группируем кнопки в ряды
    button_rows: List[List[types.InlineKeyboardButton]] = []
    current_row: List[types.InlineKeyboardButton] = []
    
    for slot in slots:
        time_str = format_slot_time(slot)
        
        current_row.append(types.InlineKeyboardButton(
            time_str,
            callback_data=f"user_slot_{slot.get('id')}"
        ))
        
        if len(current_row) >= row_width:
            button_rows.append(current_row)
            current_row = []
    
    # Добавляем последний неполный ряд
    if current_row:
        button_rows.append(current_row)
    
    # Добавляем ряды в клавиатуру
    for row in button_rows:
        keyboard.add(*row)
    
    # Кнопка "Назад"
    keyboard.add(types.InlineKeyboardButton(
        "🔙 Back",
        callback_data=f"user_calendar_{calendar_id}"
    ))
    
    return keyboard


def get_back_to_calendars_keyboard() -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры с кнопкой возврата к календарям
    
    Returns:
        InlineKeyboardMarkup с кнопкой "Назад"
    """
    keyboard = types.InlineKeyboardMarkup()
    keyboard.add(types.InlineKeyboardButton(
        "◀️ Назад к календарям",
        callback_data="back_to_calendars"
    ))
    return keyboard

