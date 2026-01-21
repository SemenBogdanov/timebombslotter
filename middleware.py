"""
Middleware и декораторы для проверки прав доступа на основе ролевой модели

Роли (по убыванию прав):
- supadmin: аппрув, назначение admin, весь функционал
- admin: аппрув, весь функционал  
- premuser: весь функционал без аппрува
- user: только бронь публичных календарей
- nobody: ожидает аппрува
"""
import functools
import logging
from typing import Callable, Optional, Any, TypeVar, cast

import telebot

from config import Config
from database import DatabaseManager
from constants import UserRole, UserStatus

logger = logging.getLogger(__name__)
_db_instance: Optional[DatabaseManager] = None

# Type variable для сохранения типа функции
F = TypeVar('F', bound=Callable[..., Any])


def get_db() -> DatabaseManager:
    """Ленивая инициализация DatabaseManager"""
    global _db_instance
    if _db_instance is None:
        _db_instance = DatabaseManager()
    return _db_instance


# Глобальная переменная для бота (будет установлена в bot.py)
bot_instance: Optional[telebot.TeleBot] = None


def set_bot_instance(bot: telebot.TeleBot) -> None:
    """Установка экземпляра бота для использования в декораторах"""
    global bot_instance
    bot_instance = bot


def get_user_role(user_id: int) -> UserRole:
    """
    Получение роли пользователя
    
    Args:
        user_id: Telegram ID пользователя
    
    Returns:
        UserRole пользователя
    """
    # Супер-админ определяется по конфигу
    if str(user_id) == str(Config.ADMIN_ID):
        return UserRole.SUPADMIN
    
    db = get_db()
    db_user = db.get_user_by_telegram_id(user_id)
    if not db_user:
        return UserRole.NOBODY
    
    role_str = db_user.get('role', 'nobody')
    try:
        return UserRole(role_str)
    except ValueError:
        return UserRole.NOBODY


# === Декораторы для проверки ролей ===

def supadmin_required(func: F) -> F:
    """Декоратор: только для SUPADMIN"""
    @functools.wraps(func)
    def wrapper(message: telebot.types.Message, *args: Any, **kwargs: Any) -> Any:
        user_id = message.from_user.id
        role = get_user_role(user_id)
        
        if role != UserRole.SUPADMIN:
            logger.warning(f"Пользователь {user_id} ({role.value}) попытался использовать supadmin-команду")
            if bot_instance:
                bot_instance.reply_to(message, "❌ Эта команда доступна только супер-администратору.")
            return None
        
        return func(message, *args, **kwargs)
    
    return cast(F, wrapper)


def admin_required(func: F) -> F:
    """Декоратор: для SUPADMIN и ADMIN (может аппрувить)"""
    @functools.wraps(func)
    def wrapper(message: telebot.types.Message, *args: Any, **kwargs: Any) -> Any:
        user_id = message.from_user.id
        role = get_user_role(user_id)
        
        if not UserRole.can_approve_users(role):
            logger.warning(f"Пользователь {user_id} ({role.value}) попытался использовать admin-команду")
            if bot_instance:
                bot_instance.reply_to(message, "❌ У вас нет прав для выполнения этой команды.")
            return None
        
        return func(message, *args, **kwargs)
    
    return cast(F, wrapper)


def calendar_manager_required(func: F) -> F:
    """Декоратор: для SUPADMIN, ADMIN, PREMUSER (может управлять календарями)"""
    @functools.wraps(func)
    def wrapper(message: telebot.types.Message, *args: Any, **kwargs: Any) -> Any:
        user_id = message.from_user.id
        role = get_user_role(user_id)
        
        if not UserRole.can_manage_calendars(role):
            logger.warning(f"Пользователь {user_id} ({role.value}) попытался управлять календарями")
            if bot_instance:
                bot_instance.reply_to(message, "❌ У вас нет прав для управления календарями.")
            return None
        
        return func(message, *args, **kwargs)
    
    return cast(F, wrapper)


def user_required(func: F) -> F:
    """Декоратор: для всех кроме NOBODY (может бронировать)"""
    @functools.wraps(func)
    def wrapper(message: telebot.types.Message, *args: Any, **kwargs: Any) -> Any:
        user_id = message.from_user.id
        role = get_user_role(user_id)
        
        if not UserRole.can_book_slots(role):
            logger.warning(f"Пользователь {user_id} ({role.value}) попытался забронировать без прав")
            if bot_instance:
                bot_instance.reply_to(message, "⏳ Ваш аккаунт ожидает подтверждения администратором.")
            return None
        
        return func(message, *args, **kwargs)
    
    return cast(F, wrapper)


# === Вспомогательные функции ===

def is_admin(user_id: int) -> bool:
    """
    Проверка, является ли пользователь администратором (SUPADMIN или ADMIN)
    Для обратной совместимости
    """
    role = get_user_role(user_id)
    return role in (UserRole.SUPADMIN, UserRole.ADMIN)


def is_supadmin(user_id: int) -> bool:
    """Проверка, является ли пользователь супер-администратором"""
    return get_user_role(user_id) == UserRole.SUPADMIN


def can_manage_calendars(user_id: int) -> bool:
    """Проверка, может ли пользователь управлять календарями"""
    return UserRole.can_manage_calendars(get_user_role(user_id))


def can_book_slots(user_id: int) -> bool:
    """Проверка, может ли пользователь бронировать слоты"""
    return UserRole.can_book_slots(get_user_role(user_id))


def get_user_status(user_id: int) -> Optional[str]:
    """Получение статуса пользователя (для обратной совместимости)"""
    db = get_db()
    db_user = db.get_user_by_telegram_id(user_id)
    if db_user:
        return db_user.get('status')
    return None


def is_user_active(user_id: int) -> bool:
    """Проверка активности (для обратной совместимости)"""
    return can_book_slots(user_id)


# === Rate Limiting ===

def rate_limit_check(func: F) -> F:
    """Декоратор для проверки rate limit"""
    @functools.wraps(func)
    def wrapper(message: telebot.types.Message, *args: Any, **kwargs: Any) -> Any:
        from utils.rate_limiter import rate_limiter
        
        user_id = message.from_user.id
        allowed, wait_time = rate_limiter.is_allowed(user_id)
        
        if not allowed:
            logger.warning(f"Rate limit превышен для пользователя {user_id}, ожидание {wait_time} сек.")
            if bot_instance:
                bot_instance.reply_to(
                    message, 
                    f"⚠️ Слишком много запросов. Подождите {wait_time} сек."
                )
            return None
        
        return func(message, *args, **kwargs)
    
    return cast(F, wrapper)
