import random
import uuid
from datetime import UTC, datetime, timedelta

from core.enums import ExecutionStrategy, WorkerQueue, queue_for_strategy
from modules.scheduler.finalize import derive_status
from modules.scheduler.service import current_slot, idempotency_key
from workers.backoff import backoff_delay

T0 = datetime(2026, 12, 28, 15, 0, tzinfo=UTC)


def test_slot_on_time_and_future() -> None:
    assert current_slot(T0, 300, T0) == T0
    assert current_slot(T0, 300, T0 - timedelta(seconds=10)) == T0


def test_missed_slots_collapse_to_latest() -> None:
    now = T0 + timedelta(seconds=300 * 7 + 42)
    assert current_slot(T0, 300, now) == T0 + timedelta(seconds=300 * 7)


def test_idempotency_key_is_per_schedule_and_slot() -> None:
    sid = uuid.uuid4()
    assert idempotency_key(sid, T0) == idempotency_key(sid, T0)
    assert idempotency_key(sid, T0) != idempotency_key(sid, T0 + timedelta(seconds=300))
    assert idempotency_key(sid, T0) != idempotency_key(uuid.uuid4(), T0)


def test_backoff_exponential_capped() -> None:
    d = [backoff_delay(a, base=5, cap=60, jitter=0) for a in range(1, 6)]
    assert d == [5, 10, 20, 40, 60]
    rng = random.Random(1)
    j = backoff_delay(3, base=5, cap=60, jitter=0.2, rng=rng)
    assert 16 <= j <= 24
    assert backoff_delay(1, base=5, cap=60, jitter=0, retry_after=90) == 90


def test_derive_run_status() -> None:
    assert derive_status(["completed", "completed"]) == "completed"
    assert derive_status(["completed", "failed"]) == "partial"
    assert derive_status(["failed", "failed"]) == "failed"
    assert derive_status(["completed", "paused"]) == "paused"
    assert derive_status(["completed", "running"]) is None
    assert derive_status([]) is None


def test_queue_routing() -> None:
    assert queue_for_strategy(ExecutionStrategy.BROWSER) == WorkerQueue.BROWSER
    assert queue_for_strategy(ExecutionStrategy.HTTP) == WorkerQueue.HTTP
    assert queue_for_strategy(ExecutionStrategy.MOCK) == WorkerQueue.HTTP
