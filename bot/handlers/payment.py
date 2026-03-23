"""Handlers for /pay command — monthly meter reading input flow (v2: 5 inputs)."""

from __future__ import annotations

import datetime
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

from bot.states.payment import PaymentFSM
from services.calculator import MeterReadings, calculate_bill
from services.formatter import format_bill
from services.sheets import read_last_readings, read_tariffs, write_readings

logger = logging.getLogger(__name__)
router = Router()

# Reusable cancel button — appended to every input step
_CANCEL_KB = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="❌ Отмена", callback_data="pay:cancel")],
])

_INVALID_INPUT = (
    "Ой, кажется это не число. Попробуйте ещё раз или нажмите «❌ Отмена»."
)


# ---------------------------------------------------------------------------
# /pay — start the flow
# ---------------------------------------------------------------------------

@router.message(Command("pay"))
async def cmd_pay(message: Message, state: FSMContext) -> None:
    tariffs = read_tariffs()
    last = read_last_readings()
    await state.update_data(tariffs=tariffs, last=last)

    tariff_lines = [
        f"  {name} — {info['price']:.2f} ₽/{info['unit']}"
        for name, info in tariffs.items()
    ]

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Да, изменились", callback_data="tariff_changed"),
            InlineKeyboardButton(text="Нет, всё ок",    callback_data="tariff_ok"),
        ],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="pay:cancel")],
    ])

    await message.answer(
        "<b>Текущие тарифы:</b>\n"
        + "\n".join(tariff_lines)
        + "\n\nТарифы изменились?",
        reply_markup=kb,
    )
    await state.set_state(PaymentFSM.ask_tariff_change)


# ---------------------------------------------------------------------------
# Cancel — works from any step
# ---------------------------------------------------------------------------

@router.callback_query(F.data == "pay:cancel")
async def pay_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    await state.clear()

    from bot.handlers.start import _MAIN_MENU
    await callback.message.answer(
        "Ввод отменён. Возвращаемся в главное меню.",
        reply_markup=_MAIN_MENU,
    )


# ---------------------------------------------------------------------------
# Tariff change question
# ---------------------------------------------------------------------------

