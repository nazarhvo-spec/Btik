import random
from collections import Counter
from html import escape

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

router = Router()

# Ігри по чатах: {chat_id: game}
games: dict[int, dict] = {}

MIN_PLAYERS = 4
MAFIA = "🔪 Мафія"
DOCTOR = "💉 Лікар"
CIVIL = "🧑 Мирний житель"


def make_game() -> dict:
    return {
        "players": {},         # {user_id: name}
        "started": False,
        "phase": None,         # None, "night" або "day"
        "roles": {},           # {user_id: роль}
        "alive": set(),        # ідентифікатори живих гравців
        "night": {"mafia": None, "doctor": None},
        "votes": {},           # {voter_id: target_id}
    }


def mention(user_id: int, name: str) -> str:
    return f'<a href="tg://user?id={user_id}">{escape(name)}</a>'


def keyboard(prefix: str, chat_id: int, ids: list[int], names: dict[int, str]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=names[uid], callback_data=f"{prefix}:{chat_id}:{uid}")]
        for uid in ids
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def alive_names(game: dict) -> dict[int, str]:
    return {uid: game["players"][uid] for uid in game["alive"]}


def check_winner(game: dict) -> str | None:
    alive = game["alive"]
    mafia = [uid for uid in alive if game["roles"][uid] == MAFIA]
    if not mafia:
        return "Мирні жителі перемогли! 🎉"
    if len(mafia) >= len(alive) - len(mafia):
        return "Мафія перемогла! 🔪"
    return None


def roles_summary(game: dict) -> str:
    return "\n".join(f"{game['players'][uid]} - {role}" for uid, role in game["roles"].items())


async def finish_if_over(message: Message, chat_id: int, game: dict) -> bool:
    result = check_winner(game)
    if result is None:
        return False
    games.pop(chat_id, None)
    await message.answer(f"🏁 {result}\n\nРолі гравців:\n{roles_summary(game)}")
    return True


# ---------- Підготовка гри ----------

