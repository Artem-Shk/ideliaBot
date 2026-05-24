import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramNetworkError
from aiogram.types import BotCommand

from bot import database as db
from bot.config import load_settings
from bot.handlers import router
from bot.scheduler import send_due_reminders, setup_scheduler
from bot.proxy_pool import resolve_proxy
from bot.telegram_client import create_bot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

BOT_COMMANDS = [
    BotCommand(command="start", description="Запуск и меню"),
    BotCommand(command="list", description="Список подписок"),
    BotCommand(command="chart", description="График списаний"),
    BotCommand(command="help", description="Как пользоваться"),
]


async def setup_bot_commands(bot: Bot) -> None:
    await bot.set_my_commands(BOT_COMMANDS)


def _print_network_help(proxy: str | None) -> None:
    print(
        "\nНе удалось подключиться к Telegram API (api.telegram.org).\n"
        "В РФ без VPN это обычное ограничение.\n\n"
        "Что сделать:\n"
        "  1. Включите VPN (Clash, v2rayN, Nekoray и т.п.)\n"
        "  2. В .env укажите локальный прокси клиента, например:\n"
        "     BOT_PROXY=http://127.0.0.1:7890        (Clash)\n"
        "     BOT_PROXY=socks5://127.0.0.1:10808     (v2rayN)\n"
        "  3. Или положите прокси в data.json (PROXY_AUTO=1)\n"
        "  4. Проверка: python scripts/test_connection.py\n"
        "  5. Запуск: python run.py\n",
        flush=True,
    )
    if proxy:
        print(f"Сейчас в .env: BOT_PROXY={proxy}\n", flush=True)


async def main() -> None:
    settings = load_settings()
    await db.init_db()

    proxy = await resolve_proxy(settings.bot_token, settings.bot_proxy)
    if not proxy and not settings.bot_proxy:
        logger.error("Рабочий прокси не найден в data.json")
        _print_network_help(None)
        raise SystemExit(1)

    bot = create_bot(settings.bot_token, proxy)
    dp = Dispatcher()
    dp.include_router(router)

    try:
        me = await bot.get_me()
    except TelegramNetworkError as exc:
        logger.error("%s", exc)
        _print_network_help(proxy)
        await bot.session.close()
        raise SystemExit(1) from exc

    await setup_bot_commands(bot)

    scheduler = setup_scheduler(bot, settings)
    scheduler.start()

    await send_due_reminders(bot, settings)
    logger.info("Бот @%s запущен. Напоминания каждые %s мин.", me.username, settings.check_interval_minutes)

    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
