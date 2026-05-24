import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from bot.recurrence import format_recurrence_label, parse_schedule

KNOWN_SERVICES = [
    "youtube premium",
    "youtube",
    "netflix",
    "spotify",
    "apple music",
    "icloud",
    "google one",
    "yandex plus",
    "яндекс плюс",
    "кинопоиск",
    "okko",
    "ivi",
    "megogo",
    "telegram premium",
    "chatgpt",
    "openai",
    "adobe",
    "microsoft 365",
    "office 365",
    "playstation plus",
    "xbox game pass",
    "vpn",
    "notion",
    "dropbox",
    "zoom",
]


@dataclass
class ParsedCharge:
    amount: float
    currency: str
    charge_date: date
    service_name: str
    raw_text: str
    recurrence: str = "monthly"


def _normalize_amount(value: str) -> float:
    cleaned = value.replace(" ", "").replace(",", ".")
    return float(cleaned)


def _parse_amount(text: str) -> Optional[tuple[float, str]]:
    patterns = [
        r"(\d+(?:[.,]\d{1,2})?)\s*(?:₽|руб\.?|RUB|р\.?\b)",
        r"(?:списан[оиеа]|оплат[аы]|сумм[аы]|плат[ёе]ж|подписк[аи]|тариф).*?(\d+(?:[.,]\d{1,2})?)",
        r"(\d+(?:[.,]\d{1,2})?)\s*(?:RUB|RUR)",
    ]
    lower = text.lower()
    for pattern in patterns:
        match = re.search(pattern, lower, re.IGNORECASE)
        if match:
            return _normalize_amount(match.group(1)), "RUB"
    return None


def _next_monthly_guess(today: date) -> date:
    month = today.month + 1
    year = today.year
    if month > 12:
        month = 1
        year += 1
    day = min(today.day, _days_in_month(year, month))
    return date(year, month, day)


def _days_in_month(year: int, month: int) -> int:
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    return (next_month - timedelta(days=1)).day


def _guess_service(text: str) -> Optional[str]:
    lower = text.lower()
    for service in KNOWN_SERVICES:
        if service in lower:
            return service.title()

    m = re.search(r"(?:за|подписк[аи]\s+на|сервис[а]?\s+)[«\"']?([^«»\"'\n,.]{3,40})", text, re.IGNORECASE)
    if m:
        name = m.group(1).strip()
        if not re.fullmatch(r"\d+.*", name):
            return name[:1].upper() + name[1:]

    m = re.search(r"[«\"']([^«»\"']{3,40})[»\"']", text)
    if m:
        return m.group(1).strip()

    return None


def parse_charge_message(text: str, today: Optional[date] = None) -> Optional[ParsedCharge]:
    if not text or len(text.strip()) < 8:
        return None

    today = today or date.today()
    amount_data = _parse_amount(text)
    if not amount_data:
        return None

    amount, currency = amount_data
    schedule = parse_schedule(text, today)
    if schedule:
        charge_date, recurrence = schedule
    else:
        charge_date = _next_monthly_guess(today)
        recurrence = "monthly"

    service = _guess_service(text) or "Подписка"

    return ParsedCharge(
        amount=amount,
        currency=currency,
        charge_date=charge_date,
        service_name=service,
        raw_text=text.strip()[:500],
        recurrence=recurrence,
    )


def format_amount(amount: float, currency: str = "RUB") -> str:
    if currency == "RUB":
        if amount == int(amount):
            return f"{int(amount)}₽"
        return f"{amount:.2f}₽".replace(".", ",")
    return f"{amount:.2f} {currency}"


def format_date(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def format_schedule(charge_date: date, recurrence: str) -> str:
    when = format_date(charge_date)
    label = format_recurrence_label(recurrence)
    if recurrence == "once":
        return f"{when} ({label})"
    if recurrence != "monthly":
        return f"{when}, {label}"
    return f"{when} ({label})"