@router.callback_query(PaymentFSM.ask_tariff_change, F.data == "tariff_ok")
async def tariff_ok(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    await _ask_cold_water(callback.message, state)


@router.callback_query(PaymentFSM.ask_tariff_change, F.data == "tariff_changed")
async def tariff_changed(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "Обновите тарифы командой /tariffs, затем снова нажмите /pay."
    )
    await state.clear()


# ---------------------------------------------------------------------------
# Step 1: Cold water
# ---------------------------------------------------------------------------

async def _ask_cold_water(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    last = data.get("last")
    prev = f"\n📊 В прошлый раз: <b>{last['cold_curr']:.3f}</b>" if last else ""
    await message.answer(
        f"1️⃣ <b>Холодная вода</b>{prev}\n"
        f"Введите показания <i>(точка или запятая — оба работают: 31.5 или 31,5)</i>:",
        reply_markup=_CANCEL_KB,
    )
    await state.set_state(PaymentFSM.enter_cold)


@router.message(PaymentFSM.enter_cold)
async def enter_cold(message: Message, state: FSMContext) -> None:
    value = _parse_number(message.text)
    if value is None:
        await message.answer(_INVALID_INPUT, reply_markup=_CANCEL_KB)
        return
    await state.update_data(cold_curr=value)
    await _ask_hot_water(message, state)


# ---------------------------------------------------------------------------
# Step 2: Hot water
# ---------------------------------------------------------------------------

async def _ask_hot_water(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    last = data.get("last")
    prev = f"\n📊 В прошлый раз: <b>{last['hot_curr']:.3f}</b>" if last else ""
    await message.answer(
        f"2️⃣ <b>Горячая вода</b>{prev}\n"
        f"Введите показания <i>(точка или запятая — оба работают)</i>:",
        reply_markup=_CANCEL_KB,
    )
    await state.set_state(PaymentFSM.enter_hot)


@router.message(PaymentFSM.enter_hot)
async def enter_hot(message: Message, state: FSMContext) -> None:
    value = _parse_number(message.text)
    if value is None:
        await message.answer(_INVALID_INPUT, reply_markup=_CANCEL_KB)
        return
    await state.update_data(hot_curr=value)
    await _ask_elec_t1(message, state)


# ---------------------------------------------------------------------------
# Step 3: Electricity T1 (Пик)
# ---------------------------------------------------------------------------

async def _ask_elec_t1(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    last = data.get("last")
    prev = f"\n📊 В прошлый раз: <b>{last['elec_t1_curr']:.2f}</b>" if last else ""
    await message.answer(
        f"3️⃣ <b>Электричество Т1 (Пик)</b> — 10.40 ₽/кВт·ч{prev}\n"
        f"Введите показания <i>(точка или запятая — оба работают)</i>:",
        reply_markup=_CANCEL_KB,
    )
    await state.set_state(PaymentFSM.enter_elec_t1)


@router.message(PaymentFSM.enter_elec_t1)
async def enter_elec_t1(message: Message, state: FSMContext) -> None:
    value = _parse_number(message.text)
    if value is None:
        await message.answer(_INVALID_INPUT, reply_markup=_CANCEL_KB)
        return
    await state.update_data(elec_t1_curr=value)
    await _ask_elec_t2(message, state)


# ---------------------------------------------------------------------------
# Step 4: Electricity T2 (Ночь)
# ---------------------------------------------------------------------------

async def _ask_elec_t2(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    last = data.get("last")
    prev = f"\n📊 В прошлый раз: <b>{last['elec_t2_curr']:.2f}</b>" if last else ""
    await message.answer(
        f"4️⃣ <b>Электричество Т2 (Ночь)</b> — 3.77 ₽/кВт·ч{prev}\n"
        f"Введите показания <i>(точка или запятая — оба работают)</i>:",
        reply_markup=_CANCEL_KB,
    )
    await state.set_state(PaymentFSM.enter_elec_t2)


@router.message(PaymentFSM.enter_elec_t2)
async def enter_elec_t2(message: Message, state: FSMContext) -> None:
    value = _parse_number(message.text)
    if value is None:
        await message.answer(_INVALID_INPUT, reply_markup=_CANCEL_KB)
        return
    await state.update_data(elec_t2_curr=value)
    await _ask_elec_t3(message, state)


# ---------------------------------------------------------------------------
# Step 5: Electricity T3 (Полупик)
# ---------------------------------------------------------------------------

async def _ask_elec_t3(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    last = data.get("last")
    prev = f"\n📊 В прошлый раз: <b>{last['elec_t3_curr']:.2f}</b>" if last else ""
    await message.answer(
        f"5️⃣ <b>Электричество Т3 (Полупик)</b> — 7.28 ₽/кВт·ч{prev}\n"
        f"Введите показания <i>(точка или запятая — оба работают)</i>:",
        reply_markup=_CANCEL_KB,
    )
    await state.set_state(PaymentFSM.enter_elec_t3)


@router.message(PaymentFSM.enter_elec_t3)
async def enter_elec_t3(message: Message, state: FSMContext) -> None:
    value = _parse_number(message.text)
    if value is None:
        await message.answer(_INVALID_INPUT, reply_markup=_CANCEL_KB)
        return
    await state.update_data(elec_t3_curr=value)
    await _show_confirmation(message, state)


# ---------------------------------------------------------------------------
# Confirmation
# ---------------------------------------------------------------------------

async def _show_confirmation(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    last = data.get("last")
    tariffs = data["tariffs"]

    cold_prev    = last["cold_curr"]    if last else 0
    hot_prev     = last["hot_curr"]     if last else 0
    elec_t1_prev = last["elec_t1_curr"] if last else 0
    elec_t2_prev = last["elec_t2_curr"] if last else 0
    elec_t3_prev = last["elec_t3_curr"] if last else 0

    readings = MeterReadings(
        cold_prev=cold_prev,       cold_curr=data["cold_curr"],
        hot_prev=hot_prev,         hot_curr=data["hot_curr"],
        elec_t1_prev=elec_t1_prev, elec_t1_curr=data["elec_t1_curr"],
        elec_t2_prev=elec_t2_prev, elec_t2_curr=data["elec_t2_curr"],
        elec_t3_prev=elec_t3_prev, elec_t3_curr=data["elec_t3_curr"],
    )

    try:
        bill = calculate_bill(readings, tariffs)
    except ValueError as e:
        await message.answer(f"Ошибка: {e}\nПопробуйте /pay заново.")
        await state.clear()
        return

    month = datetime.date.today().strftime("%Y-%m")
    text = format_bill(bill, month)

    await state.update_data(
        readings=readings, bill=bill, month=month,
        cold_prev=cold_prev, hot_prev=hot_prev,
        elec_t1_prev=elec_t1_prev,
        elec_t2_prev=elec_t2_prev,
        elec_t3_prev=elec_t3_prev,
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💾 Сохранить", callback_data="confirm_save"),
            InlineKeyboardButton(text="❌ Отмена",    callback_data="pay:cancel"),
        ]
    ])

    await message.answer(text + "\n\nСохранить в таблицу?", reply_markup=kb)
    await state.set_state(PaymentFSM.confirm)


@router.callback_query(PaymentFSM.confirm, F.data == "confirm_save")
async def confirm_save(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)

    data = await state.get_data()
    bill = data["bill"]
    month = data["month"]

    # Save locally first, then push to Google Sheets
    from services.cache import save_to_cache
    save_to_cache(month, data, bill)

    write_readings(
        month=month,
        cold_prev=data["cold_prev"],       cold_curr=data["cold_curr"],
        hot_prev=data["hot_prev"],         hot_curr=data["hot_curr"],
        elec_t1_prev=data["elec_t1_prev"], elec_t1_curr=data["elec_t1_curr"],
        elec_t2_prev=data["elec_t2_prev"], elec_t2_curr=data["elec_t2_curr"],
        elec_t3_prev=data["elec_t3_prev"], elec_t3_curr=data["elec_t3_curr"],
        cold_cost=bill.cold.cost,
        hot_cost=bill.hot.cost,
        elec_t1_cost=bill.elec.t1.cost,
        elec_t2_cost=bill.elec.t2.cost,
        elec_t3_cost=bill.elec.t3.cost,
        elec_total=bill.elec.total_cost,
        drain_cost=bill.drain.cost,
        total=bill.total,
    )

    from bot.handlers.start import _MAIN_MENU
    bill_text = format_bill(bill, month)
    await callback.message.answer(
        "✅ Сохранено в таблицу!\n\n"
        "Текст для хозяйки (можно скопировать):\n\n"
        + bill_text,
        reply_markup=_MAIN_MENU,
    )
    await state.clear()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_number(text: str | None) -> float | None:
    if not text:
        return None
    try:
        return float(text.strip().replace(",", "."))
    except ValueError:
        return None
