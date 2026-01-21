"""
Конфигурационный файл для загрузки переменных окружения
"""
import os
from typing import Optional, List
from dotenv import load_dotenv

# Загрузка переменных окружения из .env файла
load_dotenv()


class Config:
    """Класс для хранения конфигурации приложения"""
    
    # Токен Telegram бота
    TOKEN: Optional[str] = os.getenv('TOKEN')
    
    # URI подключения к PostgreSQL
    DB_URI: Optional[str] = os.getenv('DB_URI')
    
    # ID супер-администратора (telegram_id владельца бота)
    # Этот пользователь автоматически получает роль SUPADMIN
    ADMIN_ID: Optional[str] = os.getenv('ADMIN_ID')
    
    @classmethod
    def validate(cls) -> bool:
        """
        Проверка наличия всех необходимых переменных окружения
        
        Returns:
            True если все переменные присутствуют
        
        Raises:
            ValueError: Если отсутствуют обязательные переменные
        """
        missing: List[str] = []
        
        if not cls.TOKEN:
            missing.append('TOKEN')
        if not cls.DB_URI:
            missing.append('DB_URI')
        if not cls.ADMIN_ID:
            missing.append('ADMIN_ID')
        else:
            try:
                int(cls.ADMIN_ID)
            except (TypeError, ValueError):
                missing.append('ADMIN_ID (must be a valid integer)')
        
        if missing:
            raise ValueError(
                f"Отсутствуют обязательные переменные окружения: {', '.join(missing)}"
            )
        
        return True
    
    @classmethod
    def get_admin_id(cls) -> int:
        """
        Получение ID администратора как целого числа
        
        Returns:
            ID администратора
        
        Raises:
            ValueError: Если ADMIN_ID не установлен или невалиден
        """
        if not cls.ADMIN_ID:
            raise ValueError("ADMIN_ID не установлен")
        return int(cls.ADMIN_ID)
