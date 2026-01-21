"""
Сервис для отправки уведомлений
"""
import logging
from typing import Optional, Dict, Any, TYPE_CHECKING, List

from utils.formatters import format_slot_time_range

if TYPE_CHECKING:
    import telebot

logger = logging.getLogger(__name__)


class NotificationService:
    """Сервис для отправки уведомлений пользователям"""
    
    def __init__(self, bot: 'telebot.TeleBot', admin_id: int):
        """
        Инициализация сервиса
        
        Args:
            bot: Экземпляр Telegram бота
            admin_id: Telegram ID администратора
        """
        self.bot = bot
        self.admin_id = admin_id
    
    def notify_admin_new_user(self, user: Any, user_service: Optional[Any] = None, db_user: Optional[Dict[str, Any]] = None) -> bool:
        """
        Уведомление администраторов о новом пользователе
        
        Args:
            user: Объект пользователя Telegram
            user_service: Сервис для работы с пользователями (опционально, для уведомления всех админов)
            db_user: Данные пользователя из БД (опционально, для создания кнопок одобрения/отклонения)
        
        Returns:
            True если хотя бы одно уведомление отправлено
        """
        try:
            notification = f"""
🔔 Новая заявка на регистрацию:

👤 Имя: {user.first_name or 'Не указано'}
📝 Username: @{user.username or 'Не указано'}
🆔 Telegram ID: {user.id}

Выберите действие:
            """
            
            # Создаем клавиатуру с кнопками одобрения/отклонения, если передан db_user
            keyboard = None
            if db_user and db_user.get('id'):
                from telebot import types
                keyboard = types.InlineKeyboardMarkup(row_width=2)
                user_id = db_user.get('id')
                user_name = db_user.get('first_name', 'Пользователь')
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
            
            # Уведомляем всех администраторов, если передан user_service
            if user_service:
                admins = user_service.get_all_admins()
                success_count = 0
                for admin in admins:
                    try:
                        admin_telegram_id = admin.get('telegram_id')
                        if admin_telegram_id:
                            self.bot.send_message(
                                admin_telegram_id, 
                                notification,
                                reply_markup=keyboard
                            )
                            success_count += 1
                            logger.info(f"Администратор {admin_telegram_id} уведомлен о новом пользователе {user.id}")
                    except Exception as e:
                        logger.error(f"Ошибка при уведомлении администратора {admin.get('telegram_id')}: {e}")
                
                return success_count > 0
            else:
                # Fallback: уведомляем только главного администратора
                self.bot.send_message(
                    self.admin_id, 
                    notification,
                    reply_markup=keyboard
                )
                logger.info(f"Администратор {self.admin_id} уведомлен о новом пользователе {user.id}")
                return True
        except Exception as e:
            logger.error(f"Ошибка при уведомлении администратора: {e}")
            return False
    
    def notify_admin_new_booking(
        self,
        booking: Dict[str, Any],
        slot: Dict[str, Any],
        user: Dict[str, Any],
        calendar: Dict[str, Any],
        keyboard: Optional[Any] = None
    ) -> bool:
        """
        Уведомление администратора о новом бронировании
        
        Args:
            booking: Данные бронирования
            slot: Данные слота
            user: Данные пользователя
            calendar: Данные календаря
            keyboard: Inline клавиатура (опционально)
        
        Returns:
            True если уведомление отправлено
        """
        try:
            time_str = format_slot_time_range(slot)
            
            notification = f"""
🔔 Новое бронирование требует подтверждения:

📅 Календарь: {calendar.get('name', 'Неизвестно')}
🕐 Время: {time_str}
👤 Пользователь: {user.get('first_name', 'Не указано')} (@{user.get('username', 'Не указано')})
🆔 User ID: {user.get('telegram_id')}
📝 Описание: {booking.get('description', 'Не указано')}
🆔 Booking ID: {booking.get('id')}
            """
            
            self.bot.send_message(
                self.admin_id,
                notification,
                reply_markup=keyboard
            )
            logger.info(f"Администратор уведомлен о новом бронировании {booking.get('id')}")
            return True
        except Exception as e:
            logger.error(f"Ошибка при уведомлении о бронировании: {e}")
            return False
    
    def notify_user_booking_approved(
        self,
        telegram_id: int,
        slot: Dict[str, Any],
        description: Optional[str] = None
    ) -> bool:
        """
        Уведомление пользователя о подтверждении бронирования
        
        Args:
            telegram_id: Telegram ID пользователя
            slot: Данные слота
            description: Описание бронирования
        
        Returns:
            True если уведомление отправлено
        """
        try:
            time_str = format_slot_time_range(slot)
            
            notification = f"""
✅ Ваше бронирование подтверждено!

📅 Время: {time_str}
            """
            
            if description:
                notification += f"\n📝 Описание: {description}"
            
            self.bot.send_message(telegram_id, notification)
            return True
        except Exception as e:
            logger.error(f"Ошибка при уведомлении пользователя {telegram_id}: {e}")
            return False
    
    def notify_user_booking_rejected(
        self,
        telegram_id: int,
        slot: Dict[str, Any],
        description: Optional[str] = None
    ) -> bool:
        """
        Уведомление пользователя об отклонении бронирования
        
        Args:
            telegram_id: Telegram ID пользователя
            slot: Данные слота
            description: Описание бронирования
        
        Returns:
            True если уведомление отправлено
        """
        try:
            time_str = format_slot_time_range(slot)
            
            notification = f"""
❌ Ваше бронирование отклонено администратором.

📅 Время: {time_str}
            """
            
            if description:
                notification += f"\n📝 Описание: {description}"
            
            self.bot.send_message(telegram_id, notification)
            return True
        except Exception as e:
            logger.error(f"Ошибка при уведомлении пользователя {telegram_id}: {e}")
            return False
    
    def notify_user_booking_cancelled(
        self,
        telegram_id: int,
        slot: Dict[str, Any],
        description: Optional[str] = None
    ) -> bool:
        """
        Уведомление пользователя об отмене бронирования
        
        Args:
            telegram_id: Telegram ID пользователя
            slot: Данные слота
            description: Описание бронирования
        
        Returns:
            True если уведомление отправлено
        """
        try:
            time_str = format_slot_time_range(slot)
            
            notification = f"""
❌ Ваше бронирование отменено администратором.

📅 Время: {time_str}
            """
            
            if description:
                notification += f"\n📝 Описание: {description}"
            
            self.bot.send_message(telegram_id, notification)
            return True
        except Exception as e:
            logger.error(f"Ошибка при уведомлении пользователя {telegram_id}: {e}")
            return False
    
    def notify_user_approved(self, telegram_id: int) -> bool:
        """
        Уведомление пользователя об одобрении регистрации
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            True если уведомление отправлено
        """
        try:
            notification = """
✅ Ваш запрос на регистрацию одобрен администратором!

Теперь вы можете использовать бота.
            """
            self.bot.send_message(telegram_id, notification)
            return True
        except Exception as e:
            logger.error(f"Ошибка при уведомлении пользователя {telegram_id}: {e}")
            return False
    
    def notify_user_rejected(self, telegram_id: int) -> bool:
        """
        Уведомление пользователя об отклонении регистрации
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            True если уведомление отправлено
        """
        try:
            notification = """
❌ Ваш запрос на регистрацию отклонен администратором.

Если вы считаете, что это ошибка, свяжитесь с администратором.
            """
            self.bot.send_message(telegram_id, notification)
            return True
        except Exception as e:
            logger.error(f"Ошибка при уведомлении пользователя {telegram_id}: {e}")
            return False

