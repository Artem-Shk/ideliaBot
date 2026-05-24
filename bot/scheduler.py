import logging
from datetime import date

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from bot import database as db
from bot.config import Settings
from bot.keyboards import reminder_kb
from bot.parser import format_amount, format_date

logger = logging.getLogger(__name__)


def build_reminder_text(sub: db.Subscription) -> str:
    amount = format_amount(sub.amount, sub.currency)
    when = format_date(sub.next_charge_date)
    return (
        f"Оставить {amount} за {sub.service_name}?\n"
        f"Списание запланировано на {when}."
    )


async def send_due_reminders(bot: Bot, settings: Settings) -> None:
    today = date.today()
    due = await db.get_due_for_reminder(settings.reminder_days_before, today)
    for sub in due:
        try:
            await bot.send_message(
                sub.user_id,
                build_reminder_text(sub),
                reply_markup=reminder_kb(sub.id),
            )
            await db.mark_reminder_sent(sub.id, sub.next_charge_date)
        except Exception:
            logger.exception("Не удалось отправить напоминание user=%s sub=%s", sub.user_id, sub.id)


def setup_scheduler(bot: Bot, settings: Settings) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()

    async def job() -> None:
        await send_due_reminders(bot, settings)

    scheduler.add_job(
        job,
        "interval",
        minutes=settings.check_interval_minutes,
        id="charge_reminders",
        replace_existing=True,
    )
    return scheduler
