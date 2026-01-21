-- Миграция: добавление поля status в таблицу Slots и description в Bookings
-- Выполните этот скрипт, если база данных уже создана без этих полей

-- Добавляем поле status в Slots, если его еще нет
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'slots' AND column_name = 'status'
    ) THEN
        ALTER TABLE Slots ADD COLUMN status VARCHAR(50) DEFAULT 'available';
        -- Устанавливаем статус 'available' для существующих слотов
        UPDATE Slots SET status = 'available' WHERE status IS NULL;
    END IF;
END $$;

-- Добавляем поле description в Bookings, если его еще нет
DO $$ 
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'bookings' AND column_name = 'description'
    ) THEN
        ALTER TABLE Bookings ADD COLUMN description TEXT;
    END IF;
END $$;

