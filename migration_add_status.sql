-- Миграция: добавление поля status в таблицу Users
-- Выполните этот скрипт, если база данных уже создана без поля status

-- Добавляем поле status, если его еще нет
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'users' AND column_name = 'status'
    ) THEN
        ALTER TABLE Users ADD COLUMN status VARCHAR(50) DEFAULT 'pending';
    END IF;
END $$;

-- Обновляем существующих пользователей-админов
UPDATE Users 
SET status = 'active' 
WHERE is_admin = TRUE AND (status IS NULL OR status = 'pending');

