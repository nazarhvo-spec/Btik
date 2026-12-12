import random
from html import escape

from aiogram import Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import Message

router = Router()

# Ігри по чатах: {chat_id: {"players": {user_id: name}, "started": bool}}
games: dict[int, dict] = {}

MIN_PLAYERS = 4


def mention(user_id: int, name: str) -> str:
    return f'<a href="tg://user?id={user_id}">{escape(name)}</a>'


@router.message(Command("newgame"))
async def new_game(message: Message) -> None:
    chat_id = message.chat.id
    if chat_id in games:
        await message.answer("Гра вже створена. Напишіть /join, щоб приєднатися.")
        return
    games[chat_id] = {"players": {}, "started": False}
    await message.answer(
        "🎭 Створено гру «Мафія»!\n\n"
        f"/join - приєднатися (потрібно щонайменше {MIN_PLAYERS} гравці)\n"
        "/leave - вийти з гри\n"
        "/players - список гравців\n"
        "/call - закликати всіх гравців\n"
        "/startgame - почати гру\n"
        "/endgame - завершити гру"
    )


@router.message(Command("join"))
async def join(message: Message) -> None:
    game = games.get(message.chat.id)
    if game is None:
        await message.answer("Гри ще немає. Напишіть /newgame.")
        return
    if game["started"]:
        await message.answer("Гра вже почалась.")
        return

    user = message.from_user
    if user.id in game["players"]:
        await message.answer("Ви вже в грі.")
        return

    game["players"][user.id] = user.first_name
    await message.answer(f"{user.first_name} приєднався(лась)! Гравців: {len(game['players'])}")


@router.message(Command("leave"))
async def leave(message: Message) -> None:
    game = games.get(message.chat.id)
    if game is None or game["started"]:
        await message.answer("Зараз вийти з гри не можна.")
        return
    if game["players"].pop(message.from_user.id, None) is None:
        await message.answer("Вас немає в грі.")
        return
    await message.answer(f"{message.from_user.first_name} вийшов(ла) з гри.")


@router.message(Command("players"))
async def players(message: Message) -> None:
    game = games.get(message.chat.id)
    if game is None or not game["players"]:
        await message.answer("Гравців поки немає.")
        return
    names = "\n".join(f"{i}. {name}" for i, name in enumerate(game["players"].values(), start=1))
    await message.answer(f"Гравці ({len(game['players'])}):\n{names}")


@router.message(Command("call"))
async def call_all(message: Message) -> None:
    game = games.get(message.chat.id)
    if game is None or not game["players"]:
        await message.answer("Немає гравців для виклику. Напишіть /newgame і /join.")
        return
    tags = " ".join(mention(uid, name) for uid, name in game["players"].items())
    await message.answer(f"📣 Гравці, до гри!\n{tags}", parse_mode="HTML")


@router.message(Command("startgame"))
async def start_game(message: Message) -> None:
    game = games.get(message.chat.id)
    if game is None:
        await message.answer("Гри ще немає. Напишіть /newgame.")
        return
    if game["started"]:
        await message.answer("Гра вже триває.")
        return
    if len(game["players"]) < MIN_PLAYERS:
        await message.answer(f"Потрібно щонайменше {MIN_PLAYERS} гравці. Зараз: {len(game['players'])}.")
        return

    ids = list(game["players"].keys())
    random.shuffle(ids)
    mafia_count = max(1, len(ids) // 3)

    roles: dict[int, str] = {}
    for i, uid in enumerate(ids):
        if i < mafia_count:
            roles[uid] = "🔪 Мафія"
        else:
            roles[uid] = "🧑 Мирний житель"
    # Один мирний житель стає лікарем
    doctor_id = next(uid for uid in ids if roles[uid] == "🧑 Мирний житель")
    roles[doctor_id] = "💉 Лікар"

    failed = []
    for uid, name in game["players"].items():
        try:
            await message.bot.send_message(uid, f"Ваша роль у грі «Мафія»: {roles[uid]}")
        except TelegramAPIError:
            failed.append(name)

    game["started"] = True
    text = f"🎭 Гру почато! Гравців: {len(ids)}, мафії: {mafia_count}.\nРолі надіслано в особисті повідомлення."
    if failed:
        text += (
            "\nНе вдалося надіслати ролі: " + ", ".join(failed)
            + ". Ці гравці мають спочатку написати боту в особисті /start."
        )
    await message.answer(text)


@router.message(Command("endgame"))
async def end_game(message: Message) -> None:
    if games.pop(message.chat.id, None) is None:
        await message.answer("Немає активної гри.")
        return
    await message.answer("Гру завершено.")
