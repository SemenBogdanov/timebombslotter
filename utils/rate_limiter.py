"""
Rate limiter для защиты от злоупотреблений
Использует sliding window алгоритм
"""
import time
from collections import defaultdict
from typing import Dict, Tuple
import logging

logger = logging.getLogger(__name__)


class RateLimiter:
    """Простой rate limiter на основе sliding window"""
    
    def __init__(self, max_requests: int = 30, window_seconds: int = 60):
        """
        Инициализация rate limiter
        
        Args:
            max_requests: Максимальное количество запросов в окне
            window_seconds: Размер временного окна в секундах
        """
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: Dict[int, list] = defaultdict(list)
    
    def is_allowed(self, user_id: int) -> Tuple[bool, int]:
        """
        Проверка, разрешён ли запрос для пользователя
        
        Args:
            user_id: ID пользователя
        
        Returns:
            Tuple (разрешено, секунд до сброса)
        """
        now = time.time()
        window_start = now - self.window_seconds
        
        # Очищаем старые запросы
        self.requests[user_id] = [
            ts for ts in self.requests[user_id] 
            if ts > window_start
        ]
        
        if len(self.requests[user_id]) >= self.max_requests:
            oldest = min(self.requests[user_id])
            wait_time = int(oldest + self.window_seconds - now) + 1
            logger.warning(f"Rate limit превышен для пользователя {user_id}. Ожидание: {wait_time} сек.")
            return False, wait_time
        
        self.requests[user_id].append(now)
        return True, 0
    
    def reset(self, user_id: int):
        """Сброс счетчика для пользователя"""
        if user_id in self.requests:
            del self.requests[user_id]
    
    def get_stats(self, user_id: int) -> Dict[str, int]:
        """
        Получение статистики для пользователя
        
        Args:
            user_id: ID пользователя
        
        Returns:
            Словарь с количеством запросов и лимитом
        """
        now = time.time()
        window_start = now - self.window_seconds
        
        # Очищаем старые запросы
        self.requests[user_id] = [
            ts for ts in self.requests[user_id] 
            if ts > window_start
        ]
        
        return {
            'requests': len(self.requests[user_id]),
            'max_requests': self.max_requests,
            'window_seconds': self.window_seconds
        }


# Глобальный экземпляр
rate_limiter = RateLimiter(max_requests=30, window_seconds=60)

