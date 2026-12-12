import asyncio
import logging

from aiogram import Bot, Dispatcher

from config import BOT_TOKEN
from handlers import start, tasks


async def main() -> None:
    logging.basicConfig(level=logging.INFO)

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Підключаємо роутери з окремих файлів
    dp.include_router(start.router)
    dp.include_router(tasks.router)
    from handlers import mafia, start, tasks
...
dp.include_router(start.router)
dp.include_router(tasks.router)
dp.include_router(mafia.router)

    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
