"""Scheduler service entrypoint: `python -m modules.scheduler.main`."""

import asyncio
import contextlib
import signal

from connectors.sync import sync_connector_registry
from core.config import Settings, get_settings
from core.database import dispose_engine, session_scope
from core.logging import configure_logging, get_logger
from core.queue import close_valkey, get_valkey
from modules.notifications.delivery import deliver_pending
from modules.notifications.push import FcmSender, PushSender, ServiceAccount
from modules.notifications.telegram import TelegramSender, deliver_telegram
from modules.scheduler.service import tick

log = get_logger(__name__)


def build_push_sender(settings: Settings) -> PushSender | None:
    if not settings.fcm_credentials_file:
        return None
    return FcmSender(
        ServiceAccount.from_file(settings.fcm_credentials_file),
        endpoint=settings.fcm_endpoint,
        timeout_seconds=settings.push_timeout_seconds,
    )


async def push_loop(sender: PushSender, settings: Settings, stop: asyncio.Event) -> None:
    """Deliver pending notifications to Android devices until stopped."""
    while not stop.is_set():
        try:
            async with session_scope() as session:
                stats = await deliver_pending(session, sender, settings)
            if stats.touched or stats.devices_removed:
                log.info(
                    "push_delivery",
                    sent=stats.sent,
                    skipped=stats.skipped,
                    failed=stats.failed,
                    retried=stats.retried,
                    devices_removed=stats.devices_removed,
                )
        except Exception:
            log.exception("push_delivery_failed")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=settings.push_interval_seconds)


async def telegram_loop(sender: TelegramSender, settings: Settings, stop: asyncio.Event) -> None:
    """Deliver pending notifications to Telegram until stopped (Phase 5)."""
    while not stop.is_set():
        try:
            async with session_scope() as session:
                stats = await deliver_telegram(session, sender, settings)
            if stats.touched:
                log.info(
                    "telegram_delivery",
                    sent=stats.sent,
                    skipped=stats.skipped,
                    failed=stats.failed,
                    retried=stats.retried,
                )
        except Exception:
            log.exception("telegram_delivery_failed")
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(stop.wait(), timeout=settings.telegram_interval_seconds)


async def main() -> None:
    configure_logging("scheduler")
    settings = get_settings()
    async with session_scope() as session:
        await sync_connector_registry(session)
    valkey = get_valkey()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)
    sender = build_push_sender(settings)
    push_task = asyncio.create_task(push_loop(sender, settings, stop)) if sender else None
    telegram = TelegramSender(settings) if settings.telegram_bot_token else None
    telegram_task = (
        asyncio.create_task(telegram_loop(telegram, settings, stop)) if telegram else None
    )
    log.info(
        "scheduler_started",
        tick_seconds=settings.scheduler_tick_seconds,
        push_enabled=sender is not None,
        telegram_enabled=telegram is not None,
    )
    try:
        while not stop.is_set():
            try:
                stats = await tick(valkey, settings)
                if stats.runs_created or stats.expired or stats.recovered or stats.redispatched:
                    log.info(
                        "scheduler_tick",
                        runs_created=stats.runs_created,
                        slots_skipped=stats.slots_skipped,
                        expired=stats.expired,
                        recovered=stats.recovered,
                        redispatched=stats.redispatched,
                        promoted=stats.promoted,
                        jobs=len(stats.jobs),
                    )
            except Exception:
                log.exception("scheduler_tick_failed")
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=settings.scheduler_tick_seconds)
    finally:
        stop.set()
        if push_task is not None:
            await push_task
        if sender is not None:
            await sender.aclose()
        if telegram_task is not None:
            await telegram_task
        if telegram is not None:
            await telegram.aclose()
        log.info("scheduler_stopped")
        await close_valkey()
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
