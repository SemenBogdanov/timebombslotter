"""
Модуль для парсинга даты и времени из текста
"""
import re
from datetime import datetime, timedelta, date, time
from typing import Optional, Tuple, List
import logging

logger = logging.getLogger(__name__)


class DateParser:
    """Класс для парсинга даты и времени из текста"""
    
    # Паттерны для распознавания даты и времени
    DATE_PATTERNS: List[Tuple[str, str]] = [
        # Формат: ДД.ММ.ГГГГ или ДД/ММ/ГГГГ
        (r'(\d{1,2})[./](\d{1,2})[./](\d{4})', '%d.%m.%Y'),
        # Формат: ДД.ММ или ДД/ММ (текущий год)
        (r'(\d{1,2})[./](\d{1,2})(?!\d)', '%d.%m'),
        # Формат: завтра, послезавтра
        (r'завтра', 'tomorrow'),
        (r'послезавтра', 'day_after_tomorrow'),
        # Формат: сегодня
        (r'сегодня', 'today'),
    ]
    
    TIME_PATTERNS: List[Tuple[str, str]] = [
        # Формат: ЧЧ:ММ
        (r'(\d{1,2}):(\d{2})', '%H:%M'),
        # Формат: ЧЧ.ММ
        (r'(\d{1,2})\.(\d{2})', '%H.%M'),
        # Формат: ЧЧ ММ
        (r'(\d{1,2})\s+(\d{2})', '%H %M'),
    ]
    
    @staticmethod
    def parse_datetime(text: str) -> Optional[Tuple[datetime, datetime]]:
        """
        Парсинг даты и времени из текста
        
        Args:
            text: Текст с датой и временем
        
        Returns:
            Кортеж (start_time, end_time) или None если не удалось распарсить
        """
        text = text.lower().strip()
        
        # Парсим дату
        parsed_date = DateParser._parse_date(text)
        if not parsed_date:
            return None
        
        # Парсим время
        times = DateParser._parse_times(text)
        if not times or len(times) < 1:
            return None
        
        start_time = times[0]
        end_time = times[1] if len(times) > 1 else start_time + timedelta(hours=1)
        
        # Объединяем дату и время
        start_datetime = datetime.combine(parsed_date, start_time.time())
        end_datetime = datetime.combine(parsed_date, end_time.time())
        
        # Если время окончания раньше времени начала, значит это следующий день
        if end_datetime <= start_datetime:
            end_datetime += timedelta(days=1)
        
        return (start_datetime, end_datetime)
    
    @staticmethod
    def _parse_date(text: str) -> Optional[date]:
        """
        Парсинг даты из текста
        
        Args:
            text: Текст для парсинга
        
        Returns:
            Дата или None
        """
        today = datetime.now().date()
        
        # Проверяем специальные слова
        if re.search(r'\bсегодня\b', text):
            return today
        elif re.search(r'\bзавтра\b', text):
            return today + timedelta(days=1)
        elif re.search(r'\bпослезавтра\b', text):
            return today + timedelta(days=2)
        
        # Парсим дату по паттернам
        for pattern, date_format in DateParser.DATE_PATTERNS:
            match = re.search(pattern, text)
            if match:
                try:
                    if date_format == '%d.%m':
                        # Текущий год
                        date_str = match.group(0)
                        day, month = map(int, re.findall(r'\d+', date_str))
                        result_date = datetime(today.year, month, day).date()
                        # Если дата в прошлом, берем следующий год
                        if result_date < today:
                            result_date = datetime(today.year + 1, month, day).date()
                        return result_date
                    elif date_format in ['%d.%m.%Y', '%d/%m/%Y']:
                        date_str = match.group(0).replace('/', '.')
                        return datetime.strptime(date_str, '%d.%m.%Y').date()
                except ValueError:
                    continue
        
        # Если дата не найдена, используем сегодня
        return today
    
    @staticmethod
    def _parse_times(text: str) -> Optional[List[datetime]]:
        """
        Парсинг времени из текста
        
        Args:
            text: Текст для парсинга
        
        Returns:
            Список datetime объектов или None
        """
        times: List[datetime] = []
        
        for pattern, time_format in DateParser.TIME_PATTERNS:
            matches = re.finditer(pattern, text)
            for match in matches:
                try:
                    time_str = match.group(0)
                    # Нормализуем формат
                    if '.' in time_str:
                        time_str = time_str.replace('.', ':')
                    elif ' ' in time_str:
                        time_str = time_str.replace(' ', ':')
                    
                    time_obj = datetime.strptime(time_str, '%H:%M').time()
                    times.append(datetime.combine(datetime.today(), time_obj))
                except ValueError:
                    continue
        
        if not times:
            return None
        
        return times
    
    @staticmethod
    def format_datetime(dt: datetime, fmt: str = '%d.%m.%Y %H:%M') -> str:
        """
        Форматирование datetime для отображения
        
        Args:
            dt: datetime объект
            fmt: Формат строки
        
        Returns:
            Отформатированная строка
        """
        return dt.strftime(fmt)
