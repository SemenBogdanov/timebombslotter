# TimeBomb Slotter - Telegram бот для управления календарями и бронированием

Telegram бот на Python для управления календарями и бронированием временных слотов.

## Технологии

- **Python 3.8+**
- **pyTelegramBotAPI** - библиотека для работы с Telegram Bot API
- **PostgreSQL** - база данных
- **psycopg2-binary** - драйвер для PostgreSQL

## Структура проекта

```
timebombslotter/
├── bot.py              # Основной файл бота
├── config.py           # Конфигурация и загрузка переменных окружения
├── database.py          # DatabaseManager класс (Singleton) для работы с БД
├── init.sql            # SQL скрипт для создания таблиц
├── requirements.txt    # Зависимости проекта
├── .env.example        # Пример файла с переменными окружения
└── README.md           # Документация
```

## Установка

1. Клонируйте репозиторий или создайте проект

2. Установите зависимости:
```bash
pip install -r requirements.txt
```

3. Создайте базу данных PostgreSQL:
```bash
createdb timebombslotter
```

4. Выполните SQL скрипт для создания таблиц:
```bash
psql -d timebombslotter -f init.sql
```

5. Создайте файл `.env` на основе `.env.example`:
```bash
cp .env.example .env
```

6. Заполните переменные окружения в файле `.env`:
   - `TOKEN` - токен вашего Telegram бота (получить у @BotFather)
   - `DB_URI` - URI подключения к PostgreSQL
   - `ADMIN_ID` - ваш Telegram ID

## Запуск

### Локальный запуск

```bash
python bot.py
```

### Запуск с Docker

1. Убедитесь, что у вас установлены Docker и Docker Compose

2. Создайте файл `.env` на основе `.env.example`:
```bash
cp .env.example .env
```

3. Заполните переменные окружения в файле `.env`:
   - `TOKEN` - токен вашего Telegram бота (получить у @BotFather)
   - `ADMIN_ID` - ваш Telegram ID
   - `DB_URI` - URI подключения к PostgreSQL (для Docker: `postgresql://timebomb:your_secure_password@db:5432/timebombslotter`)
   - `POSTGRES_USER` - пользователь PostgreSQL (по умолчанию: `timebomb`)
   - `POSTGRES_PASSWORD` - пароль PostgreSQL
   - `POSTGRES_DB` - имя базы данных (по умолчанию: `timebombslotter`)

4. Запустите контейнеры:
```bash
docker compose up --build
```

5. Для запуска в фоновом режиме:
```bash
docker compose up -d --build
```

6. Просмотр логов:
```bash
docker compose logs -f bot
```

7. Остановка:
```bash
docker compose down
```

**Примечание:** При первом запуске база данных автоматически инициализируется скриптом `init.sql`.

## Структура ролей пользователей

- **supadmin**: полный доступ, может аппрувить пользователей и назначать админов
- **admin**: полный доступ, может аппрувить пользователей
- **premuser**: расширенный доступ (управление календарями), без аппрува
- **user**: обычный пользователь, может бронировать доступные слоты
- **nobody**: пользователь, ожидающий подтверждения (нет доступа к функционалу)

## Health check

Бот поднимает простой HTTP health-check сервер:
- Порт по умолчанию: `8000` (можно изменить через переменную окружения `HEALTHCHECK_PORT`)
- Эндпоинт: `GET /health` возвращает `200 OK` и тело `OK`

Это удобно использовать в Docker / Kubernetes для liveness/readiness-проб.

## Запуск тестов

Для запуска тестов используется `pytest`:

```bash
pytest
```

Или через `Makefile`:

```bash
make test       # запустить все тесты
make test-cov   # запустить тесты с отчётом покрытие в html/
```

## База данных

### Таблицы

- **Users** - пользователи бота
- **Calendars** - календари
- **Slots** - временные слоты
- **Bookings** - бронирования

### DatabaseManager

Класс `DatabaseManager` реализует паттерн Singleton и предоставляет следующие методы:

#### CRUD для Users:
- `create_user()` - создание пользователя
- `get_user_by_telegram_id()` - получение по Telegram ID
- `get_user_by_id()` - получение по ID
- `update_user()` - обновление данных
- `delete_user()` - удаление пользователя

#### CRUD для Calendars:
- `create_calendar()` - создание календаря
- `get_calendar_by_id()` - получение по ID
- `get_calendars_by_owner()` - получение календарей владельца
- `update_calendar()` - обновление календаря
- `delete_calendar()` - удаление календаря

#### CRUD для Slots:
- `create_slot()` - создание слота
- `get_slot_by_id()` - получение по ID
- `get_slots_by_calendar()` - получение слотов календаря
- `get_available_slots()` - получение доступных слотов
- `update_slot()` - обновление слота
- `delete_slot()` - удаление слота

#### CRUD для Bookings:
- `create_booking()` - создание бронирования
- `get_booking_by_id()` - получение по ID
- `get_bookings_by_user()` - получение бронирований пользователя
- `get_bookings_by_slot()` - получение бронирований слота
- `update_booking()` - обновление бронирования
- `delete_booking()` - удаление бронирования

## Разработка

Для добавления новых функций бота, редактируйте файл `bot.py` и добавляйте новые обработчики команд.

## Лицензия

MIT

