import re
from datetime import date, timedelta

MONTHS_RU = {
    "январ": 1,
    "феврал": 2,
    "март": 3,
    "апрел": 4,
    "ма": 5,
    "июн": 6,
    "июл": 7,
    "август": 8,
    "сентябр": 9,
    "октябр": 10,
    "ноябр": 11,
    "декабр": 12,
}

WEEKDAYS_RU = {
    "понедельник": 0,
    "вторник": 1,
    "сред": 2,
    "четверг": 3,
    "пятниц": 4,
    "суббот": 5,
    "воскресен": 6,
}


def _days_in_month(year: int, month: int) -> int:
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    return (next_month - timedelta(days=1)).day


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, min(day, _days_in_month(year, month)))
    except ValueError:
        return None


def first_date_for_monthly_day(day: int, today: date) -> date:
    candidate = _safe_date(today.year, today.month, day)
    if candidate and candidate >= today:
        return candidate
    month = today.month + 1
    year = today.year
    if month > 12:
        month = 1
        year += 1
    return _safe_date(year, month, day) or date(year, month, _days_in_month(year, month))


def next_weekday(weekday: int, on_or_after: date) -> date:
    days_ahead = (weekday - on_or_after.weekday()) % 7
    if days_ahead == 0:
        return on_or_after
    return on_or_after + timedelta(days=days_ahead)


def advance_charge_date(current: date, recurrence: str) -> date:
    if recurrence == "once":
        return current

    if recurrence.startswith("monthly:"):
        day = int(recurrence.split(":", 1)[1])
        month = current.month + 1
        year = current.year
        if month > 12:
            month = 1
            year += 1
        return _safe_date(year, month, day) or date(year, month, _days_in_month(year, month))

    if recurrence.startswith("weekly:"):
        weekday = int(recurrence.split(":", 1)[1])
        nxt = current + timedelta(days=1)
        return next_weekday(weekday, nxt)

    return _advance_same_day(current)


def _advance_same_day(d: date) -> date:
    month = d.month + 1
    year = d.year
    if month > 12:
        month = 1
        year += 1
    return _safe_date(year, month, d.day) or date(year, month, _days_in_month(year, month))


def format_recurrence_label(recurrence: str) -> str:
    if recurrence == "once":
        return "один раз"
    if recurrence.startswith("monthly:"):
        return f"каждое {recurrence.split(':', 1)[1]} число месяца"
    if recurrence.startswith("weekly:"):
        names = list(WEEKDAYS_RU.keys())
        wd = int(recurrence.split(":", 1)[1])
        name = names[wd] if wd < len(names) else "день недели"
        return f"каждый {name}"
    return "ежемесячно"


def parse_schedule(text: str, today: date | None = None) -> tuple[date, str] | None:
    today = today or date.today()
    lower = text.lower()

    if re.search(r"(?:разово|единоразово|однократно|один\s+раз)", lower):
        rel = _parse_relative_only(lower, today)
        if rel:
            return rel, "once"

    monthly_day = _parse_monthly_day(lower, today)
    if monthly_day:
        return monthly_day

    weekly = _parse_weekly(lower, today)
    if weekly:
        return weekly

    explicit = _parse_explicit_date(lower, today)
    if explicit:
        recurrence = "monthly"
        if re.search(r"кажд\w+\s+(?:месяц|мес)|ежемесячн", lower):
            recurrence = f"monthly:{explicit.day}"
        return explicit, recurrence

    relative = _parse_relative_only(lower, today)
    if relative:
        recurrence = "monthly"
        m = re.search(
            r"(\d{1,2})\s*(?:-?(?:го|е|им|ье|ьё|й))?\s+числ[ао].*?(?:кажд|ежемесяч)",
            lower,
        )
        if m:
            day = int(m.group(1))
            if 1 <= day <= 31:
                recurrence = f"monthly:{day}"
                return first_date_for_monthly_day(day, today), recurrence
        return relative, recurrence

    return None


def _parse_monthly_day(lower: str, today: date) -> tuple[date, str] | None:
    patterns = [
        r"(?:кажд(?:ый|ое|ая)|ежемесячн\w*)\s+(\d{1,2})\s*(?:-?(?:го|е|им|ье|ьё|й))?(?:\s+числ)?",
        r"(\d{1,2})\s*(?:-?(?:го|е|им|ье|ьё|й))?\s+числ[ао]\s+(?:каждого\s+)?(?:месяц|мес\.?)",
        r"(\d{1,2})\s+числ[ао]\s+каждого\s+месяц",
        r"списан\w*\s+(\d{1,2})\s*(?:-?(?:го|е|им))?\s+числ",
        r"в\s+(\d{1,2})\s+числ[ао]",
        r"(\d{1,2})\s*[-.]?\s*числ[ао]\s+кажд",
        r"по\s+(\d{1,2})\s*(?:-?(?:му|м|ые))?\s+числ",
        r"(\d{1,2})\s+числ[ао]\s+кажд\w+\s+месяц",
    ]
    for pattern in patterns:
        m = re.search(pattern, lower)
        if m:
            day = int(m.group(1))
            if 1 <= day <= 31:
                charge = first_date_for_monthly_day(day, today)
                return charge, f"monthly:{day}"
    return None


def _parse_weekly(lower: str, today: date) -> tuple[date, str] | None:
    for stem, weekday in WEEKDAYS_RU.items():
        if re.search(rf"(?:кажд\w+|по)\s+{stem}", lower):
            charge = next_weekday(weekday, today)
            return charge, f"weekly:{weekday}"
    return None


def _parse_explicit_date(lower: str, today: date) -> date | None:
    m = re.search(r"(\d{1,2})[./](\d{1,2})[./](\d{2,4})", lower)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if year < 100:
            year += 2000
        parsed = _safe_date(year, month, day)
        if parsed:
            return parsed

    m = re.search(
        r"(\d{1,2})\s+(январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр)\w*(?:\s+(\d{4}))?",
        lower,
    )
    if m:
        day = int(m.group(1))
        month = next(v for k, v in MONTHS_RU.items() if m.group(2).startswith(k))
        year = int(m.group(3)) if m.group(3) else today.year
        parsed = _safe_date(year, month, day)
        if parsed:
            if parsed < today and not m.group(3):
                parsed = _safe_date(year + 1, month, day) or parsed
            return parsed
    return None


def _parse_relative_only(lower: str, today: date) -> date | None:
    if re.search(r"\bсегодня\b", lower):
        return today
    if re.search(r"послезавтра", lower):
        return today + timedelta(days=2)
    if re.search(r"завтра", lower):
        return today + timedelta(days=1)
    m = re.search(r"через\s+(\d+)\s+дн", lower)
    if m:
        return today + timedelta(days=int(m.group(1)))
    return None
