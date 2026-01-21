import pytest

from constants import UserRole


class TestUserService:
    def test_get_user_role_supadmin(self, user_service, mock_db, monkeypatch):
        """SUPADMIN определяется по ADMIN_ID из конфига."""
        monkeypatch.setattr('services.user_service.Config.ADMIN_ID', '12345')

        role = user_service.get_user_role(12345)

        assert role == UserRole.SUPADMIN

    def test_get_user_role_nobody_not_found(self, user_service, mock_db):
        """Несуществующий пользователь получает роль NOBODY."""
        mock_db.get_user_by_telegram_id.return_value = None

        role = user_service.get_user_role(99999)

        assert role == UserRole.NOBODY

    def test_approve_user(self, user_service, mock_db):
        """Одобрение пользователя меняет роль на USER."""
        mock_db.update_user.return_value = {'id': 1, 'role': 'user'}

        result = user_service.approve_user(1)

        mock_db.update_user.assert_called_once()
        assert result['role'] == 'user'


