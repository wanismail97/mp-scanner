import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    title: str
    body: str | None
    search_profile_id: uuid.UUID | None
    listing_id: uuid.UUID | None
    scan_run_id: uuid.UUID | None
    payload: dict[str, Any]
    status: str
    created_at: datetime
    read_at: datetime | None


class ReadAllOut(BaseModel):
    updated: int
