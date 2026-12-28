"""Exponential backoff for job retries."""

import random


def backoff_delay(
    attempt: int,
    *,
    base: float,
    cap: float,
    jitter: float = 0.2,
    retry_after: float | None = None,
    rng: random.Random | None = None,
) -> float:
    """Delay before retry after failed attempt `attempt` (1-based).

    base * 2^(attempt-1), capped at `cap`, with +/- `jitter` fraction. A connector-supplied
    `retry_after` (e.g. rate limiting) is honoured as a lower bound.
    """
    delay = min(cap, base * (2 ** max(attempt - 1, 0)))
    if jitter:
        delay *= 1 + (rng or random).uniform(-jitter, jitter)
    if retry_after is not None:
        delay = max(delay, retry_after)
    return max(delay, 0.0)
