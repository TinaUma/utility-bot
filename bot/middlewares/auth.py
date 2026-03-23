"""Whitelist middleware — restricts bot access to approved Telegram user IDs."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.types import CallbackQuery, Message, TelegramObject

from config.settings import ADMIN_ID, ALLOWED_USERS

logger = logging.getLogger(__name__)


def _deny_text() -> str:
    return "Доступ ограничен. Бот настроен для приватного использования. 🔒"


class WhitelistMiddleware(BaseMiddleware):
    """Allow only user IDs listed in ALLOWED_USERS (config/settings.py).

    If ALLOWED_USERS is empty, all users are allowed (open mode).
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        # Open mode: no restrictions configured
        if not ALLOWED_USERS:
            return await handler(event, data)

        user = self._extract_user(event)
        if user is None or user["id"] not in ALLOWED_USERS:
            bot: Bot = data["bot"]
            await self._deny(event, bot, user)
            return  # stop propagation — no handler called

        return await handler(event, data)

    @staticmethod
    def _extract_user(event: TelegramObject) -> dict | None:
        from_user = None
        if isinstance(event, Message):
            from_user = event.from_user
        elif isinstance(event, CallbackQuery):
            from_user = event.from_user
        if from_user is None:
            return None
        return {"id": from_user.id, "username": from_user.username}

    @staticmethod
    async def _deny(event: TelegramObject, bot: Bot, user: dict | None) -> None:
        text = _deny_text()

        # Log locally
        uid = user["id"] if user else "unknown"
        username = user["username"] if user else None
        logger.warning("Unauthorized access attempt: id=%s username=%s", uid, username)

        # Silent admin notification
        if ADMIN_ID:
            mention = f"@{username}" if username else f"id={uid}"
            try:
                await bot.send_message(
                    chat_id=ADMIN_ID,
                    text=f"⚠️ Попытка доступа: {mention}",
                )
            except Exception:
                logger.exception("Failed to notify admin about unauthorized access")

        if isinstance(event, Message):
            await bot.send_message(chat_id=event.chat.id, text=text)
        elif isinstance(event, CallbackQuery):
            await bot.answer_callback_query(
                callback_query_id=event.id,
                text=text,
                show_alert=True,
            )
