"""
Сервис для работы с пользователями
"""
import logging
from typing import Optional, List, Dict, Any

from database import DatabaseManager
from constants import UserRole, UserStatus, ROLE_TEXT, ROLE_EMOJI
from config import Config

logger = logging.getLogger(__name__)


class UserService:
    """Сервис для управления пользователями с ролевой моделью"""
    
    def __init__(self, db: DatabaseManager):
        """
        Инициализация сервиса
        
        Args:
            db: Экземпляр DatabaseManager
        """
        self.db = db
    
    # === Проверки ролей ===
    
    def get_user_role(self, telegram_id: int) -> UserRole:
        """
        Получение роли пользователя
        
        Args:
            telegram_id: Telegram ID пользователя
        
        Returns:
            UserRole пользователя (NOBODY если не найден)
        """
        # Супер-админ определяется по конфигу
        if str(telegram_id) == str(Config.ADMIN_ID):
            return UserRole.SUPADMIN
        
        user = self.db.get_user_by_telegram_id(telegram_id)
        if not user:
            return UserRole.NOBODY
        
        role_str = user.get('role', 'nobody')
        try:
            return UserRole(role_str)
        except ValueError:
            return UserRole.NOBODY
    
    def is_supadmin(self, telegram_id: int) -> bool:
        """Проверка роли SUPADMIN"""
        return self.get_user_role(telegram_id) == UserRole.SUPADMIN
    
    def is_admin(self, telegram_id: int) -> bool:
        """
        Проверка роли ADMIN или выше (для обратной совместимости)
        Включает: SUPADMIN, ADMIN
        """
        role = self.get_user_role(telegram_id)
        return role in (UserRole.SUPADMIN, UserRole.ADMIN)
    
    def is_premuser(self, telegram_id: int) -> bool:
        """Проверка роли PREMUSER или выше"""
        role = self.get_user_role(telegram_id)
        return role in (UserRole.SUPADMIN, UserRole.ADMIN, UserRole.PREMUSER)
    
    def is_user(self, telegram_id: int) -> bool:
        """Проверка что пользователь имеет как минимум роль USER"""
        role = self.get_user_role(telegram_id)
        return role != UserRole.NOBODY
    
    def can_approve_users(self, telegram_id: int) -> bool:
        """Может ли пользователь аппрувить других"""
        return UserRole.can_approve_users(self.get_user_role(telegram_id))
    
    def can_assign_admin(self, telegram_id: int) -> bool:
        """Может ли пользователь назначать роль admin"""
        return UserRole.can_assign_admin(self.get_user_role(telegram_id))
    
    def can_manage_calendars(self, telegram_id: int) -> bool:
        """Может ли пользователь управлять календарями"""
        return UserRole.can_manage_calendars(self.get_user_role(telegram_id))
    
    def can_book_slots(self, telegram_id: int) -> bool:
        """Может ли пользователь бронировать слоты"""
        return UserRole.can_book_slots(self.get_user_role(telegram_id))
    
    def has_full_access(self, telegram_id: int) -> bool:
        """Имеет ли пользователь полный доступ (создание календарей и т.д.)"""
        return UserRole.has_full_access(self.get_user_role(telegram_id))
    
    # === Управление пользователями ===
    
    def get_or_create_user(
        self,
        telegram_id: int,
        username: Optional[str] = None,
        first_name: Optional[str] = None,
        last_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Получение или создание пользователя
        
        Args:
            telegram_id: Telegram ID
            username: Username пользователя
            first_name: Имя
            last_name: Фамилия
        
        Returns:
            Данные пользователя
        """
        user = self.db.get_user_by_telegram_id(telegram_id)
        
        if user:
            # Если это супер-админ, убеждаемся что роль установлена
            if str(telegram_id) == str(Config.ADMIN_ID) and user.get('role') != UserRole.SUPADMIN.value:
                self.db.update_user(user['id'], role=UserRole.SUPADMIN.value)
                user['role'] = UserRole.SUPADMIN.value
            return user
        
        # Определяем роль для нового пользователя
        if str(telegram_id) == str(Config.ADMIN_ID):
            role = UserRole.SUPADMIN
            status = UserStatus.ACTIVE
        else:
            role = UserRole.NOBODY
            status = UserStatus.PENDING
        
        return self.db.create_user(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
            status=status.value,
            role=role.value
        )
    
    def get_user_by_telegram_id(self, telegram_id: int) -> Optional[Dict[str, Any]]:
        """Получение пользователя по Telegram ID"""
        return self.db.get_user_by_telegram_id(telegram_id)
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Получение пользователя по ID в базе данных"""
        return self.db.get_user_by_id(user_id)
    
    def approve_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Одобрение пользователя (роль nobody → user)
        
        Args:
            user_id: ID пользователя
        
        Returns:
            Обновленные данные пользователя
        """
        logger.info(f"Одобрение пользователя {user_id}")
        return self.db.update_user(
            user_id, 
            role=UserRole.USER.value,
            status=UserStatus.ACTIVE.value
        )
    
    def set_user_role(self, user_id: int, role: UserRole) -> Optional[Dict[str, Any]]:
        """
        Установка роли пользователю
        
        Args:
            user_id: ID пользователя
            role: Новая роль
        
        Returns:
            Обновленные данные пользователя
        """
        logger.info(f"Изменение роли пользователя {user_id} на {role.value}")
        
        # Для ролей с доступом устанавливаем active статус
        if role != UserRole.NOBODY:
            return self.db.update_user(
                user_id, 
                role=role.value,
                status=UserStatus.ACTIVE.value
            )
        else:
            return self.db.update_user(
                user_id, 
                role=role.value,
                status=UserStatus.PENDING.value
            )
    
    def block_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Блокировка пользователя (роль → nobody)"""
        logger.info(f"Блокировка пользователя {user_id}")
        return self.db.update_user(
            user_id, 
            role=UserRole.NOBODY.value,
            status=UserStatus.BLOCKED.value
        )
    
    def get_pending_users(self) -> List[Dict[str, Any]]:
        """Получение списка пользователей, ожидающих подтверждения (role=nobody)"""
        return self.db.get_users_by_role(UserRole.NOBODY.value)
    
    def is_user_active(self, telegram_id: int) -> bool:
        """
        Проверка, имеет ли пользователь активный статус (role != nobody)
        
        Для обратной совместимости
        """
        return self.can_book_slots(telegram_id)
    
    def find_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Поиск пользователя по username"""
        return self.db.find_user_by_username(username)
    
    # === Устаревшие методы (для обратной совместимости) ===
    
    def set_admin_status(self, user_id: int, is_admin: bool = True) -> Optional[Dict[str, Any]]:
        """
        DEPRECATED: Используйте set_user_role()
        Установка роли admin
        """
        if is_admin:
            return self.set_user_role(user_id, UserRole.ADMIN)
        else:
            return self.set_user_role(user_id, UserRole.USER)
    
    # === Утилиты ===
    
    def get_user_display_name(self, user: Dict[str, Any]) -> str:
        """Получение отображаемого имени (@username или first_name)"""
        username = user.get('username', '')
        first_name = user.get('first_name', 'Неизвестно')
        
        if username:
            return f"@{username}" if not username.startswith('@') else username
        return first_name
    
    def get_role_display(self, user: Dict[str, Any]) -> str:
        """
        Получение отображаемой роли пользователя с эмодзи
        
        Args:
            user: Данные пользователя
        
        Returns:
            Строка вида "👑 Супер-админ"
        """
        role_str = user.get('role', 'nobody')
        emoji = ROLE_EMOJI.get(role_str, '❓')
        text = ROLE_TEXT.get(role_str, 'Неизвестно')
        return f"{emoji} {text}"
    
    def get_all_admins(self) -> List[Dict[str, Any]]:
        """Получение списка всех админов (supadmin + admin)"""
        supadmins = self.db.get_users_by_role(UserRole.SUPADMIN.value)
        admins = self.db.get_users_by_role(UserRole.ADMIN.value)
        return supadmins + admins

