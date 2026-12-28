"""Synchronise connectors registered in code into the `marketplaces` and `connectors` tables.

Only metadata is written; operational settings changed in the database (enabled,
concurrency, timeout, config) are preserved on later syncs. New real marketplaces are inserted
disabled (`enabled_by_default`), so nothing contacts a marketplace until the owner enables it.
"""

from sqlalchemy import case, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from connectors.registry import available_connectors
from core.enums import HealthStatus
from core.models import Connector, Marketplace


async def sync_connector_registry(session: AsyncSession) -> list[str]:
    registered = available_connectors()
    for cls in registered.values():
        meta = cls.metadata
        await session.execute(
            insert(Marketplace)
            .values(
                id=meta.marketplace_id,
                name=meta.marketplace_name,
                base_url=meta.marketplace_base_url,
                enabled=meta.enabled_by_default,
            )
            .on_conflict_do_update(
                index_elements=[Marketplace.id],
                set_={"name": meta.marketplace_name, "base_url": meta.marketplace_base_url},
            )
        )
        await session.execute(
            insert(Connector)
            .values(
                id=meta.id,
                marketplace_id=meta.marketplace_id,
                name=meta.name,
                execution_strategy=meta.execution_strategy.value,
                capabilities=meta.capabilities.model_dump(),
                enabled=meta.enabled_by_default,
                concurrency=meta.default_concurrency,
                timeout_seconds=meta.default_timeout_seconds,
                max_attempts=meta.default_max_attempts,
            )
            .on_conflict_do_update(
                index_elements=[Connector.id],
                set_={
                    "name": meta.name,
                    "marketplace_id": meta.marketplace_id,
                    "execution_strategy": meta.execution_strategy.value,
                    "capabilities": meta.capabilities.model_dump(),
                    "health_status": case(
                        (
                            Connector.health_status == HealthStatus.DISABLED.value,
                            HealthStatus.UNKNOWN.value,
                        ),
                        else_=Connector.health_status,
                    ),
                },
            )
        )
    # Connectors present in the database but not available in code cannot run.
    await session.execute(
        update(Connector)
        .where(Connector.id.not_in(list(registered) or [""]))
        .values(health_status=HealthStatus.DISABLED.value)
    )
    return list(registered)
