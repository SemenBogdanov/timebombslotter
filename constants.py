"""
Константы и перечисления для приложения TimeBomb Slotter
"""
from enum import Enum


class UserRole(str, Enum):
    """
    Роли пользователей (иерархия прав доступа)
    
    supadmin - Супер-админ: аппрув пользователей, назначение admin, весь функционал
    admin    - Админ: аппрув пользователей, весь функционал, НЕ может назначать admin
    premuser - Премиум: весь функционал, НЕ может аппрувить и назначать роли
    user     - Пользователь: только бронь публичных календарей и просмотр своих записей
    nobody   - Неподтверждённый: ожидает аппрува, нет доступа к функционалу
    """
    SUPADMIN = 'supadmin'
    ADMIN = 'admin'
    PREMUSER = 'premuser'
    USER = 'user'
    NOBODY = 'nobody'
    
    def __str__(self) -> str:
        return self.value
    
    @classmethod
    def can_approve_users(cls, role: 'UserRole') -> bool:
        """Может ли роль аппрувить пользователей"""
        return role in (cls.SUPADMIN, cls.ADMIN)
    
    @classmethod
    def can_assign_admin(cls, role: 'UserRole') -> bool:
        """Может ли роль назначать admin"""
        return role == cls.SUPADMIN
    
    @classmethod
    def can_manage_calendars(cls, role: 'UserRole') -> bool:
        """Может ли роль управлять календарями (создавать, редактировать)"""
        return role in (cls.SUPADMIN, cls.ADMIN, cls.PREMUSER)
    
    @classmethod
    def can_book_slots(cls, role: 'UserRole') -> bool:
        """Может ли роль бронировать слоты"""
        return role in (cls.SUPADMIN, cls.ADMIN, cls.PREMUSER, cls.USER)
    
    @classmethod
    def has_full_access(cls, role: 'UserRole') -> bool:
        """Имеет ли роль полный доступ к функционалу"""
        return role in (cls.SUPADMIN, cls.ADMIN, cls.PREMUSER)


class UserStatus(str, Enum):
    """Статусы пользователя (deprecated, используйте UserRole)"""
    PENDING = 'pending'
    ACTIVE = 'active'
    BLOCKED = 'blocked'
    
    def __str__(self) -> str:
        return self.value


class SlotStatus(str, Enum):
    """Статусы слота"""
    AVAILABLE = 'available'
    ON_HOLD = 'on_hold'
    BOOKED = 'booked'
    DELETED = 'deleted'
    
    def __str__(self) -> str:
        return self.value


class BookingStatus(str, Enum):
    """Статусы бронирования"""
    PENDING = 'pending'
    APPROVED = 'approved'
    CONFIRMED = 'confirmed'
    REJECTED = 'rejected'
    CANCELLED = 'cancelled'
    
    def __str__(self) -> str:
        return self.value


class AccessType(str, Enum):
    """Типы доступа к календарю"""
    PRIVATE = 'private'
    PUBLIC = 'public'
    SHARED = 'shared'
    
    def __str__(self) -> str:
        return self.value


# Названия дней недели на русском
WEEKDAYS_RU: dict[str, str] = {
    'Monday': 'Пн',
    'Tuesday': 'Вт',
    'Wednesday': 'Ср',
    'Thursday': 'Чт',
    'Friday': 'Пт',
    'Saturday': 'Сб',
    'Sunday': 'Вс'
}

# Полные названия дней недели на русском
WEEKDAYS_RU_FULL: dict[str, str] = {
    'Monday': 'Понедельник',
    'Tuesday': 'Вторник',
    'Wednesday': 'Среда',
    'Thursday': 'Четверг',
    'Friday': 'Пятница',
    'Saturday': 'Суббота',
    'Sunday': 'Воскресенье'
}

# Настройки по умолчанию
DEFAULT_START_TIME = '10:00'
DEFAULT_END_TIME = '19:00'
DEFAULT_SLOT_DURATION_MINUTES = 60
DEFAULT_MAX_BOOKINGS_PER_SLOT = 1

# Ограничения
MAX_DATES_TO_SHOW = 30
MAX_BUTTON_TEXT_LENGTH = 60

# Эмодзи для статусов
STATUS_EMOJI: dict[str, str] = {
    'available': '🟢',
    'on_hold': '🟡',
    'booked': '🔴',
    'pending': '🟡',
    'approved': '✅',
    'confirmed': '✅',
    'rejected': '❌',
    'cancelled': '❌',
    'active': '✅',
    'blocked': '🚫',
}

# Эмодзи для статусов слотов
SLOT_STATUS_EMOJI: dict[str, str] = {
    'available': '🟢',
    'on_hold': '🟡',
    'booked': '🔴',
    'deleted': '🗑️',
}

# Эмодзи для типов доступа
ACCESS_TYPE_EMOJI: dict[str, str] = {
    'private': '🔒',
    'public': '🌐',
    'shared': '👥',
}

# Тексты для типов доступа
ACCESS_TYPE_TEXT: dict[str, str] = {
    'private': 'Приватный',
    'public': 'Публичный',
    'shared': 'Расшаренный',
}

# Эмодзи для ролей пользователей
ROLE_EMOJI: dict[str, str] = {
    'supadmin': '👑',
    'admin': '⚡️',
    'premuser': '💎',
    'user': '👤',
    'nobody': '⏳',
}

# Тексты для ролей пользователей
ROLE_TEXT: dict[str, str] = {
    'supadmin': 'Супер-админ',
    'admin': 'Админ',
    'premuser': 'Премиум',
    'user': 'Пользователь',
    'nobody': 'Ожидает подтверждения',
}

