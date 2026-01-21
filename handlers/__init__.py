"""
Обработчики команд и callback запросов
"""
from handlers.common import register_common_handlers
from handlers.admin import register_admin_handlers
from handlers.user import register_user_handlers
from handlers.callbacks import register_callback_handlers

__all__ = [
    'register_common_handlers',
    'register_admin_handlers',
    'register_user_handlers',
    'register_callback_handlers',
]


def register_all_handlers(bot, db, services):
    """
    Регистрация всех обработчиков
    
    Args:
        bot: Экземпляр Telegram бота
        db: Экземпляр DatabaseManager
        services: Словарь с сервисами
    """
    register_common_handlers(bot, db, services)
    register_admin_handlers(bot, db, services)
    register_user_handlers(bot, db, services)
    register_callback_handlers(bot, db, services)

