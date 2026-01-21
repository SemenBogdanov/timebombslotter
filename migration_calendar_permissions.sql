-- Миграция: добавление access_type в calendars, создание calendar_permissions, изменение slot_duration_minutes
-- Выполните этот скрипт, если база данных уже создана без этих изменений

-- Добавляем колонку access_type в calendars, если ее еще нет
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'calendars' AND column_name = 'access_type'
    ) THEN
        ALTER TABLE calendars ADD COLUMN access_type VARCHAR(50) DEFAULT 'private';
        -- Добавляем constraint для проверки значений
        ALTER TABLE calendars ADD CONSTRAINT valid_access_type 
            CHECK (access_type IN ('private', 'public', 'shared'));
    END IF;
END $$;

-- Изменяем default значение для slot_duration_minutes на 60
DO $$ 
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'calendars' AND column_name = 'slot_duration_minutes'
    ) THEN
        -- Обновляем существующие записи, если они имеют значение по умолчанию 30
        UPDATE calendars SET slot_duration_minutes = 60 WHERE slot_duration_minutes = 30;
        -- Изменяем default значение
        ALTER TABLE calendars ALTER COLUMN slot_duration_minutes SET DEFAULT 60;
    END IF;
END $$;

-- Создаем таблицу calendar_permissions, если ее еще нет
CREATE TABLE IF NOT EXISTS calendar_permissions (
    id SERIAL PRIMARY KEY,
    calendar_id INTEGER REFERENCES calendars(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(calendar_id, user_id)
);

-- Создаем индексы для calendar_permissions, если их еще нет
CREATE INDEX IF NOT EXISTS idx_calendar_permissions_calendar_id ON calendar_permissions(calendar_id);
CREATE INDEX IF NOT EXISTS idx_calendar_permissions_user_id ON calendar_permissions(user_id);
CREATE INDEX IF NOT EXISTS idx_calendars_access_type ON calendars(access_type);

