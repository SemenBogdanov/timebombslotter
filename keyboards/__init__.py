"""
Клавиатуры для Telegram бота
"""
from keyboards.admin import (
    get_admin_menu,
    get_cancel_keyboard,
    get_calendar_dashboard_keyboard,
    get_calendar_access_keyboard,
    get_calendar_time_settings_keyboard,
    get_fill_slots_mode_keyboard,
    get_fill_slots_period_keyboard,
    get_delete_calendar_confirm_keyboard,
)
from keyboards.user import (
    get_calendars_keyboard,
    get_dates_keyboard,
    get_slots_keyboard,
)
from keyboards.common import (
    get_booking_approval_keyboard,
    get_agenda_keyboard,
)

__all__ = [
    # Admin keyboards
    'get_admin_menu',
    'get_cancel_keyboard',
    'get_calendar_dashboard_keyboard',
    'get_calendar_access_keyboard',
    'get_calendar_time_settings_keyboard',
    'get_fill_slots_mode_keyboard',
    'get_fill_slots_period_keyboard',
    'get_delete_calendar_confirm_keyboard',
    # User keyboards
    'get_calendars_keyboard',
    'get_dates_keyboard',
    'get_slots_keyboard',
    # Common keyboards
    'get_booking_approval_keyboard',
    'get_agenda_keyboard',
]

