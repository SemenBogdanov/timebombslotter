# Changelog

## [1.0.0] - 2025-01-XX

### Added
- Ролевая модель пользователей (supadmin, admin, premuser, user, nobody)
- Система календарей с типами доступа (private, public, shared)
- Автоматическая генерация слотов
- Система бронирований с подтверждением
- Docker поддержка
- Rate limiting для защиты от злоупотреблений
- Health check endpoint (`GET /health`)
- Базовая структура тестов (pytest, Makefile, coverage)

### Fixed
- Исправлены отступы и структура в `bot.py`
- Добавлена валидация `ADMIN_ID` в конфигурации
- Улучшена обработка ошибок БД с логированием контекста запроса
- Исправлена логика `register_echo_handler` и echo-обработчика
