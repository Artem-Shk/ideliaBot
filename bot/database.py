import aiosqlite
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from bot.recurrence import advance_charge_date

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "subscriptions.db"


@dataclass
class Subscription:
    id: int
    user_id: int
    service_name: str
    amount: float
    currency: str
    next_charge_date: date
    recurrence: str
    active: bool
    reminder_sent_for: Optional[date]


async def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                service_name TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT NOT NULL DEFAULT 'RUB',
                next_charge_date TEXT NOT NULL,
                recurrence TEXT NOT NULL DEFAULT 'monthly',
                active INTEGER NOT NULL DEFAULT 1,
                reminder_sent_for TEXT,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_subs_user ON subscriptions(user_id)"
        )
        await db.execute(
            "CREATE INDEX IF NOT EXISTS idx_subs_date ON subscriptions(next_charge_date, active)"
        )
        await db.commit()


def _row_to_sub(row: tuple) -> Subscription:
    return Subscription(
        id=row[0],
        user_id=row[1],
        service_name=row[2],
        amount=row[3],
        currency=row[4],
        next_charge_date=date.fromisoformat(row[5]),
        recurrence=row[6],
        active=bool(row[7]),
        reminder_sent_for=date.fromisoformat(row[8]) if row[8] else None,
    )


async def add_subscription(
    user_id: int,
    service_name: str,
    amount: float,
    currency: str,
    next_charge_date: date,
    recurrence: str = "monthly",
) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO subscriptions
                (user_id, service_name, amount, currency, next_charge_date, recurrence)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, service_name, amount, currency, next_charge_date.isoformat(), recurrence),
        )
        await db.commit()
        return cursor.lastrowid


async def get_subscription(sub_id: int, user_id: int) -> Optional[Subscription]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, user_id, service_name, amount, currency,
                   next_charge_date, recurrence, active, reminder_sent_for
            FROM subscriptions
            WHERE id = ? AND user_id = ?
            """,
            (sub_id, user_id),
        ) as cursor:
            row = await cursor.fetchone()
            return _row_to_sub(row) if row else None


async def list_active_subscriptions(user_id: int) -> list[Subscription]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, user_id, service_name, amount, currency,
                   next_charge_date, recurrence, active, reminder_sent_for
            FROM subscriptions
            WHERE user_id = ? AND active = 1
            ORDER BY next_charge_date
            """,
            (user_id,),
        ) as cursor:
            rows = await cursor.fetchall()
            return [_row_to_sub(r) for r in rows]


async def get_due_for_reminder(reminder_days_before: int, today: date) -> list[Subscription]:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            """
            SELECT id, user_id, service_name, amount, currency,
                   next_charge_date, recurrence, active, reminder_sent_for
            FROM subscriptions
            WHERE active = 1
            """,
        ) as cursor:
            rows = await cursor.fetchall()

    result: list[Subscription] = []
    for row in rows:
        sub = _row_to_sub(row)
        remind_on = sub.next_charge_date - timedelta(days=reminder_days_before)
        if today < remind_on:
            continue
        if today > sub.next_charge_date:
            continue
        if sub.reminder_sent_for == sub.next_charge_date:
            continue
        result.append(sub)
    return result


async def mark_reminder_sent(sub_id: int, charge_date: date) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE subscriptions SET reminder_sent_for = ? WHERE id = ?",
            (charge_date.isoformat(), sub_id),
        )
        await db.commit()


async def deactivate_subscription(sub_id: int, user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "UPDATE subscriptions SET active = 0 WHERE id = ? AND user_id = ?",
            (sub_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0


async def advance_subscription(sub_id: int, user_id: int) -> Optional[Subscription]:
    sub = await get_subscription(sub_id, user_id)
    if not sub or not sub.active:
        return None

    next_date = advance_charge_date(sub.next_charge_date, sub.recurrence)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE subscriptions
            SET next_charge_date = ?, reminder_sent_for = NULL
            WHERE id = ?
            """,
            (next_date.isoformat(), sub_id),
        )
        await db.commit()
    return await get_subscription(sub_id, user_id)


async def delete_subscription(sub_id: int, user_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "DELETE FROM subscriptions WHERE id = ? AND user_id = ?",
            (sub_id, user_id),
        )
        await db.commit()
        return cursor.rowcount > 0
