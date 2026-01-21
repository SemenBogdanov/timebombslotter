"""
Основной файл Telegram бота TimeBomb Slotter

Этот файл служит точкой входа и инициализирует все компоненты.
Бизнес-логика вынесена в сервисы (services/),
обработчики - в handlers/,
клавиатуры - в keyboards/.
"""
import logging
import os
import sys
import time
import fcntl
import signal
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any

import requests
import telebot

from config import Config
from database import DatabaseManager
from date_parser import DateParser
from slot_generator import SlotGenerationService

# Сервисы
from services.user_service import UserService
from services.calendar_service import CalendarService
from services.booking_service import BookingService
from services.notification_service import NotificationService

# Обработчики
from handlers import register_all_handlers

# Middleware
from middleware import set_bot_instance

# Настройка логирования
log_dir = os.path.join(os.path.dirname(__file__), 'logs')
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, 'bot.log')

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def create_app() -> tuple:
    """
    Создание и настройка приложения
    
    Returns:
        Кортеж (bot, db, services)
    """
    # Валидация конфигурации
    Config.validate()

    # Инициализация бота и базы данных
    bot = telebot.TeleBot(Config.TOKEN)
    db = DatabaseManager()

    # Автоматическая инициализация базы данных
    try:
        db.initialize_database()
    except Exception as e:
        logger.error(f"Ошибка при инициализации базы данных: {e}")
        logger.error("Убедитесь, что база данных доступна и выполните init.sql вручную")
        # Продолжаем выполнение, но это может привести к ошибкам при использовании БД
        # В продакшене лучше прервать выполнение: sys.exit(1)

    # Состояния пользователей для FSM
    user_states: Dict[int, Any] = {}
    
    # Инициализация сервисов
    try:
        admin_id = Config.get_admin_id()
    except ValueError as e:
        logger.error(f"Ошибка при получении ADMIN_ID: {e}")
        raise ValueError("ADMIN_ID должен быть валидным числом") from e
    
    user_service = UserService(db)
    calendar_service = CalendarService(db)
    booking_service = BookingService(db)
    notification_service = NotificationService(bot, admin_id)
    slot_generator = SlotGenerationService(db)
    date_parser = DateParser()
    
    # Словарь сервисов для передачи в handlers
    services = {
        'user_service': user_service,
        'calendar_service': calendar_service,
        'booking_service': booking_service,
        'notification_service': notification_service,
        'slot_generator': slot_generator,
        'date_parser': date_parser,
        'user_states': user_states,
    }
    
    # Устанавливаем экземпляр бота для middleware
    set_bot_instance(bot)
    
    # Регистрируем все обработчики
    register_all_handlers(bot, db, services)
    
    # Регистрируем echo handler последним
    register_echo_handler(bot, services)
    
    return bot, db, services


def register_echo_handler(bot: telebot.TeleBot, services: Dict[str, Any]):
    """
    Регистрация обработчика для необработанных сообщений
    
    Args:
        bot: Экземпляр бота
        services: Словарь сервисов
    """
    user_states = services['user_states']
    user_service = services['user_service']
    
    from keyboards.common import get_menu_by_role

    @bot.message_handler(func=lambda message: True)
    def echo_message(message: telebot.types.Message):
        """Обработчик всех необработанных сообщений"""
        # Список кнопок меню (все роли)
        menu_buttons = [
            # Полный доступ (supadmin, admin, premuser)
            '📅 Бронь',
            '📆 Сегодня',
            '📆 Завтра',
            '📋 Мои календари',
            '🗓 Моё расписание',
            '⚡️ Заполнить свободные слоты',
            '👥 Пользователи',
            # Пользователь (user)
            '📅 Записаться',
            '📋 Мои записи',
            # Неподтверждённый (nobody)
            '⏳ Статус заявки',
            # Общие
            '❌ Отмена'
        ]
        
        # Если это кнопка меню, не обрабатываем
        if message.text and message.text in menu_buttons:
            return
        
        user_id = message.from_user.id
        
        # Проверяем состояние
        if user_id in user_states:
            state = user_states.get(user_id)
            if isinstance(state, dict):
                action = state.get('action')
                # Пропускаем состояния со специальными обработчиками
                if action in [
                    'booking_description', 
                    'edit_calendar_time', 
                    'edit_slot_duration', 
                    'adding_slot', 
                    'creating_calendar', 
                    'adding_user_to_calendar'
                ]:
                    return
            return
        
        # Защита от ложных срабатываний для ввода времени
        if message.text and ('-' in message.text or ':' in message.text):
            import re
            time_pattern = r'\d{1,2}:\d{2}'
            if re.search(time_pattern, message.text):
                return
        
        # Отвечаем с меню соответствующим роли
        role = user_service.get_user_role(message.from_user.id)
        menu = get_menu_by_role(role)
        bot.reply_to(
            message, 
            "Используйте кнопки меню или команды. /help для справки.", 
            reply_markup=menu
        )


