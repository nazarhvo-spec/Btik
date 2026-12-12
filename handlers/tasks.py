from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

router = Router()

# Тимчасове сховище в пам'яті: {user_id: [завдання, ...]}
# Після перезапуску бота дані зникнуть. Для збереження потрібна БД.
tasks_db: dict[int, list[str]] = {}


class AddTask(StatesGroup):
    waiting_for_text = State()


@router.message(Command("add"))
async def add_start(message: Message, state: FSMContext) -> None:
    await state.set_state(AddTask.waiting_for_text)
    await message.answer("Напишіть текст завдання:")


@router.message(Command("cancel"))
async def cancel_action(message: Message, state: FSMContext) -> None:
    current = await state.get_state()
    if current is None:
        await message.answer("Немає активної дії для скасування.")
        return
    await state.clear()
    await message.answer("Дію скасовано.")


@router.message(AddTask.waiting_for_text, F.text)
async def add_save(message: Message, state: FSMContext) -> None:
    user_id = message.from_user.id
    tasks_db.setdefault(user_id, []).append(message.text)
    await state.clear()
    await message.answer("Завдання додано ✅")


@router.message(Command("list"))
async def list_tasks(message: Message) -> None:
    items = tasks_db.get(message.from_user.id, [])
    if not items:
        await message.answer("Список завдань порожній.")
        return

    text = "\n".join(f"{i}. {task}" for i, task in enumerate(items, start=1))
    await message.answer(f"Ваші завдання:\n{text}")
