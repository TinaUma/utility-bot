"""APScheduler setup — monthly tariff check on the 1st of each month."""

from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


def create_scheduler() -> AsyncIOScheduler:
    """Create and configure the scheduler (does NOT start it yet)."""
    global _scheduler
    _scheduler = AsyncIOScheduler(timezone="Europe/Moscow")
    return _scheduler


def setup_tariff_job(scheduler: AsyncIOScheduler, bot) -> None:  # noqa: ANN001
    """Register the monthly tariff-check job.

    Runs on the 1st of every month at 09:00 Moscow time.
    Import is deferred to avoid circular imports at module load.
    """
    from bot.handlers.tariff_alert import run_tariff_check  # noqa: PLC0415

    scheduler.add_job(
        run_tariff_check,
        trigger=CronTrigger(day=1, hour=9, minute=0, timezone="Europe/Moscow"),
        args=[bot],
        id="tariff_check_monthly",
        replace_existing=True,
        misfire_grace_time=3600,  # allow up to 1h late start (e.g. bot was down)
    )
    logger.info("Tariff check job scheduled: 1st of each month at 09:00 MSK")
