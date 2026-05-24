import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.config import load_settings
from bot.proxy_pool import check_proxy, find_working_proxy, get_proxy_list_path, load_proxy_urls, resolve_proxy


async def main() -> None:
    settings = load_settings()

    if settings.bot_proxy:
        ok = await check_proxy(settings.bot_token, settings.bot_proxy, 12)
        if ok:
            print(f"OK [BOT_PROXY] {settings.bot_proxy}")
            return
        print(f"FAIL [BOT_PROXY] {settings.bot_proxy}")

    path = get_proxy_list_path()
    if path.exists():
        proxies = load_proxy_urls(path)
        print(f"Файл {path.name}: {len(proxies)} прокси, ищем рабочий...")
        proxy = await find_working_proxy(
            settings.bot_token,
            proxies,
            max_tries=int(__import__("os").getenv("PROXY_MAX_TRIES", "80")),
        )
        if proxy:
            print(f"OK [data.json] {proxy}")
            print(f"Сохранено в data/working_proxy.txt — добавьте в .env:\nBOT_PROXY={proxy}")
            return

    proxy = await resolve_proxy(settings.bot_token, None)
    if proxy:
        print(f"OK {proxy}")
        return

    print("Не удалось подключиться ни через один прокси.")
    sys.exit(1)


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
