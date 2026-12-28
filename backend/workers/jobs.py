"""Scan job payload passed through the Valkey queue."""

import json
import uuid

from pydantic import BaseModel

from core.enums import WorkerQueue


class ScanJob(BaseModel):
    """One connector of one scan run. Idempotency is enforced by the database row state."""

    scan_run_connector_id: uuid.UUID
    scan_run_id: uuid.UUID
    connector_id: str
    queue: WorkerQueue

    def dumps(self) -> str:
        return self.model_dump_json()

    @classmethod
    def loads(cls, data: str) -> "ScanJob":
        return cls.model_validate(json.loads(data))
