"""
Модуль для управления подключением к базе данных PostgreSQL
Использует паттерн Singleton для единственного экземпляра подключения
"""
import psycopg2
from psycopg2 import pool
from psycopg2.extras import RealDictCursor
from contextlib import contextmanager
from typing import Optional, List, Dict, Any
import logging

from config import Config

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    Класс для управления подключением к базе данных PostgreSQL
    Реализует паттерн Singleton
    """
    _instance = None
    _connection_pool = None
    
    def __new__(cls):
        """Реализация паттерна Singleton"""
        if cls._instance is None:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Инициализация пула подключений"""
        if self._connection_pool is None:
            try:
                # Нормализуем DB_URI: убираем +psycopg2 если есть (psycopg2 не поддерживает этот формат)
                db_uri = Config.DB_URI
                if db_uri and db_uri.startswith('postgresql+psycopg2://'):
                    db_uri = db_uri.replace('postgresql+psycopg2://', 'postgresql://', 1)
                
                self._connection_pool = psycopg2.pool.ThreadedConnectionPool(
                    minconn=1,
                    maxconn=10,
                    dsn=db_uri
                )
                logger.info("Пул подключений к базе данных создан успешно")
            except Exception as e:
                logger.error(f"Ошибка при создании пула подключений: {e}")
                raise
    
    @contextmanager
    def get_connection(self):
        """
        Контекстный менеджер для получения подключения из пула
        Автоматически возвращает подключение в пул после использования
        """
        conn = None
        try:
            conn = self._connection_pool.getconn()
            yield conn
            conn.commit()
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Ошибка при работе с базой данных: {e}")
            raise
        finally:
            if conn:
                self._connection_pool.putconn(conn)
    
    def execute_query(self, query: str, params: Optional[tuple] = None, fetch: bool = False) -> Optional[List[Dict[str, Any]]]:
        """
        Выполнение SQL запроса
        
        Args:
            query: SQL запрос
            params: Параметры для запроса
            fetch: Если True, возвращает результаты запроса
        
        Returns:
            Список словарей с результатами или None
        """
        try:
            with self.get_connection() as conn:
                with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                    cursor.execute(query, params)
                    if fetch:
                        result = cursor.fetchall()
                        return result
                    return None
        except Exception as e:
            # Логируем контекст SQL-запроса для упрощения отладки
            query_preview = (query or '').replace('\n', ' ')[:100] if query else ''
            logger.error(
                f"Ошибка SQL запроса: '{query_preview}...' "
                f"Параметры: {params}. Ошибка: {e}"
            )
            raise
    
    def execute_one(self, query: str, params: Optional[tuple] = None) -> Optional[Dict[str, Any]]:
        """
        Выполнение SQL запроса с возвратом одной записи
        
        Args:
            query: SQL запрос
            params: Параметры для запроса
        
        Returns:
            Словарь с результатом или None
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, params)
                return cursor.fetchone()
    
    # CRUD операции для Users
    def create_user(self, telegram_id: int, username: Optional[str] = None, 
                   first_name: Optional[str] = None, last_name: Optional[str] = None,
                   status: str = 'pending', role: str = 'nobody') -> Dict[str, Any]:
        """Создание нового пользователя"""
        query = """
            INSERT INTO users (telegram_id, username, first_name, last_name, status, role)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (telegram_id) 
            DO UPDATE SET 
                username = EXCLUDED.username,
                first_name = EXCLUDED.first_name,
                last_name = EXCLUDED.last_name,
                updated_at = CURRENT_TIMESTAMP
            RETURNING *
        """
        return self.execute_one(query, (telegram_id, username, first_name, last_name, status, role))
    
    def get_pending_users(self) -> List[Dict[str, Any]]:
        """Получение всех пользователей со статусом pending"""
        query = "SELECT * FROM users WHERE status = 'pending' ORDER BY created_at DESC"
        return self.execute_query(query, fetch=True) or []
    
    def get_users_by_role(self, role: str) -> List[Dict[str, Any]]:
        """
        Получение всех пользователей с указанной ролью
        
        Args:
            role: Роль пользователя (supadmin, admin, premuser, user, nobody)
        
        Returns:
            Список пользователей
        """
        query = "SELECT * FROM users WHERE role = %s ORDER BY created_at DESC"
        return self.execute_query(query, (role,), fetch=True) or []
    
    def get_user_by_telegram_id(self, telegram_id: int) -> Optional[Dict[str, Any]]:
        """Получение пользователя по Telegram ID"""
        query = "SELECT * FROM users WHERE telegram_id = %s"
        return self.execute_one(query, (telegram_id,))
    
    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Получение пользователя по ID"""
        query = "SELECT * FROM users WHERE id = %s"
        return self.execute_one(query, (user_id,))
    
    def update_user(self, user_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        """Обновление данных пользователя"""
        if not kwargs:
            return None
        
        set_clauses = [f"{key} = %s" for key in kwargs.keys()]
        values = list(kwargs.values()) + [user_id]
        
        query = f"""
            UPDATE users 
            SET {', '.join(set_clauses)}
            WHERE id = %s
            RETURNING *
        """
        return self.execute_one(query, tuple(values))
    
    def delete_user(self, user_id: int) -> bool:
        """Удаление пользователя"""
        query = "DELETE FROM users WHERE id = %s"
        self.execute_query(query, (user_id,))
        return True
    
    # CRUD операции для Calendars
    def create_calendar(self, name: str, owner_id: int, description: Optional[str] = None) -> Dict[str, Any]:
        """Создание нового календаря"""
        query = """
            INSERT INTO calendars (name, description, owner_id)
            VALUES (%s, %s, %s)
            RETURNING *
        """
        return self.execute_one(query, (name, description, owner_id))
    
    def get_calendar_by_id(self, calendar_id: int) -> Optional[Dict[str, Any]]:
        """Получение календаря по ID"""
        query = "SELECT * FROM calendars WHERE id = %s"
        return self.execute_one(query, (calendar_id,))
    
    def get_calendars_by_owner(self, owner_id: int) -> List[Dict[str, Any]]:
        """Получение всех календарей владельца"""
        query = "SELECT * FROM calendars WHERE owner_id = %s ORDER BY created_at DESC"
        return self.execute_query(query, (owner_id,), fetch=True) or []
    
    def get_available_calendars(self) -> List[Dict[str, Any]]:
        """Получение всех активных календарей, доступных для бронирования"""
        query = """
            SELECT DISTINCT c.* 
            FROM calendars c
            INNER JOIN slots s ON s.calendar_id = c.id
            WHERE c.is_active = TRUE 
            AND s.is_available = TRUE 
            AND s.status = 'available'
            AND s.current_bookings < s.max_bookings
            AND s.start_time >= CURRENT_TIMESTAMP
            ORDER BY c.name ASC
        """
        return self.execute_query(query, fetch=True) or []
    
    def get_user_accessible_calendars(self, user_id: int) -> List[Dict[str, Any]]:
        """
        Получение всех календарей, доступных пользователю, с доступными слотами
        
        Логика:
        - Календари, где owner_id == user_id (владелец)
        - Календари с access_type == 'public' (публичные)
        - Календари, где user_id присутствует в calendar_permissions (расшаренные)
        - Только календари, у которых есть доступные слоты (status='available', is_available=TRUE)
        
        Args:
            user_id: ID пользователя
        
        Returns:
            Список календарей с информацией о владельце
        """
        query = """
            SELECT DISTINCT 
                c.*,
                u.telegram_id as owner_telegram_id,
                u.username as owner_username,
                u.first_name as owner_first_name
            FROM calendars c
            LEFT JOIN users u ON c.owner_id = u.id
            LEFT JOIN calendar_permissions cp ON c.id = cp.calendar_id AND cp.user_id = %s
            INNER JOIN slots s ON s.calendar_id = c.id
            WHERE c.is_active = TRUE
            AND (
                c.owner_id = %s
                OR c.access_type = 'public'
                OR cp.user_id IS NOT NULL
            )
            AND s.is_available = TRUE
            AND s.status = 'available'
            AND s.current_bookings < s.max_bookings
            AND s.start_time >= CURRENT_TIMESTAMP
            ORDER BY c.name ASC
        """
        return self.execute_query(query, (user_id, user_id), fetch=True) or []
    
    # CRUD операции для Calendar Permissions
    def add_calendar_permission(self, calendar_id: int, user_id: int) -> Dict[str, Any]:
        """Добавление права доступа пользователю к календарю"""
        query = """
            INSERT INTO calendar_permissions (calendar_id, user_id)
            VALUES (%s, %s)
            ON CONFLICT (calendar_id, user_id) DO NOTHING
            RETURNING *
        """
        return self.execute_one(query, (calendar_id, user_id))
    
    def remove_calendar_permission(self, calendar_id: int, user_id: int) -> bool:
        """Удаление права доступа пользователя к календарю"""
        query = """
            DELETE FROM calendar_permissions 
            WHERE calendar_id = %s AND user_id = %s
        """
        self.execute_query(query, (calendar_id, user_id))
        return True
    
    def get_calendar_permissions(self, calendar_id: int) -> List[Dict[str, Any]]:
        """Получение списка пользователей с доступом к календарю"""
        query = """
            SELECT cp.*, u.telegram_id, u.username, u.first_name, u.last_name
            FROM calendar_permissions cp
            JOIN users u ON cp.user_id = u.id
            WHERE cp.calendar_id = %s
            ORDER BY cp.created_at ASC
        """
        return self.execute_query(query, (calendar_id,), fetch=True) or []
    
    def find_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Поиск пользователя по username (без @)"""
        # Убираем @ если есть
        username_clean = username.lstrip('@')
        query = "SELECT * FROM users WHERE username = %s OR username = %s"
        return self.execute_one(query, (username_clean, f"@{username_clean}"))
    
    def update_calendar(self, calendar_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        """Обновление календаря"""
        if not kwargs:
            return None
        
        set_clauses = [f"{key} = %s" for key in kwargs.keys()]
        values = list(kwargs.values()) + [calendar_id]
        
        query = f"""
            UPDATE calendars 
            SET {', '.join(set_clauses)}
            WHERE id = %s
            RETURNING *
        """
        return self.execute_one(query, tuple(values))
    
    def delete_calendar(self, calendar_id: int) -> bool:
        """Удаление календаря"""
        query = "DELETE FROM calendars WHERE id = %s"
        self.execute_query(query, (calendar_id,))
        return True
    
    def check_slot_overlap(self, calendar_id: int, start_time: str, end_time: str) -> bool:
        """
        Проверка пересечения временных интервалов слотов в календаре
        
        Проверяет все слоты (кроме удаленных), чтобы предотвратить дубликаты
        независимо от статуса (available, booked, on_hold и т.д.)
        
        Формула пересечения: (new_start < existing_end) AND (new_end > existing_start)
        Это означает, что интервалы пересекаются, если начало одного меньше конца другого
        И конец одного больше начала другого.
        
        Args:
            calendar_id: ID календаря
            start_time: Начало нового временного интервала (ISO format или TIMESTAMP)
            end_time: Конец нового временного интервала (ISO format или TIMESTAMP)
        
        Returns:
            True если есть пересечение, False если нет
        """
        query = """
            SELECT EXISTS(
                SELECT 1 
                FROM slots 
                WHERE calendar_id = %s 
                AND status != 'deleted'
                AND (
                    (start_time < %s AND end_time > %s)
                )
            ) as has_overlap
        """
        # Правильная формула пересечения интервалов (строгое пересечение, без касания):
        # Существующий интервал пересекается с новым, если:
        # начало существующего < конец нового И конец существующего > начало нового
        # Это позволяет слоту заканчиваться в 18:00, а следующему начинаться в 18:00 (касание, не пересечение)
        # Параметры: calendar_id, new_end_time, new_start_time
        result = self.execute_one(query, (calendar_id, end_time, start_time))
        return result.get('has_overlap', False) if result else False
    
    def check_slot_overlap_for_owner(
        self, 
        owner_id: int, 
        start_time: str, 
        end_time: str,
        exclude_slot_id: Optional[int] = None
    ) -> bool:
        """
        Проверка пересечения временных интервалов слотов ВСЕХ календарей владельца.
        
        Эта проверка необходима для предотвращения дублирования слотов между
        разными календарями одного владельца (например, "Рабочий" 09:00-18:00
        и "Личный" 18:00-09:00 — слот на 18:00 не должен создаваться в обоих).
        
        Формула пересечения: (new_start < existing_end) AND (new_end > existing_start)
        Позволяет "касание" (один слот заканчивается в 18:00, другой начинается в 18:00).
        
        Args:
            owner_id: ID владельца календарей (users.id)
            start_time: Начало нового временного интервала (ISO format или TIMESTAMP)
            end_time: Конец нового временного интервала (ISO format или TIMESTAMP)
            exclude_slot_id: ID слота для исключения из проверки (при редактировании)
        
        Returns:
            True если есть пересечение, False если нет
        """
        if exclude_slot_id:
            query = """
                SELECT EXISTS(
                    SELECT 1 
                    FROM slots s
                    INNER JOIN calendars c ON s.calendar_id = c.id
                    WHERE c.owner_id = %s 
                    AND s.status != 'deleted'
                    AND s.id != %s
                    AND (s.start_time < %s AND s.end_time > %s)
                ) as has_overlap
            """
            result = self.execute_one(query, (owner_id, exclude_slot_id, end_time, start_time))
        else:
            query = """
                SELECT EXISTS(
                    SELECT 1 
                    FROM slots s
                    INNER JOIN calendars c ON s.calendar_id = c.id
                    WHERE c.owner_id = %s 
                    AND s.status != 'deleted'
                    AND (s.start_time < %s AND s.end_time > %s)
                ) as has_overlap
            """
            result = self.execute_one(query, (owner_id, end_time, start_time))
        
        return result.get('has_overlap', False) if result else False
    
    def get_owner_id_by_calendar(self, calendar_id: int) -> Optional[int]:
        """
        Получение owner_id календаря по его ID
        
        Args:
            calendar_id: ID календаря
        
        Returns:
            owner_id владельца или None
        """
        query = "SELECT owner_id FROM calendars WHERE id = %s"
        result = self.execute_one(query, (calendar_id,))
        return result.get('owner_id') if result else None
    
    # CRUD операции для Slots
    def create_slot(self, calendar_id: int, start_time: str, end_time: str, 
                   max_bookings: int = 1) -> Dict[str, Any]:
        """Создание нового слота"""
        query = """
            INSERT INTO slots (calendar_id, start_time, end_time, max_bookings)
            VALUES (%s, %s, %s, %s)
            RETURNING *
        """
        return self.execute_one(query, (calendar_id, start_time, end_time, max_bookings))
    
    def bulk_insert_slots(self, slots: List[Dict[str, Any]]) -> int:
        """
        Множественная вставка слотов для производительности
        
        Args:
            slots: Список словарей с данными слотов. Каждый словарь должен содержать:
                - calendar_id: int
                - start_time: str (ISO format или TIMESTAMP)
                - end_time: str (ISO format или TIMESTAMP)
                - max_bookings: int (опционально, по умолчанию 1)
        
        Returns:
            Количество вставленных записей
        """
        if not slots:
            return 0
        
        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                # Используем execute_values для bulk insert
                from psycopg2.extras import execute_values
                
                # Подготавливаем данные для вставки
                values = []
                for slot in slots:
                    max_bookings = slot.get('max_bookings', 1)
                    values.append((
                        slot['calendar_id'],
                        slot['start_time'],
                        slot['end_time'],
                        max_bookings
                    ))
                
                # Выполняем bulk insert
                insert_query = """
                    INSERT INTO slots (calendar_id, start_time, end_time, max_bookings)
                    VALUES %s
                """
                
                execute_values(
                    cursor,
                    insert_query,
                    values,
                    template=None,
                    page_size=100
                )
                
                conn.commit()
                return len(values)
    
    def get_slot_by_id(self, slot_id: int) -> Optional[Dict[str, Any]]:
        """Получение слота по ID"""
        query = "SELECT * FROM slots WHERE id = %s"
        return self.execute_one(query, (slot_id,))
    
    def get_slots_by_calendar(self, calendar_id: int) -> List[Dict[str, Any]]:
        """Получение всех слотов календаря"""
        query = """
            SELECT * FROM slots 
            WHERE calendar_id = %s 
            ORDER BY start_time ASC
        """
        return self.execute_query(query, (calendar_id,), fetch=True) or []
    
    def get_available_slots(self, calendar_id: int) -> List[Dict[str, Any]]:
        """Получение доступных слотов календаря"""
        query = """
            SELECT * FROM slots 
            WHERE calendar_id = %s 
            AND is_available = TRUE 
            AND status = 'available'
            AND current_bookings < max_bookings
            AND start_time >= CURRENT_TIMESTAMP
            ORDER BY start_time ASC
        """
        return self.execute_query(query, (calendar_id,), fetch=True) or []
    
    def get_available_dates_for_calendar(self, calendar_id: int) -> List[str]:
        """Получение списка дат с доступными слотами для календаря"""
        query = """
            SELECT DISTINCT DATE(start_time) as date
            FROM slots
            WHERE calendar_id = %s
            AND is_available = TRUE
            AND status = 'available'
            AND current_bookings < max_bookings
            AND start_time >= CURRENT_TIMESTAMP
            ORDER BY date ASC
            LIMIT 30
        """
        results = self.execute_query(query, (calendar_id,), fetch=True) or []
        return [str(row['date']) for row in results]
    
    def get_all_dates_for_calendar(self, calendar_id: int) -> List[str]:
        """Получение списка всех дат со слотами для календаря (включая занятые)"""
        query = """
            SELECT DISTINCT DATE(start_time) as date
            FROM slots
            WHERE calendar_id = %s
            ORDER BY date ASC
            LIMIT 60
        """
        results = self.execute_query(query, (calendar_id,), fetch=True) or []
        return [str(row['date']) for row in results]
    
    def get_slots_by_date(self, calendar_id: int, date: str) -> List[Dict[str, Any]]:
        """Получение доступных слотов календаря на конкретную дату"""
        query = """
            SELECT * FROM slots
            WHERE calendar_id = %s
            AND DATE(start_time) = %s
            AND is_available = TRUE
            AND status = 'available'
            AND current_bookings < max_bookings
            AND start_time >= CURRENT_TIMESTAMP
            ORDER BY start_time ASC
        """
        return self.execute_query(query, (calendar_id, date), fetch=True) or []
    
    def get_agenda_by_date(self, calendar_id: int, date: str) -> List[Dict[str, Any]]:
        """
        Получение повестки дня (слотов с бронированиями) на конкретную дату
        
        Args:
            calendar_id: ID календаря
            date: Дата в формате 'YYYY-MM-DD'
        
        Returns:
            Список слотов с информацией о бронированиях
        """
        query = """
            SELECT 
                s.id as slot_id,
                s.start_time,
                s.end_time,
                s.status as slot_status,
                s.is_available,
                b.id as booking_id,
                b.status as booking_status,
                b.description as booking_description,
                u.id as user_id,
                u.telegram_id,
                u.username,
                u.first_name
            FROM slots s
            LEFT JOIN bookings b ON s.id = b.slot_id
            LEFT JOIN users u ON b.user_id = u.id
            WHERE s.calendar_id = %s
            AND DATE(s.start_time) = %s
            ORDER BY s.start_time ASC
        """
        return self.execute_query(query, (calendar_id, date), fetch=True) or []
    
    def get_today_agenda_for_owner(self, owner_id: int) -> List[Dict[str, Any]]:
        """
        Получение расписания на сегодня по ВСЕМ календарям владельца.
        
        Возвращает все слоты (с бронированиями) на текущий день,
        отсортированные по времени, со всех календарей данного владельца.
        
        Args:
            owner_id: ID владельца (users.id)
        
        Returns:
            Список слотов с информацией о бронированиях и календаре
        """
        query = """
            SELECT 
                c.id as calendar_id,
                c.name as calendar_name,
                s.id as slot_id,
                s.start_time,
                s.end_time,
                s.status as slot_status,
                s.is_available,
                b.id as booking_id,
                b.status as booking_status,
                b.description as booking_description,
                bu.id as booked_user_id,
                bu.telegram_id as booked_telegram_id,
                bu.username as booked_username,
                bu.first_name as booked_first_name
            FROM calendars c
            INNER JOIN slots s ON s.calendar_id = c.id
            LEFT JOIN bookings b ON s.id = b.slot_id
            LEFT JOIN users bu ON b.user_id = bu.id
            WHERE c.owner_id = %s
            AND c.is_active = TRUE
            AND DATE(s.start_time) = CURRENT_DATE
            AND s.status != 'deleted'
            ORDER BY s.start_time ASC, c.name ASC
        """
        return self.execute_query(query, (owner_id,), fetch=True) or []
    
    def get_tomorrow_agenda_for_owner(self, owner_id: int) -> List[Dict[str, Any]]:
        """
        Получение расписания на завтра по ВСЕМ календарям владельца.
        
        Возвращает все слоты (с бронированиями) на завтрашний день,
        отсортированные по времени, со всех календарей данного владельца.
        
        Args:
            owner_id: ID владельца (users.id)
        
        Returns:
            Список слотов с информацией о бронированиях и календаре
        """
        query = """
            SELECT 
                c.id as calendar_id,
                c.name as calendar_name,
                s.id as slot_id,
                s.start_time,
                s.end_time,
                s.status as slot_status,
                s.is_available,
                b.id as booking_id,
                b.status as booking_status,
                b.description as booking_description,
                bu.id as booked_user_id,
                bu.telegram_id as booked_telegram_id,
                bu.username as booked_username,
                bu.first_name as booked_first_name
            FROM calendars c
            INNER JOIN slots s ON s.calendar_id = c.id
            LEFT JOIN bookings b ON s.id = b.slot_id
            LEFT JOIN users bu ON b.user_id = bu.id
            WHERE c.owner_id = %s
            AND c.is_active = TRUE
            AND DATE(s.start_time) = CURRENT_DATE + INTERVAL '1 day'
            AND s.status != 'deleted'
            ORDER BY s.start_time ASC, c.name ASC
        """
        return self.execute_query(query, (owner_id,), fetch=True) or []
    
    def update_slot(self, slot_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        """Обновление слота"""
        if not kwargs:
            return None
        
        set_clauses = [f"{key} = %s" for key in kwargs.keys()]
        values = list(kwargs.values()) + [slot_id]
        
        query = f"""
            UPDATE slots 
            SET {', '.join(set_clauses)}
            WHERE id = %s
            RETURNING *
        """
        return self.execute_one(query, tuple(values))
    
    def delete_slot(self, slot_id: int) -> bool:
        """
        Удаление слота (только если нет активных бронирований)
        
        Args:
            slot_id: ID слота
        
        Returns:
            True если слот удален, False если не удалось (есть бронирования)
        """
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                # Проверяем, есть ли активные бронирования
                cursor.execute("""
                    SELECT COUNT(*) as count
                    FROM bookings
                    WHERE slot_id = %s
                    AND status IN ('pending', 'approved', 'confirmed')
                """, (slot_id,))
                
                result = cursor.fetchone()
                if result and result.get('count', 0) > 0:
                    # Есть активные бронирования - не удаляем
                    return False
                
                # Удаляем слот
                cursor.execute("DELETE FROM slots WHERE id = %s", (slot_id,))
                conn.commit()
                return True
    
    # CRUD операции для Bookings
    def create_booking(self, slot_id: int, user_id: int, status: str = 'confirmed', 
                      description: Optional[str] = None) -> Dict[str, Any]:
        """Создание нового бронирования"""
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                # Проверяем, нет ли уже бронирования от этого пользователя на этот слот
                cursor.execute("""
                    SELECT id FROM bookings
                    WHERE slot_id = %s AND user_id = %s
                """, (slot_id, user_id))
                existing_booking = cursor.fetchone()
                
                if existing_booking:
                    raise ValueError("У вас уже есть бронирование на этот слот")
                
                # Проверяем доступность слота
                cursor.execute("""
                    SELECT * FROM slots 
                    WHERE id = %s 
                    AND is_available = TRUE 
                    AND status = 'available'
                    AND current_bookings < max_bookings
                """, (slot_id,))
                slot = cursor.fetchone()
                
                if not slot:
                    raise ValueError("Слот недоступен для бронирования")
                
                # Создаем бронирование
                cursor.execute("""
                    INSERT INTO bookings (slot_id, user_id, status, description)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (slot_id, user_id) DO NOTHING
                    RETURNING *
                """, (slot_id, user_id, status, description))
                
                booking = cursor.fetchone()
                
                if not booking:
                    # Если бронирование не создано из-за конфликта, проверяем еще раз
                    cursor.execute("""
                        SELECT id FROM bookings
                        WHERE slot_id = %s AND user_id = %s
                    """, (slot_id, user_id))
                    existing = cursor.fetchone()
                    if existing:
                        raise ValueError("У вас уже есть бронирование на этот слот")
                    else:
                        raise ValueError("Не удалось создать бронирование")
                
                # Если статус pending, переводим слот в on_hold
                if status == 'pending':
                    cursor.execute("""
                        UPDATE slots 
                        SET status = 'on_hold',
                            current_bookings = current_bookings + 1
                        WHERE id = %s
                    """, (slot_id,))
                else:
                    # Увеличиваем счетчик бронирований
                    cursor.execute("""
                        UPDATE slots 
                        SET current_bookings = current_bookings + 1
                        WHERE id = %s
                    """, (slot_id,))
                
                conn.commit()
                return booking
    
    def get_booking_by_id(self, booking_id: int) -> Optional[Dict[str, Any]]:
        """Получение бронирования по ID"""
        query = "SELECT * FROM bookings WHERE id = %s"
        return self.execute_one(query, (booking_id,))
    
    def get_bookings_by_user(self, user_id: int) -> List[Dict[str, Any]]:
        """Получение всех бронирований пользователя"""
        query = """
            SELECT b.*, s.start_time, s.end_time, c.name as calendar_name
            FROM bookings b
            JOIN slots s ON b.slot_id = s.id
            JOIN calendars c ON s.calendar_id = c.id
            WHERE b.user_id = %s
            ORDER BY s.start_time DESC
        """
        return self.execute_query(query, (user_id,), fetch=True) or []
    
    def get_bookings_by_slot(self, slot_id: int) -> List[Dict[str, Any]]:
        """Получение всех бронирований слота"""
        query = """
            SELECT b.*, u.telegram_id, u.username, u.first_name
            FROM bookings b
            JOIN users u ON b.user_id = u.id
            WHERE b.slot_id = %s
            ORDER BY b.created_at ASC
        """
        return self.execute_query(query, (slot_id,), fetch=True) or []
    
    def update_booking(self, booking_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        """Обновление бронирования"""
        if not kwargs:
            return None
        
        set_clauses = [f"{key} = %s" for key in kwargs.keys()]
        values = list(kwargs.values()) + [booking_id]
        
        query = f"""
            UPDATE bookings 
            SET {', '.join(set_clauses)}
            WHERE id = %s
            RETURNING *
        """
        return self.execute_one(query, tuple(values))
    
    def approve_booking(self, booking_id: int) -> Optional[Dict[str, Any]]:
        """Подтверждение бронирования"""
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                # Получаем бронирование
                cursor.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
                booking = cursor.fetchone()
                
                if not booking:
                    return None
                
                slot_id = booking['slot_id']
                
                # Обновляем статус бронирования на 'approved'
                cursor.execute("""
                    UPDATE bookings 
                    SET status = 'approved', updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s
                    RETURNING *
                """, (booking_id,))
                
                updated_booking = cursor.fetchone()
                
                # Обновляем статус слота на 'booked'
                cursor.execute("""
                    UPDATE slots 
                    SET status = 'booked'
                    WHERE id = %s
                """, (slot_id,))
                
                conn.commit()
                return updated_booking
    
    def reject_booking(self, booking_id: int) -> bool:
        """Отклонение бронирования"""
        with self.get_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                # Получаем бронирование
                cursor.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
                booking = cursor.fetchone()
                
                if not booking:
                    return False
                
                slot_id = booking['slot_id']
                
                # Удаляем бронирование (или ставим статус 'rejected')
                # Удаляем для освобождения слота
                cursor.execute("DELETE FROM bookings WHERE id = %s", (booking_id,))
                
                # Возвращаем слот в статус 'available' (free)
                cursor.execute("""
                    UPDATE slots 
                    SET status = 'available',
                        current_bookings = GREATEST(0, current_bookings - 1)
                    WHERE id = %s
                """, (slot_id,))
                
                conn.commit()
                return True
    
    def delete_booking(self, booking_id: int) -> bool:
        """Удаление бронирования"""
        with self.get_connection() as conn:
            with conn.cursor() as cursor:
                # Получаем slot_id перед удалением
                cursor.execute("SELECT slot_id FROM bookings WHERE id = %s", (booking_id,))
                result = cursor.fetchone()
                
                if result:
                    slot_id = result[0]
                    # Удаляем бронирование
                    cursor.execute("DELETE FROM bookings WHERE id = %s", (booking_id,))
                    # Уменьшаем счетчик бронирований
                    cursor.execute("""
                        UPDATE slots 
                        SET current_bookings = GREATEST(0, current_bookings - 1)
                        WHERE id = %s
                    """, (slot_id,))
                
                conn.commit()
                return True
    
    def initialize_database(self):
        """Автоматическая инициализация базы данных при первом запуске"""
        try:
            # Используем отдельное подключение с AUTOCOMMIT для выполнения скрипта
            import psycopg2
            from psycopg2 import extensions
            
            # Получаем параметры подключения из пула
            db_uri = Config.DB_URI
            if db_uri and db_uri.startswith('postgresql+psycopg2://'):
                db_uri = db_uri.replace('postgresql+psycopg2://', 'postgresql://', 1)
            
            # Создаем отдельное подключение для инициализации
            init_conn = psycopg2.connect(db_uri)
            init_conn.set_isolation_level(extensions.ISOLATION_LEVEL_AUTOCOMMIT)
            
            try:
                with init_conn.cursor() as cursor:
                    # Проверяем, существует ли таблица users
                    cursor.execute("""
                        SELECT EXISTS (
                            SELECT FROM information_schema.tables 
                            WHERE table_schema = 'public' 
                            AND table_name = 'users'
                        );
                    """)
                    exists = cursor.fetchone()[0]
                    
                    if not exists:
                        logger.info("Таблицы не найдены. Выполняю инициализацию базы данных...")
                        # Читаем и выполняем init.sql
                        import os
                        init_sql_path = os.path.join(os.path.dirname(__file__), 'init.sql')
                        if os.path.exists(init_sql_path):
                            with open(init_sql_path, 'r', encoding='utf-8') as f:
                                init_sql = f.read()
                            
                            # Удаляем только однострочные комментарии (строки, начинающиеся с --)
                            # Но сохраняем -- внутри строк (в кавычках или dollar-quotes)
                            lines = []
                            for line in init_sql.split('\n'):
                                stripped = line.strip()
                                # Пропускаем пустые строки и строки, которые полностью являются комментариями
                                if not stripped or stripped.startswith('--'):
                                    continue
                                # Удаляем комментарии в конце строки (но не внутри кавычек)
                                comment_pos = line.find('--')
                                if comment_pos >= 0:
                                    # Простая проверка: если перед -- нет нечетного количества кавычек
                                    before_comment = line[:comment_pos]
                                    # Считаем одинарные кавычки (учитывая экранирование '')
                                    single_quotes = 0
                                    i = 0
                                    while i < len(before_comment):
                                        if before_comment[i] == "'":
                                            if i + 1 < len(before_comment) and before_comment[i+1] == "'":
                                                i += 2  # Пропускаем ''
                                            else:
                                                single_quotes += 1
                                                i += 1
                                        else:
                                            i += 1
                                    
                                    # Если четное количество кавычек, то комментарий вне строки
                                    if single_quotes % 2 == 0:
                                        line = line[:comment_pos].rstrip()
                                
                                if line.strip():  # Добавляем только непустые строки
                                    lines.append(line)
                            
                            init_sql_clean = '\n'.join(lines)
                            
                            # Разбиваем SQL на команды, правильно обрабатывая dollar-quoting
                            commands = self._split_sql_commands(init_sql_clean)
                            
                            # Выполняем команды по одной
                            for i, command in enumerate(commands):
                                if command.strip():
                                    try:
                                        cursor.execute(command)
                                        logger.debug(f"Выполнена команда {i+1}/{len(commands)}")
                                    except Exception as cmd_error:
                                        error_msg = str(cmd_error).lower()
                                        # Пропускаем только ошибки "already exists" для IF NOT EXISTS
                                        if 'already exists' in error_msg or 'duplicate' in error_msg:
                                            logger.debug(f"Команда {i+1} пропущена (уже существует)")
                                        else:
                                            logger.error(f"Ошибка при выполнении команды {i+1}: {cmd_error}")
                                            logger.error(f"Команда (первые 200 символов): {command[:200]}")
                                            raise
                            
                            logger.info("База данных успешно инициализирована")
                        else:
                            logger.warning(f"Файл init.sql не найден по пути: {init_sql_path}")
                    else:
                        logger.info("База данных уже инициализирована")
                        
                        # Проверяем и применяем миграции, если нужно
                        self._apply_migrations(init_conn)
            finally:
                init_conn.close()
        except Exception as e:
            logger.error(f"Ошибка при инициализации базы данных: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # Не поднимаем исключение, чтобы бот мог продолжить работу
            logger.warning("Продолжаю работу без автоматической инициализации. Выполните init.sql вручную.")
    
    def _apply_migrations(self, conn):
        """Применение миграций для существующих баз данных"""
        migrations = [
            'migration_add_calendar_settings.sql',
            'migration_calendar_permissions.sql',
            'migration_user_roles.sql',
        ]
        
        try:
            import os
            for migration_file in migrations:
                migration_path = os.path.join(os.path.dirname(__file__), migration_file)
                if os.path.exists(migration_path):
                    try:
                        with conn.cursor() as cursor:
                            with open(migration_path, 'r', encoding='utf-8') as f:
                                migration_sql = f.read()
                            
                            # Выполняем миграцию
                            commands = self._split_sql_commands(migration_sql)
                            for command in commands:
                                if command.strip():
                                    try:
                                        cursor.execute(command)
                                    except Exception as e:
                                        # Игнорируем ошибки "уже существует" и другие некритичные ошибки
                                        error_msg = str(e).lower()
                                        if 'already exists' not in error_msg and 'duplicate' not in error_msg:
                                            logger.debug(f"Миграция {migration_file}: {e}")
                    except Exception as e:
                        logger.debug(f"Ошибка при применении миграции {migration_file}: {e}")
        except Exception as e:
            logger.debug(f"Ошибка при применении миграций: {e}")
    
    def _split_sql_commands(self, sql_text: str) -> List[str]:
        """
        Разбивает SQL текст на отдельные команды, правильно обрабатывая dollar-quoting
        
        Args:
            sql_text: SQL текст для разбора
        
        Returns:
            Список SQL команд
        """
        commands = []
        current_command = []
        in_dollar_quote = False
        dollar_tag = ''
        i = 0
        
        while i < len(sql_text):
            # Проверяем dollar-quote
            if i < len(sql_text) - 1 and sql_text[i:i+2] == '$$':
                if not in_dollar_quote:
                    # Начало dollar-quote
                    # Определяем тег (текст между $$ и следующим $$)
                    tag_start = i + 2
                    # Ищем следующий $$
                    tag_end = sql_text.find('$$', tag_start)
                    if tag_end > 0:
                        dollar_tag = sql_text[tag_start:tag_end]
                        in_dollar_quote = True
                        current_command.append('$$' + dollar_tag + '$$')
                        i = tag_end + 2
                        continue
                else:
                    # Конец dollar-quote
                    # Проверяем, совпадает ли тег
                    if dollar_tag == '':
                        # Пустой тег - просто $$
                        in_dollar_quote = False
                        dollar_tag = ''
                        current_command.append('$$')
                        i += 2
                        continue
                    else:
                        # Проверяем, совпадает ли тег
                        if i + 2 + len(dollar_tag) <= len(sql_text):
                            potential_end = sql_text[i+2:i+2+len(dollar_tag)]
                            if potential_end == dollar_tag and i + 2 + len(dollar_tag) < len(sql_text) and sql_text[i+2+len(dollar_tag)] == '$':
                                # Нашли закрывающий тег
                                in_dollar_quote = False
                                current_command.append('$$' + dollar_tag + '$$')
                                i += 2 + len(dollar_tag) + 1
                                dollar_tag = ''
                                continue
            
            if not in_dollar_quote and sql_text[i] == ';':
                # Конец команды (только если не внутри dollar-quote)
                current_command.append(';')
                cmd = ''.join(current_command).strip()
                if cmd and cmd != ';':
                    commands.append(cmd)
                current_command = []
                i += 1
            else:
                current_command.append(sql_text[i])
                i += 1
        
        # Добавляем последнюю команду, если есть
        if current_command:
            cmd = ''.join(current_command).strip()
            if cmd and cmd != ';':
                commands.append(cmd)
        
        return commands
    
    def close(self):
        """Закрытие пула подключений"""
        if self._connection_pool:
            self._connection_pool.closeall()
            logger.info("Пул подключений закрыт")

