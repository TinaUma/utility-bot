"""Tariff alert handler — sends diff notification and handles admin confirmation."""

from __future__ import annotations

import json
import logging

from aiogram import Bot, F, Router
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from config.settings import ALLOWED_USERS
from services.sheets import update_tariff
from services.tariff_monitor import TariffDiff, compare_tariffs

logger = logging.getLogger(__name__)
router = Router()


# ---------------------------------------------------------------------------
# Send alert (called by scheduler)
# ---------------------------------------------------------------------------

async def send_tariff_alert(bot: Bot, diffs: list[TariffDiff]) -> None:
    """Send tariff change alert to all whitelisted users."""
    if not diffs:
        return

    lines = ["⚠️ <b>Обнаружены изменения тарифов!</b>\n"]
    for d in diffs:
        lines.append(
            f"  • <b>{d.service}</b>: {d.old_price:.2f} → <b>{d.new_price:.2f} ₽</b>"
        )
    lines.append(f"\n<i>Источник: {diffs[0].source}</i>")
    lines.append("\nОбновить тарифы в Google Sheets?")

    # Encode diffs in callback data as JSON (compact)
    payload = json.dumps(
        [{"s": d.service, "p": d.new_price} for d in diffs],
        ensure_ascii=False,
        separators=(",", ":"),
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Да, обновить",
                callback_data=f"ta:apply:{payload}",
            ),
            InlineKeyboardButton(
                text="❌ Пропустить",
                callback_data="ta:skip",
            ),
        ]
    ])

    for uid in ALLOWED_USERS:
        try:
            await bot.send_message(
                chat_id=uid,
                text="\n".join(lines),
                reply_markup=kb,
            )
        except Exception as exc:
            logger.warning("Could not send alert to %s: %s", uid, exc)


# ---------------------------------------------------------------------------
# Callbacks
# ---------------------------------------------------------------------------

@router.callback_query(F.data.startswith("ta:apply:"))
async def apply_tariffs(callback: CallbackQuery) -> None:
    """Apply detected tariff changes to Google Sheets."""
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)

    raw = callback.data[len("ta:apply:"):]
    try:
        items: list[dict] = json.loads(raw)
    except (json.JSONDecodeError, KeyError):
        await callback.message.answer("Ошибка разбора данных. Попробуйте запустить проверку вручную.")
        return

    updated, failed = [], []
    for item in items:
        try:
            update_tariff(item["s"], item["p"])
            updated.append(f"  ✅ {item['s']} → {item['p']:.2f} ₽")
        except Exception as exc:
            failed.append(f"  ❌ {item['s']}: {exc}")
            logger.error("Failed to update tariff %s: %s", item["s"], exc)

    result_lines = ["<b>Тарифы обновлены в Google Sheets:</b>\n"] + updated
    if failed:
        result_lines += ["\n<b>Ошибки:</b>"] + failed

    await callback.message.answer("\n".join(result_lines))


@router.callback_query(F.data == "ta:skip")
async def skip_tariffs(callback: CallbackQuery) -> None:
    await callback.answer()
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer("Тарифы оставлены без изменений.")


# ---------------------------------------------------------------------------
# Manual check command (for testing)
# ---------------------------------------------------------------------------

async def run_tariff_check(bot: Bot) -> None:
    """Run comparison and send alert if needed. Called by scheduler."""
    logger.info("Running tariff check...")
    try:
        diffs = compare_tariffs()
        if diffs:
            await send_tariff_alert(bot, diffs)
            logger.info("Alert sent: %d changes found", len(diffs))
        else:
            logger.info("No tariff changes detected")
    except Exception as exc:
        logger.error("Tariff check failed: %s", exc)
