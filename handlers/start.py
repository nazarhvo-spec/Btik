from aiogram import Router
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        f"Привіт, {message.from_user.first_name}! 👋\n"
        "Я бот для планування завдань.\n\n"
        "Натисніть /help, щоб побачити команди."
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "Доступні команди:\n"
        "/add - додати завдання\n"
        "/list - показати всі завдання\n"
        "/cancel - скасувати додавання"
    )
