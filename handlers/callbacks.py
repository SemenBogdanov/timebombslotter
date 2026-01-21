"""
Обработчики callback запросов
"""
import logging
from typing import Dict, Any
from datetime import datetime, date, timedelta

import telebot
from telebot import types

from database import DatabaseManager
from constants import (
    UserRole, SlotStatus, BookingStatus, AccessType,
    ACCESS_TYPE_EMOJI, ACCESS_TYPE_TEXT, WEEKDAYS_RU
)
from keyboards.admin import (
    get_cancel_keyboard,
    get_calendar_dashboard_keyboard,
    get_calendar_access_keyboard,
    get_calendar_time_settings_keyboard,
    get_fill_slots_mode_keyboard,
    get_fill_slots_period_keyboard,
    get_delete_calendar_confirm_keyboard,
    get_calendars_list_keyboard,
)
from keyboards.user import get_calendars_keyboard, get_dates_keyboard, get_slots_keyboard
from keyboards.common import get_menu_by_role
from services.user_service import UserService
from services.calendar_service import CalendarService
from services.booking_service import BookingService
from services.notification_service import NotificationService
from slot_generator import SlotGenerationService
from utils.formatters import (
    format_datetime, format_date_with_weekday, format_slot_time,
    format_slot_time_range, format_time, parse_datetime_from_db
)

logger = logging.getLogger(__name__)


