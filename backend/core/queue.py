"""Valkey connection, typed command helpers and queue key naming."""

from collections.abc import Awaitable
from typing import Any, cast

from valkey.asyncio import Valkey

from core.config import get_settings

_client: Valkey | None = None


def get_valkey() -> Valkey:
    global _client
    if _client is None:
        _client = Valkey.from_url(get_settings().valkey_url, decode_responses=True)
    return _client


async def close_valkey() -> None:
    global _client
    if _client is not None:
        await _client.aclose()
    _client = None


def key(*parts: str) -> str:
    return ":".join([get_settings().queue_prefix, *parts])


def queue_key(strategy_queue: str) -> str:
    return key("queue", strategy_queue)


def delayed_key() -> str:
    return key("delayed")


def cancel_key(scan_run_id: str) -> str:
    return key("cancel", scan_run_id)


def concurrency_key(connector_id: str) -> str:
    return key("concurrency", connector_id)


async def run_script(client: Valkey, script: str, keys: list[str], args: list[object]) -> Any:
    """EVAL a Lua script (valkey's type stubs mix sync and async return types)."""
    return await cast(
        Awaitable[Any], client.eval(script, len(keys), *keys, *[str(a) for a in args])
    )
