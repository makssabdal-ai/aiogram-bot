import argparse
import asyncio
from os import getenv

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from dotenv import load_dotenv

from database.db import Database
from handlers import register_all_handlers
from utils.ci import check_database_url, CHECK_TOKEN


async def main(check: bool = False):
    if check:
        # Never use the production .env or contact Telegram in a smoke launch.
        token = CHECK_TOKEN
        database_url = check_database_url()
        proxy = None
    else:
        load_dotenv()
        token = getenv("BOT_TOKEN")
        database_url = getenv("DATABASE_URL")
        proxy = getenv("BOT_PROXY") or None
        if not token or not database_url:
            raise SystemExit("Критическая ошибка: BOT_TOKEN или DATABASE_URL не найдены в .env")

    print("[INFO] Запуск бота...")
    db = Database(database_url)
    bot = None
    try:
        print("[DB] Подключение к базе данных...")
        await db.connect()
        print("[DB] Инициализация таблиц...")
        await db.init_tables()

        bot = Bot(
            token=token,
            session=AiohttpSession(proxy=proxy),
            default=DefaultBotProperties(parse_mode="HTML")
        )
        dp = Dispatcher()
        dp["db"] = db
        register_all_handlers(dp)

        if check:
            update_types = dp.resolve_used_update_types()
            if not update_types:
                raise RuntimeError("No Telegram updates registered")
            print(f"[CHECK] Telegram: PostgreSQL ready, {len(dp.sub_routers)} routers registered.")
            print("[CHECK] Telegram startup successful (no external API calls).")
            return

        print("[INFO] Бот успешно запущен в режиме Polling.")
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
            timeout=60
        )
    except KeyboardInterrupt:
        print("Bot stopped by user")
    finally:
        if bot is not None:
            await bot.session.close()
        await db.close()
        print("[INFO] Бот остановлен.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Telegram bot")
    parser.add_argument("--check", action="store_true", help="Isolated startup check using TEST_DATABASE_URL")
    asyncio.run(main(check=parser.parse_args().check))