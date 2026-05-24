import logging

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

logger = logging.getLogger(__name__)


def create_bot(token: str, proxy: str | None = None) -> Bot:
    session = AiohttpSession(proxy=proxy) if proxy else AiohttpSession()
    if proxy:
        logger.info("Telegram API через прокси: %s", _mask_proxy(proxy))
    else:
        logger.warning(
            "Прокси не задан. Если api.telegram.org недоступен, "
            "добавьте BOT_PROXY в .env (VPN: Clash 7890, v2rayN 10808)."
        )
    return Bot(
        token=token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def _mask_proxy(url: str) -> str:
    if "@" not in url:
        return url
    scheme, rest = url.split("://", 1)
    _, host = rest.rsplit("@", 1)
    return f"{scheme}://***@{host}"
