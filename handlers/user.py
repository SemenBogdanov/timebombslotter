"""
Обработчики команд пользователей
"""
import logging
from typing import Dict, Any

import telebot
from telebot import types

from database import DatabaseManager
from constants import UserRole, BookingStatus
from keyboards.admin import get_cancel_keyboard
from keyboards.user import get_calendars_keyboard, get_user_menu
from keyboards.common import get_booking_approval_keyboard, get_menu_by_role
from services.user_service import UserService
from services.calendar_service import CalendarService
from services.booking_service import BookingService
from services.notification_service import NotificationService
from middleware import user_required, rate_limit_check
from utils.formatters import format_slot_time_range, format_datetime

logger = logging.getLogger(__name__)


def register_user_handlers(
    bot: telebot.TeleBot,
    db: DatabaseManager,
    services: Dict[str, Any]
):
    """
    Регистрация обработчиков для пользователей
    
    Args:
        bot: Экземпляр бота
        db: Экземпляр DatabaseManager
        services: Словарь сервисов
    """
    user_service: UserService = services['user_service']
    calendar_service: CalendarService = services['calendar_service']
    booking_service: BookingService = services['booking_service']
    notification_service: NotificationService = services['notification_service']
    user_states: Dict[int, Any] = services['user_states']
    
    # === Обработчики кнопок меню пользователя ===
    
    @bot.message_handler(func=lambda message: message.text == '📅 Записаться')
    def user_book_slot(message: telebot.types.Message):
        """Обработчик кнопки 'Записаться' для пользователя"""
        user_id = message.from_user.id
        
        # Пропускаем если у пользователя полный доступ - у него свой обработчик через '📅 Бронь'
        if user_service.has_full_access(user_id):
            return
        
        # Проверяем статус пользователя
        if not user_service.is_user_active(user_id):
            db_user = db.get_user_by_telegram_id(user_id)
            if not db_user:
                bot.reply_to(
                    message,
                    "❌ Пользователь не найден. Используйте /start для регистрации."
                )
            else:
                bot.reply_to(
                    message,
                    "⏳ Ваш аккаунт ожидает подтверждения администратором."
                )
            return
        
        db_user = db.get_user_by_telegram_id(user_id)
        if not db_user:
            bot.reply_to(message, "❌ Ошибка: пользователь не найден.")
            return
        
        user_db_id = db_user.get('id')
        calendars = calendar_service.get_accessible_calendars(user_db_id)
        
        if not calendars:
            bot.reply_to(
                message,
                "❌ Нет доступных календарей для записи.\n"
                "Попросите администратора добавить вас к календарю.",
                reply_markup=get_user_menu()
            )
            return
        
        response = "📅 Доступные календари:\n\n"
        
        for calendar in calendars:
            calendar_name = calendar.get('name', 'Без названия')
            owner_username = calendar.get('owner_username', '')
            owner_first_name = calendar.get('owner_first_name', 'Неизвестно')
            owner_display = f"@{owner_username}" if owner_username else owner_first_name
            
            response += f"📌 {calendar_name}\n"
            response += f"   (by {owner_display})\n"
            if calendar.get('description'):
                response += f"   {calendar.get('description')}\n"
            response += "\n"
        
        keyboard = get_calendars_keyboard(calendars)
        bot.reply_to(message, response, reply_markup=keyboard)
    
    @bot.message_handler(func=lambda message: message.text == '📋 Мои записи')
    def user_my_bookings(message: telebot.types.Message):
        """Обработчик кнопки 'Мои записи' для пользователя"""
        user_id = message.from_user.id
        
        # Пропускаем если у пользователя полный доступ
        if user_service.has_full_access(user_id):
            return
        
        # Проверяем статус пользователя
        if not user_service.is_user_active(user_id):
            db_user = db.get_user_by_telegram_id(user_id)
            if not db_user:
                bot.reply_to(
                    message,
                    "❌ Пользователь не найден. Используйте /start для регистрации."
                )
            else:
                bot.reply_to(
                    message,
                    "⏳ Ваш аккаунт ожидает подтверждения администратором."
                )
            return
        
        db_user = db.get_user_by_telegram_id(user_id)
        if not db_user:
            bot.reply_to(
                message,
                "❌ Пользователь не найден. Используйте /start для регистрации."
            )
            return
        
        bookings = booking_service.get_user_bookings(db_user['id'])
        
        if not bookings:
            bot.reply_to(
                message,
                "📭 У вас пока нет бронирований.\n\n"
                "Используйте «📅 Записаться» для создания записи.",
                reply_markup=get_user_menu()
            )
            return
        
        response = "📋 Ваши записи:\n"
        response += "─" * 18 + "\n\n"
        
        for booking in bookings:
            status = booking.get('status', '')
            if status in [BookingStatus.CONFIRMED.value, BookingStatus.APPROVED.value]:
                status_emoji = "✅"
                status_text = "подтверждено"
            elif status == BookingStatus.PENDING.value:
                status_emoji = "⏳"
                status_text = "ожидает"
            else:
                status_emoji = "❌"
                status_text = status
            
            calendar_name = booking.get('calendar_name', 'Неизвестный календарь')
            start_time = booking.get('start_time')
            end_time = booking.get('end_time')
            
            response += f"{status_emoji} {calendar_name}\n"
            response += f"   📅 {format_datetime(start_time)} - {format_datetime(end_time, '%H:%M')}\n"
            response += f"   Статус: {status_text}\n"
            if booking.get('description'):
                response += f"   └ {booking.get('description')}\n"
            response += "\n"
        
        response += "─" * 18
        
        bot.reply_to(message, response, reply_markup=get_user_menu())
    
    # === Команды ===
    
    @bot.message_handler(commands=['my_bookings'])
    def my_bookings_command(message: telebot.types.Message):
        """Обработчик команды /my_bookings"""
        user_id = message.from_user.id
        
        # Проверяем статус пользователя
        if not user_service.is_user_active(user_id):
            db_user = db.get_user_by_telegram_id(user_id)
            if not db_user:
                bot.reply_to(
                    message,
                    "❌ Пользователь не найден. Используйте /start для регистрации."
                )
            else:
                bot.reply_to(
                    message,
                    "⏳ Ваш аккаунт ожидает подтверждения администратором."
                )
            return
        
        db_user = db.get_user_by_telegram_id(user_id)
        if not db_user:
            bot.reply_to(
                message,
                "Пользователь не найден. Используйте /start для регистрации."
            )
            return
        
        bookings = booking_service.get_user_bookings(db_user['id'])
        
        if not bookings:
            bot.reply_to(message, "У вас пока нет бронирований.")
            return
        
        response = "📅 Ваши бронирования:\n\n"
        for booking in bookings:
            status = booking.get('status', '')
            if status == BookingStatus.CONFIRMED.value:
                status_emoji = "✅"
            elif status == BookingStatus.PENDING.value:
                status_emoji = "⏳"
            elif status == BookingStatus.APPROVED.value:
                status_emoji = "✅"
            else:
                status_emoji = "❌"
            
            response += f"{status_emoji} {booking.get('calendar_name', 'Неизвестный календарь')}\n"
            response += f"   Время: {booking.get('start_time')} - {booking.get('end_time')}\n"
            response += f"   Статус: {status}\n"
            if booking.get('description'):
                response += f"   Описание: {booking.get('description')}\n"
            response += "\n"
        
        bot.reply_to(message, response)
    
    @bot.message_handler(commands=['calendars'])
    def show_calendars_command(message: telebot.types.Message):
        """Обработчик команды /calendars - показ доступных календарей"""
        user_id = message.from_user.id
        
        # Пропускаем если у пользователя полный доступ - у него свой обработчик
        if user_service.has_full_access(user_id):
            return
        
        # Проверяем статус пользователя
        if not user_service.is_user_active(user_id):
            db_user = db.get_user_by_telegram_id(user_id)
            if not db_user:
                bot.reply_to(
                    message,
                    "❌ Пользователь не найден. Используйте /start для регистрации."
                )
            else:
                bot.reply_to(
                    message,
                    "⏳ Ваш аккаунт ожидает подтверждения администратором."
                )
            return
        
        db_user = db.get_user_by_telegram_id(user_id)
        if not db_user:
            bot.reply_to(message, "❌ Ошибка: пользователь не найден.")
            return
        
        user_db_id = db_user.get('id')
        calendars = calendar_service.get_accessible_calendars(user_db_id)
        
        if not calendars:
            bot.reply_to(
                message,
                "❌ Нет доступных календарей для записи. Попросите администратора добавить вас."
            )
            return
        
        response = "📅 Доступные календари:\n\n"
        
        for calendar in calendars:
            calendar_name = calendar.get('name', 'Без названия')
            owner_username = calendar.get('owner_username', '')
            owner_first_name = calendar.get('owner_first_name', 'Неизвестно')
            owner_display = f"@{owner_username}" if owner_username else owner_first_name
            
            response += f"📌 {calendar_name}\n"
            response += f"   (by {owner_display})\n"
            if calendar.get('description'):
                response += f"   {calendar.get('description')}\n"
            response += "\n"
        
        keyboard = get_calendars_keyboard(calendars)
        bot.reply_to(message, response, reply_markup=keyboard)
    
    # Обработчик state machine для ввода описания задачи
    @bot.message_handler(func=lambda message: (
        message.from_user.id in user_states and 
        isinstance(user_states.get(message.from_user.id), dict) and
        user_states.get(message.from_user.id, {}).get('action') == 'booking_description'
    ))
    @rate_limit_check
    def process_booking_description(message: telebot.types.Message):
        """Обработка описания задачи и создание бронирования"""
        user_id = message.from_user.id
        state = user_states[user_id]
        slot_id = state['slot_id']
        description = message.text.strip() if message.text.strip() != '-' else None
        
        # Проверяем что пользователь может бронировать
        if not user_service.can_book_slots(user_id):
            bot.send_message(
                message.chat.id,
                "⏳ Ваш аккаунт ожидает подтверждения администратором."
            )
            del user_states[user_id]
            return
        
        db_user = db.get_user_by_telegram_id(user_id)
        if not db_user:
            bot.send_message(message.chat.id, "Ошибка: пользователь не найден.")
            del user_states[user_id]
            return
        
        slot = calendar_service.get_slot(slot_id)
        if not slot:
            bot.send_message(message.chat.id, "Ошибка: слот не найден.")
            del user_states[user_id]
            return
        
        # Проверяем доступность слота
        if not booking_service.is_slot_available(slot_id):
            bot.send_message(
                message.chat.id,
                "❌ К сожалению, этот слот больше недоступен."
            )
            del user_states[user_id]
            return
        
        try:
            calendar = calendar_service.get_calendar(slot.get('calendar_id'))
            if not calendar:
                bot.send_message(message.chat.id, "Ошибка: календарь не найден.")
                del user_states[user_id]
                return
            
            # Проверяем, является ли пользователь владельцем календаря
            is_owner = calendar_service.is_calendar_owner(calendar['id'], db_user['id'])
            
            # Проверяем, нет ли уже бронирования
            if booking_service.has_user_booking_for_slot(slot_id, db_user['id']):
                reply_markup = get_menu_by_role(user_service.get_user_role(user_id))
                bot.send_message(
                    message.chat.id,
                    "❌ У вас уже есть бронирование на этот слот.",
                    reply_markup=reply_markup
                )
                del user_states[user_id]
                return
            
            # Создаем бронирование
            try:
                booking = booking_service.create_booking(
                    slot_id=slot_id,
                    user_id=db_user['id'],
                    description=description,
                    auto_approve=is_owner
                )
            except ValueError as e:
                reply_markup = get_menu_by_role(user_service.get_user_role(user_id))
                bot.send_message(
                    message.chat.id,
                    f"❌ {str(e)}",
                    reply_markup=reply_markup
                )
                del user_states[user_id]
                return
            
            if not booking:
                reply_markup = get_menu_by_role(user_service.get_user_role(user_id))
                bot.send_message(
                    message.chat.id,
                    "❌ Не удалось создать бронирование. Слот может быть уже занят.",
                    reply_markup=reply_markup
                )
                del user_states[user_id]
                return
            
            time_str = format_slot_time_range(slot)
            
            del user_states[user_id]
            
            # Уведомляем администратора если это не владелец
            if not is_owner:
                keyboard = get_booking_approval_keyboard(booking.get('id'))
                notification_service.notify_admin_new_booking(
                    booking=booking,
                    slot=slot,
                    user=db_user,
                    calendar=calendar,
                    keyboard=keyboard
                )
            
            # Формируем ответ
            if is_owner:
                response = f"""
✅ Бронирование создано и подтверждено!

📅 Время: {time_str}
✅ Статус: подтверждено
                """
            else:
                response = f"""
✅ Бронирование создано!

📅 Время: {time_str}
⏳ Статус: pending (ожидает подтверждения администратором)
                """
            
            if description:
                response += f"\n📝 Описание: {description}"
            
            reply_markup = get_menu_by_role(user_service.get_user_role(user_id))
            bot.send_message(message.chat.id, response, reply_markup=reply_markup)
            
            logger.info(
                f"Пользователь {user_id} создал бронирование {booking.get('id')} "
                f"для слота {slot_id} со статусом {booking.get('status')}"
            )
            
        except Exception as e:
            logger.error(f"Ошибка при создании бронирования: {e}")
            bot.send_message(
                message.chat.id,
                f"❌ Ошибка при создании бронирования: {str(e)}"
            )
            del user_states[user_id]

