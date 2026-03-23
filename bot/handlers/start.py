"""Handler for /start command — main menu with inline buttons."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

router = Router()

_MAIN_MENU = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="💦 Ввести воду",      callback_data="menu:water")],
    [InlineKeyboardButton(text="⚡ Ввести свет",       callback_data="menu:electricity")],
    [InlineKeyboardButton(text="📊 Посмотреть отчет", callback_data="menu:report")],
])


async def _send_main_menu(message: Message) -> None:
    await message.answer(
        "<b>Nikita Utility Tracker</b>\n"
        "Выберите действие:",
        reply_markup=_MAIN_MENU,
    )


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await _send_main_menu(message)


# ---------------------------------------------------------------------------
# Menu callbacks
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "menu:water")
async def menu_water(callback: CallbackQuery, state: FSMContext) -> None:
    """Start the /pay flow — bot will ask cold water first."""
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    # Delegate to payment flow by simulating the /pay entry point
    from bot.handlers.payment import cmd_pay
    await cmd_pay(callback.message, state)


@router.callback_query(F.data == "menu:electricity")
async def menu_electricity(callback: CallbackQuery, state: FSMContext) -> None:
    """Start the /pay flow — same entry, user goes through all 5 steps."""
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    from bot.handlers.payment import cmd_pay
    await cmd_pay(callback.message, state)


@router.callback_query(F.data == "menu:report")
async def menu_report(callback: CallbackQuery) -> None:
    """Show billing history."""
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    from bot.handlers.history import cmd_history
    await cmd_history(callback.message)
