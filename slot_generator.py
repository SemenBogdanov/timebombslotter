"""
Сервис для генерации слотов в календарях
"""
from datetime import datetime, date, timedelta, time
from typing import Dict, List, Optional
import logging

from database import DatabaseManager

logger = logging.getLogger(__name__)


class SlotGenerationResult:
    """DTO для результата генерации слотов"""
    
    def __init__(self, created: int = 0, skipped: int = 0):
        """
        Инициализация результата
        
        Args:
            created: Количество созданных слотов
            skipped: Количество пропущенных слотов
        """
        self.created = created
        self.skipped = skipped
    
    def to_dict(self) -> Dict[str, int]:
        """
        Преобразование в словарь
        
        Returns:
            Словарь с результатами
        """
        return {
            'created': self.created,
            'skipped': self.skipped
        }
    
    def __repr__(self) -> str:
        return f"SlotGenerationResult(created={self.created}, skipped={self.skipped})"


class SlotGenerationService:
    """Сервис для генерации слотов в календарях"""
    
    def __init__(self, db: DatabaseManager):
        """
        Инициализация сервиса
        
        Args:
            db: Экземпляр DatabaseManager
        """
        self.db = db
    
    def generate_slots_batch(
        self,
        calendar_id: int,
        date_range_start: date,
        date_range_end: date,
        start_from: Optional[datetime] = None,
    ) -> SlotGenerationResult:
        """
        Генерация слотов для календаря в указанном диапазоне дат
        
        Проверяет пересечение со ВСЕМИ календарями владельца,
        чтобы избежать дублирования слотов на граничном времени
        (например, 18:00 для календарей 09:00-18:00 и 18:00-09:00).
        
        Args:
            calendar_id: ID календаря
            date_range_start: Начальная дата диапазона
            date_range_end: Конечная дата диапазона (включительно)
            start_from: Опциональное время начала (для "сегодня с ближайшего часа")
        
        Returns:
            SlotGenerationResult с количеством созданных и пропущенных слотов
        """
        result = SlotGenerationResult()
        
        # Получаем настройки календаря
        calendar = self.db.get_calendar_by_id(calendar_id)
        if not calendar:
            logger.error(f"Календарь {calendar_id} не найден")
            return result
        
        # Получаем owner_id для проверки пересечения по всем календарям владельца
        owner_id = calendar.get('owner_id')
        if not owner_id:
            logger.error(f"У календаря {calendar_id} не найден владелец")
            return result
        
        # Получаем настройки по умолчанию
        default_start_time = self._parse_time(
            calendar.get('default_start_time'),
            default=time(10, 0)
        )
        default_end_time = self._parse_time(
            calendar.get('default_end_time'),
            default=time(19, 0)
        )
        slot_duration_minutes = calendar.get('slot_duration_minutes', 60)
        
        logger.info(
            f"Генерация слотов для календаря {calendar_id}: "
            f"{date_range_start} - {date_range_end}, "
            f"время: {default_start_time} - {default_end_time}, "
            f"длительность: {slot_duration_minutes} мин"
        )
        
        # Список слотов для вставки
        slots_to_insert: List[Dict] = []
        
        # Итерируемся по дням в диапазоне
        current_date = date_range_start
        while current_date <= date_range_end:
            # Создаем datetime для начала и конца рабочего дня
            day_start = datetime.combine(current_date, default_start_time)
            
            # Обрабатываем случай, когда время работы переходит через полночь
            if default_end_time < default_start_time:
                day_end = datetime.combine(current_date + timedelta(days=1), default_end_time)
            else:
                day_end = datetime.combine(current_date, default_end_time)
            
            # Если указан start_from (для варианта "сегодня с ближайшего часа")
            if start_from and current_date == start_from.date():
                if start_from > day_start:
                    day_start = start_from
            
            # Итерируемся по времени с шагом slot_duration
            current_time = day_start
            slot_duration = timedelta(minutes=slot_duration_minutes)
            
            while current_time + slot_duration <= day_end:
                slot_start = current_time
                slot_end = current_time + slot_duration
                
                # Проверяем пересечение со ВСЕМИ календарями данного владельца
                has_overlap = self.db.check_slot_overlap_for_owner(
                    owner_id=owner_id,
                    start_time=slot_start.isoformat(),
                    end_time=slot_end.isoformat()
                )
                
                if not has_overlap:
                    slots_to_insert.append({
                        'calendar_id': calendar_id,
                        'start_time': slot_start.isoformat(),
                        'end_time': slot_end.isoformat(),
                        'max_bookings': 1
                    })
                else:
                    result.skipped += 1
                    logger.debug(
                        f"Слот пропущен из-за пересечения в календарях владельца: "
                        f"{slot_start.isoformat()} - {slot_end.isoformat()}"
                    )
                
                current_time += slot_duration
            
            current_date += timedelta(days=1)
        
        # Выполняем bulk insert
        if slots_to_insert:
            try:
                inserted_count = self.db.bulk_insert_slots(slots_to_insert)
                result.created = inserted_count
                logger.info(
                    f"Создано слотов: {result.created}, "
                    f"пропущено: {result.skipped}"
                )
            except Exception as e:
                logger.error(f"Ошибка при bulk insert слотов: {e}")
                result.skipped += len(slots_to_insert)
        else:
            logger.info("Нет слотов для создания")
        
        return result
    
    def _parse_time(self, value, default: time) -> time:
        """
        Парсинг времени из значения базы данных
        
        Args:
            value: Значение (может быть str, time или None)
            default: Значение по умолчанию
        
        Returns:
            Объект time
        """
        if isinstance(value, time):
            return value
        
        if isinstance(value, str):
            try:
                time_parts = value.split(':')
                hour = int(time_parts[0])
                minute = int(time_parts[1]) if len(time_parts) > 1 else 0
                second = int(time_parts[2]) if len(time_parts) > 2 else 0
                return time(hour, minute, second)
            except (ValueError, IndexError):
                pass
        
        return default
