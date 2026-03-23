"""Handlers for /tariffs command — view and update tariffs."""

from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

from bot.states.payment import TariffUpdateFSM
from services.formatter import format_tariffs
from services.sheets import read_tariffs, update_tariff

logger = logging.getLogger(__name__)
router = Router()

SERVICE_NAMES = ["Холодная вода", "Горячая вода", "Электричество"]


@router.message(Command("tariffs"))
async def cmd_tariffs(message: Message) -> None:
    tariffs = read_tariffs()
    text = format_tariffs(tariffs)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Изменить тариф", callback_data="tariff_edit")],
    ])

    await message.answer(text, reply_markup=kb)


@router.callback_query(F.data == "tariff_edit")
async def tariff_edit_start(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=name, callback_data=f"tedit_{i}")]
        for i, name in enumerate(SERVICE_NAMES)
    ] + [
        [InlineKeyboardButton(text="Отмена", callback_data="tedit_cancel")]
    ])

    await callback.message.answer("Какой тариф изменить?", reply_markup=kb)
    await state.set_state(TariffUpdateFSM.choose_service)


@router.callback_query(TariffUpdateFSM.choose_service, F.data.startswith("tedit_"))
async def tariff_choose_service(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)

    if callback.data == "tedit_cancel":
        await callback.message.answer("Отменено.")
        await state.clear()
        return

    idx = int(callback.data.split("_")[1])
    service_name = SERVICE_NAMES[idx]
    await state.update_data(service_name=service_name)
    await callback.message.answer(
        f"Введите новую цену для <b>{service_name}</b> (число):"
    )
    await state.set_state(TariffUpdateFSM.enter_price)


@router.message(TariffUpdateFSM.enter_price)
async def tariff_enter_price(message: Message, state: FSMContext) -> None:
    try:
        price = float(message.text.strip().replace(",", "."))
    except (ValueError, AttributeError):
        await message.answer("Введите число. Например: 55.30")
        return

    if price <= 0:
        await message.answer("Цена должна быть больше нуля.")
        return

    data = await state.get_data()
    service_name = data["service_name"]

    update_tariff(service_name, price)
    await message.answer(
        f"Тариф обновлён: <b>{service_name}</b> — {price:.2f} ₽"
    )
    await state.clear()
