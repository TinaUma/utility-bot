"""Handler for /history command — show payment history."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from services.formatter import format_history
from services.sheets import read_all_readings

router = Router()


@router.message(Command("history"))
async def cmd_history(message: Message) -> None:
    records = read_all_readings()
    text = format_history(records)
    await message.answer(text)
