"""
Сервис для работы с календарями
"""
import logging
from datetime import datetime, date, timedelta, time
from typing import Optional, List, Dict, Any

from database import DatabaseManager
from constants import AccessType, SlotStatus, ACCESS_TYPE_EMOJI, ACCESS_TYPE_TEXT

logger = logging.getLogger(__name__)


class CalendarService:
    """Сервис для управления календарями и слотами"""
    
    def __init__(self, db: DatabaseManager):
        """
        Инициализация сервиса
        
        Args:
            db: Экземпляр DatabaseManager
        """
        self.db = db
    
    def create_calendar(
        self,
        name: str,
        owner_id: int,
        description: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Создание нового календаря
        
        Args:
            name: Название календаря
            owner_id: ID владельца
            description: Описание календаря
        
        Returns:
            Созданный календарь
        """
        logger.info(f"Создание календаря '{name}' для владельца {owner_id}")
        return self.db.create_calendar(name=name, owner_id=owner_id, description=description)
    
    def get_calendar(self, calendar_id: int) -> Optional[Dict[str, Any]]:
        """
        Получение календаря по ID
        
        Args:
            calendar_id: ID календаря
        
        Returns:
            Данные календаря или None
        """
        return self.db.get_calendar_by_id(calendar_id)
    
    def get_user_calendars(self, owner_id: int) -> List[Dict[str, Any]]:
        """
        Получение всех календарей пользователя
        
        Args:
            owner_id: ID владельца
        
        Returns:
            Список календарей
        """
        return self.db.get_calendars_by_owner(owner_id)
    
    def get_accessible_calendars(self, user_id: int) -> List[Dict[str, Any]]:
        """
        Получение доступных пользователю календарей с доступными слотами
        
        Args:
            user_id: ID пользователя
        
        Returns:
            Список доступных календарей
        """
        return self.db.get_user_accessible_calendars(user_id)
    
    def update_calendar(self, calendar_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        """
        Обновление календаря
        
        Args:
            calendar_id: ID календаря
            **kwargs: Поля для обновления
        
        Returns:
            Обновленный календарь
        """
        logger.info(f"Обновление календаря {calendar_id}: {kwargs}")
        return self.db.update_calendar(calendar_id, **kwargs)
    
    def delete_calendar(self, calendar_id: int) -> bool:
        """
        Удаление календаря
        
        Args:
            calendar_id: ID календаря
        
        Returns:
            True если удалено успешно
        """
        logger.info(f"Удаление календаря {calendar_id}")
        return self.db.delete_calendar(calendar_id)
    
    def set_access_type(self, calendar_id: int, access_type: AccessType) -> Optional[Dict[str, Any]]:
        """
        Установка типа доступа к календарю
        
        Args:
            calendar_id: ID календаря
            access_type: Тип доступа
        
        Returns:
            Обновленный календарь
        """
        return self.update_calendar(calendar_id, access_type=access_type.value)
    
    def update_working_hours(
        self,
        calendar_id: int,
        start_time: time,
        end_time: time
    ) -> Optional[Dict[str, Any]]:
        """
        Обновление рабочих часов календаря
        
        Args:
            calendar_id: ID календаря
            start_time: Время начала
            end_time: Время окончания
        
        Returns:
            Обновленный календарь
        """
        return self.update_calendar(
            calendar_id,
            default_start_time=start_time,
            default_end_time=end_time
        )
    
    def update_slot_duration(
        self,
        calendar_id: int,
        duration_minutes: int
    ) -> Optional[Dict[str, Any]]:
        """
        Обновление длительности слота
        
        Args:
            calendar_id: ID календаря
            duration_minutes: Длительность в минутах
        
        Returns:
            Обновленный календарь
        """
        return self.update_calendar(calendar_id, slot_duration_minutes=duration_minutes)
    
    # Управление правами доступа
    
    def add_user_permission(self, calendar_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Добавление права доступа пользователю
        
        Args:
            calendar_id: ID календаря
            user_id: ID пользователя
        
        Returns:
            Созданная запись прав доступа
        """
        logger.info(f"Добавление прав доступа: календарь {calendar_id}, пользователь {user_id}")
        return self.db.add_calendar_permission(calendar_id, user_id)
    
    def remove_user_permission(self, calendar_id: int, user_id: int) -> bool:
        """
        Удаление права доступа пользователя
        
        Args:
            calendar_id: ID календаря
            user_id: ID пользователя
        
        Returns:
            True если удалено успешно
        """
        logger.info(f"Удаление прав доступа: календарь {calendar_id}, пользователь {user_id}")
        return self.db.remove_calendar_permission(calendar_id, user_id)
    
    def get_calendar_permissions(self, calendar_id: int) -> List[Dict[str, Any]]:
        """
        Получение списка пользователей с доступом к календарю
        
        Args:
            calendar_id: ID календаря
        
        Returns:
            Список пользователей с правами доступа
        """
        return self.db.get_calendar_permissions(calendar_id)
    
    def is_calendar_owner(self, calendar_id: int, user_id: int) -> bool:
        """
        Проверка, является ли пользователь владельцем календаря
        
        Args:
            calendar_id: ID календаря
            user_id: ID пользователя
        
        Returns:
            True если пользователь — владелец
        """
        calendar = self.get_calendar(calendar_id)
        if not calendar:
            return False
        return calendar.get('owner_id') == user_id
    
    # Работа со слотами
    
    def get_available_dates(self, calendar_id: int) -> List[str]:
        """
        Получение дат с доступными слотами
        
        Args:
            calendar_id: ID календаря
        
        Returns:
            Список дат в формате 'YYYY-MM-DD'
        """
        return self.db.get_available_dates_for_calendar(calendar_id)
    
    def get_all_dates(self, calendar_id: int) -> List[str]:
        """
        Получение всех дат со слотами (включая занятые)
        
        Args:
            calendar_id: ID календаря
        
        Returns:
            Список дат в формате 'YYYY-MM-DD'
        """
        return self.db.get_all_dates_for_calendar(calendar_id)
    
    def get_slots_by_date(self, calendar_id: int, date_str: str) -> List[Dict[str, Any]]:
        """
        Получение доступных слотов на дату
        
        Args:
            calendar_id: ID календаря
            date_str: Дата в формате 'YYYY-MM-DD'
        
        Returns:
            Список слотов
        """
        return self.db.get_slots_by_date(calendar_id, date_str)
    
    def get_agenda(self, calendar_id: int, date_str: str) -> List[Dict[str, Any]]:
        """
        Получение повестки дня (слоты с бронированиями)
        
        Args:
            calendar_id: ID календаря
            date_str: Дата в формате 'YYYY-MM-DD'
        
        Returns:
            Список слотов с информацией о бронированиях
        """
        return self.db.get_agenda_by_date(calendar_id, date_str)
    
    def create_slot(
        self,
        calendar_id: int,
        start_time: datetime,
        end_time: datetime,
        max_bookings: int = 1
    ) -> Dict[str, Any]:
        """
        Создание слота
        
        Проверяет пересечение со ВСЕМИ календарями владельца,
        чтобы избежать дублирования слотов на граничном времени
        (например, 18:00 для календарей 09:00-18:00 и 18:00-09:00).
        
        Args:
            calendar_id: ID календаря
            start_time: Время начала
            end_time: Время окончания
            max_bookings: Максимум бронирований
        
        Returns:
            Созданный слот
        
        Raises:
            ValueError: Если слот пересекается с существующим в любом календаре владельца
        """
        # Получаем owner_id календаря для проверки пересечения по всем его календарям
        owner_id = self.db.get_owner_id_by_calendar(calendar_id)
        if not owner_id:
            raise ValueError("Календарь не найден")
        
        # Проверяем пересечение со ВСЕМИ календарями данного владельца
        has_overlap = self.db.check_slot_overlap_for_owner(
            owner_id=owner_id,
            start_time=start_time.isoformat(),
            end_time=end_time.isoformat()
        )
        
        if has_overlap:
            raise ValueError("Слот пересекается с существующим слотом в одном из ваших календарей")
        
        return self.db.create_slot(
            calendar_id=calendar_id,
            start_time=start_time.isoformat(),
            end_time=end_time.isoformat(),
            max_bookings=max_bookings
        )
    
    def get_slot(self, slot_id: int) -> Optional[Dict[str, Any]]:
        """
        Получение слота по ID
        
        Args:
            slot_id: ID слота
        
        Returns:
            Данные слота или None
        """
        return self.db.get_slot_by_id(slot_id)
    
    def delete_slot(self, slot_id: int) -> bool:
        """
        Удаление слота (если нет активных бронирований)
        
        Args:
            slot_id: ID слота
        
        Returns:
            True если удалено успешно
        """
        logger.info(f"Удаление слота {slot_id}")
        return self.db.delete_slot(slot_id)
    
    def update_slot(self, slot_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        """
        Обновление слота
        
        Args:
            slot_id: ID слота
            **kwargs: Поля для обновления
        
        Returns:
            Обновленный слот
        """
        return self.db.update_slot(slot_id, **kwargs)
    
    def get_access_info(self, calendar: Dict[str, Any]) -> Dict[str, str]:
        """
        Получение информации о типе доступа календаря
        
        Args:
            calendar: Данные календаря
        
        Returns:
            Словарь с emoji и текстом типа доступа
        """
        access_type = calendar.get('access_type', AccessType.PRIVATE.value)
        return {
            'emoji': ACCESS_TYPE_EMOJI.get(access_type, '🔒'),
            'text': ACCESS_TYPE_TEXT.get(access_type, 'Приватный')
        }

