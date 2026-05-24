# -*- coding: utf-8 -*-
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.parser import parse_charge_message
from bot.recurrence import advance_charge_date, parse_schedule

TODAY = date(2026, 5, 24)


def check(text: str, expected_date: date, expected_rec: str) -> None:
    p = parse_charge_message(text, TODAY)
    assert p, f"parse failed: {text!r}"
    assert p.charge_date == expected_date, f"{p.charge_date} != {expected_date}"
    assert p.recurrence == expected_rec, f"{p.recurrence} != {expected_rec}"
    if expected_rec != "once":
        assert advance_charge_date(p.charge_date, p.recurrence) > p.charge_date


def main() -> None:
    check("завтра спишут 499 руб за Netflix", date(2026, 5, 25), "monthly")
    check("15 числа каждого месяца 499 руб YouTube", date(2026, 6, 15), "monthly:15")
    check("ежемесячно 15-го 199 руб Spotify", date(2026, 6, 15), "monthly:15")
    check("послезавтра списание 300 руб", date(2026, 5, 26), "monthly")
    check("каждый понедельник 99 руб", date(2026, 5, 25), "weekly:0")

    s = parse_schedule("15 числа каждого месяца", TODAY)
    assert s == (date(2026, 6, 15), "monthly:15")
    print("all ok")


if __name__ == "__main__":
    main()
