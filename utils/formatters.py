"""
Утилиты для форматирования дат и времени
"""
from datetime import datetime, date, time
from typing import Optional, Union, Any

from constants import WEEKDAYS_RU, WEEKDAYS_RU_FULL


def parse_datetime_from_db(value: Any) -> Optional[datetime]:
    """
    Парсинг datetime из значения базы данных
    
    Args:
        value: Значение из БД (может быть str, datetime или None)
    
    Returns:
        datetime объект или None
    """
    if value is None:
        return None
    
    if isinstance(value, datetime):
        return value
    
    if isinstance(value, str):
        try:
            # Пытаемся парсить ISO формат
            return datetime.fromisoformat(value.replace('Z', '+00:00'))
        except ValueError:
            pass
        
        try:
            # Пытаемся парсить формат 'YYYY-MM-DD HH:MM:SS'
            return datetime.strptime(value, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
        
        try:
            # Пытаемся парсить формат 'YYYY-MM-DD HH:MM'
            return datetime.strptime(value, '%Y-%m-%d %H:%M')
        except ValueError:
            pass
    
    return None


def format_datetime(dt: Optional[Union[datetime, str]], fmt: str = '%d.%m.%Y %H:%M') -> str:
    """
    Форматирование datetime для отображения
    
    Args:
        dt: datetime объект или строка ISO формата
        fmt: Формат вывода (по умолчанию DD.MM.YYYY HH:MM)
    
    Returns:
        Отформатированная строка или 'N/A' если datetime невалидный
    """
    parsed = parse_datetime_from_db(dt)
    if parsed is None:
        return 'N/A'
    
    return parsed.strftime(fmt)


def format_date(d: Optional[Union[date, datetime, str]], fmt: str = '%d.%m.%Y') -> str:
    """
    Форматирование даты для отображения
    
    Args:
        d: date, datetime объект или строка
        fmt: Формат вывода (по умолчанию DD.MM.YYYY)
    
    Returns:
        Отформатированная строка
    """
    if d is None:
        return 'N/A'
    
    if isinstance(d, str):
        try:
            d = datetime.strptime(d, '%Y-%m-%d').date()
        except ValueError:
            parsed = parse_datetime_from_db(d)
            if parsed:
                d = parsed.date()
            else:
                return d
    
    if isinstance(d, datetime):
        d = d.date()
    
    return d.strftime(fmt)


def format_time(t: Optional[Union[time, datetime, str]], fmt: str = '%H:%M') -> str:
    """
    Форматирование времени для отображения
    
    Args:
        t: time, datetime объект или строка
        fmt: Формат вывода (по умолчанию HH:MM)
    
    Returns:
        Отформатированная строка
    """
    if t is None:
        return 'N/A'
    
    if isinstance(t, str):
        parsed = parse_datetime_from_db(t)
        if parsed:
            t = parsed.time()
        else:
            # Пытаемся извлечь время из строки
            if ' ' in t:
                t = t.split(' ')[1][:5]
            return t[:5] if len(t) >= 5 else t
    
    if isinstance(t, datetime):
        t = t.time()
    
    if isinstance(t, time):
        return t.strftime(fmt)
    
    return str(t)[:5]


def format_slot_time(slot: dict) -> str:
    """
    Форматирование времени начала слота (только HH:MM)
    
    Args:
        slot: Словарь с данными слота
    
    Returns:
        Строка вида 'HH:MM'
    """
    start_time = slot.get('start_time')
    return format_time(start_time)


def format_slot_time_range(slot: dict) -> str:
    """
    Форматирование временного интервала слота
    
    Args:
        slot: Словарь с данными слота (должен содержать start_time и end_time)
    
    Returns:
        Строка вида 'DD.MM.YYYY HH:MM - HH:MM'
    """
    start_time = slot.get('start_time')
    end_time = slot.get('end_time')
    
    start_dt = parse_datetime_from_db(start_time)
    end_dt = parse_datetime_from_db(end_time)
    
    if start_dt is None or end_dt is None:
        # Fallback на исходные значения
        return f"{start_time} - {end_time}"
    
    return f"{start_dt.strftime('%d.%m.%Y %H:%M')} - {end_dt.strftime('%H:%M')}"


def get_weekday_ru(d: Union[date, datetime, str], short: bool = True) -> str:
    """
    Получение названия дня недели на русском
    
    Args:
        d: date, datetime объект или строка формата 'YYYY-MM-DD'
        short: Короткое название (Пн) или полное (Понедельник)
    
    Returns:
        Название дня недели на русском
    """
    if isinstance(d, str):
        try:
            d = datetime.strptime(d, '%Y-%m-%d').date()
        except ValueError:
            return ''
    
    if isinstance(d, datetime):
        d = d.date()
    
    weekday_en = d.strftime('%A')
    weekday_dict = WEEKDAYS_RU if short else WEEKDAYS_RU_FULL
    
    return weekday_dict.get(weekday_en, '')


def format_date_with_weekday(d: Union[date, datetime, str], short_weekday: bool = True) -> str:
    """
    Форматирование даты с днем недели
    
    Args:
        d: date, datetime объект или строка формата 'YYYY-MM-DD'
        short_weekday: Короткое название дня недели
    
    Returns:
        Строка вида 'DD.MM.YYYY (Пн)'
    """
    if isinstance(d, str):
        try:
            d = datetime.strptime(d, '%Y-%m-%d').date()
        except ValueError:
            return d
    
    if isinstance(d, datetime):
        d = d.date()
    
    formatted_date = d.strftime('%d.%m.%Y')
    weekday = get_weekday_ru(d, short=short_weekday)
    
    return f"{formatted_date} ({weekday})"


def format_booking_notification(
    slot: dict,
    user: Optional[dict] = None,
    calendar: Optional[dict] = None,
    booking: Optional[dict] = None
) -> dict:
    """
    Форматирование данных для уведомления о бронировании
    
    Args:
        slot: Данные слота
        user: Данные пользователя (опционально)
        calendar: Данные календаря (опционально)
        booking: Данные бронирования (опционально)
    
    Returns:
        Словарь с отформатированными данными
    """
    time_str = format_slot_time_range(slot)
    
    result = {
        'time_str': time_str,
        'calendar_name': calendar.get('name', 'Неизвестно') if calendar else 'Неизвестно',
    }
    
    if user:
        username = user.get('username', '')
        first_name = user.get('first_name', 'Не указано')
        result['user_display'] = f"@{username}" if username else first_name
        result['user_first_name'] = first_name
        result['telegram_id'] = user.get('telegram_id')
    
    if booking:
        result['booking_id'] = booking.get('id')
        result['description'] = booking.get('description', 'Не указано')
        result['status'] = booking.get('status')
    
    return result

