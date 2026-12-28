"""Worker router: places scan jobs on the HTTP or browser queue and manages delayed retries."""

import time
from collections.abc import Awaitable, Iterable
from typing import cast

from valkey.asyncio import Valkey

from core.config import get_settings
from core.enums import WorkerQueue
from core.queue import cancel_key, delayed_key, queue_key, run_script
from workers.jobs import ScanJob

# Atomically move due delayed jobs onto their target queues.
_PROMOTE_LUA = """
local due = redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1], 'LIMIT', 0, tonumber(ARGV[2]))
for _, member in ipairs(due) do
  if redis.call('ZREM', KEYS[1], member) == 1 then
    local q = cjson.decode(member)['queue']
    redis.call('LPUSH', ARGV[3] .. q, member)
  end
end
return #due
"""


async def enqueue(valkey: Valkey, jobs: Iterable[ScanJob]) -> int:
    count = 0
    async with valkey.pipeline(transaction=False) as pipe:
        for job in jobs:
            pipe.lpush(queue_key(job.queue.value), job.dumps())
            count += 1
        if count:
            await pipe.execute()
    return count


async def enqueue_delayed(valkey: Valkey, job: ScanJob, delay_seconds: float) -> None:
    await valkey.zadd(delayed_key(), {job.dumps(): time.time() + max(delay_seconds, 0)})


async def promote_due(valkey: Valkey, limit: int = 500) -> int:
    prefix = queue_key("")
    result = await run_script(valkey, _PROMOTE_LUA, [delayed_key()], [time.time(), limit, prefix])
    return int(result)


async def dequeue(valkey: Valkey, queue: WorkerQueue, block_seconds: int = 1) -> ScanJob | None:
    item = await cast(
        Awaitable[list[str] | None], valkey.brpop([queue_key(queue.value)], timeout=block_seconds)
    )
    if item is None:
        return None
    _, payload = item
    return ScanJob.loads(payload)


async def request_cancel(valkey: Valkey, scan_run_ids: Iterable[str]) -> None:
    ttl = get_settings().cancel_key_ttl_seconds
    async with valkey.pipeline(transaction=False) as pipe:
        n = 0
        for run_id in scan_run_ids:
            pipe.set(cancel_key(run_id), "1", ex=ttl)
            n += 1
        if n:
            await pipe.execute()


async def is_cancelled(valkey: Valkey, scan_run_id: str) -> bool:
    return bool(await valkey.exists(cancel_key(scan_run_id)))
