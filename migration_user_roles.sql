-- Миграция: Добавление ролевой модели пользователей
-- Заменяет is_admin (boolean) + status на role (enum)
-- 
-- Роли:
--   supadmin - Супер-админ: аппрув, назначение admin, весь функционал
--   admin    - Админ: аппрув, весь функционал, без назначения admin
--   premuser - Премиум: весь функционал, без аппрува и назначения ролей
--   user     - Пользователь: бронь публичных + просмотр своих записей
--   nobody   - Неподтверждённый: ожидает аппрува

-- 1. Добавляем колонку role
ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(20) DEFAULT 'nobody';

-- 2. Миграция данных из старой модели
-- Админы (is_admin = true) становятся admin
UPDATE users SET role = 'admin' WHERE is_admin = TRUE AND role = 'nobody';

-- Активные пользователи (status = 'active' и не админ) становятся user
UPDATE users SET role = 'user' WHERE status = 'active' AND is_admin = FALSE AND role = 'nobody';

-- Заблокированные остаются nobody (или можно добавить отдельную роль blocked)
-- UPDATE users SET role = 'nobody' WHERE status = 'blocked';

-- Pending остаются nobody
-- (уже установлено по умолчанию)

-- 3. Устанавливаем SUPADMIN для главного администратора
-- ВАЖНО: Замените TELEGRAM_ID на реальный ID супер-админа из конфига
-- Это будет сделано через код при первом запуске

-- 4. Добавляем constraint на допустимые значения роли
ALTER TABLE users DROP CONSTRAINT IF EXISTS valid_user_role;
ALTER TABLE users ADD CONSTRAINT valid_user_role 
    CHECK (role IN ('supadmin', 'admin', 'premuser', 'user', 'nobody'));

-- 5. Создаём индекс для роли
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);

-- 6. Опционально: удаляем старые колонки (закомментировано для безопасности)
-- ALTER TABLE users DROP COLUMN IF EXISTS is_admin;
-- ALTER TABLE users DROP COLUMN IF EXISTS status;

-- Проверка результата миграции
SELECT role, COUNT(*) as count FROM users GROUP BY role;

