import asyncio
import json
import logging
import os
import random
from pathlib import Path

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
CACHE_FILE = ROOT / "data" / "working_proxy.txt"


def get_proxy_list_path() -> Path:
    raw = os.getenv("PROXY_LIST_FILE", "data.json").strip()
    path = Path(raw)
    return path if path.is_absolute() else ROOT / path


def load_proxy_urls(path: Path | None = None) -> list[str]:
    path = path or get_proxy_list_path()
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    urls: list[str] = []
    for item in data:
        if isinstance(item, dict) and item.get("proxy"):
            urls.append(str(item["proxy"]))
    return urls


def read_cached_proxy() -> str | None:
    if not CACHE_FILE.exists():
        return None
    value = CACHE_FILE.read_text(encoding="utf-8").strip()
    return value or None


def save_cached_proxy(proxy: str) -> None:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(proxy, encoding="utf-8")


async def check_proxy(token: str, proxy: str, timeout: int) -> bool:
    session = AiohttpSession(proxy=proxy, timeout=timeout)
    bot = Bot(token=token, session=session)
    try:
        await bot.get_me()
        return True
    except Exception:
        return False
    finally:
        await bot.session.close()


async def find_working_proxy(
    token: str,
    proxies: list[str],
    *,
    max_tries: int = 60,
    concurrency: int = 12,
    timeout: int = 12,
    use_cache: bool = True,
) -> str | None:
    if use_cache:
        cached = read_cached_proxy()
        if cached:
            logger.info("Проверяем сохранённый прокси...")
            if await check_proxy(token, cached, timeout):
                return cached
            logger.warning("Сохранённый прокси не работает, подбираем новый...")

    if not proxies:
        return None

    sample = proxies if len(proxies) <= max_tries else random.sample(proxies, max_tries)
    logger.info("Проверяем %d прокси (параллельно до %d)...", len(sample), concurrency)

    found = asyncio.Event()
    winner: list[str] = []
    sem = asyncio.Semaphore(concurrency)

    async def worker(proxy: str) -> None:
        if found.is_set():
            return
        async with sem:
            if found.is_set():
                return
            if await check_proxy(token, proxy, timeout):
                if not found.is_set():
                    winner.append(proxy)
                    found.set()
                    logger.info("Найден рабочий прокси: %s", proxy)

    await asyncio.gather(*[worker(p) for p in sample], return_exceptions=True)

    if winner:
        save_cached_proxy(winner[0])
        return winner[0]
    return None


async def resolve_proxy(token: str, explicit: str | None) -> str | None:
    if explicit:
        return explicit

    auto = os.getenv("PROXY_AUTO", "1").strip().lower()
    if auto in ("0", "false", "no", "off"):
        return None

    path = get_proxy_list_path()
    if not path.exists():
        return None

    proxies = load_proxy_urls(path)
    if not proxies:
        return None

    max_tries = int(os.getenv("PROXY_MAX_TRIES", "80"))
    concurrency = int(os.getenv("PROXY_CONCURRENCY", "15"))
    timeout = int(os.getenv("PROXY_TIMEOUT", "12"))

    return await find_working_proxy(
        token,
        proxies,
        max_tries=max_tries,
        concurrency=concurrency,
        timeout=timeout,
    )
