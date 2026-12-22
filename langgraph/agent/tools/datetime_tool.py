"""Tool 4: Date and Time - same output as the n8n 'Date and Time' code tool."""

import calendar
import json
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from langchain_core.tools import tool

from agent import config


def current_time_info(timezone: str | None = None, now: datetime | None = None) -> dict:
    """Return date/time facts for a zone. `now` can be injected for testing."""
    tz_name = timezone or config.DEFAULT_TIMEZONE
    tz = ZoneInfo(tz_name)  # raises ZoneInfoNotFoundError for bad names
    moment = now.astimezone(tz) if now else datetime.now(tz)
    return {
        "timezone": tz_name,
        "date": moment.strftime("%Y-%m-%d"),
        "time": moment.strftime("%H:%M:%S"),
        "weekday": moment.strftime("%A"),
        "dayOfMonth": moment.day,
        "daysInMonth": calendar.monthrange(moment.year, moment.month)[1],
    }


@tool
def date_time(timezone: str = "Asia/Karachi") -> str:
    """Returns the current date, time and weekday for any IANA timezone (for example
    Asia/Karachi, America/New_York, Europe/London), plus dayOfMonth and daysInMonth.
    Use it whenever the current date or time is needed. To find days left in the month,
    subtract dayOfMonth from daysInMonth with the calculator.
    """
    try:
        info = current_time_info(timezone.strip() or None)
    except ZoneInfoNotFoundError:
        return (
            f'Invalid timezone "{timezone}". Use an IANA name such as Asia/Karachi, '
            "America/New_York or Europe/London."
        )
    return json.dumps(info)
