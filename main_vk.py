import argparse
import asyncio
from os import getenv

from dotenv import load_dotenv

from database.db import Database
from utils.ci import check_database_url
from vk_bot.bot import VKCakeBot
from vk_bot.client import VKApiError, VKClient


def parse_group_id(value: str) -> int:
    value = value.strip().rstrip("/")
    if value.isdigit():
        return int(value)
    marker = "club"
    if marker in value:
        group_id = value.rsplit(marker, 1)[1]
        if group_id.isdigit():
            return int(group_id)
    raise ValueError("VK_GROUP_ID должен быть числом, club123456 или ссылкой вида https://vk.com/club123456")


async def main(check: bool = False):
    if check:
        # Never use the production .env or contact VK in a smoke launch.
        group_id = 1
        group_token = "ci-test-only"
        database_url = check_database_url()
    else:
        load_dotenv(override=True)
        group_token = getenv("VK_GROUP_TOKEN")
        group_value = getenv("VK_GROUP_ID")
        database_url = getenv("DATABASE_URL")
        token = getenv("BOT_TOKEN") or getenv("BOT_TOKEN ")
        admin_ids = getenv("ADMIN_IDS") or getenv("ADMIN_IDS ")
        if not group_token or not group_value or not database_url:
            raise SystemExit("Критическая ошибка: VK_GROUP_TOKEN, VK_GROUP_ID или DATABASE_URL не найдены в .env")
        if not token or not admin_ids:
            raise SystemExit("Критическая ошибка: BOT_TOKEN или ADMIN_IDS не найдены. VK-бот не сможет отправлять заказы администраторам в Telegram.")
        try:
            group_id = parse_group_id(group_value)
        except ValueError as exc:
            raise SystemExit(f"Критическая ошибка: {exc}") from exc

    db = Database(database_url)
    client = VKClient(token=group_token, group_id=group_id)
    try:
        print("[VK DB] Подключение к базе данных...")
        await db.connect()
        await db.init_tables()
        bot = VKCakeBot(client=client, db=db)

        if check:
            if bot.db is not db or bot.client is not client:
                raise RuntimeError("VK application initialization failed")
            print("[CHECK] VK: PostgreSQL ready, client and state initialized.")
            print("[CHECK] VK startup successful (no external API calls).")
            return

        print("[VK] Запуск VK-бота в режиме Long Poll...")
        async with client:
            while True:
                updates = await client.poll()
                for update in updates:
                    try:
                        await bot.handle_update(update)
                    except Exception as exc:
                        print(f"[VK ERROR] Failed to handle update: {exc}")
    except VKApiError as exc:
        print(f"[VK ERROR] {exc}")
        print("Проверьте, что VK_GROUP_TOKEN - это токен сообщества с доступом к сообщениям.")
        print("В настройках сообщества VK также должен быть включен Long Poll API и события входящих сообщений.")
    finally:
        await client.close()
        await db.close()
        print("[VK] Бот остановлен.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="VK bot")
    parser.add_argument("--check", action="store_true", help="Isolated startup check using TEST_DATABASE_URL")
    asyncio.run(main(check=parser.parse_args().check))