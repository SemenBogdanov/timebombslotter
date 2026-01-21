"""
Обработчики команд для пользователей с полным доступом
(supadmin, admin, premuser)
"""
import logging
from typing import Dict, Any, Optional
from datetime import datetime, date

import telebot
from telebot import types

from database import DatabaseManager
from constants import UserRole, ROLE_EMOJI, ROLE_TEXT
from keyboards.admin import (
    get_cancel_keyboard,
    get_calendars_list_keyboard,
    get_pending_users_keyboard,
)
from keyboards.user import get_calendars_keyboard
from keyboards.common import get_menu_by_role
from services.user_service import UserService
from services.calendar_service import CalendarService
from services.booking_service import BookingService
from date_parser import DateParser
from middleware import rate_limit_check
from utils.formatters import (
    format_datetime, 
    format_time, 
    format_date_with_weekday,
    parse_datetime_from_db
)

logger = logging.getLogger(__name__)


def register_admin_handlers(
    bot: telebot.TeleBot,
    db: DatabaseManager,
    services: Dict[str, Any]
):
    """
    Регистрация обработчиков администратора
    
    Args:
        bot: Экземпляр бота
        db: Экземпляр DatabaseManager
        services: Словарь сервисов
    """
    user_service: UserService = services['user_service']
    calendar_service: CalendarService = services['calendar_service']
    user_states: Dict[int, Any] = services['user_states']
    date_parser: DateParser = services['date_parser']
    
    def _format_agenda_response(agenda: list, target_date: date, title: str) -> str:
        """
        Форматирование ответа с расписанием
        
        Args:
            agenda: Список слотов с бронированиями
            target_date: Дата расписания
            title: Заголовок (например, "на сегодня" или "на завтра")
        
        Returns:
            Отформатированная строка
        """
        response = f"📆 Расписание {title}\n"
        response += f"📅 {format_date_with_weekday(target_date)}\n"
        response += "─" * 18 + "\n\n"
        
        if not agenda:
            response += f"📭 {title.capitalize()} нет запланированных слотов.\n\n"
            response += "Используйте «📋 Мои календари» для создания слотов."
            return response
        
        # Группируем слоты по календарям
        calendars_slots: Dict[int, Dict[str, Any]] = {}
        for slot in agenda:
            cal_id = slot.get('calendar_id')
            if cal_id not in calendars_slots:
                calendars_slots[cal_id] = {
                    'name': slot.get('calendar_name'),
                    'slots': []
                }
            calendars_slots[cal_id]['slots'].append(slot)
        
        # Формируем ответ по календарям
        for cal_id, cal_data in calendars_slots.items():
            response += f"📋 {cal_data['name']}\n"
            
            # Обрабатываем уникальные слоты (убираем дубли по slot_id)
            seen_slots = set()
            for slot in cal_data['slots']:
                slot_id = slot.get('slot_id')
                if slot_id in seen_slots:
                    continue
                seen_slots.add(slot_id)
                
                start_time = parse_datetime_from_db(slot.get('start_time'))
                end_time = parse_datetime_from_db(slot.get('end_time'))
                
                time_str = f"{format_time(start_time)}-{format_time(end_time)}"
                
                # Определяем цвет по наличию бронирования, а не по статусу слота
                has_booking = slot.get('booking_id') is not None
                status_emoji = '🔴' if has_booking else '🟢'
                
                # Информация о бронировании
                if has_booking:
                    booked_username = slot.get('booked_username', '')
                    booked_first_name = slot.get('booked_first_name', 'Неизвестно')
                    user_display = f"@{booked_username}" if booked_username else booked_first_name
                    
                    response += f"  {status_emoji} {time_str} — {user_display}"
                    if slot.get('booking_description'):
                        response += f"\n      └ {slot.get('booking_description')}"
                    response += "\n"
                else:
                    response += f"  {status_emoji} {time_str} — свободно\n"
            
            response += "\n"
        
        # Подсчет статистики
        total_slots = len(set(s.get('slot_id') for s in agenda))
        booked_slots = len(set(s.get('slot_id') for s in agenda if s.get('booking_id')))
        free_slots = total_slots - booked_slots
        
        response += "─" * 18 + "\n"
        response += f"📊 Всего: {total_slots} | 🔴 Занято: {booked_slots} | 🟢 Свободно: {free_slots}"
        
        return response
    
    def _get_user_menu(telegram_id: int) -> types.ReplyKeyboardMarkup:
        """Получение меню для пользователя по его роли"""
        role = user_service.get_user_role(telegram_id)
        return get_menu_by_role(role)
    
    @bot.message_handler(func=lambda message: message.text == '📆 Сегодня')
    def show_today_agenda(message: telebot.types.Message):
        """Показ расписания на сегодня по всем календарям"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        db_user = db.get_user_by_telegram_id(message.from_user.id)
        if not db_user:
            bot.reply_to(
                message,
                "❌ Ошибка: пользователь не найден.",
                reply_markup=_get_user_menu(message.from_user.id)
            )
            return
        
        agenda = db.get_today_agenda_for_owner(db_user.get('id'))
        today = date.today()
        response = _format_agenda_response(agenda, today, "на сегодня")
        bot.reply_to(message, response, reply_markup=_get_user_menu(message.from_user.id))
    
    @bot.message_handler(func=lambda message: message.text == '📆 Завтра')
    def show_tomorrow_agenda(message: telebot.types.Message):
        """Показ расписания на завтра по всем календарям"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        db_user = db.get_user_by_telegram_id(message.from_user.id)
        if not db_user:
            bot.reply_to(
                message,
                "❌ Ошибка: пользователь не найден.",
                reply_markup=_get_user_menu(message.from_user.id)
            )
            return
        
        from datetime import timedelta
        agenda = db.get_tomorrow_agenda_for_owner(db_user.get('id'))
        tomorrow = date.today() + timedelta(days=1)
        response = _format_agenda_response(agenda, tomorrow, "на завтра")
        bot.reply_to(message, response, reply_markup=_get_user_menu(message.from_user.id))
    
    @bot.message_handler(func=lambda message: message.text == '📅 Бронь')
    def admin_book_slot(message: telebot.types.Message):
        """Обработчик кнопки 'Бронь' для пользователей с полным доступом"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        user_id = db.get_user_by_telegram_id(message.from_user.id)
        if not user_id:
            bot.reply_to(message, "❌ Ошибка: пользователь не найден.")
            return
        
        user_db_id = user_id.get('id')
        calendars = calendar_service.get_accessible_calendars(user_db_id)
        
        if not calendars:
            bot.reply_to(message, "❌ Нет доступных календарей для записи.")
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
    
    @bot.message_handler(func=lambda message: message.text == '🗓 Моё расписание')
    def show_schedule_menu(message: telebot.types.Message):
        """Показ меню выбора календаря для просмотра расписания"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        db_user = db.get_user_by_telegram_id(message.from_user.id)
        if not db_user:
            bot.reply_to(
                message,
                "❌ Ошибка: пользователь не найден.",
                reply_markup=_get_user_menu(message.from_user.id)
            )
            return
        
        calendars = calendar_service.get_user_calendars(db_user.get('id'))
        
        if not calendars:
            bot.reply_to(
                message,
                "❌ У вас пока нет календарей.",
                reply_markup=_get_user_menu(message.from_user.id)
            )
            return
        
        response = "📅 Выберите календарь для просмотра расписания:\n\n"
        keyboard = types.InlineKeyboardMarkup(row_width=1)
        
        for calendar in calendars:
            response += f"📌 {calendar.get('name')}\n"
            keyboard.add(types.InlineKeyboardButton(
                f"📅 {calendar.get('name')}",
                callback_data=f'calendar_agenda_{calendar.get("id")}'
            ))
        
        bot.reply_to(message, response, reply_markup=keyboard)
    
    @bot.message_handler(func=lambda message: message.text == '📋 Мои календари')
    def show_calendars(message: telebot.types.Message):
        """Показ календарей пользователя"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        db_user = db.get_user_by_telegram_id(message.from_user.id)
        if not db_user:
            bot.reply_to(message, "Ошибка: пользователь не найден.")
            return
        
        calendars = calendar_service.get_user_calendars(db_user['id'])
        
        response = "📋 Ваши календари:\n\n"
        
        if not calendars:
            response += "У вас пока нет календарей.\n\n"
        else:
            for calendar in calendars:
                status = "✅ Активен" if calendar.get('is_active') else "❌ Неактивен"
                response += f"📅 {calendar.get('name')}\n"
                response += f"   Статус: {status}\n"
                response += f"   ID: {calendar.get('id')}\n\n"
        
        keyboard = get_calendars_list_keyboard(calendars)
        bot.reply_to(message, response, reply_markup=keyboard)
    
    @bot.message_handler(func=lambda message: message.text == '👥 Пользователи')
    def show_users(message: telebot.types.Message):
        """Показ пользователей, ожидающих подтверждения (только для supadmin/admin)"""
        if not user_service.can_approve_users(message.from_user.id):
            return
        
        pending_users = user_service.get_pending_users()
        
        if not pending_users:
            bot.reply_to(message, "Нет пользователей, ожидающих подтверждения.")
            return
        
        response = "👥 Пользователи, ожидающие подтверждения:\n\n"
        
        for user in pending_users:
            response += f"👤 {user.get('first_name', 'Не указано')}\n"
            response += f"   Username: @{user.get('username', 'Не указано')}\n"
            response += f"   ID: {user.get('telegram_id')}\n\n"
        
        keyboard = get_pending_users_keyboard(pending_users)
        bot.reply_to(message, response, reply_markup=keyboard)
    
    # Обработка состояний для создания календаря
    @bot.message_handler(func=lambda message: (
        message.from_user.id in user_states and 
        user_states.get(message.from_user.id) == 'waiting_calendar_name'
    ))
    @rate_limit_check
    def process_calendar_name(message: telebot.types.Message):
        """Обработка названия календаря"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        user_id = message.from_user.id
        calendar_name = message.text.strip()
        
        if not calendar_name:
            bot.reply_to(
                message,
                "Название календаря не может быть пустым. Попробуйте еще раз:"
            )
            return
        
        user_states[user_id] = {'action': 'creating_calendar', 'name': calendar_name}
        bot.reply_to(
            message,
            "Введите описание календаря (или отправьте '-' для пропуска):",
            reply_markup=get_cancel_keyboard()
        )
    
    @bot.message_handler(func=lambda message: (
        message.from_user.id in user_states and 
        isinstance(user_states.get(message.from_user.id), dict) and
        user_states.get(message.from_user.id, {}).get('action') == 'creating_calendar'
    ))
    def process_calendar_description(message: telebot.types.Message):
        """Обработка описания календаря"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        user_id = message.from_user.id
        state = user_states[user_id]
        description = message.text.strip() if message.text.strip() != '-' else None
        
        db_user = db.get_user_by_telegram_id(user_id)
        calendar = calendar_service.create_calendar(
            name=state['name'],
            owner_id=db_user['id'],
            description=description
        )
        
        del user_states[user_id]
        bot.reply_to(
            message,
            f"✅ Календарь '{calendar['name']}' успешно создан!",
            reply_markup=_get_user_menu(message.from_user.id)
        )
    
    # Обработка состояний для добавления слота
    @bot.message_handler(func=lambda message: (
        message.from_user.id in user_states and 
        isinstance(user_states.get(message.from_user.id), dict) and
        user_states.get(message.from_user.id, {}).get('action') == 'adding_slot'
    ))
    @rate_limit_check
    def process_slot_datetime(message: telebot.types.Message):
        """Обработка даты и времени слота"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        user_id = message.from_user.id
        state = user_states[user_id]
        calendar_id = state['calendar_id']
        
        parsed = date_parser.parse_datetime(message.text)
        
        if not parsed:
            bot.send_message(
                message.chat.id,
                "❌ Не удалось распознать дату и время.\n\n"
                "Примеры форматов:\n"
                "• 25.12.2024 14:00\n"
                "• завтра 15:30\n"
                "• сегодня 10:00 12:00\n"
                "• 25.12 14:00 16:00\n\n"
                "Попробуйте еще раз:"
            )
            return
        
        start_time, end_time = parsed
        
        try:
            slot = calendar_service.create_slot(
                calendar_id=calendar_id,
                start_time=start_time,
                end_time=end_time
            )
            
            del user_states[user_id]
            bot.send_message(
                message.chat.id,
                f"✅ Слот успешно добавлен!\n\n"
                f"📅 Время: {format_datetime(start_time)} - {format_datetime(end_time, '%H:%M')}",
                reply_markup=_get_user_menu(message.from_user.id)
            )
        except ValueError as e:
            bot.send_message(
                message.chat.id,
                f"❌ Ошибка: {str(e)}\n\nПожалуйста, выберите другое время.",
                reply_markup=get_cancel_keyboard()
            )
        except Exception as e:
            logger.error(f"Ошибка при создании слота: {e}")
            bot.send_message(
                message.chat.id,
                f"❌ Ошибка при создании слота: {str(e)}",
                reply_markup=_get_user_menu(message.from_user.id)
            )
            del user_states[user_id]
    
    # Обработка редактирования времени календаря
    @bot.message_handler(func=lambda message: (
        message.from_user.id in user_states and 
        isinstance(user_states.get(message.from_user.id), dict) and
        user_states.get(message.from_user.id, {}).get('action') == 'edit_calendar_time'
    ))
    def process_edit_calendar_time(message: telebot.types.Message):
        """Обработка ввода рабочего времени календаря"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        user_id = message.from_user.id
        state = user_states.get(user_id, {})
        calendar_id = state.get('calendar_id')
        
        if not calendar_id:
            bot.send_message(
                message.chat.id,
                "❌ Ошибка состояния. Попробуйте еще раз.",
                reply_markup=_get_user_menu(message.from_user.id)
            )
            user_states.pop(user_id, None)
            return
        
        text = message.text.strip()
        try:
            if '-' in text:
                start_str, end_str = [x.strip() for x in text.split('-', 1)]
            else:
                parts = text.split()
                if len(parts) != 2:
                    raise ValueError("Неверный формат")
                start_str, end_str = parts
            
            from datetime import time
            start_time = datetime.strptime(start_str, "%H:%M").time()
            end_time = datetime.strptime(end_str, "%H:%M").time()
            
            if start_time == end_time:
                raise ValueError("Время начала и окончания не могут быть одинаковыми")
            
            calendar_service.update_working_hours(calendar_id, start_time, end_time)
            
            user_states.pop(user_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ Время работы обновлено: {start_str} - {end_str}",
                reply_markup=_get_user_menu(message.from_user.id)
            )
        except Exception as e:
            logger.error(f"Ошибка при обновлении времени календаря: {e}")
            bot.send_message(
                message.chat.id,
                "❌ Не удалось распознать время.\n"
                "Ожидаемый формат: HH:MM-HH:MM (например, 10:00-19:00).\n"
                "Попробуйте еще раз:",
                reply_markup=get_cancel_keyboard()
            )
    
    # Обработка редактирования длительности слота
    @bot.message_handler(func=lambda message: (
        message.from_user.id in user_states and 
        isinstance(user_states.get(message.from_user.id), dict) and
        user_states.get(message.from_user.id, {}).get('action') == 'edit_slot_duration'
    ))
    def process_edit_slot_duration(message: telebot.types.Message):
        """Обработка ввода длительности слота"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        user_id = message.from_user.id
        state = user_states.get(user_id, {})
        calendar_id = state.get('calendar_id')
        
        if not calendar_id:
            bot.send_message(
                message.chat.id,
                "❌ Ошибка состояния. Попробуйте еще раз.",
                reply_markup=_get_user_menu(message.from_user.id)
            )
            user_states.pop(user_id, None)
            return
        
        text = message.text.strip()
        try:
            duration = int(text)
            if duration <= 0 or duration > 480:
                raise ValueError("Недопустимая длительность")
            
            calendar_service.update_slot_duration(calendar_id, duration)
            
            user_states.pop(user_id, None)
            bot.send_message(
                message.chat.id,
                f"✅ Длительность слота обновлена: {duration} мин",
                reply_markup=_get_user_menu(message.from_user.id)
            )
        except Exception as e:
            logger.error(f"Ошибка при обновлении длительности слота: {e}")
            bot.send_message(
                message.chat.id,
                "❌ Неверное значение.\nВведите целое число минут, например: 60",
                reply_markup=get_cancel_keyboard()
            )
    
    # Обработка добавления пользователя к календарю
    @bot.message_handler(func=lambda message: (
        message.from_user.id in user_states and 
        isinstance(user_states.get(message.from_user.id), dict) and
        user_states.get(message.from_user.id, {}).get('action') == 'adding_user_to_calendar'
    ))
    def process_add_user_to_calendar(message: telebot.types.Message):
        """Обработка добавления пользователя к календарю"""
        if not user_service.has_full_access(message.from_user.id):
            return
        
        user_id = message.from_user.id
        state = user_states[user_id]
        calendar_id = state['calendar_id']
        
        target_user = None
        
        # Проверяем, есть ли пересланное сообщение
        if hasattr(message, 'forward_from') and message.forward_from:
            target_telegram_id = message.forward_from.id
            target_user = db.get_user_by_telegram_id(target_telegram_id)
        elif message.text:
            username = message.text.strip().lstrip('@')
            if username:
                target_user = user_service.find_user_by_username(username)
        
        if not target_user:
            bot.reply_to(
                message,
                "❌ Пользователь не найден.\n\n"
                "Убедитесь, что:\n"
                "• Пользователь зарегистрирован в боте\n"
                "• @username указан правильно\n"
                "• Сообщение переслано корректно\n\n"
                "Попробуйте еще раз:"
            )
            return
        
        # Проверяем, не является ли пользователь владельцем календаря
        if calendar_service.is_calendar_owner(calendar_id, target_user['id']):
            bot.reply_to(message, "❌ Владелец календаря уже имеет полный доступ.")
            del user_states[user_id]
            return
        
        try:
            permission = calendar_service.add_user_permission(calendar_id, target_user['id'])
            
            if permission:
                bot.reply_to(
                    message,
                    f"✅ Пользователь @{target_user.get('username', 'неизвестно')} добавлен к календарю!",
                    reply_markup=_get_user_menu(message.from_user.id)
                )
            else:
                bot.reply_to(
                    message,
                    f"ℹ️ Пользователь @{target_user.get('username', 'неизвестно')} уже имеет доступ к календарю.",
                    reply_markup=_get_user_menu(message.from_user.id)
                )
        except Exception as e:
            logger.error(f"Ошибка при добавлении пользователя к календарю: {e}")
            bot.reply_to(
                message,
                f"❌ Ошибка при добавлении пользователя: {str(e)}",
                reply_markup=_get_user_menu(message.from_user.id)
            )
        
        del user_states[user_id]

