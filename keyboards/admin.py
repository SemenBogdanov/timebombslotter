"""
Клавиатуры для администратора
"""
from typing import List, Dict, Any, Optional
from telebot import types

from constants import MAX_BUTTON_TEXT_LENGTH


def get_admin_menu() -> types.ReplyKeyboardMarkup:
    """
    Создание главного меню администратора
    
    Returns:
        ReplyKeyboardMarkup с кнопками меню
    """
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    
    # Верхний ряд - Бронь + План сегодня + План завтра
    keyboard.row(
        types.KeyboardButton('📅 Бронь'),
        types.KeyboardButton('📆 Сегодня'),
        types.KeyboardButton('📆 Завтра')
    )
    
    # Средний ряд - Мои календари + Моё расписание
    keyboard.row(
        types.KeyboardButton('📋 Мои календари'),
        types.KeyboardButton('🗓 Моё расписание')
    )
    
    # Нижний ряд - Пользователи + Отмена
    keyboard.row(
        types.KeyboardButton('👥 Пользователи'),
        types.KeyboardButton('❌ Отмена')
    )
    
    return keyboard


def get_cancel_keyboard() -> types.ReplyKeyboardMarkup:
    """
    Создание клавиатуры с кнопкой отмены
    
    Returns:
        ReplyKeyboardMarkup с кнопкой Отмена
    """
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    keyboard.add(types.KeyboardButton('❌ Отмена'))
    return keyboard


def get_calendar_dashboard_keyboard(calendar_id: int) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры дашборда календаря
    
    Args:
        calendar_id: ID календаря
    
    Returns:
        InlineKeyboardMarkup с кнопками управления
    """
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    keyboard.add(types.InlineKeyboardButton(
        '⚙️ Настройки доступа',
        callback_data=f'calendar_access_{calendar_id}'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '📅 Посмотреть загрузку',
        callback_data=f'calendar_agenda_{calendar_id}'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '⚡️ Заполнить свободные слоты',
        callback_data=f'fill_slots_calendar_{calendar_id}'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '⏱ Настройки времени',
        callback_data=f'calendar_time_{calendar_id}'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '🗑 Удалить календарь',
        callback_data=f'calendar_delete_confirm_{calendar_id}'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '◀️ Назад к календарям',
        callback_data='back_to_admin_calendars'
    ))
    
    return keyboard


def get_calendar_access_keyboard(
    calendar_id: int,
    access_type: str,
    permissions: List[Dict[str, Any]]
) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры настроек доступа
    
    Args:
        calendar_id: ID календаря
        access_type: Текущий тип доступа
        permissions: Список пользователей с доступом
    
    Returns:
        InlineKeyboardMarkup с кнопками управления доступом
    """
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    # Кнопка переключения типа доступа
    if access_type == 'private':
        keyboard.add(types.InlineKeyboardButton(
            '🌐 Сделать Публичным',
            callback_data=f'calendar_toggle_access_{calendar_id}_public'
        ))
    else:
        keyboard.add(types.InlineKeyboardButton(
            '🔒 Сделать Приватным',
            callback_data=f'calendar_toggle_access_{calendar_id}_private'
        ))
    
    keyboard.add(types.InlineKeyboardButton(
        '➕ Добавить пользователя',
        callback_data=f'calendar_add_user_{calendar_id}'
    ))
    
    # Кнопки удаления пользователей
    for perm in permissions:
        first_name = perm.get('first_name', 'Не указано')
        keyboard.add(types.InlineKeyboardButton(
            f"🗑 {first_name}",
            callback_data=f'calendar_remove_user_{calendar_id}_{perm.get("user_id")}'
        ))
    
    keyboard.add(types.InlineKeyboardButton(
        '◀️ Назад',
        callback_data=f'admin_calendar_{calendar_id}'
    ))
    
    return keyboard


