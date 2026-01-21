-- Миграция: добавление колонок настроек по умолчанию в таблицу calendars
-- Выполните этот скрипт, если база данных уже создана без этих колонок

-- Добавляем колонку default_start_time, если ее еще нет
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'calendars' AND column_name = 'default_start_time'
    ) THEN
        ALTER TABLE calendars ADD COLUMN default_start_time TIME DEFAULT '10:00';
    END IF;
END $$;

-- Добавляем колонку default_end_time, если ее еще нет
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'calendars' AND column_name = 'default_end_time'
    ) THEN
        ALTER TABLE calendars ADD COLUMN default_end_time TIME DEFAULT '19:00';
    END IF;
END $$;

-- Добавляем колонку slot_duration_minutes, если ее еще нет
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'calendars' AND column_name = 'slot_duration_minutes'
    ) THEN
        ALTER TABLE calendars ADD COLUMN slot_duration_minutes INTEGER DEFAULT 30;
    END IF;
END $$;

