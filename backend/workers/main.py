"""Worker service entrypoint: `python -m workers.main --queue http|browser`."""

import argparse
import asyncio
import signal

from connectors.sync import sync_connector_registry
from core.database import dispose_engine, session_scope
from core.enums import WorkerQueue
from core.logging import configure_logging
from core.queue import close_valkey, get_valkey
from workers.worker import Worker


async def main(queue: WorkerQueue) -> None:
    configure_logging(f"worker-{queue.value}")
    async with session_scope() as session:
        await sync_connector_registry(session)
    worker = Worker(get_valkey(), queue)
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, worker.stop)
    try:
        await worker.run_forever()
    finally:
        await close_valkey()
        await dispose_engine()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", choices=[q.value for q in WorkerQueue], required=True)
    args = parser.parse_args()
    asyncio.run(main(WorkerQueue(args.queue)))