def register_callback_handlers(
    bot: telebot.TeleBot,
    db: DatabaseManager,
    services: Dict[str, Any]
):
    """
    Регистрация обработчиков callback запросов
    
    Args:
        bot: Экземпляр бота
        db: Экземпляр DatabaseManager
        services: Словарь сервисов
    """
    user_service: UserService = services['user_service']
    calendar_service: CalendarService = services['calendar_service']
    booking_service: BookingService = services['booking_service']
    notification_service: NotificationService = services['notification_service']
    slot_generator: SlotGenerationService = services['slot_generator']
    user_states: Dict[int, Any] = services['user_states']
    
    # ============ Создание календаря ============
    
    @bot.callback_query_handler(func=lambda call: call.data == 'create_calendar_from_list')
    def create_calendar_from_list(call: telebot.types.CallbackQuery):
        """Начало создания календаря"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        user_states[call.from_user.id] = 'waiting_calendar_name'
        bot.answer_callback_query(call.id)
        bot.send_message(
            call.message.chat.id,
            "Введите название календаря:",
            reply_markup=get_cancel_keyboard()
        )
    
    # ============ Дашборд календаря ============
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('admin_calendar_'))
    def show_calendar_dashboard(call: telebot.types.CallbackQuery):
        """Показ дашборда календаря"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[2])
        calendar = calendar_service.get_calendar(calendar_id)
        
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        access_info = calendar_service.get_access_info(calendar)
        
        response = f"""
📅 {calendar.get('name')}

{access_info['emoji']} Доступ: {access_info['text']}
        """
        if calendar.get('description'):
            response += f"\n📝 {calendar.get('description')}"
        
        keyboard = get_calendar_dashboard_keyboard(calendar_id)
        
        bot.answer_callback_query(call.id)
        bot.edit_message_text(
            response,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data == 'back_to_admin_calendars')
    def back_to_admin_calendars(call: telebot.types.CallbackQuery):
        """Возврат к списку календарей"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        db_user = db.get_user_by_telegram_id(call.from_user.id)
        if not db_user:
            bot.answer_callback_query(call.id, "Ошибка: пользователь не найден")
            return
        
        calendars = calendar_service.get_user_calendars(db_user['id'])
        
        if not calendars:
            bot.edit_message_text(
                "У вас пока нет календарей. Создайте первый календарь!",
                call.message.chat.id,
                call.message.message_id
            )
            return
        
        response = "📋 Ваши календари:\n\n"
        for calendar in calendars:
            status = "✅ Активен" if calendar.get('is_active') else "❌ Неактивен"
            response += f"📅 {calendar.get('name')}\n"
            response += f"   Статус: {status}\n"
            response += f"   ID: {calendar.get('id')}\n\n"
        
        keyboard = get_calendars_list_keyboard(calendars)
        bot.edit_message_text(
            response,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    # ============ Настройки доступа ============
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_access_'))
    def show_calendar_access_settings(call: telebot.types.CallbackQuery):
        """Показ настроек доступа"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[2])
        calendar = calendar_service.get_calendar(calendar_id)
        
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        access_type = calendar.get('access_type', 'private')
        permissions = calendar_service.get_calendar_permissions(calendar_id)
        
        response = f"""
⚙️ Настройки доступа

📅 Календарь: {calendar.get('name')}

Текущий тип доступа: {access_type}
        """
        
        if permissions:
            response += f"\n👥 Пользователи с доступом ({len(permissions)}):\n"
            for perm in permissions:
                username = perm.get('username', 'Не указано')
                first_name = perm.get('first_name', 'Не указано')
                response += f"  • {first_name} (@{username})\n"
        else:
            response += "\n👥 Пользователи с доступом: нет"
        
        keyboard = get_calendar_access_keyboard(calendar_id, access_type, permissions)
        
        bot.answer_callback_query(call.id)
        bot.edit_message_text(
            response,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_toggle_access_'))
    def toggle_calendar_access(call: telebot.types.CallbackQuery):
        """Переключение типа доступа"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        parts = call.data.split('_')
        calendar_id = int(parts[3])
        new_access_type = parts[4]
        
        calendar_service.set_access_type(
            calendar_id,
            AccessType(new_access_type)
        )
        
        bot.answer_callback_query(call.id, f"Доступ изменен на {new_access_type}")
        
        # Обновляем меню
        call.data = f'calendar_access_{calendar_id}'
        show_calendar_access_settings(call)
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_add_user_'))
    def add_user_to_calendar_start(call: telebot.types.CallbackQuery):
        """Начало добавления пользователя"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[3])
        
        user_states[call.from_user.id] = {
            'action': 'adding_user_to_calendar',
            'calendar_id': calendar_id
        }
        
        bot.answer_callback_query(call.id, "Введите @username")
        bot.edit_message_text(
            "➕ Добавить пользователя\n\n"
            "Отправьте @username пользователя или перешлите его сообщение:",
            call.message.chat.id,
            call.message.message_id
        )
        bot.send_message(
            call.message.chat.id,
            "Введите @username или перешлите сообщение:",
            reply_markup=get_cancel_keyboard()
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_remove_user_'))
    def remove_user_from_calendar(call: telebot.types.CallbackQuery):
        """Удаление пользователя из календаря"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        parts = call.data.split('_')
        calendar_id = int(parts[3])
        target_user_id = int(parts[4])
        
        calendar_service.remove_user_permission(calendar_id, target_user_id)
        
        bot.answer_callback_query(call.id, "Доступ удален")
        
        # Обновляем меню
        call.data = f'calendar_access_{calendar_id}'
        show_calendar_access_settings(call)
    
    # ============ Настройки времени ============
    
    @bot.callback_query_handler(func=lambda call: (
        call.data.startswith('calendar_time_') and 
        not call.data.startswith('calendar_time_edit_')
    ))
    def show_calendar_time_settings(call: telebot.types.CallbackQuery):
        """Показ настроек времени"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[2])
        calendar = calendar_service.get_calendar(calendar_id)
        
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        default_start_time = calendar.get('default_start_time', '10:00')
        default_end_time = calendar.get('default_end_time', '19:00')
        slot_duration = calendar.get('slot_duration_minutes', 60)
        
        response = f"""
⏱ Настройки времени

📅 Календарь: {calendar.get('name')}

⏰ Рабочее время: {default_start_time} - {default_end_time}
⏳ Длительность слота: {slot_duration} мин
        """
        
        keyboard = get_calendar_time_settings_keyboard(calendar_id)
        
        bot.answer_callback_query(call.id)
        bot.edit_message_text(
            response,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_time_edit_'))
    def edit_calendar_time_start(call: telebot.types.CallbackQuery):
        """Начало редактирования времени"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[3])
        
        user_states[call.from_user.id] = {
            'action': 'edit_calendar_time',
            'calendar_id': calendar_id
        }
        
        bot.answer_callback_query(call.id)
        try:
            bot.edit_message_text(
                "⏰ Введите время работы календаря в формате HH:MM-HH:MM\n\n"
                "Например: 10:00-19:00",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=None
            )
        except:
            pass
        
        bot.send_message(
            call.message.chat.id,
            "⏰ Введите время работы календаря в формате HH:MM-HH:MM\n\n"
            "Например: 10:00-19:00",
            reply_markup=get_cancel_keyboard()
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_duration_edit_'))
    def edit_calendar_duration_start(call: telebot.types.CallbackQuery):
        """Начало редактирования длительности"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[3])
        
        user_states[call.from_user.id] = {
            'action': 'edit_slot_duration',
            'calendar_id': calendar_id
        }
        
        bot.answer_callback_query(call.id)
        try:
            bot.edit_message_text(
                "⏳ Введите длительность слота в минутах.\n\nНапример: 60",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=None
            )
        except:
            pass
        
        bot.send_message(
            call.message.chat.id,
            "⏳ Введите длительность слота в минутах.\n\nНапример: 60",
            reply_markup=get_cancel_keyboard()
        )
    
    # ============ Удаление календаря ============
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_delete_confirm_'))
    def confirm_delete_calendar(call: telebot.types.CallbackQuery):
        """Подтверждение удаления"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[3])
        calendar = calendar_service.get_calendar(calendar_id)
        
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        text = (
            f"⚠️ Вы уверены, что хотите удалить календарь \"{calendar.get('name')}\"?\n\n"
            f"Будут удалены ВСЕ слоты и бронирования."
        )
        
        keyboard = get_delete_calendar_confirm_keyboard(calendar_id)
        
        bot.answer_callback_query(call.id)
        bot.edit_message_text(
            text,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_delete_yes_'))
    def delete_calendar_callback(call: telebot.types.CallbackQuery):
        """Удаление календаря"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        parts = call.data.split('_')
        if len(parts) < 4:
            bot.answer_callback_query(call.id, "Некорректный запрос")
            return
        
        calendar_id = int(parts[3])
        
        try:
            calendar_service.delete_calendar(calendar_id)
            bot.answer_callback_query(call.id, "Календарь удален")
            
            # Возвращаемся к списку
            call.data = 'back_to_admin_calendars'
            back_to_admin_calendars(call)
            
        except Exception as e:
            logger.error(f"Ошибка при удалении календаря: {e}")
            bot.answer_callback_query(call.id, "Ошибка при удалении")
    
    # ============ Заполнение слотов ============
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('fill_slots_calendar_'))
    def select_calendar_for_fill_slots(call: telebot.types.CallbackQuery):
        """Выбор режима заполнения"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[3])
        calendar = calendar_service.get_calendar(calendar_id)
        
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        keyboard = get_fill_slots_mode_keyboard(calendar_id)
        
        bot.answer_callback_query(call.id, "Выберите режим")
        bot.edit_message_text(
            f"📅 Календарь: {calendar.get('name')}\n\n"
            f"Выберите режим заполнения свободных слотов:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('fill_slots_mode_'))
    def select_fill_slots_mode(call: telebot.types.CallbackQuery):
        """Выбор режима"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        parts = call.data.split('_')
        calendar_id = int(parts[3])
        mode = parts[4]
        
        calendar = calendar_service.get_calendar(calendar_id)
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        if mode == 'single':
            # Ручное добавление одного слота
            user_states[call.from_user.id] = {
                'action': 'adding_slot',
                'calendar_id': calendar_id
            }
            
            text = (
                "🕐 Добавление одного слота\n\n"
                "Введите дату и время слота.\n\n"
                "Примеры форматов:\n"
                "• 25.12.2024 14:00\n"
                "• завтра 15:30\n"
                "• сегодня 10:00 12:00\n"
                "• 25.12 14:00 16:00\n\n"
                "Отправьте время:"
            )
            
            bot.answer_callback_query(call.id, "Режим: один слот")
            try:
                bot.edit_message_text(
                    text,
                    call.message.chat.id,
                    call.message.message_id,
                    reply_markup=None
                )
            except:
                pass
            
            bot.send_message(
                call.message.chat.id,
                text,
                reply_markup=get_cancel_keyboard()
            )
            return
        
        if mode == 'auto':
            keyboard = get_fill_slots_period_keyboard(calendar_id)
            
            bot.answer_callback_query(call.id, "Выберите период")
            bot.edit_message_text(
                f"📅 Календарь: {calendar.get('name')}\n\n"
                f"Выберите период для автозаполнения:",
                call.message.chat.id,
                call.message.message_id,
                reply_markup=keyboard
            )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('fill_slots_period_'))
    def fill_slots_period(call: telebot.types.CallbackQuery):
        """Генерация слотов на период"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        logger.info(f"fill_slots_period: callback_data={call.data}")
        
        try:
            parts = call.data.split('_')
            calendar_id = int(parts[3])
            period = '_'.join(parts[4:])
            
            calendar = calendar_service.get_calendar(calendar_id)
            if not calendar:
                bot.answer_callback_query(call.id, "Календарь не найден")
                return
        except Exception as e:
            logger.error(f"Ошибка парсинга: {e}")
            bot.answer_callback_query(call.id, f"Ошибка: {str(e)}")
            return
        
        now = datetime.now()
        today = now.date()
        start_from = None
        
        if period == 'today':
            date_start = today
            date_end = today
            next_hour = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
            start_from = next_hour
            period_name = "сегодня (с ближайшего часа)"
        elif period == 'tomorrow':
            date_start = today + timedelta(days=1)
            date_end = date_start
            period_name = "завтра"
        elif period == 'current_week':
            days_since_monday = today.weekday()
            if days_since_monday >= 5:
                days_until_next_monday = 7 - days_since_monday
                date_start = today + timedelta(days=days_until_next_monday)
            else:
                date_start = today - timedelta(days=days_since_monday)
            date_end = date_start + timedelta(days=4)
            period_name = "текущей недели"
        elif period == 'next_week':
            days_since_monday = today.weekday()
            if days_since_monday == 6:
                days_until_next_monday = 1
            else:
                days_until_next_monday = 7 - days_since_monday
            next_monday = today + timedelta(days=days_until_next_monday)
            date_start = next_monday
            date_end = date_start + timedelta(days=4)
            period_name = "следующей недели"
        else:
            bot.answer_callback_query(call.id, "Неизвестный период")
            return
        
        bot.answer_callback_query(call.id, "Генерация слотов...")
        bot.edit_message_text(
            f"⚡️ Генерация слотов для {period_name}...\nПожалуйста, подождите...",
            call.message.chat.id,
            call.message.message_id
        )
        
        try:
            logger.info(
                f"Генерация слотов: calendar={calendar_id}, "
                f"period={period}, start={date_start}, end={date_end}"
            )
            
            result = slot_generator.generate_slots_batch(
                calendar_id=calendar_id,
                date_range_start=date_start,
                date_range_end=date_end,
                start_from=start_from,
            )
            
            logger.info(f"Результат: created={result.created}, skipped={result.skipped}")
            
            report = f"""
✅ Слоты успешно сгенерированы!

📅 Календарь: {calendar.get('name')}
📆 Период: {period_name}
📅 Даты: {date_start.strftime('%d.%m.%Y')} - {date_end.strftime('%d.%m.%Y')}

✨ Создано слотов: {result.created}
            """
            
            if result.skipped > 0:
                report += f"\n⚠️ {result.skipped} слотов пропущено из-за пересечений"
            
            bot.edit_message_text(
                report,
                call.message.chat.id,
                call.message.message_id
            )
            
        except Exception as e:
            logger.error(f"Ошибка генерации слотов: {e}", exc_info=True)
            try:
                bot.edit_message_text(
                    f"❌ Ошибка при генерации слотов:\n{str(e)}",
                    call.message.chat.id,
                    call.message.message_id
                )
            except:
                bot.send_message(
                    call.message.chat.id,
                    f"❌ Ошибка при генерации слотов:\n{str(e)}"
                )
    
    # ============ Одобрение пользователей ============
    
    @bot.callback_query_handler(func=lambda call: (
        call.data.startswith('approve_') and 
        not call.data.startswith('approve_booking_')
    ))
    def approve_user(call: telebot.types.CallbackQuery):
        """Одобрение пользователя"""
        if not user_service.can_approve_users(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        user_id = int(call.data.split('_')[1])
        db_user = user_service.get_user_by_id(user_id)
        
        if not db_user:
            bot.answer_callback_query(call.id, "Пользователь не найден")
            return
        
        user_service.approve_user(user_id)
        
        notification_service.notify_user_approved(db_user['telegram_id'])
        
        bot.answer_callback_query(call.id, "✅ Пользователь одобрен")
        
        # Обновляем сообщение с результатом
        updated_text = f"""
✅ Заявка одобрена:

👤 Имя: {db_user.get('first_name', 'Не указано')}
📝 Username: @{db_user.get('username', 'Не указано')}
🆔 Telegram ID: {db_user.get('telegram_id')}

Пользователь получил доступ к боту.
        """
        bot.edit_message_text(
            updated_text,
            call.message.chat.id,
            call.message.message_id
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('reject_user_'))
    def reject_user(call: telebot.types.CallbackQuery):
        """Отклонение пользователя"""
        if not user_service.can_approve_users(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        user_id = int(call.data.split('_')[2])
        db_user = user_service.get_user_by_id(user_id)
        
        if not db_user:
            bot.answer_callback_query(call.id, "Пользователь не найден")
            return
        
        # Блокируем пользователя (устанавливаем статус blocked)
        user_service.block_user(user_id)
        
        # Уведомляем пользователя об отклонении
        notification_service.notify_user_rejected(db_user['telegram_id'])
        
        bot.answer_callback_query(call.id, "❌ Пользователь отклонен")
        
        # Обновляем сообщение с результатом
        updated_text = f"""
❌ Заявка отклонена:

👤 Имя: {db_user.get('first_name', 'Не указано')}
📝 Username: @{db_user.get('username', 'Не указано')}
🆔 Telegram ID: {db_user.get('telegram_id')}

Пользователь получил уведомление об отклонении.
        """
        bot.edit_message_text(
            updated_text,
            call.message.chat.id,
            call.message.message_id
        )
    
    # ============ Бронирования ============
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('approve_booking_'))
    def approve_booking(call: telebot.types.CallbackQuery):
        """Подтверждение бронирования"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        booking_id = int(call.data.split('_')[2])
        
        details = booking_service.get_booking_with_details(booking_id)
        if not details or not details['booking']:
            bot.answer_callback_query(call.id, "Бронирование не найдено")
            return
        
        booking = details['booking']
        slot = details['slot']
        db_user = details['user']
        
        try:
            updated_booking = booking_service.approve_booking(booking_id)
            
            if not updated_booking:
                bot.answer_callback_query(call.id, "Ошибка при подтверждении")
                return
            
            if db_user and slot:
                notification_service.notify_user_booking_approved(
                    telegram_id=db_user['telegram_id'],
                    slot=slot,
                    description=booking.get('description')
                )
            
            time_str = format_slot_time_range(slot) if slot else 'N/A'
            
            bot.answer_callback_query(call.id, "Бронирование подтверждено")
            
            try:
                bot.edit_message_text(
                    f"✅ Бронирование #{booking_id} подтверждено!\n\n"
                    f"👤 Пользователь: {db_user.get('first_name', 'Неизвестно') if db_user else 'N/A'}\n"
                    f"🕐 Время: {time_str}",
                    call.message.chat.id,
                    call.message.message_id
                )
            except:
                pass
            
            bot.send_message(
                call.message.chat.id,
                "✅ Бронирование подтверждено!",
                reply_markup=get_menu_by_role(user_service.get_user_role(call.from_user.id))
            )
            
            logger.info(f"Администратор подтвердил бронирование {booking_id}")
            
        except Exception as e:
            logger.error(f"Ошибка подтверждения бронирования: {e}")
            bot.answer_callback_query(call.id, f"Ошибка: {str(e)}")
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('reject_booking_'))
    def reject_booking(call: telebot.types.CallbackQuery):
        """Отклонение бронирования"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        booking_id = int(call.data.split('_')[2])
        
        details = booking_service.get_booking_with_details(booking_id)
        if not details or not details['booking']:
            bot.answer_callback_query(call.id, "Бронирование не найдено")
            return
        
        booking = details['booking']
        slot = details['slot']
        db_user = details['user']
        
        try:
            success = booking_service.reject_booking(booking_id)
            
            if not success:
                bot.answer_callback_query(call.id, "Ошибка при отклонении")
                return
            
            if db_user and slot:
                notification_service.notify_user_booking_rejected(
                    telegram_id=db_user['telegram_id'],
                    slot=slot,
                    description=booking.get('description')
                )
            
            time_str = format_slot_time_range(slot) if slot else 'N/A'
            
            bot.answer_callback_query(call.id, "Бронирование отклонено")
            
            try:
                bot.edit_message_text(
                    f"❌ Бронирование #{booking_id} отклонено!\n\n"
                    f"👤 Пользователь: {db_user.get('first_name', 'Неизвестно') if db_user else 'N/A'}\n"
                    f"🕐 Время: {time_str}",
                    call.message.chat.id,
                    call.message.message_id
                )
            except:
                pass
            
            bot.send_message(
                call.message.chat.id,
                "❌ Бронирование отклонено.",
                reply_markup=get_menu_by_role(user_service.get_user_role(call.from_user.id))
            )
            
            logger.info(f"Администратор отклонил бронирование {booking_id}")
            
        except Exception as e:
            logger.error(f"Ошибка отклонения бронирования: {e}")
            bot.answer_callback_query(call.id, f"Ошибка: {str(e)}")
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('cancel_booking_'))
    def cancel_booking_from_agenda(call: telebot.types.CallbackQuery):
        """Отмена бронирования"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        booking_id = int(call.data.split('_')[2])
        
        details = booking_service.get_booking_with_details(booking_id)
        if not details or not details['booking']:
            bot.answer_callback_query(call.id, "Бронирование не найдено")
            return
        
        booking = details['booking']
        slot = details['slot']
        db_user = details['user']
        
        try:
            success = booking_service.cancel_booking(booking_id)
            
            if not success:
                bot.answer_callback_query(call.id, "Ошибка при отмене")
                return
            
            if db_user and slot:
                notification_service.notify_user_booking_cancelled(
                    telegram_id=db_user['telegram_id'],
                    slot=slot,
                    description=booking.get('description')
                )
            
            bot.answer_callback_query(call.id, "Бронирование отменено")
            
            logger.info(f"Администратор отменил бронирование {booking_id}")
            
            # Обновляем повестку дня если возможно
            if slot:
                try:
                    start_dt = parse_datetime_from_db(slot.get('start_time'))
                    if start_dt:
                        date_str = start_dt.strftime('%Y-%m-%d')
                        calendar = details['calendar']
                        if calendar:
                            call.data = f'agenda_date_{calendar["id"]}_{date_str}'
                            show_agenda_for_date(call)
                            return
                except:
                    pass
            
            time_str = format_slot_time_range(slot) if slot else 'N/A'
            bot.edit_message_text(
                f"✅ Бронирование #{booking_id} отменено!\n\n"
                f"👤 Пользователь: {db_user.get('first_name', 'Неизвестно') if db_user else 'N/A'}\n"
                f"🕐 Время: {time_str}",
                call.message.chat.id,
                call.message.message_id
            )
            
        except Exception as e:
            logger.error(f"Ошибка отмены бронирования: {e}")
            bot.answer_callback_query(call.id, f"Ошибка: {str(e)}")
    
    # ============ Повестка дня ============
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('calendar_agenda_'))
    def show_calendar_agenda_date_selection(call: telebot.types.CallbackQuery):
        """Выбор даты для повестки"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        calendar_id = int(call.data.split('_')[2])
        calendar = calendar_service.get_calendar(calendar_id)
        
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        all_dates = calendar_service.get_all_dates(calendar_id)
        
        if not all_dates:
            bot.answer_callback_query(call.id, "В календаре пока нет слотов")
            bot.edit_message_text(
                f"📅 {calendar['name']}\n\nСлотов пока нет.",
                call.message.chat.id,
                call.message.message_id
            )
            return
        
        formatted_dates = []
        for date_str in all_dates[:30]:
            formatted_dates.append((date_str, format_date_with_weekday(date_str)))
        
        keyboard = types.InlineKeyboardMarkup(row_width=2)
        for date_str, formatted_date in formatted_dates:
            keyboard.add(types.InlineKeyboardButton(
                formatted_date,
                callback_data=f'agenda_date_{calendar_id}_{date_str}'
            ))
        
        keyboard.add(types.InlineKeyboardButton(
            '◀️ Назад',
            callback_data=f'admin_calendar_{calendar_id}'
        ))
        
        bot.answer_callback_query(call.id, "Выберите дату")
        bot.edit_message_text(
            f"📅 {calendar.get('name')}\n\nВыберите дату для просмотра расписания:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('agenda_date_'))
    def show_agenda_for_date(call: telebot.types.CallbackQuery):
        """Показ повестки на дату"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        parts = call.data.split('_')
        calendar_id = int(parts[2])
        date_str = parts[3]
        
        calendar = calendar_service.get_calendar(calendar_id)
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        agenda_items = calendar_service.get_agenda(calendar_id, date_str)
        formatted_date = format_date_with_weekday(date_str, short_weekday=False)
        
        if not agenda_items:
            bot.answer_callback_query(call.id, "Нет слотов на эту дату")
            bot.edit_message_text(
                f"📅 {calendar.get('name')}\n📆 Дата: {formatted_date}\n\n❌ Нет слотов.",
                call.message.chat.id,
                call.message.message_id
            )
            return
        
        # Группируем слоты
        slots_dict = {}
        for item in agenda_items:
            slot_id = item.get('slot_id')
            if slot_id not in slots_dict:
                slots_dict[slot_id] = {
                    'slot_id': slot_id,
                    'start_time': item.get('start_time'),
                    'end_time': item.get('end_time'),
                    'slot_status': item.get('slot_status'),
                    'is_available': item.get('is_available'),
                    'bookings': []
                }
            
            if item.get('booking_id'):
                slots_dict[slot_id]['bookings'].append({
                    'booking_id': item.get('booking_id'),
                    'booking_status': item.get('booking_status'),
                    'description': item.get('booking_description'),
                    'username': item.get('username'),
                    'first_name': item.get('first_name'),
                    'telegram_id': item.get('telegram_id')
                })
        
        response = f"📅 Расписание: {formatted_date}\n\n"
        keyboard = types.InlineKeyboardMarkup(row_width=1)
        
        sorted_slots = sorted(slots_dict.values(), key=lambda x: x.get('start_time', ''))
        
        for slot in sorted_slots:
            time_str = format_time(slot.get('start_time'))
            bookings = slot.get('bookings', [])
            slot_status = slot.get('slot_status', SlotStatus.AVAILABLE.value)
            
            if not bookings and slot_status == SlotStatus.AVAILABLE.value:
                response += f"{time_str} 🟢 Свободно\n"
                keyboard.add(types.InlineKeyboardButton(
                    f"🗑 Удалить {time_str}",
                    callback_data=f'delete_slot_{slot.get("slot_id")}'
                ))
            else:
                for booking in bookings:
                    booking_status = booking.get('booking_status', BookingStatus.CONFIRMED.value)
                    username = booking.get('username', '') or booking.get('first_name', 'неизвестно')
                    username_display = f"@{username}" if username and not username.startswith('@') else username
                    description = booking.get('description', 'Без описания')
                    
                    if booking_status == BookingStatus.APPROVED.value:
                        response += f"{time_str} 🔴 Занято: {username_display}\n"
                        response += f"└ Тема: {description}\n"
                        keyboard.add(types.InlineKeyboardButton(
                            f"❌ Отменить {time_str}",
                            callback_data=f'cancel_booking_{booking.get("booking_id")}'
                        ))
                    elif booking_status == BookingStatus.PENDING.value:
                        response += f"{time_str} 🟡 Запрос: {username_display}\n"
                        response += f"└ Тема: {description}\n"
                        keyboard.add(types.InlineKeyboardButton(
                            f"✅ Подтвердить {time_str}",
                            callback_data=f'approve_booking_{booking.get("booking_id")}'
                        ))
                        keyboard.add(types.InlineKeyboardButton(
                            f"❌ Отклонить {time_str}",
                            callback_data=f'reject_booking_{booking.get("booking_id")}'
                        ))
                    elif booking_status == BookingStatus.CONFIRMED.value:
                        response += f"{time_str} 🔴 Занято: {username_display}\n"
                        response += f"└ Тема: {description}\n"
                        keyboard.add(types.InlineKeyboardButton(
                            f"❌ Отменить {time_str}",
                            callback_data=f'cancel_booking_{booking.get("booking_id")}'
                        ))
        
        keyboard.add(types.InlineKeyboardButton(
            '◀️ Назад',
            callback_data=f'calendar_agenda_{calendar_id}'
        ))
        
        bot.answer_callback_query(call.id)
        bot.edit_message_text(
            response,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('delete_slot_'))
    def delete_slot_from_agenda(call: telebot.types.CallbackQuery):
        """Удаление слота"""
        if not user_service.has_full_access(call.from_user.id):
            bot.answer_callback_query(call.id, "Нет прав")
            return
        
        slot_id = int(call.data.split('_')[2])
        
        slot = calendar_service.get_slot(slot_id)
        if not slot:
            bot.answer_callback_query(call.id, "Слот не найден")
            return
        
        if slot.get('status') != SlotStatus.AVAILABLE.value or slot.get('current_bookings', 0) > 0:
            bot.answer_callback_query(call.id, "Нельзя удалить слот с бронированиями")
            return
        
        try:
            success = calendar_service.delete_slot(slot_id)
            
            if not success:
                bot.answer_callback_query(call.id, "Не удалось удалить слот")
                return
            
            bot.answer_callback_query(call.id, "Слот удален")
            
            calendar_id = slot.get('calendar_id')
            calendar = calendar_service.get_calendar(calendar_id) if calendar_id else None
            
            if calendar:
                try:
                    start_dt = parse_datetime_from_db(slot.get('start_time'))
                    if start_dt:
                        date_str = start_dt.strftime('%Y-%m-%d')
                        call.data = f'agenda_date_{calendar_id}_{date_str}'
                        show_agenda_for_date(call)
                        return
                except Exception as e:
                    logger.error(f"Ошибка обновления повестки: {e}")
            
            bot.send_message(
                call.message.chat.id,
                "✅ Слот удален.",
                reply_markup=get_menu_by_role(user_service.get_user_role(call.from_user.id))
            )
            
            logger.info(f"Администратор удалил слот {slot_id}")
            
        except Exception as e:
            logger.error(f"Ошибка удаления слота: {e}")
            bot.answer_callback_query(call.id, f"Ошибка: {str(e)}")
    
    # ============ Пользовательские колбэки ============
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('user_calendar_'))
    def user_select_calendar(call: telebot.types.CallbackQuery):
        """Выбор календаря пользователем"""
        calendar_id = int(call.data.split('_')[2])
        
        db_user = db.get_user_by_telegram_id(call.from_user.id)
        if not db_user:
            bot.answer_callback_query(call.id, "Пользователь не найден")
            return
        
        user_db_id = db_user.get('id')
        accessible_calendars = calendar_service.get_accessible_calendars(user_db_id)
        calendar_ids = [c.get('id') for c in accessible_calendars]
        
        if calendar_id not in calendar_ids:
            bot.answer_callback_query(call.id, "Нет доступа к календарю")
            return
        
        calendar = calendar_service.get_calendar(calendar_id)
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        dates = calendar_service.get_available_dates(calendar_id)
        
        if not dates:
            bot.answer_callback_query(call.id, "Нет доступных слотов")
            bot.edit_message_text(
                f"📅 {calendar.get('name')}\n\n❌ Нет доступных слотов.",
                call.message.chat.id,
                call.message.message_id
            )
            return
        
        keyboard = get_dates_keyboard(calendar_id, dates)
        
        bot.answer_callback_query(call.id, "Выберите дату")
        bot.edit_message_text(
            f"📅 {calendar.get('name')}\n\nВыберите дату:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('user_date_'))
    def user_select_date(call: telebot.types.CallbackQuery):
        """Выбор даты пользователем"""
        parts = call.data.split('_')
        calendar_id = int(parts[2])
        date_str = parts[3]
        
        calendar = calendar_service.get_calendar(calendar_id)
        if not calendar:
            bot.answer_callback_query(call.id, "Календарь не найден")
            return
        
        slots = calendar_service.get_slots_by_date(calendar_id, date_str)
        
        # Фильтруем только доступные
        available_slots = [
            s for s in slots 
            if s.get('status') == SlotStatus.AVAILABLE.value and s.get('is_available', True)
        ]
        
        if not available_slots:
            bot.answer_callback_query(call.id, "Нет доступных слотов")
            formatted_date = format_date_with_weekday(date_str)
            bot.edit_message_text(
                f"📅 {calendar.get('name')}\n📆 Дата: {formatted_date}\n\n❌ Нет доступных слотов.",
                call.message.chat.id,
                call.message.message_id
            )
            return
        
        formatted_date = format_date_with_weekday(date_str)
        keyboard = get_slots_keyboard(calendar_id, available_slots)
        
        bot.answer_callback_query(call.id, "Выберите время")
        bot.edit_message_text(
            f"📅 {calendar.get('name')}\n📆 Дата: {formatted_date}\n\nВыберите время:",
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )
    
    @bot.callback_query_handler(func=lambda call: call.data.startswith('user_slot_'))
    def user_select_slot(call: telebot.types.CallbackQuery):
        """Выбор слота - переход к вводу описания"""
        slot_id = int(call.data.split('_')[2])
        user_id = call.from_user.id
        
        slot = calendar_service.get_slot(slot_id)
        if not slot:
            bot.answer_callback_query(call.id, "Слот не найден")
            return
        
        if not booking_service.is_slot_available(slot_id):
            bot.answer_callback_query(call.id, "Слот недоступен")
            return
        
        user_states[user_id] = {
            'action': 'booking_description',
            'slot_id': slot_id
        }
        
        time_str = format_slot_time_range(slot)
        
        bot.answer_callback_query(call.id, "Введите описание")
        bot.edit_message_text(
            f"📅 Выбран слот:\n🕐 {time_str}\n\nВведите описание задачи:",
            call.message.chat.id,
            call.message.message_id
        )
        bot.send_message(
            call.message.chat.id,
            "Введите описание задачи (или отправьте '-' для пропуска):",
            reply_markup=get_cancel_keyboard()
        )
    
    @bot.callback_query_handler(func=lambda call: call.data == 'back_to_calendars')
    def back_to_calendars(call: telebot.types.CallbackQuery):
        """Возврат к списку календарей пользователя"""
        db_user = db.get_user_by_telegram_id(call.from_user.id)
        if not db_user:
            bot.answer_callback_query(call.id, "Пользователь не найден")
            return
        
        user_db_id = db_user.get('id')
        calendars = calendar_service.get_accessible_calendars(user_db_id)
        
        if not calendars:
            bot.answer_callback_query(call.id, "Нет доступных календарей")
            bot.edit_message_text(
                "❌ Нет доступных календарей.",
                call.message.chat.id,
                call.message.message_id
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
        bot.edit_message_text(
            response,
            call.message.chat.id,
            call.message.message_id,
            reply_markup=keyboard
        )

