"""Scheduler service entrypoint: `python -m modules.scheduler.main`."""

import asyncio
import contextlib
import signal

from connectors.sync import sync_connector_registry
from core.config import get_settings
from core.database import dispose_engine, session_scope
from core.logging import configure_logging, get_logger
from core.queue import close_valkey, get_valkey
from modules.scheduler.service import tick

log = get_logger(__name__)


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
    log.info("scheduler_started", tick_seconds=settings.scheduler_tick_seconds)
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
        log.info("scheduler_stopped")
        await close_valkey()
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