def acquire_lock(lock_file_path: str):
    """Попытка получить блокировку файла"""
    try:
        lock_file = open(lock_file_path, 'w')
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        lock_file.write(str(os.getpid()))
        lock_file.flush()
        return lock_file
    except (IOError, OSError):
        return None


def release_lock(lock_file, lock_file_path: str):
    """Освобождение блокировки"""
    if lock_file:
        try:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
            lock_file.close()
            if os.path.exists(lock_file_path):
                os.remove(lock_file_path)
        except Exception:
            pass


def main():
    """Главная функция запуска бота"""
    lock_file_path = '/tmp/timebombslotter_bot.lock'
    
    # Пытаемся получить блокировку
    lock_file = acquire_lock(lock_file_path)
    if not lock_file:
        logger.error("❌ Бот уже запущен! Другой процесс использует этот бот.")
        logger.error(f"   Если вы уверены, что другой процесс не запущен, удалите файл:")
        logger.error(f"   rm {lock_file_path}")
        sys.exit(1)
    
    logger.info("✅ Блокировка получена - бот запущен")
    
    # Создаем приложение
    bot, db, services = create_app()

    # Простой HTTP health-check сервер (опционально, для Docker/Kubernetes)
    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == '/health':
                self.send_response(200)
                self.send_header('Content-type', 'text/plain; charset=utf-8')
                self.end_headers()
                self.wfile.write(b'OK')
            else:
                self.send_response(404)
                self.end_headers()

        # Отключаем стандартный лог HTTP-сервера, чтобы не засорять логи бота
        def log_message(self, format, *args):
            return

    def run_health_server():
        try:
            port = int(os.getenv('HEALTHCHECK_PORT', '8000'))
            server = HTTPServer(('0.0.0.0', port), HealthHandler)
            logger.info(f"Health check сервер запущен на порту {port} (GET /health)")
            server.serve_forever()
        except Exception as e:
            logger.error(f"Не удалось запустить health check сервер: {e}")

    # Запускаем health-check сервер в отдельном потоке
    threading.Thread(target=run_health_server, daemon=True).start()

    # Флаг для корректной остановки
    stop_flag = {'stop': False}

    # Обработчик сигналов
    def signal_handler(signum, frame):
        logger.info(f"Получен сигнал {signum}, останавливаю бота...")
        stop_flag['stop'] = True
        try:
            bot.stop_polling()
        except Exception as e:
            logger.error(f"Ошибка при остановке polling: {e}")

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        while True:
            try:
                bot.infinity_polling(
                    none_stop=True,
                    timeout=30,
                    long_polling_timeout=30
                )
            except KeyboardInterrupt:
                logger.info("Бот остановлен пользователем (KeyboardInterrupt)")
                break
            except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as e:
                if stop_flag['stop']:
                    logger.info("Получен сигнал остановки, выходим из цикла polling")
                    break
                logger.warning(f"Таймаут или ошибка подключения к Telegram API: {e}")
                logger.info("Переподключение через 5 секунд...")
                time.sleep(5)
                continue
            except Exception as e:
                if stop_flag['stop']:
                    logger.info("Получен сигнал остановки, выходим из цикла polling после ошибки")
                    break
                logger.error(f"Неожиданная ошибка при работе бота: {e}")
                logger.info("Переподключение через 10 секунд...")
                time.sleep(10)
                continue

            # Если polling завершился без исключения и установлен флаг остановки — выходим
            if stop_flag['stop']:
                logger.info("Polling завершен, флаг остановки установлен, выходим")
                break
    except KeyboardInterrupt:
        logger.info("Бот остановлен пользователем (внешний KeyboardInterrupt)")
    finally:
        release_lock(lock_file, lock_file_path)
        db.close()
        logger.info("Ресурсы освобождены, бот остановлен")


if __name__ == '__main__':
    main()
