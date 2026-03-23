import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

from bot.handlers import fallback, history, payment, start, tariff_alert, tariffs
from bot.middlewares.auth import WhitelistMiddleware
from bot.scheduler import create_scheduler, setup_tariff_job
from config.settings import BOT_TOKEN

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

# Security: restrict access to whitelisted users only
dp.message.middleware(WhitelistMiddleware())
dp.callback_query.middleware(WhitelistMiddleware())

dp.include_router(start.router)
dp.include_router(payment.router)
dp.include_router(tariffs.router)
dp.include_router(history.router)
dp.include_router(tariff_alert.router)
dp.include_router(fallback.router)  # must be last — catches everything unhandled


@dp.startup()
async def on_startup() -> None:
    scheduler = create_scheduler()
    setup_tariff_job(scheduler, bot)
    scheduler.start()
    logger.info("Scheduler started")


@dp.shutdown()
async def on_shutdown() -> None:
    from bot.scheduler import _scheduler  # noqa: PLC0415
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")


async def main():
    logger.info("Starting nikitin_bot...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
