"""Fallback handler — catches any unrecognized message outside of active FSM flows."""

from __future__ import annotations

from aiogram import Router
from aiogram.types import Message

from bot.handlers.start import _MAIN_MENU

router = Router()


@router.message()
async def fallback(message: Message) -> None:
    """Reply to any message that no other handler matched."""
    await message.answer(
        "Не совсем понимаю, что вы имеете в виду. 🤔\n\n"
        "Воспользуйтесь меню ниже — там всё, что умеет этот бот:",
        reply_markup=_MAIN_MENU,
    )
