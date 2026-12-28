"""Per-connector concurrency limits shared by all workers (Valkey leases with expiry)."""

import time

from valkey.asyncio import Valkey

from core.queue import concurrency_key, run_script

_ACQUIRE_LUA = """
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ARGV[1])
if redis.call('ZSCORE', KEYS[1], ARGV[4]) then
  redis.call('ZADD', KEYS[1], ARGV[2], ARGV[4])
  return 1
end
if redis.call('ZCARD', KEYS[1]) < tonumber(ARGV[3]) then
  redis.call('ZADD', KEYS[1], ARGV[2], ARGV[4])
  return 1
end
return 0
"""


async def acquire(
    valkey: Valkey, connector_id: str, lease_id: str, limit: int, lease_seconds: float
) -> bool:
    now = time.time()
    ok = await run_script(
        valkey,
        _ACQUIRE_LUA,
        [concurrency_key(connector_id)],
        [now, now + lease_seconds, limit, lease_id],
    )
    return bool(ok)


async def release(valkey: Valkey, connector_id: str, lease_id: str) -> None:
    await valkey.zrem(concurrency_key(connector_id), lease_id)
