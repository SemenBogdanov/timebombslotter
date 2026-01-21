"""
Общие клавиатуры
"""
from typing import List, Dict, Any, Optional
from telebot import types

from utils.formatters import format_time
from constants import STATUS_EMOJI, SlotStatus, BookingStatus, UserRole


def get_menu_by_role(role: UserRole) -> types.ReplyKeyboardMarkup:
    """
    Получение клавиатуры меню в зависимости от роли пользователя
    
    Args:
        role: Роль пользователя
    
    Returns:
        ReplyKeyboardMarkup с соответствующим меню
    """
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True)
    
    if role in (UserRole.SUPADMIN, UserRole.ADMIN, UserRole.PREMUSER):
        # Полный доступ (календари, слоты, брони)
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
        
        if role in (UserRole.SUPADMIN, UserRole.ADMIN):
            # Только для тех кто может аппрувить
            keyboard.row(
                types.KeyboardButton('👥 Пользователи'),
                types.KeyboardButton('❌ Отмена')
            )
        else:
            # PREMUSER без управления пользователями
            keyboard.add(types.KeyboardButton('❌ Отмена'))
    
    elif role == UserRole.USER:
        # Ограниченный доступ (только бронь публичных и свои записи)
        keyboard.row(
            types.KeyboardButton('📅 Записаться'),
            types.KeyboardButton('📋 Мои записи')
        )
        keyboard.add(types.KeyboardButton('❌ Отмена'))
    
    else:
        # NOBODY - только кнопка ожидания
        keyboard.add(types.KeyboardButton('⏳ Статус заявки'))
    
    return keyboard


def get_booking_approval_keyboard(booking_id: int) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры для подтверждения/отклонения бронирования
    
    Args:
        booking_id: ID бронирования
    
    Returns:
        InlineKeyboardMarkup с кнопками Approve/Reject
    """
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    keyboard.add(
        types.InlineKeyboardButton(
            '✅ Approve',
            callback_data=f'approve_booking_{booking_id}'
        ),
        types.InlineKeyboardButton(
            '❌ Reject',
            callback_data=f'reject_booking_{booking_id}'
        )
    )
    
    return keyboard


def get_agenda_keyboard(
    calendar_id: int,
    slots_data: List[Dict[str, Any]]
) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры для повестки дня
    
    Args:
        calendar_id: ID календаря
        slots_data: Данные слотов с бронированиями
    
    Returns:
        InlineKeyboardMarkup с кнопками управления слотами
    """
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    
    for slot in slots_data:
        slot_id = slot.get('slot_id')
        slot_status = slot.get('slot_status', SlotStatus.AVAILABLE.value)
        bookings = slot.get('bookings', [])
        
        # Получаем время начала
        time_str = format_time(slot.get('start_time'))
        
        if not bookings and slot_status == SlotStatus.AVAILABLE.value:
            # Свободный слот - кнопка удаления
            keyboard.add(types.InlineKeyboardButton(
                f"🗑 Удалить {time_str}",
                callback_data=f'delete_slot_{slot_id}'
            ))
        else:
            # Есть бронирования
            for booking in bookings:
                booking_id = booking.get('booking_id')
                booking_status = booking.get('booking_status', BookingStatus.CONFIRMED.value)
                
                if booking_status == BookingStatus.PENDING.value:
                    # Кнопки подтверждения/отклонения
                    keyboard.add(types.InlineKeyboardButton(
                        f"✅ Подтвердить {time_str}",
                        callback_data=f'approve_booking_{booking_id}'
                    ))
                    keyboard.add(types.InlineKeyboardButton(
                        f"❌ Отклонить {time_str}",
                        callback_data=f'reject_booking_{booking_id}'
                    ))
                elif booking_status in [BookingStatus.APPROVED.value, BookingStatus.CONFIRMED.value]:
                    # Кнопка отмены
                    keyboard.add(types.InlineKeyboardButton(
                        f"❌ Отменить {time_str}",
                        callback_data=f'cancel_booking_{booking_id}'
                    ))
    
    # Кнопка "Назад"
    keyboard.add(types.InlineKeyboardButton(
        '◀️ Назад',
        callback_data=f'calendar_agenda_{calendar_id}'
    ))
    
    return keyboard


def get_date_selection_keyboard(
    calendar_id: int,
    dates: List[tuple],  # (date_str, formatted_date)
    callback_prefix: str = 'agenda_date'
) -> types.InlineKeyboardMarkup:
    """
    Создание клавиатуры выбора даты (общая)
    
    Args:
        calendar_id: ID календаря
        dates: Список кортежей (date_str, formatted_date)
        callback_prefix: Префикс для callback_data
    
    Returns:
        InlineKeyboardMarkup с датами
    """
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    for date_str, formatted_date in dates:
        keyboard.add(types.InlineKeyboardButton(
            formatted_date,
            callback_data=f'{callback_prefix}_{calendar_id}_{date_str}'
        ))
    
    keyboard.add(types.InlineKeyboardButton(
        '◀️ Назад',
        callback_data=f'admin_calendar_{calendar_id}'
    ))
    
    return keyboard

