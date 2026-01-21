"""
Общие обработчики команд (start, help и т.д.)
"""
import logging
from typing import Dict, Any

import telebot
from telebot import types

from database import DatabaseManager
from constants import UserRole, UserStatus, ROLE_TEXT, ROLE_EMOJI
from keyboards.common import get_menu_by_role
from services.user_service import UserService
from services.notification_service import NotificationService

logger = logging.getLogger(__name__)


def register_common_handlers(
    bot: telebot.TeleBot,
    db: DatabaseManager,
    services: Dict[str, Any]
):
    """
    Регистрация общих обработчиков
    
    Args:
        bot: Экземпляр бота
        db: Экземпляр DatabaseManager
        services: Словарь сервисов
    """
    user_service: UserService = services['user_service']
    notification_service: NotificationService = services['notification_service']
    
    @bot.message_handler(commands=['start'])
    def start_command(message: telebot.types.Message):
        """Обработчик команды /start"""
        user = message.from_user
        user_id = user.id
        logger.info(f"Пользователь {user_id} запустил бота")
        
        # Создаём или получаем пользователя (с правильной ролью)
        # Проверяем, был ли пользователь создан только что
        existing_user = user_service.get_user_by_telegram_id(user_id)
        is_new_user = existing_user is None
        
        db_user = user_service.get_or_create_user(
            telegram_id=user_id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name
        )
        
        # Получаем роль пользователя
        role = user_service.get_user_role(user_id)
        menu = get_menu_by_role(role)
        
        # Формируем приветствие в зависимости от роли
        role_emoji = ROLE_EMOJI.get(role.value, '👤')
        role_text = ROLE_TEXT.get(role.value, 'Пользователь')
        
        if role == UserRole.NOBODY:
            # Новый пользователь или ожидает подтверждения
            welcome_text = f"""
Привет, {user.first_name or 'пользователь'}! 👋

Ваш запрос на регистрацию отправлен администратору.
⏳ Ожидайте подтверждения.
            """
            # Уведомляем администраторов о новом пользователе
            # Отправляем уведомление сразу для всех новых пользователей с ролью NOBODY
            # Это гарантирует, что администратор получит уведомление при первом обращении
            if is_new_user:
                notification_service.notify_admin_new_user(user, user_service, db_user)
        
        elif role == UserRole.USER:
            welcome_text = f"""
Привет, {user.first_name or 'пользователь'}! 👋

{role_emoji} Ваша роль: {role_text}

Выберите действие из меню:
            """
        
        elif role in (UserRole.SUPADMIN, UserRole.ADMIN, UserRole.PREMUSER):
            welcome_text = f"""
👋 Добро пожаловать, {user.first_name or 'Admin'}!

{role_emoji} Ваша роль: {role_text}

Выберите действие из меню:
            """
        
        else:
            welcome_text = f"Привет! Ваш статус: {role.value}"
        
        bot.reply_to(message, welcome_text, reply_markup=menu)
    
    @bot.message_handler(commands=['help'])
    def help_command(message: telebot.types.Message):
        """Обработчик команды /help"""
        user_id = message.from_user.id
        role = user_service.get_user_role(user_id)
        
        if role in (UserRole.SUPADMIN, UserRole.ADMIN):
            help_text = """
📖 Справка для администратора:

Основные команды:
/start - Главное меню
/help - Показать эту справку

Доступные действия:
📅 Бронь - забронировать слот для себя
📆 Сегодня/Завтра - расписание на день
📋 Мои календари - управление календарями
🗓 Моё расписание - просмотреть загрузку
👥 Пользователи - одобрение новых пользователей
❌ Отмена - отменить текущее действие
            """
        elif role == UserRole.PREMUSER:
            help_text = """
📖 Справка (Премиум):

Основные команды:
/start - Главное меню
/help - Показать эту справку

Доступные действия:
📅 Бронь - забронировать слот
📆 Сегодня/Завтра - расписание на день
📋 Мои календари - управление календарями
🗓 Моё расписание - просмотреть загрузку
❌ Отмена - отменить текущее действие
            """
        elif role == UserRole.USER:
            help_text = """
📖 Справка по использованию бота:

Основные команды:
/start - Начать работу с ботом
/help - Показать эту справку

Доступные действия:
📅 Записаться - выбор календаря и бронирование слота
📋 Мои записи - показать ваши бронирования
❌ Отмена - отменить текущее действие
            """
        else:
            help_text = """
📖 Справка:

⏳ Ваш аккаунт ожидает подтверждения администратором.

После подтверждения вам станут доступны:
• Просмотр доступных календарей
• Бронирование слотов
• Просмотр своих записей
            """
        
        menu = get_menu_by_role(role)
        bot.reply_to(message, help_text, reply_markup=menu)
    
    @bot.message_handler(func=lambda message: message.text == '❌ Отмена')
    def cancel_action(message: telebot.types.Message):
        """Отмена текущего действия"""
        user_id = message.from_user.id
        user_states = services.get('user_states', {})
        
        if user_id in user_states:
            del user_states[user_id]
        
        role = user_service.get_user_role(user_id)
        menu = get_menu_by_role(role)
        bot.reply_to(message, "Действие отменено.", reply_markup=menu)
    
    @bot.message_handler(func=lambda message: message.text == '⏳ Статус заявки')
    def check_status(message: telebot.types.Message):
        """Проверка статуса заявки на регистрацию"""
        user_id = message.from_user.id
        role = user_service.get_user_role(user_id)
        
        if role == UserRole.NOBODY:
            bot.reply_to(
                message,
                "⏳ Ваш запрос на регистрацию ещё не подтверждён.\n\n"
                "Пожалуйста, ожидайте — администратор рассмотрит вашу заявку.",
                reply_markup=get_menu_by_role(role)
            )
        else:
            role_emoji = ROLE_EMOJI.get(role.value, '👤')
            role_text = ROLE_TEXT.get(role.value, 'Пользователь')
            bot.reply_to(
                message,
                f"✅ Ваш аккаунт активен!\n\n{role_emoji} Роль: {role_text}",
                reply_markup=get_menu_by_role(role)
            )

