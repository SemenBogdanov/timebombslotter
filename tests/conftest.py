import pytest
from unittest.mock import MagicMock


@pytest.fixture
def mock_db():
    """Мок DatabaseManager."""
    return MagicMock()


@pytest.fixture
def user_service(mock_db):
    """UserService с мок-БД."""
    from services.user_service import UserService
    return UserService(mock_db)


@pytest.fixture
def calendar_service(mock_db):
    """CalendarService с мок-БД."""
    from services.calendar_service import CalendarService
    return CalendarService(mock_db)


@pytest.fixture
def booking_service(mock_db):
    """BookingService с мок-БД."""
    from services.booking_service import BookingService
    return BookingService(mock_db)


@pytest.fixture
def slot_generator_service(mock_db):
    """SlotGenerationService с мок-БД."""
    from slot_generator import SlotGenerationService
    return SlotGenerationService(mock_db)