def get_calendar_time_settings_keyboard(calendar_id: int) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры настроек времени
    
    Args:
        calendar_id: ID календаря
    
    Returns:
        InlineKeyboardMarkup с кнопками настроек времени
    """
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    keyboard.add(types.InlineKeyboardButton(
        '🕰 Изменить время работы',
        callback_data=f'calendar_time_edit_{calendar_id}'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '⏳ Изменить длительность слота',
        callback_data=f'calendar_duration_edit_{calendar_id}'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '◀️ Назад к календарю',
        callback_data=f'admin_calendar_{calendar_id}'
    ))
    
    return keyboard


def get_fill_slots_mode_keyboard(calendar_id: int) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры выбора режима заполнения слотов
    
    Args:
        calendar_id: ID календаря
    
    Returns:
        InlineKeyboardMarkup с режимами заполнения
    """
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    keyboard.add(types.InlineKeyboardButton(
        '➕ Один слот вручную',
        callback_data=f'fill_slots_mode_{calendar_id}_single'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '⚡️ Автозаполнение свободных слотов',
        callback_data=f'fill_slots_mode_{calendar_id}_auto'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '◀️ Назад',
        callback_data=f'admin_calendar_{calendar_id}'
    ))
    
    return keyboard


def get_fill_slots_period_keyboard(calendar_id: int) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры выбора периода для автозаполнения
    
    Args:
        calendar_id: ID календаря
    
    Returns:
        InlineKeyboardMarkup с периодами
    """
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    keyboard.add(types.InlineKeyboardButton(
        '📅 Сегодня (с ближайшего часа)',
        callback_data=f'fill_slots_period_{calendar_id}_today'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '📅 Завтра',
        callback_data=f'fill_slots_period_{calendar_id}_tomorrow'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '📆 Текущая неделя',
        callback_data=f'fill_slots_period_{calendar_id}_current_week'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '📆 След. неделя',
        callback_data=f'fill_slots_period_{calendar_id}_next_week'
    ))
    keyboard.add(types.InlineKeyboardButton(
        '◀️ Назад',
        callback_data=f'fill_slots_calendar_{calendar_id}'
    ))
    
    return keyboard


def get_delete_calendar_confirm_keyboard(calendar_id: int) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры подтверждения удаления календаря
    
    Args:
        calendar_id: ID календаря
    
    Returns:
        InlineKeyboardMarkup с кнопками подтверждения
    """
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    keyboard.add(
        types.InlineKeyboardButton(
            '✅ Да, удалить',
            callback_data=f'calendar_delete_yes_{calendar_id}'
        ),
        types.InlineKeyboardButton(
            '❌ Отмена',
            callback_data=f'admin_calendar_{calendar_id}'
        )
    )
    
    return keyboard


def get_calendars_list_keyboard(
    calendars: List[Dict[str, Any]],
    show_create_button: bool = True
) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры списка календарей админа
    
    Args:
        calendars: Список календарей
        show_create_button: Показывать кнопку создания
    
    Returns:
        InlineKeyboardMarkup со списком календарей
    """
    keyboard = types.InlineKeyboardMarkup()
    
    for calendar in calendars:
        keyboard.add(types.InlineKeyboardButton(
            f"📅 {calendar.get('name')}",
            callback_data=f"admin_calendar_{calendar.get('id')}"
        ))
    
    if show_create_button:
        keyboard.add(types.InlineKeyboardButton(
            '➕ Создать календарь',
            callback_data='create_calendar_from_list'
        ))
    
    return keyboard


def get_pending_users_keyboard(users: List[Dict[str, Any]]) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры для одобрения пользователей
    
    Args:
        users: Список пользователей со статусом pending
    
    Returns:
        InlineKeyboardMarkup с кнопками одобрения и отклонения
    """
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    for user in users:
        user_name = user.get('first_name', 'Пользователь')
        user_id = user.get('id')
        keyboard.add(
            types.InlineKeyboardButton(
                f"✅ Одобрить {user_name}",
                callback_data=f"approve_{user_id}"
            ),
            types.InlineKeyboardButton(
                f"❌ Отклонить {user_name}",
                callback_data=f"reject_user_{user_id}"
            )
        )
    
    return keyboard

