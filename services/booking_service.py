"""
Сервис для работы с бронированиями
"""
import logging
from typing import Optional, List, Dict, Any

from database import DatabaseManager
from constants import BookingStatus, SlotStatus

logger = logging.getLogger(__name__)


class BookingService:
    """Сервис для управления бронированиями"""
    
    def __init__(self, db: DatabaseManager):
        """
        Инициализация сервиса
        
        Args:
            db: Экземпляр DatabaseManager
        """
        self.db = db
    
    def create_booking(
        self,
        slot_id: int,
        user_id: int,
        description: Optional[str] = None,
        auto_approve: bool = False
    ) -> Dict[str, Any]:
        """
        Создание бронирования
        
        Args:
            slot_id: ID слота
            user_id: ID пользователя
            description: Описание бронирования
            auto_approve: Автоматическое подтверждение (для владельцев)
        
        Returns:
            Созданное бронирование
        
        Raises:
            ValueError: Если слот недоступен или уже есть бронирование
        """
        status = BookingStatus.APPROVED if auto_approve else BookingStatus.PENDING
        
        logger.info(
            f"Создание бронирования: slot={slot_id}, user={user_id}, "
            f"status={status.value}"
        )
        
        return self.db.create_booking(
            slot_id=slot_id,
            user_id=user_id,
            status=status.value,
            description=description
        )
    
    def get_booking(self, booking_id: int) -> Optional[Dict[str, Any]]:
        """
        Получение бронирования по ID
        
        Args:
            booking_id: ID бронирования
        
        Returns:
            Данные бронирования или None
        """
        return self.db.get_booking_by_id(booking_id)
    
    def get_user_bookings(self, user_id: int) -> List[Dict[str, Any]]:
        """
        Получение всех бронирований пользователя
        
        Args:
            user_id: ID пользователя
        
        Returns:
            Список бронирований
        """
        return self.db.get_bookings_by_user(user_id)
    
    def get_slot_bookings(self, slot_id: int) -> List[Dict[str, Any]]:
        """
        Получение всех бронирований слота
        
        Args:
            slot_id: ID слота
        
        Returns:
            Список бронирований
        """
        return self.db.get_bookings_by_slot(slot_id)
    
    def approve_booking(self, booking_id: int) -> Optional[Dict[str, Any]]:
        """
        Подтверждение бронирования
        
        Args:
            booking_id: ID бронирования
        
        Returns:
            Обновленное бронирование
        """
        logger.info(f"Подтверждение бронирования {booking_id}")
        return self.db.approve_booking(booking_id)
    
    def reject_booking(self, booking_id: int) -> bool:
        """
        Отклонение бронирования
        
        Args:
            booking_id: ID бронирования
        
        Returns:
            True если отклонено успешно
        """
        logger.info(f"Отклонение бронирования {booking_id}")
        return self.db.reject_booking(booking_id)
    
    def cancel_booking(self, booking_id: int) -> bool:
        """
        Отмена бронирования
        
        Args:
            booking_id: ID бронирования
        
        Returns:
            True если отменено успешно
        """
        logger.info(f"Отмена бронирования {booking_id}")
        
        booking = self.db.get_booking_by_id(booking_id)
        if not booking:
            return False
        
        slot_id = booking.get('slot_id')
        
        # Удаляем бронирование
        success = self.db.delete_booking(booking_id)
        
        if success and slot_id:
            # Возвращаем слот в доступное состояние
            self.db.update_slot(slot_id, status=SlotStatus.AVAILABLE.value)
        
        return success
    
    def has_user_booking_for_slot(self, slot_id: int, user_id: int) -> bool:
        """
        Проверка, есть ли у пользователя бронирование на слот
        
        Args:
            slot_id: ID слота
            user_id: ID пользователя
        
        Returns:
            True если бронирование существует
        """
        bookings = self.db.get_bookings_by_slot(slot_id)
        return any(b.get('user_id') == user_id for b in bookings)
    
    def is_slot_available(self, slot_id: int) -> bool:
        """
        Проверка доступности слота для бронирования
        
        Args:
            slot_id: ID слота
        
        Returns:
            True если слот доступен
        """
        slot = self.db.get_slot_by_id(slot_id)
        if not slot:
            return False
        
        return (
            slot.get('status') == SlotStatus.AVAILABLE.value and
            slot.get('is_available', True) and
            slot.get('current_bookings', 0) < slot.get('max_bookings', 1)
        )
    
    def get_booking_with_details(self, booking_id: int) -> Optional[Dict[str, Any]]:
        """
        Получение бронирования с деталями (слот, пользователь, календарь)
        
        Args:
            booking_id: ID бронирования
        
        Returns:
            Данные бронирования с дополнительной информацией
        """
        booking = self.db.get_booking_by_id(booking_id)
        if not booking:
            return None
        
        slot = self.db.get_slot_by_id(booking.get('slot_id'))
        user = self.db.get_user_by_id(booking.get('user_id'))
        calendar = None
        
        if slot:
            calendar = self.db.get_calendar_by_id(slot.get('calendar_id'))
        
        return {
            'booking': booking,
            'slot': slot,
            'user': user,
            'calendar': calendar
        }