@router.message(Command("newgame"))
async def new_game(message: Message) -> None:
    chat_id = message.chat.id
    if chat_id in games:
        await message.answer("Гра вже створена. Напишіть /join, щоб приєднатися.")
        return
    games[chat_id] = make_game()
    await message.answer(
        "🎭 Створено гру «Мафія»!\n\n"
        f"/join - приєднатися (потрібно щонайменше {MIN_PLAYERS} гравці)\n"
        "/leave - вийти з гри\n"
        "/players - список гравців\n"
        "/call - закликати всіх гравців\n"
        "/startgame - почати гру\n"
        "/night - почати ніч\n"
        "/endnight - завершити ніч, почати день\n"
        "/endday - завершити день і провести голосування\n"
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
    chat_id = message.chat.id
    game = games.get(chat_id)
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
        roles[uid] = MAFIA if i < mafia_count else CIVIL
    roles[ids[-1]] = DOCTOR

    game["roles"] = roles
    game["alive"] = set(ids)
    game["started"] = True

    failed = []
    for uid, name in game["players"].items():
        try:
            await message.bot.send_message(uid, f"Ваша роль у грі «Мафія»: {roles[uid]}")
        except TelegramAPIError:
            failed.append(name)

    text = f"🎭 Гру почато! Гравців: {len(ids)}, мафії: {mafia_count}.\nРолі надіслано в особисті повідомлення."
    if failed:
        text += (
            "\nНе вдалося надіслати ролі: " + ", ".join(failed)
            + ". Ці гравці мають спочатку написати боту в особисті /start."
        )
    text += "\n\nКоли будете готові, напишіть /night."
    await message.answer(text)


# ---------- Ніч ----------

@router.message(Command("night"))
async def night(message: Message) -> None:
    chat_id = message.chat.id
    game = games.get(chat_id)
    if game is None or not game["started"]:
        await message.answer("Гра ще не почалась. Напишіть /startgame.")
        return
    if game["phase"] == "night":
        await message.answer("Зараз уже ніч.")
        return

    game["phase"] = "night"
    game["night"] = {"mafia": None, "doctor": None}
    names = alive_names(game)

    for uid in game["alive"]:
        role = game["roles"][uid]
        if role == MAFIA:
            targets = [t for t in game["alive"] if game["roles"][t] != MAFIA]
            kb = keyboard("k", chat_id, targets, names)
            text = "🔪 Оберіть, кого вбити цієї ночі:"
        elif role == DOCTOR:
            kb = keyboard("h", chat_id, list(game["alive"]), names)
            text = "💉 Кого врятувати цієї ночі?"
        else:
            continue
        try:
            await message.bot.send_message(uid, text, reply_markup=kb)
        except TelegramAPIError:
            pass

    await message.answer("🌙 Настала ніч. Мафія і лікар роблять вибір у приватних повідомленнях.")


@router.callback_query(F.data.startswith(("k:", "h:")))
async def night_choice(callback: CallbackQuery) -> None:
    prefix, chat_id_str, target_str = callback.data.split(":")
    game = games.get(int(chat_id_str))
    actor = callback.from_user.id
    target = int(target_str)

    if (
        game is None
        or game["phase"] != "night"
        or actor not in game["alive"]
        or target not in game["alive"]
    ):
        await callback.answer("Зараз ця дія недоступна.", show_alert=True)
        return

    role = game["roles"][actor]
    if prefix == "k":
        if role != MAFIA or game["roles"][target] == MAFIA:
            await callback.answer("Це не ваша дія.", show_alert=True)
            return
        game["night"]["mafia"] = target
    else:
        if role != DOCTOR:
            await callback.answer("Це не ваша дія.", show_alert=True)
            return
        game["night"]["doctor"] = target

    await callback.answer("Вибір збережено.")
    await callback.message.edit_text(f"Ваш вибір: {game['players'][target]}")


@router.message(Command("endnight"))
async def end_night(message: Message) -> None:
    chat_id = message.chat.id
    game = games.get(chat_id)
    if game is None or game["phase"] != "night":
        await message.answer("Зараз не ніч.")
        return

    kill = game["night"]["mafia"]
    heal = game["night"]["doctor"]
    game["phase"] = "day"

    if kill is None:
        text = "Ця ніч минула спокійно."
    elif kill == heal:
        text = "Мафія напала, але лікар урятував гравця!"
    else:
        game["alive"].discard(kill)
        text = f"Уночі загинув(ла) {game['players'][kill]}."

    game["votes"] = {}
    if await finish_if_over(message, chat_id, game):
        return

    names = alive_names(game)
    kb = keyboard("v", chat_id, sorted(names, key=lambda u: names[u]), names)
    text += "\n\n☀️ Настав день. Обговоріть і проголосуйте:"
    await message.answer(text, reply_markup=kb)


# ---------- День ----------

@router.callback_query(F.data.startswith("v:"))
async def vote(callback: CallbackQuery) -> None:
    _, chat_id_str, target_str = callback.data.split(":")
    game = games.get(int(chat_id_str))
    voter = callback.from_user.id
    target = int(target_str)

    if (
        game is None
        or game["phase"] != "day"
        or voter not in game["alive"]
        or target not in game["alive"]
        or voter == target
    ):
        await callback.answer("Голос не враховано.", show_alert=True)
        return

    game["votes"][voter] = target
    await callback.answer(f"Ваш голос за {game['players'][target]} враховано.")


@router.message(Command("endday"))
async def end_day(message: Message) -> None:
    chat_id = message.chat.id
    game = games.get(chat_id)
    if game is None or game["phase"] != "day":
        await message.answer("Зараз не день.")
        return

    counts = Counter(game["votes"].values())
    game["votes"] = {}
    game["phase"] = None

    if not counts:
        text = "Ніхто не голосував, нікого не виключено."
    else:
        top = counts.most_common()
        if len(top) > 1 and top[0][1] == top[1][1]:
            text = "Голоси розділились порівну, нікого не виключено."
        else:
            out = top[0][0]
            game["alive"].discard(out)
            text = f"Виключено: {game['players'][out]}."

    if await finish_if_over(message, chat_id, game):
        return

    text += "\n\n🌙 Щоб почалась наступна ніч, напишіть /night."
    await message.answer(text)


@router.message(Command("endgame"))
async def end_game(message: Message) -> None:
    if games.pop(message.chat.id, None) is None:
        await message.answer("Немає активної гри.")
        return
    await message.answer("Гру завершено.")
